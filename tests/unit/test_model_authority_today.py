"""What Gate 2 and Gate 3 models may change today (PI-01, PI-10, DOC-R21).

These rules are open subject decisions, not a target. The table only makes sure that technical
work never gives a model more or less authority unnoticed. If a test fails, the rule itself has
changed: that needs an approved decision, not an adjusted expectation.
"""

import asyncio

import pytest
from app.assessments.contracts import Answer
from app.assessments.gate1 import evaluate_gate1
from app.assessments.gate2 import run_gate2
from app.assessments.quality_funnel import adoptable_s2_findings, run_quality_funnel
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway

from tests.fixtures import CONFIG
from tests.fixtures.p4_fixtures import (
    ScriptedP4Provider,
    make_funnel_document,
    make_s1_finding,
    make_s2_finding,
)

SIGNAL = "Andere Arbeiten zeigen eine andere Verteilung."
LOCATED = {
    "counter_page": 5,
    "counter_quote": "eine Generalisierung auf andere Branchen wird ausdrücklich ausgeschlossen.",
}
INVENTED = {"counter_page": 5, "counter_quote": "Dieser Satz steht nirgends in der Arbeit."}
NONE_FOUND: dict = {}
UNCERTAIN = {"verdict": "UNCERTAIN"}
COUNTER = {"counter_found": True, "verdict": "COUNTER_FOUND"}
SIGNAL_2B = {"rationale": SIGNAL}


def gate2(raw, answer_2a, answer_2b):
    document, config = make_funnel_document(), RuntimeConfig(CONFIG)
    provider = ScriptedP4Provider(
        g2a_by_claim={"Probe": answer_2a}, g2b_by_claim={"Probe": answer_2b}
    )
    gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)
    gate1 = evaluate_gate1([raw], document)
    return asyncio.run(run_gate2(gate1, document, gateway, config, CallBudget(9, 90000)))


@pytest.mark.parametrize(
    ("answer_2b", "effective", "counts"),
    [
        (NONE_FOUND, Answer.NOT_FULFILLED, True),
        (UNCERTAIN, Answer.UNCLEAR, False),
        (SIGNAL_2B, Answer.UNCLEAR, False),
        ({**COUNTER, **INVENTED}, Answer.UNCLEAR, False),
        ({**COUNTER, **LOCATED}, Answer.UNCLEAR, False),
        (LOCATED, Answer.UNCLEAR, False),
    ],
    ids=["none", "uncertain", "signal", "invented", "located", "located-without-verdict"],
)
def test_a_model_can_turn_a_core_no_into_unclear_but_never_into_yes(answer_2b, effective, counts):
    """PI-01: doubt, a signal or an unverifiable quote is enough today."""
    raw = make_s1_finding(
        "core-no",
        claim_type="ABSENCE",
        page=None,
        quote="",
        search_scope=["hauptteil"],
        absence_reason="Nicht gefunden.",
        description="Probe: Keine Kreuzvalidierung dokumentiert.",
    )
    (status,) = gate2(raw, {}, answer_2b).s1_statuses
    assert (status.effective_answer, status.gate_passed) == (effective, counts)
    assert status.original_answer == Answer.NOT_FULFILLED  # the first answer is never replaced


@pytest.mark.parametrize(
    ("answer_2a", "answer_2b", "state"),
    [
        ({}, NONE_FOUND, "GATE2_VERIFIED"),
        ({}, UNCERTAIN, "GATE2_CHALLENGED"),
        ({}, SIGNAL_2B, "GATE2_CHALLENGED"),
        ({}, {**COUNTER, **INVENTED}, "GATE2_CHALLENGED"),
        ({}, {**COUNTER, **LOCATED}, "GATE2_CHALLENGED"),
        ({"quote_supports_claim": "PARTIAL"}, NONE_FOUND, "GATE2_CHALLENGED"),
        ({"rationale": SIGNAL}, NONE_FOUND, "GATE2_CHALLENGED"),
        ({"quote_supports_claim": "MISINTERPRETED"}, NONE_FOUND, "GATE2_STOPPED"),
    ],
    ids=[
        "none",
        "uncertain",
        "signal-2b",
        "invented",
        "located",
        "partial",
        "signal-2a",
        "misread",
    ],
)
def test_only_a_misread_verdict_stops_a_core_finding_of_layer_2(answer_2a, answer_2b, state):
    """PI-10: a single model verdict removes the finding from the adoptable ones."""
    raw = make_s2_finding("core", description="Probe: Keine Kreuzvalidierung.")
    result = gate2(raw, answer_2a, answer_2b)
    assert result.events[-1].to_state == state
    assert [f.finding_id for f in result.findings] == ([] if state == "GATE2_STOPPED" else ["core"])
    assert result.stopped_count == (state == "GATE2_STOPPED")


@pytest.mark.parametrize("overlapping", [False, True])
def test_merging_with_a_criterion_finding_removes_the_adoption_right(overlapping):
    """DOC-R21: Gate 3 keeps the criterion finding as representative of the pair."""
    layer2 = make_s2_finding("layer2", description="Probe: Keine Kreuzvalidierung.")
    reviewer = make_s2_finding(
        "reviewer",
        description="Zweifel: Keine Kreuzvalidierung.",
        **{}
        if overlapping
        else {
            "criterion_ids": ["3.1"],
            "page": 6,
            "quote": "[MUE2024] Müller (2024): Synthetische Bewertungsverfahren.",
        },
    ).model_copy(
        update={
            "layer": "S1",
            "module": "criterion-reviewer",
            "extra_provenance": {"source": "LEGACY_CRITERION_REVIEWER"},
        }
    )
    document, config = make_funnel_document(), RuntimeConfig(CONFIG)
    provider = ScriptedP4Provider(g2b_by_claim={"Zweifel": UNCERTAIN})
    package = asyncio.run(
        run_quality_funnel(
            [layer2, reviewer],
            document,
            work_type="BA",
            gateway=LLMGateway(config.models, {"ollama": provider}, config.policy),
            runtime_config=config,
            budget=CallBudget(9, 90000),
        )
    ).model_dump(mode="json")
    assert set(adoptable_s2_findings(package)) == (set() if overlapping else {"layer2"})
    states = [
        e["to_state"]
        for e in package["audit_protocol"]["verification_events"]
        if e["finding_id"] == "layer2" and e.get("to_state")
    ]
    assert "GATE2_VERIFIED" in states  # verified on its own, lost only through the merge
    assert package["audit_protocol"]["gate3_merged_duplicates"] == int(overlapping)
