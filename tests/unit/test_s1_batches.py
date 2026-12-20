"""Synthetic criterion batches and advisory sub-checks through the existing S1 executor."""

import asyncio
import json

import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.contracts import Answer
from app.assessments.s1_checks import areas
from app.assessments.s1_executor import GatewayAnswerer, KiBatch, KiBatchItem, S1Executor, S1Run
from app.assessments.s1_handlers import REGISTRY, measure_language
from app.assessments.s1_inputs import GateReport, S1Inputs
from app.llm.errors import LLMError

TEXT = "Das synthetische Verfahren wird hier anhand einer Modellfabrik untersucht."


@pytest.mark.parametrize(
    ("window", "reply", "expected"),
    [
        (4096, "nein", Answer.UNCLEAR),
        (4096, "ja", Answer.UNCLEAR),
        (32768, "ja", Answer.FULFILLED),
        (32768, "nein", Answer.NOT_FULFILLED),
        (100, "nein", Answer.NOT_VERIFIABLE),
    ],
)
def test_gate_one_uses_only_the_actual_gateway_window(monkeypatch, window, reply, expected):
    calls = []

    class Gateway:
        async def complete(self, *args, **kwargs):
            calls.append(json.loads(args[3][1]["content"]))
            return None, KiBatch(
                answers=[
                    KiBatchItem(
                        question_id="1.1-K1",
                        result=reply,
                        reasoning="Die Zielsetzung fehlt.",
                        page=2 if reply == "ja" else None,
                        quote=TEXT if reply == "ja" else "",
                    )
                ]
            )

    adapter = GatewayAnswerer(Gateway(), "model", "synthesis", "PUBLIC", object(), None)
    monkeypatch.setattr(adapter, "_context_length", lambda: window)
    catalog = ScientificCatalog()
    question = dict(catalog.questions["1.1-K1"], suchbereich=["gesamt"])
    pages = {1: "Ä" * 5400, 2: TEXT}
    inputs = S1Inputs(pages=pages, extraction_complete=True)
    run = S1Run("synthetic", "BA", "test")
    outcomes, allowed = asyncio.run(
        S1Executor(catalog, answerer=adapter)._model_outcomes(
            [question], inputs, areas(pages, True), run
        )
    )
    outcome = outcomes["1.1-K1"]
    assert outcome.answer == expected
    if window == 100:
        assert outcome.reason == "BUDGET_EXHAUSTED"
        assert not calls and not allowed and run.model_call_attempts == 0
        return
    assert len(calls) == 1
    payload = calls[0]
    assert payload["pages"] == {str(p): pages[p][start:end] for p, start, end in allowed["1.1-K1"]}
    assert payload["questions"][0]["search_area_pages"] == ([1] if window == 4096 else [1, 2])


def test_window_exhaustion_is_not_a_reviewed_question_or_an_extraction_failure():
    class NoSpace(BatchRecorder):
        def batch_fits(self, questions, pages, context):
            return False

    catalog = ScientificCatalog()
    result = execute(NoSpace())
    rows = {r["question_id"]: r for r in catalog.coverage("BA", result.results)}
    assert rows["1.1-K1"]["disposition"] == "NOT_RUN"
    assert rows["1.1-K1"]["answer"] == Answer.NOT_VERIFIABLE
    assert "BUDGET_EXHAUSTED" in rows["1.1-K1"]["reason"]
    assert rows["1.2-M1"]["disposition"] == "HUMAN_REQUIRED"
    assert result.model_call_attempts == 0


class BatchRecorder:
    def __init__(self, mode="valid"):
        self.calls = []
        self.mode = mode

    async def answer_many(self, questions, pages, context):
        self.calls.append((questions, pages, context))
        answers = [
            KiBatchItem(question_id=q["id"], result="ja", page=2, quote=TEXT) for q in questions
        ]
        if self.mode == "unknown":
            answers[0].question_id = "4.4-M1"  # never accept a human question injected by the model
        elif self.mode == "duplicate":
            answers.append(answers[0])
        elif self.mode == "missing":
            answers = []
        elif self.mode == "timeout":
            raise TimeoutError
        return KiBatch(answers=answers)


def execute(recorder=None, **updates):
    source = S1Inputs(
        pages={
            1: "Deckblatt\nMatrikelnummer: SYNTHETISCH\n",
            2: "1 Einleitung\n" + TEXT,
            3: "Literaturverzeichnis\nMuster, A. (2024): Beispiel.",
        },
        extraction_complete=True,
    )
    source = source.model_copy(update=updates)
    return asyncio.run(
        S1Executor(ScientificCatalog(), answerer=recorder).run("synthetic", "BA", source)
    )


def test_batches_are_per_criterion_bounded_and_preserve_ids_and_handler_versions():
    recorder = BatchRecorder()
    result = execute(recorder)
    assert 15 <= result.model_calls == len(recorder.calls) <= 18
    asked = []
    for questions, pages, context in recorder.calls:
        assert len({q["criterion_id"] for q in questions}) == 1
        asked += [q["id"] for q in questions]
        assert not any(q["methode"] == "MENSCH" for q in questions)
        assert sum(map(len, pages.values())) <= 12000 + 100
        assert set(context["question_pages"]) == {q["id"] for q in questions}
    assert len(asked) == len(set(asked))
    assert len(result.results) == 113
    for item in result.results:
        if item.question_id in REGISTRY:
            assert item.rule_version == REGISTRY[item.question_id].rule_version
    finding = next(f for f in result.findings if f.question_id == "4.4-K1")
    assert REGISTRY["4.4-K1"].rule_version in finding.versions.rules


@pytest.mark.parametrize("mode", ["unknown", "duplicate", "missing", "timeout"])
def test_bad_batches_fail_closed_and_omissions_are_unclear(mode):
    result = execute(BatchRecorder(mode))
    first = next(r for r in result.results if r.question_id == "1.1-K1")
    if mode == "missing":
        assert first.answer == Answer.UNCLEAR
    else:
        assert first.answer == Answer.NOT_VERIFIABLE
        assert first.not_verifiable_reason == "MODEL_UNAVAILABLE"
    assert not first.evidence_ids
    assert not any(r.question_id == "4.4-M1" for r in result.results)


def test_subchecks_are_separate_from_results_coverage_and_rule_inputs():
    result = execute(supervisor_preset="palleduhn_2026")
    assert len(result.results) == len(result.standard_inputs(GateReport())) == 113
    assert len({f.finding_id for f in result.sub_checks}) == len(result.sub_checks)
    assert any(f.kind == "CRITICISM" and f.question_id == "4.1-K1" for f in result.sub_checks)
    assert any(
        f.preset_only and f.verification_status == "NOT_VERIFIABLE" for f in result.sub_checks
    )
    assert all(f.relevance == "LOW" for f in result.sub_checks if f.preset_only)
    assert all(f.provenance[0]["advisory_only"] for f in result.sub_checks)


def test_extraction_warning_blocks_batches_and_advisory_claims():
    recorder = BatchRecorder()
    result = execute(recorder, extraction_warnings=["EXTRACTION_UNRELIABLE"])
    assert result.model_calls == 0 and not recorder.calls
    assert all(
        f.verification_status == "NOT_VERIFIABLE" and not f.evidence_ids for f in result.sub_checks
    )


def test_d08_general_consistency_counts_while_strict_style_is_preset_only():
    pages = {
        1: "1 Einleitung\nDie Quelle ist [1].\n",
        2: "Literaturverzeichnis\n[1] Muster, A. (2024): Beispiel.",
    }
    neutral = execute(pages=pages)
    strict = execute(pages=pages, supervisor_preset="palleduhn_2026")
    for result in (neutral, strict):
        assert "4.5-K2" not in result.preset_only_ids | result.style_hint_ids
        finding = next(f for f in result.findings if f.question_id == "4.5-K2")
        assert finding.module == "s1.regel" and finding.preset_only is False
        assert (
            next(r for r in result.results if r.question_id == "4.5-K2").answer == Answer.FULFILLED
        )
    assert not any(f.preset_only for f in neutral.sub_checks)
    assert any(
        f.preset_only and f.kind == "CRITICISM" and f.question_id == "4.5-K2"
        for f in strict.sub_checks
    )


@pytest.mark.parametrize("bad", [False, True])
def test_gateway_batch_schema_hints_and_id_validation(bad):
    calls = []

    class Gateway:
        async def complete(self, *args, **kwargs):
            calls.append((args, kwargs))
            return None, KiBatch(
                answers=[KiBatchItem(question_id="unknown" if bad else "1.1-K1", result="unklar")]
            )

    question = dict(ScientificCatalog().questions["1.1-K1"], hint="Synthetischer Hinweis")
    adapter = GatewayAnswerer(Gateway(), "model", "synthesis", "PUBLIC", object(), None)
    if bad:
        with pytest.raises(LLMError, match="S1_BATCH_IDS_INVALID"):
            asyncio.run(adapter.answer_many([question], {2: TEXT}))
    else:
        asyncio.run(adapter.answer_many([question], {2: TEXT}))
    payload = json.loads(calls[0][0][3][1]["content"])
    assert set(payload) == {"questions", "research_core", "pages"}
    assert payload["questions"][0]["hint"] == "Synthetischer Hinweis"
    assert calls[0][1]["output_type"] is KiBatch


def test_catalog_delta_wording_reaches_prompt_hints():
    catalog = ScientificCatalog()
    hints = S1Executor(catalog).hints()
    assert "4.5-K2" in hints and "Harvard" in hints["4.5-K2"]


def test_language_rate_uses_only_delimited_text_part_and_original_offsets():
    calls = []

    class Tool:
        async def check_pages(self, pages, **kwargs):
            calls.append(pages)
            return {
                "status": "COMPLETED_PAGE_CHECK",
                "pages": {2: 2},
                "quote_counts": {},
                "pages_checked": 1,
                "pages_total": 1,
                "complete": True,
            }

    prefix = "Deckblatt und Vorwort\n"
    body = "1 Einleitung\n" + TEXT * 20 + "\n"
    source = S1Inputs(
        pages={
            1: "Deckblatt" * 100,
            2: prefix + body + "Literaturverzeichnis\nMuster, A. (2024): Modell.",
        },
        extraction_complete=True,
    )
    result = asyncio.run(measure_language(source, Tool(), classification="PUBLIC"))
    assert set(calls[0]) == {2}
    assert "Deckblatt" not in calls[0][2] and "Literaturverzeichnis" not in calls[0][2]
    assert result.rate == 2.0
    assert result.evidence_ids == (f"s1:2:{len(prefix)}:{len(prefix + body)}",)
    source.pages = {1: "Text ohne erkennbare Grenzen. " * 100}
    result = asyncio.run(measure_language(source, Tool(), classification="PUBLIC"))
    assert result.status == "CONTEXT_INCOMPLETE" and result.rate is None
    assert len(calls) == 1
