"""Gate 2a/2b for layer 1 (concept v1.3): second model, blind, can only confirm or downgrade."""

import asyncio
import json

import pytest
from app.assessments.contracts import Answer
from app.assessments.s1_checks import Area
from app.assessments.s1_executor import S1Executor, SourceVerdict
from app.assessments.s1_gate import (
    ClaimBatch,
    ClaimVerdict,
    CounterBatch,
    CounterItem,
    GateItem,
    GatewayGate,
    rest_ranges,
    run_gate2,
)
from app.assessments.s1_handler_types import Outcome
from app.llm.errors import LLMError

from tests.fixtures.s1_thesis import FIRST, PROSE, thesis
from tests.unit.test_s1_executor import (
    DEFECT,
    INTRO,
    OUTRO,
    KiAnswer,
    Scripted,
    by_id,
    catalog,
    document,
    findings,
    run,
)

REASON = "Die Einleitung nennt keinen Handlungsbedarf."


class FakeGate:
    def __init__(self, verdict="SUPPORTED", counter=None, error=None):
        self.verdict, self.counter, self.error = verdict, counter, error
        self.claims, self.counters, self.model_calls = [], [], 0

    async def check_claims(self, items):
        if self.error:
            raise self.error
        self.model_calls += 1
        self.claims.append(items)
        return ClaimBatch(
            verdicts=[
                ClaimVerdict(question_id=i["question_id"], verdict=self.verdict) for i in items
            ]
        )

    async def counter_evidence(self, items, pages):
        if self.error:
            raise self.error
        self.model_calls += 1
        self.counters.append((items, pages))
        return CounterBatch(
            items=[
                CounterItem(
                    question_id=i["question_id"],
                    counter_evidence="ja" if self.counter else "nein",
                    quote=self.counter or "",
                    page=FIRST + 22 if self.counter else None,
                )
                for i in items
            ]
        )


def strength(gate):
    answerer = Scripted({"1.1-E1": KiAnswer(result="ja", quote=INTRO, page=FIRST)})
    return run(S1Executor(catalog(), answerer=answerer, gate=gate), document())


def criticism(gate, outro=OUTRO):
    answerer = Scripted(
        {"1.1-K1": KiAnswer(result="nein", quote=DEFECT, page=FIRST, reasoning=REASON)}
    )
    source = document(intro=DEFECT)
    source.pages[FIRST + 22] = "4 Fazit\n" + outro + " " + PROSE
    return run(S1Executor(catalog(), answerer=answerer, gate=gate), source)


def gate_status(result, qid):
    return {a.question_id: a for a in result.gate_report.answers}[qid]


@pytest.mark.parametrize(
    "verdicts", [[], ["SUPPORTED", "MISINTERPRETED"], ["MISINTERPRETED", "SUPPORTED"]]
)
def test_2a_requires_exactly_one_verdict(verdicts):
    class Gate(FakeGate):
        async def check_claims(self, items):
            return ClaimBatch(
                verdicts=[ClaimVerdict(question_id="1.1-E1", verdict=v) for v in verdicts]
            )

    result = strength(Gate())
    assert gate_status(result, "1.1-E1").status == "PENDING"
    assert not result.standard_inputs()["1.1-E1"].gate_passed


@pytest.mark.parametrize("replies", [[], ["ja", "nein"], ["nein", "ja"]])
def test_2b_requires_exactly_one_verdict(replies):
    class Gate(FakeGate):
        async def counter_evidence(self, items, pages):
            return CounterBatch(
                items=[CounterItem(question_id="1.1-K1", counter_evidence=v) for v in replies]
            )

    result = criticism(Gate())
    assert gate_status(result, "1.1-K1").status == "PENDING"
    assert not result.standard_inputs()["1.1-K1"].gate_passed


@pytest.mark.parametrize(
    ("sizes", "expected"),
    [
        ([12000] * 4, [3000] * 4),
        ([12000, 12000, 12000, 300], [3900, 3900, 3900, 300]),
        ([12000, 200, 300, 500], [11000, 200, 300, 500]),
    ],
)
def test_counter_search_redistributes_short_chapters(sizes, expected):
    names = ("einleitung", "grundlagen", "hauptteil", "fazit")
    areas = {name: Area(name, ((p, 0, sizes[p]),), True) for p, name in enumerate(names)}
    assert rest_ranges(areas, ()) == tuple((p, 0, size) for p, size in enumerate(expected))


@pytest.mark.parametrize("window", [100, 4096, 32768])
def test_counter_quote_must_be_inside_serialized_window(monkeypatch, window):
    sent = []

    class Gateway:
        async def complete(self, *args, **kwargs):
            sent.append(json.loads(args[3][1]["content"])["pages"]["2"])
            return None, CounterBatch(
                items=[
                    CounterItem(question_id="1.1-K1", counter_evidence="ja", quote=OUTRO, page=2)
                ]
            )

    gate = GatewayGate(Gateway(), "mistral", "reviewer", "PUBLIC", object(), None)
    monkeypatch.setattr(gate, "_context_length", lambda: window)
    text = "漢" * 900 + " " + OUTRO
    item = GateItem(
        catalog().questions["1.1-K1"],
        "2b",
        Outcome(Answer.NOT_FULFILLED, REASON, absence_reason=REASON),
    )
    areas = {"gesamt": Area("gesamt", ((2, 0, len(text)),), True)}
    result = asyncio.run(run_gate2([item], {2: text}, areas, gate))
    status = result.answers["1.1-K1"].status
    if window == 100:
        assert not sent and result.attempts == 0 and status == "PENDING"
    elif window == 4096:
        assert len(sent) == 1 and sent[0] and OUTRO not in sent[0]
        assert status == "PASSED" and not result.outcomes
    else:
        assert sent == [text] and status == "REJECTED"
        assert result.outcomes["1.1-K1"].answer == Answer.UNCLEAR


def test_2a_confirms_a_strength_blind_and_then_it_counts():
    gate = FakeGate("SUPPORTED")
    result = strength(gate)
    assert gate_status(result, "1.1-E1").status == "PASSED"
    assert gate_status(result, "1.1-E1").quote_supports_claim is True
    assert findings(result)["1.1-E1"].kind == "STRENGTH"
    assert result.standard_inputs()["1.1-E1"].gate_passed
    # Blind: the gate sees question and quote only, never the first model's reasoning.
    (item,) = gate.claims[0]
    assert set(item) == {"question_id", "question", "quote"} and item["quote"] == INTRO
    assert result.gate_model_calls == 1


@pytest.mark.parametrize(
    "verdict, answer", [("PARTIAL", Answer.PARTIAL), ("MISINTERPRETED", Answer.UNCLEAR)]
)
def test_2a_downgrades_and_never_counts_a_rejected_strength(verdict, answer):
    result = strength(FakeGate(verdict))
    assert by_id(result)["1.1-E1"].answer == answer
    assert gate_status(result, "1.1-E1").status == "REJECTED"
    assert findings(result)["1.1-E1"].kind != "STRENGTH"
    assert "GATE_2A_REJECTED" in findings(result)["1.1-E1"].uncertainties
    assert not result.standard_inputs()["1.1-E1"].gate_passed


def test_2b_counter_evidence_outside_the_area_challenges_a_no():
    counter = "Ein klarer Handlungsbedarf der Modellfabrik wird im Fazit ausdrücklich benannt."
    gate = FakeGate(counter=counter)
    result = criticism(gate, outro=counter)
    item = by_id(result)["1.1-K1"]
    assert item.answer == Answer.UNCLEAR and len(item.evidence_ids) == 2  # defect + counter
    assert gate_status(result, "1.1-K1").status == "REJECTED"
    assert "GATE_2B_CHALLENGED" in findings(result)["1.1-K1"].uncertainties
    items, pages = gate.counters[0]
    assert items[0]["reason_for_no"] == REASON
    assert FIRST not in pages  # the question's own area (introduction) is not searched again


def test_2b_without_located_counter_evidence_passes_the_no():
    invented = FakeGate(counter="Dieser Gegenbeleg steht nirgends in der synthetischen Arbeit.")
    for gate in (FakeGate(), invented):
        result = criticism(gate)
        assert by_id(result)["1.1-K1"].answer == Answer.NOT_FULFILLED
        assert gate_status(result, "1.1-K1").status == "PASSED"
        assert result.standard_inputs()["1.1-K1"].gate_passed
        assert findings(result)["1.1-K1"].relevance == "HIGH"


@pytest.mark.parametrize("gate", [None, FakeGate(error=LLMError(429, "Tokenbudget"))])
def test_missing_or_failing_gate_leaves_answers_pending_and_uncounted(gate):
    result = criticism(gate)
    assert by_id(result)["1.1-K1"].answer == Answer.NOT_FULFILLED
    assert gate_status(result, "1.1-K1").status == "PENDING"
    assert "GATE_2B_REQUIRED" in findings(result)["1.1-K1"].uncertainties
    assert not result.standard_inputs()["1.1-K1"].gate_passed
    assert result.notes


def test_rule_measurements_are_not_sent_to_gate_2():
    gate = FakeGate()
    pages = thesis()
    for page in range(FIRST + 15, FIRST + 26):
        pages.pop(page)
    pages[FIRST + 15] = thesis()[FIRST + 25]
    from app.assessments.s1_inputs import S1Inputs

    result = run(
        S1Executor(catalog(), answerer=Scripted(), gate=gate),
        S1Inputs(pages=pages, extraction_complete=True),
    )
    assert by_id(result)["4.4-K2"].answer == Answer.NOT_FULFILLED
    assert "4.4-K2" not in result.gate_routes and result.standard_inputs()["4.4-K2"].gate_passed


def test_nli_flags_flank_the_gate_verdict():
    quote = "Ein konkretes Konzept als Ergebnis ist nicht vorgesehen, die Arbeit bleibt offen."
    answerer = Scripted({"1.1-E1": KiAnswer(result="ja", quote=quote, page=FIRST)})
    result = run(S1Executor(catalog(), answerer=answerer, gate=FakeGate()), document(intro=quote))
    assert "NLI_NEGATION_ASYMMETRY" in findings(result)["1.1-E1"].uncertainties


def test_gateway_gate_uses_the_gateway_with_its_own_model_and_schema():
    calls = []

    class Gateway:
        async def complete(self, *args, **kwargs):
            calls.append((args, kwargs))
            return None, kwargs["output_type"]()

    gate = GatewayGate(Gateway(), "mistral", "reviewer", "PUBLIC", object(), None)
    asyncio.run(gate.check_claims([{"question_id": "1.1-E1", "question": "q", "quote": "x"}]))
    asyncio.run(gate.counter_evidence([{"question_id": "1.1-K1"}], {3: "Text"}))
    assert [c[0][:2] for c in calls] == [("mistral", "reviewer")] * 2
    assert [c[1]["output_type"] for c in calls] == [ClaimBatch, CounterBatch]


def test_trivial_literature_can_only_be_added_to_monographs_by_the_model():
    class Classifier(Scripted):
        async def classify_sources(self, entries):
            # index 0 is the monograph of the synthetic bibliography (the only book entry)
            self.sent = entries
            return SourceVerdict(
                entries=[{"index": i, "type": "NEGATIVLISTE"} for i in range(len(entries))]
            )

    answerer = Classifier()
    result = run(S1Executor(catalog(), answerer=answerer), document())
    assert len(answerer.sent) == 1 and "Auflage" in answerer.sent[0]
    assert "NEGATIVLISTE" in by_id(result)["3.1-K2"].rationale

    class Relabel(Scripted):
        async def classify_sources(self, entries):
            return SourceVerdict(entries=[{"index": 0, "type": "ZEITSCHRIFTENARTIKEL"}])

    kept = run(S1Executor(catalog(), answerer=Relabel()), document())
    assert "'MONOGRAPHIE': 1" in by_id(kept)["3.1-K2"].rationale


def test_2a_negative_clause_in_question_does_not_trigger_false_negation_flag():
    # 1.3-E1 asks "... d. h. gibt es keine rein generischen Überschriften ...": a positive quote
    # without negation must not fire NLI_NEGATION_ASYMMETRY.
    quote = "1 Einleitung ... 1\n2 Grundlagen der Planung ... 4\n3 Konzeption der Fertigung ... 10"
    source = document()
    source.pages[3] = "Inhaltsverzeichnis\n" + quote
    answerer = Scripted({"1.3-E1": KiAnswer(result="ja", quote=quote, page=3)})
    result = run(S1Executor(catalog(), answerer=answerer, gate=FakeGate()), source)
    assert "NLI_NEGATION_ASYMMETRY" not in findings(result)["1.3-E1"].uncertainties


def test_2b_groups_by_search_area_and_finds_deep_chapter_counter_evidence():
    # Counter-evidence sits deep inside the main part (page FIRST+19) where naive prefix slicing
    # would never reach it; keyword ranking brings it into the Gate 2b window.
    counter = "Die zentrale Forschungsfrage nach dem Handlungsbedarf wird hier ausdrücklich gelöst."
    source = document(intro=DEFECT)
    source.pages[FIRST + 19] = counter + " " + PROSE
    gate = FakeGate(counter=counter)
    # Gate FakeGate defaults page=FIRST+22; return FIRST+19 where the counter actually sits.
    orig_counter = gate.counter_evidence

    async def deep_counter(items, pages):
        gate.counters.append((items, pages))
        gate.model_calls += 1
        return CounterBatch(
            items=[
                CounterItem(
                    question_id=i["question_id"],
                    counter_evidence="ja",
                    quote=counter,
                    page=FIRST + 19,
                )
                for i in items
            ]
        )

    gate.counter_evidence = deep_counter
    assert orig_counter is not None
    answerer = Scripted(
        {"1.1-K1": KiAnswer(result="nein", quote=DEFECT, page=FIRST, reasoning=REASON)}
    )
    result = run(S1Executor(catalog(), answerer=answerer, gate=gate), source)
    assert by_id(result)["1.1-K1"].answer == Answer.UNCLEAR
    assert FIRST + 19 in gate.counters[0][1]
