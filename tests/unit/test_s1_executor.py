import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.contracts import Answer
from app.assessments.s1_executor import (
    GatewayAnswerer,
    GatewayTermFilter,
    KiAnswer,
    S1Executor,
    TermVerdict,
    excerpt,
    find_quote,
)
from app.assessments.s1_inputs import GateReport, S1Inputs
from app.assessments.standard_rule import StandardRuleConfig, evaluate
from app.llm.errors import LLMError
from app.services.language_tool import LocalLanguageTool

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic"
QUOTE = "Problem: Die Musterfabrik prüft Bauteile heute vollständig manuell."


def inputs(**updates):
    raw = json.loads((FIXTURES / "s1_research_core.json").read_text("utf-8"))
    raw.pop("_comment")
    raw["pages"] = {int(k): v for k, v in raw["pages"].items()}
    return S1Inputs.model_validate({**raw, **updates})


def catalog():
    return ScientificCatalog()


def run(executor, source=None, **kwargs):
    return asyncio.run(executor.run("case-s1", "PA1", source or inputs(), **kwargs))


class Recorder:
    def __init__(self, result="ja", quote=QUOTE, page=2):
        self.questions, self.answer = [], KiAnswer(result=result, quote=quote, page=page)

    async def __call__(self, question, pages, mode="answer"):
        self.questions.append(question["id"])
        return self.answer


def test_executor_answers_113_questions_and_never_asks_the_13_human_ones():
    recorder = Recorder()
    result = run(S1Executor(catalog(), answerer=recorder))
    human = {q for q, v in catalog().questions.items() if v["methode"] == "MENSCH"}
    assert len(result.results) == 113 and len(human) == 13
    assert not human & {r.question_id for r in result.results}
    assert not human & set(recorder.questions)
    rows = catalog().coverage("PA1", result.results)
    assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
    assert sum(r["disposition"] == "REVIEWED" for r in rows) == 113


def test_every_result_is_validated_or_honestly_unclear_or_not_verifiable_with_reason():
    result = run(S1Executor(catalog(), answerer=Recorder()))
    for item in result.results:
        assert item.answer in {
            Answer.FULFILLED,
            Answer.PARTIAL,
            Answer.UNCLEAR,
            Answer.NOT_VERIFIABLE,
        }
        if item.answer == Answer.NOT_VERIFIABLE:
            assert item.not_verifiable_reason
        if item.answer in {Answer.FULFILLED, Answer.PARTIAL}:
            assert item.evidence_ids and all(e.startswith("s1:") for e in item.evidence_ids)
    findings = {f.question_id: f for f in result.findings}
    assert len(findings) == 113 and all(f.layer == "S1" for f in findings.values())
    assert {f.module for f in findings.values()} <= {"s1.regel", "s1.ki", "s1.ki_regel"}
    assert findings["1.1-K1"].is_core_question is True
    assert findings["1.1-E1"].is_core_question is False
    assert all(
        f.relevance == "LOW" for f in findings.values() if f.verification_status != "PENDING"
    )


def test_quote_match_gives_location_but_missing_quote_stays_unclear():
    source = inputs()
    assert find_quote(source.pages, QUOTE, 2) == (2, 13, 80)
    assert find_quote(source.pages, "kurz", 2) is None  # too short to locate anything
    for answer, quote in [
        ("ja", "Dieser Satz steht nirgends in der Arbeit."),
        ("ja", ""),
        ("nein", QUOTE),
    ]:
        recorder = Recorder(answer, quote)
        result = run(S1Executor(catalog(), answerer=recorder))
        first = next(r for r in result.results if r.question_id == "1.1-K1")
        assert first.answer == Answer.UNCLEAR and not first.evidence_ids
    found = run(S1Executor(catalog(), answerer=Recorder()))
    assert next(r for r in found.results if r.question_id == "1.1-K1").evidence_ids == [
        "s1:2:13:80"
    ]


def test_not_applicable_needs_catalog_exception_and_located_quote():
    result = run(
        S1Executor(catalog(), answerer=Recorder("nicht_anwendbar")), inputs(extraction_warnings=[])
    )
    by_id = {r.question_id: r for r in result.results}
    assert by_id["4.4-E1"].answer == Answer.NOT_APPLICABLE  # has nicht_anwendbar_wenn
    assert by_id["1.1-K1"].answer == Answer.UNCLEAR  # no exception defined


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


def test_missing_model_or_failed_call_is_not_verifiable_with_reason():
    none = run(S1Executor(catalog()))
    first = next(r for r in none.results if r.question_id == "1.1-K1")
    assert (first.answer, first.not_verifiable_reason) == (
        Answer.NOT_VERIFIABLE,
        "SERVICE_DISABLED",
    )

    async def failing(question, pages):
        raise LLMError(429, "BUDGET")

    failed = run(S1Executor(catalog(), answerer=failing))
    assert (
        next(r for r in failed.results if r.question_id == "1.1-K1").answer == Answer.NOT_VERIFIABLE
    )


def test_rule_handlers_measure_what_is_measurable_and_admit_the_rest():
    result = run(S1Executor(catalog()))
    by_id = {r.question_id: r for r in result.results}
    assert by_id["4.2-K1"].answer == Answer.FULFILLED  # headings located in the mock
    assert by_id["4.1-K3"].not_verifiable_reason == "LAYOUT_DATA_UNAVAILABLE"
    # Open parameter, or (once textteil_definition is set) still no layout data to measure.
    expected = (
        "OPEN_PARAMETER"
        if catalog().data["parameter"]["textteil_definition"].get("wert") is None
        else "LAYOUT_DATA_UNAVAILABLE"
    )
    assert by_id["4.4-K2"].not_verifiable_reason == expected
    assert by_id["4.5-K1"].not_verifiable_reason == "NO_HANDLER"
    assert by_id["4.3-K1"].not_verifiable_reason == "SERVICE_DISABLED"
    assert all(r.answer != Answer.NOT_FULFILLED for r in result.results)  # no unapproved negatives


def test_presence_absence_is_never_a_proven_no():
    source = inputs(pages={1: "Eine Seite ohne Verzeichnisse."}, extraction_complete=True)
    result = run(S1Executor(catalog()), source)
    item = next(r for r in result.results if r.question_id == "4.2-K1")
    assert item.answer == Answer.UNCLEAR


def language_inputs():
    page = ("Dies ist ein sehr langer Beispieltext. " * 20).strip()
    return inputs(pages={1: page, 2: page}, extraction_complete=True)


def language_tool(matches_per_page):
    def handler(request):
        matches = [
            {"offset": 5, "length": 3, "message": "m", "rule": {"id": "RULE"}}
        ] * matches_per_page
        return httpx.Response(200, json={"matches": matches})

    return LocalLanguageTool(enabled=True, transport=httpx.MockTransport(handler))


def language_result(tool, term_filter=None, classification="PUBLIC"):
    executor = S1Executor(catalog(), language_tool=tool, term_filter=term_filter)
    return {
        r.question_id: r
        for r in run(executor, language_inputs(), classification=classification).results
    }


def test_language_rate_per_page_with_complete_check_is_measured():
    clean = language_result(language_tool(0))
    assert clean["4.3-K1"].answer == Answer.FULFILLED and clean["4.3-E1"].answer == Answer.FULFILLED
    assert clean["4.3-K1"].evidence_ids
    one = asyncio.run(
        S1Executor(catalog(), language_tool=language_tool(1)).run(
            "case", "PA1", language_inputs(), classification="PUBLIC"
        )
    )
    assert {r.question_id: r.answer for r in one.results}["4.3-K1"] == Answer.UNCLEAR
    assert one.measurements["4.3-K1"] == 1.0  # one finding per page


def test_term_filter_can_only_drop_flagged_strings_and_lowers_the_rate():
    async def drop_everything(quotes):
        return set(quotes) | {"never flagged"}

    filtered = asyncio.run(
        S1Executor(catalog(), language_tool=language_tool(1), term_filter=drop_everything).run(
            "case", "PA1", language_inputs(), classification="PUBLIC"
        )
    )
    assert filtered.measurements["4.3-K1"] == 0.0
    assert {r.question_id: r.answer for r in filtered.results}["4.3-K1"] == Answer.FULFILLED


def test_language_tool_stays_off_for_private_documents_and_when_disabled():
    private = language_result(language_tool(0), classification="RESTRICTED")
    assert private["4.3-K1"].not_verifiable_reason == "SERVICE_DISABLED"
    off = language_result(LocalLanguageTool(enabled=False))
    assert off["4.3-K1"].not_verifiable_reason == "SERVICE_DISABLED"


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
    finding = next(f for f in other.findings if f.question_id == "1.1-E1")
    assert finding.preset_only is True and finding.relevance == "LOW"
    assert other.preset_only_ids == {"1.1-E1"}


def test_standard_rule_counts_only_answers_that_passed_the_gate():
    result = run(S1Executor(catalog(), answerer=Recorder()))
    nothing = result.standard_inputs(GateReport())
    assert not any(v.gate_passed for v in nothing.values())
    gate = GateReport.model_validate(
        {
            "answers": [
                {"question_id": q, "status": "PASSED"} for q in ("1.1-K1", "1.1-K2", "1.1-K3")
            ]
        }
    )
    report = evaluate(
        catalog().data,
        "PA1",
        result.standard_inputs(gate),
        config=StandardRuleConfig(show_tendency=True),
    )
    assert report.automatic_grade_effect is False
    first = next(c for c in report.criteria if c.criterion_id == "1.1")
    assert first.ko_certain is False and "1.1-K1" in first.core_ids


def test_excerpt_is_bounded_and_selects_by_area():
    pages = {n: "x" * 4000 for n in range(1, 10)}
    assert sum(len(t) for t in excerpt(pages, ["gesamt"]).values()) <= 6000
    assert list(excerpt(pages, ["einleitung"])) == [1, 2]
    assert list(excerpt(pages, ["fazit"]))[0] == 7


def test_gateway_adapters_send_only_document_data_and_return_subsets():
    calls = []

    class Gateway:
        async def complete(self, *args, **kwargs):
            calls.append((args, kwargs))
            output = kwargs["output_type"]
            parsed = (
                KiAnswer(result="unklar")
                if output is KiAnswer
                else TermVerdict(terms=["GPU", "invented"])
            )
            return SimpleNamespace(), parsed

    adapter = (Gateway(), "model", "synthesis", "PUBLIC", object(), None)
    question = catalog().questions["1.1-K1"]
    answer = asyncio.run(GatewayAnswerer(*adapter)(question, {2: "Text"}))
    terms = asyncio.run(GatewayTermFilter(*adapter)(["GPU", "Fehlr"]))
    assert answer.result == "unklar" and terms == {"GPU"}
    payload = json.loads(calls[0][0][3][1]["content"])
    assert set(payload) == {"question", "exception_if_not_applicable", "search_areas", "pages"}
    assert calls[0][1]["output_type"] is KiAnswer


@pytest.mark.parametrize("bad", ["points", "grade"])
def test_model_answer_schema_has_no_grade_or_points_fields(bad):
    assert bad not in KiAnswer.model_fields and bad not in TermVerdict.model_fields


def test_human_precheck_is_off_by_default_and_never_produces_answers():
    plain = run(S1Executor(catalog(), answerer=Recorder()))
    assert plain.human_prechecks == []


def test_human_precheck_gives_hints_but_the_13_questions_stay_human_only():
    recorder = Recorder()
    result = run(S1Executor(catalog(), answerer=recorder), human_precheck=True)
    human = {q for q, v in catalog().questions.items() if v["methode"] == "MENSCH"}
    hints = {f.question_id: f for f in result.human_prechecks}
    assert set(hints) == human - {"4.4-M1"}  # consent is organizational, no hint possible
    assert all(f.module == "s1.vorpruefung" and f.layer == "S1" for f in hints.values())
    assert all(f.relevance == "LOW" and f.verification_status == "PENDING" for f in hints.values())
    assert all("HUMAN_DECISION_REQUIRED" in f.uncertainties for f in hints.values())
    assert all(
        f.description.split(": ", 1)[1].startswith("Vorprüfung ohne Urteil") for f in hints.values()
    )
    assert hints["2.5-M1"].evidence_ids == ["s1:2:13:80"]  # location only
    # No results, no coverage change, no standard-rule input for human questions.
    assert not human & {r.question_id for r in result.results}
    assert not human & {f.question_id for f in result.findings}
    rows = catalog().coverage("PA1", result.results)
    assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
    inputs_for_rule = result.standard_inputs(GateReport())
    assert not human & set(inputs_for_rule)


def test_human_precheck_without_located_quote_has_no_evidence_and_failures_are_skipped():
    unlocated = run(
        S1Executor(catalog(), answerer=Recorder("ja", "Dieser Satz steht nirgends in der Arbeit.")),
        human_precheck=True,
    )
    assert unlocated.human_prechecks
    assert all(not f.evidence_ids for f in unlocated.human_prechecks)

    async def failing(question, pages, mode="answer"):
        raise LLMError(429, "BUDGET")

    assert run(S1Executor(catalog(), answerer=failing), human_precheck=True).human_prechecks == []


def test_context_incomplete_makes_every_answer_not_verifiable_with_that_reason():
    result = run(
        S1Executor(catalog(), answerer=Recorder()),
        inputs(extraction_warnings=["CONTEXT_INCOMPLETE"]),
    )
    assert {r.answer for r in result.results} == {Answer.NOT_VERIFIABLE}
    assert {r.not_verifiable_reason for r in result.results} == {"CONTEXT_INCOMPLETE"}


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


def perspective_results(text, **updates):
    page = (text + " ") * 30
    source = inputs(pages={1: page, 2: page}, extraction_complete=True, extraction_warnings=[])
    source = source.model_copy(update=updates)
    result = run(S1Executor(catalog(), answerer=Recorder()), source)
    return {r.question_id: r for r in result.results}["4.3-E2"]


def test_w3_perspective_question_is_ki_plus_regel_and_counts_pronouns():
    assert catalog().questions["4.3-E2"]["methode"] == "KI+REGEL"
    one = perspective_results("Wir untersuchen das Verfahren und zeigen unser Vorgehen.")
    assert one.answer == Answer.FULFILLED and one.evidence_ids
    impersonal = perspective_results("Das Verfahren wird untersucht und das Vorgehen gezeigt.")
    assert impersonal.answer == Answer.FULFILLED and impersonal.evidence_ids
    mixed = perspective_results("Ich untersuche das Verfahren. Man erkennt, wir zeigen es.")
    assert mixed.answer == Answer.UNCLEAR and "ich=" in mixed.rationale
    quoted = perspective_results(
        "Das Verfahren wird gezeigt, „ich sehe es, wir auch, man sieht es“."
    )
    assert quoted.answer == Answer.FULFILLED  # quotations are not counted


def test_w3_perspective_without_text_pages_is_not_verifiable():
    item = {r.question_id: r for r in run(S1Executor(catalog())).results}["4.3-E2"]
    assert item.answer == Answer.NOT_VERIFIABLE
    assert item.not_verifiable_reason == "EXTRACTION_UNRELIABLE"
