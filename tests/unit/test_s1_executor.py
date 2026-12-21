import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.contracts import Answer
from app.assessments.s1_checks import areas, find_quote, quote_problem
from app.assessments.s1_executor import (
    GatewayAnswerer,
    GatewayTermFilter,
    KiAnswer,
    KiBatch,
    KiBatchItem,
    S1Executor,
    SourceVerdict,
    TermVerdict,
    failure_reason,
    finding_kind,
    relevance,
    select,
)
from app.assessments.s1_inputs import GateReport, S1Inputs
from app.assessments.standard_rule import StandardRuleConfig, evaluate
from app.llm.errors import LLMError
from app.services.language_tool import LocalLanguageTool

from tests.fixtures.s1_thesis import FIRST, PROSE, thesis

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic"
QUOTE = "Problem: Die Musterfabrik prüft Bauteile heute vollständig manuell."
INTRO = "Das Problem der Modellfabrik ist die manuelle Prüfung aller gefertigten Bauteile."
OUTRO = "Die Arbeit zeigt eine klare Grenze der kleinen synthetischen Stichprobe auf."
DEFECT = "Eine Forschungsfrage wird in dieser Einleitung bewusst nicht formuliert."
HUMAN = {q for q, v in ScientificCatalog().questions.items() if v["methode"] == "MENSCH"}


def inputs(**updates):
    raw = json.loads((FIXTURES / "s1_research_core.json").read_text("utf-8"))
    raw.pop("_comment")
    raw["pages"] = {int(k): v for k, v in raw["pages"].items()}
    return S1Inputs.model_validate({**raw, **updates})


def document(intro=INTRO, **updates):
    pages = thesis(
        **{
            f"p{FIRST}": "1 Einleitung\n" + intro + " " + PROSE,
            f"p{FIRST + 22}": "4 Fazit\n" + OUTRO + " " + PROSE,
        }
    )
    return S1Inputs(pages=pages, extraction_complete=True, **updates)


def catalog():
    return ScientificCatalog()


def run(executor, source=None, **kwargs):
    return asyncio.run(executor.run("case-s1", "PA1", source or inputs(), **kwargs))


class Recorder:
    """Single-question answerer (one call per question)."""

    def __init__(self, result="ja", quote=QUOTE, page=2, reasoning=""):
        self.questions = []
        self.answer = KiAnswer(result=result, quote=quote, page=page, reasoning=reasoning)

    async def __call__(self, question, pages):
        self.questions.append(question["id"])
        return self.answer


class Scripted:
    """Bundled answerer: one call per criterion, scripted answers per question id."""

    def __init__(self, answers=None, error=None):
        self.answers, self.error = answers or {}, error
        self.calls, self.model_calls = [], 0

    async def answer_many(self, questions, pages, context):
        self.calls.append(([q["id"] for q in questions], dict(pages), context))
        if self.error:
            raise self.error
        self.model_calls += 1
        return KiBatch(
            answers=[
                KiBatchItem(question_id=q["id"], **self.answers[q["id"]].model_dump())
                for q in questions
                if q["id"] in self.answers
            ]
        )


def by_id(result):
    return {r.question_id: r for r in result.results}


def findings(result):
    return {f.question_id: f for f in result.findings}


# ----------------------------------------------------------------------------- scope and coverage


def test_executor_answers_113_questions_and_never_asks_the_13_human_ones():
    recorder = Recorder()
    result = run(S1Executor(catalog(), answerer=recorder))
    assert len(result.results) == 113 and len(HUMAN) == 13
    assert not HUMAN & {r.question_id for r in result.results}
    assert not HUMAN & set(recorder.questions)
    rows = catalog().coverage("PA1", result.results)
    assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
    assert sum(r["disposition"] == "REVIEWED" for r in rows) == 113


def test_failed_calls_are_not_run_with_distinct_reasons_never_reviewed():
    # An exhausted budget and an unavailable model are different, and both NOT_RUN.
    budget = LLMError(429, "Modellaufruf- oder Tokenbudget ist ausgeschöpft.")
    assert failure_reason(budget) == "BUDGET_EXHAUSTED"
    assert failure_reason(LLMError(429, "MODEL_QUEUE_FULL")) == "MODEL_UNAVAILABLE"
    assert failure_reason(TimeoutError()) == "MODEL_UNAVAILABLE"
    for error, reason in [(budget, "BUDGET_EXHAUSTED"), (LLMError(502, "x"), "MODEL_UNAVAILABLE")]:
        result = run(S1Executor(catalog(), answerer=Scripted(error=error)), document())
        item = by_id(result)["1.1-K1"]
        assert (item.answer, item.not_verifiable_reason) == (Answer.NOT_VERIFIABLE, reason)
        rows = {r["question_id"]: r for r in catalog().coverage("PA1", result.results)}
        assert rows["1.1-K1"]["disposition"] == "NOT_RUN"
        assert rows["4.2-K1"]["disposition"] == "REVIEWED"  # rule handlers still ran


def test_missing_model_is_service_disabled():
    first = by_id(run(S1Executor(catalog())))["1.1-K1"]
    assert (first.answer, first.not_verifiable_reason) == (
        Answer.NOT_VERIFIABLE,
        "SERVICE_DISABLED",
    )


# ----------------------------------------------------------------------------- gate 1


def test_yes_needs_a_quote_from_the_questions_own_search_area():
    inside = Scripted({"1.1-K1": KiAnswer(result="ja", quote=INTRO, page=FIRST)})
    item = by_id(run(S1Executor(catalog(), answerer=inside), document()))["1.1-K1"]
    assert item.answer == Answer.FULFILLED and item.evidence_ids[0].startswith(f"s1:{FIRST}:")
    # A verbatim quote from the conclusion does not prove an introduction question.
    outside = Scripted({"1.1-K1": KiAnswer(result="ja", quote=OUTRO, page=FIRST + 22)})
    item = by_id(run(S1Executor(catalog(), answerer=outside), document()))["1.1-K1"]
    assert item.answer == Answer.UNCLEAR and not item.evidence_ids


def test_no_is_possible_with_a_reason_and_a_located_quote_or_the_whole_area():
    # NOT_FULFILLED with search scope, reason and rule version.
    reason = "Die Einleitung nennt keine Forschungsfrage."
    with_quote = Scripted(
        {"1.1-K1": KiAnswer(result="nein", quote=DEFECT, page=FIRST, reasoning=reason)}
    )
    result = run(S1Executor(catalog(), answerer=with_quote), document(intro=DEFECT))
    item = by_id(result)["1.1-K1"]
    assert item.answer == Answer.NOT_FULFILLED
    assert item.absence_reason == reason and item.search_scope == ["einleitung"]
    assert item.rule_version and item.evidence_ids
    assert result.gate_routes["1.1-K1"] == "2b"  # core NOT_FULFILLED goes to gate 2b
    finding = findings(result)["1.1-K1"]
    assert finding.kind == "CRITICISM" and finding.relevance == "HIGH"
    assert "GATE_2B_REQUIRED" in finding.uncertainties

    whole_area = Scripted({"1.1-K1": KiAnswer(result="nein", reasoning=reason)})
    item = by_id(run(S1Executor(catalog(), answerer=whole_area), document()))["1.1-K1"]
    assert item.answer == Answer.NOT_FULFILLED and not item.evidence_ids


@pytest.mark.parametrize(
    "answer, source",
    [
        (KiAnswer(result="nein"), None),  # no reason
        (KiAnswer(result="nein", reasoning="fehlt"), {1: "Ohne Kapitel. " + PROSE}),  # no area
        (KiAnswer(result="nein", quote="Nicht im Dokument vorhandener Satz mit Worten."), None),
    ],
)
def test_no_without_reason_area_or_located_quote_stays_unclear(answer, source):
    source = S1Inputs(pages=source, extraction_complete=True) if source else document()
    item = by_id(run(S1Executor(catalog(), answerer=Scripted({"1.1-K1": answer})), source))
    assert item["1.1-K1"].answer == Answer.UNCLEAR


def test_no_over_an_incomplete_extraction_stays_unclear():
    reason = "Die Einleitung nennt keine Forschungsfrage."
    answerer = Scripted({"1.1-K1": KiAnswer(result="nein", reasoning=reason)})
    source = document().model_copy(update={"extraction_complete": False})
    assert by_id(run(S1Executor(catalog(), answerer=answerer), source))["1.1-K1"].answer == (
        Answer.UNCLEAR
    )


def test_quote_rules_normalize_and_bound_the_quote():
    # Typographic quotes, soft hyphens and line-break hyphenation still match.
    pages = {
        1: "Er sagt „Die Modell-\nfabrik prüft alle Bau\u00adteile sorgfältig und vollständig“."
    }
    assert find_quote(pages, '"Die Modellfabrik prüft alle Bauteile sorgfältig und', 1)
    # A minimum length and at most three sentences.
    assert quote_problem("Zu kurz.")
    assert quote_problem("Eins ist hier. Zwei ist hier. Drei ist hier. Vier ist auch noch hier.")
    assert not quote_problem(INTRO)
    assert find_quote(pages, "kurz", 1) is None


def test_not_applicable_needs_catalog_exception_and_located_quote():
    result = run(
        S1Executor(catalog(), answerer=Recorder("nicht_anwendbar")), inputs(extraction_warnings=[])
    )
    items = by_id(result)
    assert items["4.4-E1"].answer == Answer.NOT_APPLICABLE  # has nicht_anwendbar_wenn
    assert items["1.1-K1"].answer == Answer.UNCLEAR  # no exception defined


# ----------------------------------------------------------------------------- relevance


def test_relevance_and_kind_follow_the_concept():
    assert relevance("Kern", Answer.NOT_FULFILLED, False) == "HIGH"
    assert relevance("Kern", Answer.UNCLEAR, False) == "MEDIUM"
    assert relevance("Exzellenz", Answer.NOT_FULFILLED, False) == "MEDIUM"  # R3
    assert relevance("Exzellenz", Answer.FULFILLED, False) == "LOW"
    assert relevance("Kern", Answer.NOT_FULFILLED, True) == "LOW"  # preset findings
    assert relevance("Exzellenz", Answer.NOT_FULFILLED, False, style_hint=True) == "LOW"
    assert finding_kind("Kern", Answer.FULFILLED) == "OBSERVATION"  # no automatic strength
    assert finding_kind("Exzellenz", Answer.FULFILLED) == "STRENGTH"


def test_core_ja_and_strengths_go_to_gate_2a_and_count_only_after_it():
    answerer = Scripted(
        {
            "1.1-K1": KiAnswer(result="ja", quote=INTRO, page=FIRST),
            "1.1-E1": KiAnswer(result="ja", quote=INTRO, page=FIRST),
        }
    )
    result = run(S1Executor(catalog(), answerer=answerer), document())
    assert findings(result)["1.1-E1"].kind == "STRENGTH"
    # A located quote proves the location only: a core "ja" needs gate 2a as well.
    assert result.gate_routes["1.1-E1"] == "2a" and result.gate_routes["1.1-K1"] == "2a"
    pending = result.standard_inputs(GateReport())
    assert not pending["1.1-K1"].gate_passed and not pending["1.1-E1"].gate_passed
    gate = GateReport.model_validate(
        {
            "answers": [
                {"question_id": "1.1-E1", "gate": "2a", "status": "PASSED"},
                {"question_id": "1.1-K1", "gate": "2a", "status": "PASSED"},
            ]
        }
    )
    assert result.standard_inputs(gate)["1.1-E1"].gate_passed
    assert result.standard_inputs(gate)["1.1-K1"].gate_passed
    report = evaluate(
        catalog().data, "PA1", result.standard_inputs(gate), config=StandardRuleConfig(True)
    )
    assert report.automatic_grade_effect is False


def test_every_finding_is_validated_and_layer_one():
    result = run(S1Executor(catalog(), answerer=Recorder()))
    for item in result.results:
        if item.answer == Answer.NOT_VERIFIABLE:
            assert item.not_verifiable_reason
        if item.answer in {Answer.FULFILLED, Answer.PARTIAL}:
            assert item.evidence_ids and all(e.startswith("s1:") for e in item.evidence_ids)
    rows = findings(result)
    assert len(rows) == 113 and all(f.layer == "S1" for f in rows.values())
    assert {f.module for f in rows.values()} <= {
        "s1.regel",
        "s1.ki",
        "s1.ki_regel",
        "s1.palleduhn_stil",
    }
    assert rows["4.3-E3"].module == "s1.palleduhn_stil"
    assert rows["4.3-E3"].relevance == "LOW"
    assert rows["1.1-K1"].is_core_question is True
    assert rows["1.1-E1"].is_core_question is False


# ----------------------------------------------------------------------------- selection


def test_batch_text_comes_from_the_chapters_of_the_search_area():
    answerer = Scripted()
    run(S1Executor(catalog(), answerer=answerer), document())
    ids, pages, context = next(c for c in answerer.calls if "1.1-K1" in c[0])
    assert set(pages) == {FIRST, FIRST + 1, FIRST + 2}  # 1.1 searches the introduction only
    assert sum(len(t) for t in pages.values()) <= 12000 + 200
    assert context["question_pages"]["1.1-K1"] == [FIRST, FIRST + 1, FIRST + 2]
    assert set(context["research_core"]) <= {
        "problem",
        "ziel",
        "hauptfragen",
        "teilfragen",
        "abgrenzung",
    }


def test_selection_marks_an_area_covered_only_if_it_was_sent_completely():
    area_map = areas(document().pages, True)
    question = {"id": "x", "suchbereich": ["hauptteil"]}
    assert not select([question], area_map).covered["x"]  # 13 pages exceed the batch
    assert select([{"id": "y", "suchbereich": ["einleitung"]}], area_map).covered["y"]
    assert not select([{"id": "z", "suchbereich": ["anhang"]}], area_map).covered["z"]
    # Fair share: a later question still gets text from its own area.
    many = [{"id": f"g{i}", "suchbereich": ["gesamt"]} for i in range(3)]
    late = {"id": "late", "suchbereich": ["fazit"]}
    chosen = select([*many, late], area_map)
    late_pages = {p for p, _, _ in chosen.allowed["late"]}
    assert late_pages and late_pages <= {FIRST + 22, FIRST + 23, FIRST + 24}
    assert not chosen.covered["late"]
    assert sum(e - s for p, s, e in {r for rs in chosen.allowed.values() for r in rs}) <= 12000


# ----------------------------------------------------------------------------- blocked inputs


def test_extraction_loss_and_locked_appendix_are_not_verifiable_not_no():
    broken = run(
        S1Executor(catalog(), answerer=Recorder()),
        inputs(extraction_warnings=["EXTRACTION_UNRELIABLE"]),
    )
    assert {r.answer for r in broken.results} == {Answer.NOT_VERIFIABLE}
    assert {r.not_verifiable_reason for r in broken.results} == {"EXTRACTION_UNRELIABLE"}
    locked = run(
        S1Executor(catalog(), answerer=Recorder()), inputs(extraction_warnings=["LOCKED_APPENDIX"])
    )
    reasons = {r.question_id: r.not_verifiable_reason for r in locked.results}
    assert reasons["4.4-E1"] == "LOCKED_APPENDIX" and reasons["1.1-K1"] == ""


def test_context_incomplete_makes_every_answer_not_verifiable_with_that_reason():
    result = run(
        S1Executor(catalog(), answerer=Recorder()),
        inputs(extraction_warnings=["CONTEXT_INCOMPLETE"]),
    )
    assert {r.answer for r in result.results} == {Answer.NOT_VERIFIABLE}
    assert {r.not_verifiable_reason for r in result.results} == {"CONTEXT_INCOMPLETE"}


def test_rule_handlers_measure_and_layout_questions_stay_not_verifiable():
    items = by_id(run(S1Executor(catalog()), document()))
    assert items["4.2-K1"].answer == Answer.FULFILLED
    assert items["4.1-K3"].not_verifiable_reason == "LAYOUT_DATA_UNAVAILABLE"
    assert items["4.4-K1"].answer == Answer.FULFILLED  # The text part can be delimited.
    assert items["4.3-K1"].not_verifiable_reason == "SERVICE_DISABLED"


# ----------------------------------------------------------------------------- language (4.3)


def language_tool(matches_per_page):
    def handler(request):
        matches = [
            {"offset": 5, "length": 3, "message": "m", "rule": {"id": "RULE"}}
        ] * matches_per_page
        return httpx.Response(200, json={"matches": matches})

    return LocalLanguageTool(enabled=True, transport=httpx.MockTransport(handler))


def language_run(tool, term_filter=None, classification="PUBLIC"):
    executor = S1Executor(catalog(), language_tool=tool, term_filter=term_filter)
    return run(executor, document(), classification=classification)


def test_language_rate_per_page_with_complete_check_is_measured():
    clean = by_id(language_run(language_tool(0)))
    assert clean["4.3-K1"].answer == Answer.FULFILLED and clean["4.3-K1"].evidence_ids
    one = language_run(language_tool(1))
    assert by_id(one)["4.3-K1"].answer == Answer.NOT_FULFILLED  # 1.0 per page reaches the limit
    assert one.measurements["4.3-K1"] == 1.0


def test_term_filter_cannot_push_the_rate_to_zero():
    async def drop_everything(quotes):
        return set(quotes) | {"never flagged"}

    filtered = language_run(language_tool(1), term_filter=drop_everything)
    assert filtered.measurements["4.3-K1"] == 1.0  # Proposal dropped, rate unchanged
    assert "dropped" in by_id(filtered)["4.3-K1"].rationale


def test_language_tool_stays_off_for_private_documents_and_when_disabled():
    private = by_id(language_run(language_tool(0), classification="RESTRICTED"))
    assert private["4.3-K1"].not_verifiable_reason == "SERVICE_DISABLED"
    off = by_id(language_run(LocalLanguageTool(enabled=False)))
    assert off["4.3-K1"].not_verifiable_reason == "SERVICE_DISABLED"


def test_language_tool_counts_only_spelling_grammar_punctuation_and_skips_code():
    def handler(request):
        matches = [
            {
                "offset": 0,
                "length": 4,
                "message": "Typo",
                "rule": {"id": "GERMAN_SPELLER_RULE", "category": {"id": "TYPOS"}},
            },
            {
                "offset": 5,
                "length": 4,
                "message": "Style hint",
                "rule": {"id": "STYLE_WORD", "category": {"id": "STYLE"}},
            },
            {
                "offset": 10,
                "length": 4,
                "message": "Typography hint",
                "rule": {"id": "TYPO_RULE", "category": {"id": "TYPOGRAPHY"}},
            },
            {
                "offset": 16,
                "length": 7,
                "message": "Inside inline code",
                "rule": {"id": "GERMAN_SPELLER_RULE", "category": {"id": "TYPOS"}},
            },
        ]
        return httpx.Response(200, json={"matches": matches})

    tool = LocalLanguageTool(enabled=True, transport=httpx.MockTransport(handler))
    page_text = "Fehl wort test `foo_bar` " + PROSE * 4
    result = asyncio.run(tool.check_pages({1: page_text}, classification="PUBLIC"))
    assert result["status"] == "COMPLETED_PAGE_CHECK"
    assert result["pages"][1] == 1  # only the TYPOS match outside inline code counts
    assert result["skipped_style_matches"] == 2
    assert "TYPOS" in result["counted_categories"] and "GRAMMAR" in result["counted_categories"]


def test_language_tool_keeps_partial_result_when_one_page_fails():
    def handler(request):
        if b"FAILPAGE" in request.content:
            return httpx.Response(500)
        return httpx.Response(200, json={"matches": []})

    tool = LocalLanguageTool(enabled=True, transport=httpx.MockTransport(handler))
    pages = {1: PROSE * 4, 2: "FAILPAGE " + PROSE * 4, 3: PROSE * 4}
    result = asyncio.run(tool.check_pages(pages, classification="PUBLIC"))
    assert result["status"] == "COMPLETED_PAGE_CHECK"
    assert sorted(result["pages"]) == [1, 3] and result["pages_total"] == 3
    assert result["complete"] is False  # the failed page is reported, never extrapolated


def test_language_tool_reports_unavailable_when_no_page_could_be_checked():
    tool = LocalLanguageTool(
        enabled=True, transport=httpx.MockTransport(lambda request: httpx.Response(500))
    )
    result = asyncio.run(tool.check_pages({1: PROSE * 4}, classification="PUBLIC"))
    assert result["status"] == "UNAVAILABLE_REQUIRES_HUMAN" and result["pages"] == {}


def test_language_tool_partial_sample_stays_unclear_with_scope_note():
    tool = language_tool(2)
    # Force an incomplete sample by setting a page above the 15,000-char cap.
    pages = thesis(**{f"p{FIRST}": "1 Einleitung\n" + ("Beispielsatz im Textteil. " * 700)})
    res = run(
        S1Executor(catalog(), language_tool=tool),
        S1Inputs(pages=pages, extraction_complete=True),
        classification="PUBLIC",
    )
    item = by_id(res)["4.3-K1"]
    assert item.answer == Answer.UNCLEAR
    assert "sample only" in item.rationale
    assert "4.3-K1" in res.measurements


# ----------------------------------------------------------------------------- presets and modules


def test_preset_only_questions_are_skipped_for_neutral_and_low_for_presets():
    plain = catalog()
    plain.data["palleduhn_deltas"]["eintraege"] = [
        {
            "id": "D1",
            "frage_id": "1.1-E1",
            "preset_only": True,
            "kapitel": None,
            "formulierung": "x",
        }
    ]
    neutral = run(S1Executor(plain, answerer=Recorder()))
    assert "1.1-E1" not in {r.question_id for r in neutral.results}
    other = run(S1Executor(plain, answerer=Recorder()), inputs(supervisor_preset="palleduhn_2026"))
    finding = findings(other)["1.1-E1"]
    assert finding.preset_only is True and finding.relevance == "LOW"
    assert other.preset_only_ids == {"1.1-E1"} and "1.1-E1" not in other.gate_routes


def test_module_names_follow_method_delta_and_preset():
    plain = catalog()
    plain.data["palleduhn_deltas"]["eintraege"] = [
        {"id": "D0", "frage_id": "4.2-K1", "kategorie": "!", "kapitel": None, "formulierung": "w"},
        {
            "id": "D1",
            "frage_id": "1.1-K2",
            "kategorie": "Stil",
            "kapitel": None,
            "formulierung": "x",
        },
        {
            "id": "D2",
            "frage_id": "1.1-E1",
            "preset_only": True,
            "kapitel": None,
            "formulierung": "x",
        },
    ]
    result = run(S1Executor(plain, answerer=Recorder()), inputs(supervisor_preset="palleduhn_2026"))
    modules = {f.question_id: f.module for f in result.findings}
    assert modules["1.1-K1"] == "s1.ki" and modules["4.2-K1"] == "s1.regel"
    assert modules["4.3-K1"] == "s1.ki_regel" and modules["1.1-K2"] == "s1.palleduhn_stil"
    assert modules["1.1-E1"] == "s1.preset"


def test_style_hint_deltas_are_exported_for_the_standard_rule_exclusion():
    plain = catalog()
    plain.data["palleduhn_deltas"]["eintraege"] = [
        {
            "id": "D1",
            "frage_id": "1.1-E2",
            "stilhinweis": True,
            "kapitel": None,
            "formulierung": "z",
        }
    ]
    result = run(S1Executor(plain, answerer=Recorder()))
    assert result.style_hint_ids == {"1.1-E2"}
    report = evaluate(
        plain.data,
        "PA1",
        result.standard_inputs(GateReport()),
        style_hints=result.style_hint_ids,
        preset_only=result.preset_only_ids,
    )
    first = next(c for c in report.criteria if c.criterion_id == "1.1")
    assert first.excluded["1.1-E2"] == "STYLE_HINT"


# ----------------------------------------------------------------------------- gateway adapters


def test_gateway_adapters_send_only_document_data_and_return_subsets():
    calls = []

    class Gateway:
        async def complete(self, *args, **kwargs):
            calls.append((args, kwargs))
            output = kwargs["output_type"]
            parsed = {
                KiAnswer: KiAnswer(result="unklar"),
                TermVerdict: TermVerdict(terms=["GPU", "invented"]),
                SourceVerdict: SourceVerdict(entries=[{"index": 0, "type": "MONOGRAPHIE"}]),
            }[output]
            return SimpleNamespace(), parsed

    adapter = (Gateway(), "model", "synthesis", "PUBLIC", object(), None)
    question = catalog().questions["1.1-K1"]
    answer = asyncio.run(GatewayAnswerer(*adapter)(question, {2: "Text"}))
    terms = asyncio.run(GatewayTermFilter(*adapter)(["GPU", "Fehlr"]))
    sources = asyncio.run(GatewayAnswerer(*adapter).classify_sources(["Eintrag"]))
    assert answer.result == "unklar" and terms == {"GPU"}
    assert sources.entries[0].type == "MONOGRAPHIE"
    payload = json.loads(calls[0][0][3][1]["content"])
    assert set(payload) == {"question", "exception_if_not_applicable", "search_areas", "pages"}
    assert calls[0][1]["output_type"] is KiAnswer


@pytest.mark.parametrize("bad", ["points", "grade"])
def test_model_answer_schema_has_no_grade_or_points_fields(bad):
    for model in (KiAnswer, TermVerdict, SourceVerdict):
        assert bad not in model.model_fields


def test_gateway_context_budget_fits_8192_model_on_full_30_page_thesis():
    """Regression: full thesis with real LLMGateway (context_length=8192) never hits HTTP 422."""
    from app.assessments.s1_gate import GatewayGate
    from app.core.configuration import RuntimeConfig
    from app.llm.gateway import CallBudget, LLMGateway
    from app.llm.providers.demo import DemoProvider
    from app.security.access_control import Principal, current_principal
    from app.security.information_flow import InformationLabel

    from tests.fixtures import CONFIG

    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": DemoProvider()}, config.policy)
    label = InformationLabel("PUBLIC", "case-8192", frozenset({"doc-8192"}))
    budget = CallBudget(config.limits.s1_max_model_calls, config.limits.s1_max_tokens)
    gate_budget = CallBudget(
        config.limits.s1_gate_max_model_calls, config.limits.s1_gate_max_tokens
    )
    answerer = GatewayAnswerer(gateway, "qwen", "synthesis", "PUBLIC", budget, label)
    gate = GatewayGate(gateway, "mistral", "reviewer", "PUBLIC", gate_budget, label)
    token = current_principal.set(
        Principal("synthetic-test", permissions=frozenset({"read", "process"}))
    )
    try:
        result = run(S1Executor(catalog(), answerer=answerer, gate=gate), document())
    finally:
        current_principal.reset(token)
    assert not any("(422)" in r.rationale for r in result.results)
    not_run = [r for r in result.results if r.not_verifiable_reason == "MODEL_UNAVAILABLE"]
    assert not not_run


def test_placeholders_are_interpolated_and_sperrvermerk_resolves_4_1_e3():
    answerer = Scripted()
    pages = thesis(cover=thesis()[1] + "\nSperrvermerk\nVertrauliche Unternehmensdaten.")
    result = run(
        S1Executor(catalog(), answerer=answerer), S1Inputs(pages=pages, extraction_complete=True)
    )
    assert by_id(result)["4.1-E3"].answer == Answer.FULFILLED
    assert by_id(result)["4.1-E3"].rule_version == "s1-rule.sperrvermerk.v1"
    # Verify no uninterpolated {parameter} placeholders remain in any LLM question.
    for ids, _, _ in answerer.calls:
        assert "4.1-E3" not in ids
    # Check directly on render_question.
    from app.assessments.s1_executor import render_question

    params = {n: p.get("wert") for n, p in catalog().data["parameter"].items()}
    for qid in ("2.1-E2", "3.3-K2", "4.3-K2", "4.5-K4"):
        rendered = render_question(catalog().questions[qid], params)["frage"]
        assert "{" not in rendered and "5" in rendered


def test_interested_sources_precheck_resolves_or_passes_targeted_passages():
    # Default synthetic bibliography has no PRAXISQUELLE -> 3.3-K1 resolves deterministically.
    result = run(S1Executor(catalog(), answerer=Scripted()), document())
    assert by_id(result)["3.3-K1"].answer == Answer.NOT_APPLICABLE
    # With a corporate whitepaper cited in the text, 3.3-K1 goes to the LLM with targeted excerpts.
    answerer = Scripted()
    pages = thesis(
        **{f"p{FIRST + 1}": "Laut Hersteller (Firma 2024, S. 2) spart das System 50%. " + PROSE},
        bibliography=thesis()[FIRST + 25] + "\nFirma (2024): Whitepaper GmbH. Produktbeschreibung.",
    )
    run(S1Executor(catalog(), answerer=answerer), S1Inputs(pages=pages, extraction_complete=True))
    ctx_33 = next(ctx for ids, _, ctx in answerer.calls if "3.3-K1" in ids)
    assert ctx_33.get("interested_source_passages")
