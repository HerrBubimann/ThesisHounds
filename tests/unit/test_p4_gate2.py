"""AP 2 tests: Gate 2 Skeptiker-Gate (2a semantics, 2b counter-evidence, S1-nein, unavailable)."""

from __future__ import annotations

import asyncio
from itertools import product

from app.assessments.contracts import Answer, FindingState
from app.assessments.gate1 import evaluate_gate1
from app.assessments.gate2 import run_gate2
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway

from tests.fixtures import CONFIG
from tests.fixtures.p4_fixtures import (
    SYNTHETIC_PAGE_MAP,
    ScriptedP4Provider,
    make_funnel_document,
    make_s1_finding,
    make_s2_finding,
)


def _gateway(provider: ScriptedP4Provider) -> tuple[LLMGateway, RuntimeConfig]:
    config = RuntimeConfig(CONFIG)
    return LLMGateway(config.models, {"ollama": provider}, config.policy), config


def test_s2_gate_trail_preserves_every_routed_original_and_distinguishes_signal_source():
    doc = make_funnel_document()
    gateway, config = _gateway(provider := ScriptedP4Provider())
    for verdict, signal_a, signal_b, counter in product(
        ("SUPPORTED", "PARTIAL", "MISINTERPRETED"), (False, True), (False, True), (False, True)
    ):
        marker = "Andere Arbeiten zeigen Ergebnisse."
        provider.g2a_by_claim = {
            "Probe": {
                "quote_supports_claim": verdict,
                "rationale": marker if signal_a else "Kontext.",
            }
        }
        provider.g2b_by_claim = {
            "Probe": {
                "rationale": marker if signal_b else "Kontext.",
                "counter_found": counter,
                "counter_page": 5 if counter else None,
                "counter_quote": (
                    "eine Generalisierung auf andere Branchen wird ausdrücklich ausgeschlossen."
                )
                if counter
                else "",
            }
        }
        raw = make_s2_finding(
            "probe",
            description="Probe der Generalisierung.",
            page=4,
            quote=(
                "Im Fazit wird daraus eine breite Übertragbarkeit "
                "auf sämtliche Branchen abgeleitet."
            ),
        )
        g1 = evaluate_gate1([raw], doc, page_map=SYNTHETIC_PAGE_MAP)
        original = g1.findings[0].model_dump()
        g2 = asyncio.run(run_gate2(g1, doc, gateway, config, CallBudget(8, 100000)))
        (change,) = g2.s2_gate_changes
        assert change.original_finding.model_dump() == original
        assert change.effective_state == g2.events[-1].to_state
        assert change.timestamp == g2.events[-1].timestamp
        assert change.injection_scans["G2A"]["matched_fields"] == (
            ["rationale"] if signal_a else []
        )
        codes = set(change.reason_codes)
        assert ("SECURITY_SIGNAL_G2A_MODEL_OUTPUT" in codes) == signal_a
        assert ("PARTIAL_2A" in codes) == (verdict == "PARTIAL")
        if verdict == "MISINTERPRETED":
            assert "MISINTERPRETED_QUOTE" in codes and not g2.findings
            assert "SECURITY_SIGNAL_G2B_MODEL_OUTPUT" not in codes
        else:
            assert ("SECURITY_SIGNAL_G2B_MODEL_OUTPUT" in codes) == signal_b
            assert ("COUNTER_LOCATED" in codes) == counter == bool(change.counter_evidence)
            g2.findings[0].primary_evidence.clear()
            assert change.original_finding.model_dump() == original


def test_gate2_stops_misinterpretation_challenges_omitted_context_and_verifies_true_hit():
    doc = make_funnel_document()
    f_mis = make_s2_finding(
        "f-misinterpreted",
        description="MISINTERP: Die Arbeit verzichtet vollständig auf eine Baseline.",
        page=3,
        quote="Als Baseline diente eine logistische Regression mit einer Genauigkeit von 88,5 %.",
    )
    f_ctx = make_s2_finding(
        "f-omitted-ctx",
        description="OMITTED_CTX: Die Arbeit überdehnt ihre Generalisierung ohne Einschränkung.",
        page=4,
        quote="Im Fazit wird daraus eine breite Übertragbarkeit auf sämtliche Branchen abgeleitet.",
    )
    f_true = make_s2_finding(
        "f-true-hit",
        description="TRUE_HIT: Keine Kreuzvalidierung trotz interner Datengrundlage.",
        page=3,
        quote=(
            "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
            "ohne Kreuzvalidierung."
        ),
    )
    f_med = make_s2_finding(
        "f-medium-skip",
        module="s2.literatur_aktualitaet",
        description="MEDIUM_SKIP: Literaturaktualität prüfen.",
        page=6,
        quote=(
            "[MUE2024] Müller (2024): Synthetische Bewertungsverfahren. "
            "DOI: 10.1000/synthetic-2024."
        ),
    )

    provider = ScriptedP4Provider(
        g2a_by_claim={
            "MISINTERP": {
                "quote_supports_claim": "MISINTERPRETED",
                "rationale": "Das Zitat nennt ausdrücklich eine Baseline (logistische Regression).",
            },
            "OMITTED_CTX": {
                "quote_supports_claim": "SUPPORTED",
                "rationale": "Im Satz auf Seite 4 wird breite Übertragbarkeit behauptet.",
            },
            "TRUE_HIT": {
                "quote_supports_claim": "SUPPORTED",
                "rationale": "Das Zitat belegt ausdrücklich den Verzicht auf Kreuzvalidierung.",
            },
        },
        g2b_by_claim={
            "OMITTED_CTX": {
                "counter_found": True,
                "verdict": "QUALIFIED_BY_CONTEXT",
                "rationale": "Kapitel 5 schließt die Generalisierung explizit wieder aus.",
                "counter_page": 5,
                "counter_quote": (
                    "eine Generalisierung auf andere Branchen wird ausdrücklich ausgeschlossen."
                ),
            },
            "TRUE_HIT": {
                "counter_found": False,
                "verdict": "NO_COUNTER_FOUND",
                "rationale": "Keine Kreuzvalidierung an anderer Stelle erwähnt.",
            },
        },
    )
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([f_mis, f_ctx, f_true, f_med], doc, page_map=SYNTHETIC_PAGE_MAP)
    g2 = asyncio.run(
        run_gate2(g1, doc, gateway, config, CallBudget(20, 100000), page_map=SYNTHETIC_PAGE_MAP)
    )

    # 1. MISINTERPRETED stopped in 2a and logged in audit protocol (not in active findings).
    active_by_id = {f.finding_id: f for f in g2.findings}
    assert "f-misinterpreted" not in active_by_id
    assert any(
        r.source_finding_id == "f-misinterpreted"
        and r.rejected_at_gate == "G2A"
        and r.reason_code == "MISINTERPRETED_QUOTE"
        for r in g2.rejected_entries
    )

    # 2. Omitted context -> CHALLENGED with Gate-1-verified counter-evidence preserved!
    ctx_f = active_by_id["f-omitted-ctx"]
    assert ctx_f.finding_state == FindingState.GATE2_CHALLENGED
    assert ctx_f.evidence_certainty == "CHALLENGED"
    assert len(ctx_f.counter_evidence) == 1
    assert ctx_f.counter_evidence[0].pdf_page == 5

    # 3. True hit -> VERIFIED_INTERPRETED (explicitly NOT proof of truth).
    true_f = active_by_id["f-true-hit"]
    assert true_f.finding_state == FindingState.GATE2_VERIFIED
    assert true_f.evidence_certainty == "VERIFIED_INTERPRETED"
    assert true_f.scientific_truth_verified is False
    trace = next(c for c in g2.s2_gate_changes if c.original_finding.finding_id == "f-true-hit")
    assert trace.reason_codes == ("NO_COUNTER_IN_SCOPE",)

    # 4. MEDIUM finding bypassed Gate 2 completely (0 Gate-2 calls).
    assert active_by_id["f-medium-skip"].finding_state == FindingState.GATE1_PASSED
    assert g2.routed_count == 3

    # 5. Independence (A4-12): different manufacturer than Alibaba (qwen), NO generator rationale!
    assert all(call["manufacturer"] != "Alibaba" for call in provider.calls)
    serialized_prompts = str(provider.calls)
    assert "GENERATOR_PRIVATE_RATIONALE_MUST_NOT_LEAK_TO_GATE2" not in serialized_prompts
    assert "MEDIUM_SKIP" not in serialized_prompts


def test_gate2_s1_negative_core_question_with_and_without_counter_evidence_A4_16():
    doc = make_funnel_document()
    s1_with_counter = make_s1_finding(
        "s1-no-counter",
        question_id="2.2-K1",
        is_core=True,
        answer=Answer.NOT_FULFILLED,
        claim_type="ABSENCE",
        page=None,
        quote="",
        search_scope=["hauptteil"],
        absence_reason="Kontrollgruppe im Hauptteil nicht gefunden.",
        description="S1_NO_COUNTER: Keine Kontrollgruppe dokumentiert.",
    )
    s1_without_counter = make_s1_finding(
        "s1-no-clean",
        question_id="2.2-K2",
        is_core=True,
        answer=Answer.NOT_FULFILLED,
        claim_type="ABSENCE",
        page=None,
        quote="",
        search_scope=["hauptteil", "anhang"],
        absence_reason="Keine Kreuzvalidierung dokumentiert.",
        description="S1_NO_CLEAN: Keine Kreuzvalidierung dokumentiert.",
    )
    provider = ScriptedP4Provider(
        g2b_by_claim={
            "S1_NO_COUNTER": {
                "counter_found": True,
                "verdict": "COUNTER_FOUND",
                "rationale": "Seite 5 verweist ausdrücklich auf die Kontrollgruppe im Anhang.",
                "counter_page": 5,
                "counter_quote": (
                    "Die Kontrollgruppe sowie die detaillierte Stichprobenbeschreibung "
                    "werden im Anhang vollständig dokumentiert."
                ),
                "addresses_s1_requirement": True,
            },
            "S1_NO_CLEAN": {
                "counter_found": False,
                "verdict": "NO_COUNTER_FOUND",
                "rationale": "Nirgends im Dokument erwähnt.",
            },
        }
    )
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([s1_with_counter, s1_without_counter], doc)
    g2 = asyncio.run(run_gate2(g1, doc, gateway, config, CallBudget(20, 100000)))

    s1_map = {s.question_id: s for s in g2.s1_statuses}
    assert s1_map["2.2-K1"].effective_answer == Answer.UNCLEAR
    assert s1_map["2.2-K1"].counter_evidence_found is True
    assert s1_map["2.2-K1"].gate_passed is False

    assert s1_map["2.2-K2"].effective_answer == Answer.NOT_FULFILLED
    assert s1_map["2.2-K2"].counter_evidence_found is False
    assert s1_map["2.2-K2"].gate_passed is True


def test_gate2_rejects_hallucinated_counter_quote_and_handles_partial_A4_15():
    doc = make_funnel_document()
    f_fake_counter = make_s2_finding(
        "f-fake-counter",
        description="FAKE_COUNTER: Keine Kreuzvalidierung durchgeführt.",
        page=3,
        quote=(
            "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
            "ohne Kreuzvalidierung."
        ),
    )
    f_partial = make_s2_finding(
        "f-partial",
        kind="STRENGTH",
        module="s2.staerken",
        description="PARTIAL_STRENGTH: Sehr breite empirische Evidenz in allen Blöcken.",
        page=4,
        quote=(
            "Die Ergebnisse zeigen eine konsistente Verbesserung in allen vier "
            "untersuchten Blöcken."
        ),
    )
    provider = ScriptedP4Provider(
        g2a_by_claim={
            "FAKE_COUNTER": {"quote_supports_claim": "SUPPORTED"},
            "PARTIAL_STRENGTH": {"quote_supports_claim": "PARTIAL"},
        },
        g2b_by_claim={
            "FAKE_COUNTER": {
                "counter_found": True,
                "verdict": "COUNTER_FOUND",
                "counter_page": 5,
                "counter_quote": "Erfundenes Gegenzitat des Skeptikers.",
            },
            "PARTIAL_STRENGTH": {"counter_found": False, "verdict": "NO_COUNTER_FOUND"},
        },
    )
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([f_fake_counter, f_partial], doc)
    g2 = asyncio.run(run_gate2(g1, doc, gateway, config, CallBudget(20, 100000)))
    by_id = {f.finding_id: f for f in g2.findings}

    # Hallucinated skeptic counter-quote is rejected (never stored as verified counter_evidence).
    assert by_id["f-fake-counter"].counter_evidence == []
    assert by_id["f-fake-counter"].evidence_certainty == "UNCERTAIN"
    assert any("GATE2B_COUNTER_QUOTE_REJECTED_BY_GATE1" in n for n in g2.notices)
    assert any(
        ev.stage == "G1_RECHECK" and ev.outcome == "REJECTED" and ev.finding_id == "f-fake-counter"
        for ev in g2.events
    )

    # PARTIAL in 2a downgrades certainty to CHALLENGED, never VERIFIED_INTERPRETED.
    assert by_id["f-partial"].quote_supports_claim == "PARTIAL"
    assert by_id["f-partial"].evidence_certainty == "CHALLENGED"


def test_gate2_nli_strips_s1_negative_clauses_and_downgrades_partial_strength_for_schicht1():
    from app.assessments.gate2 import _nli_hypothesis

    cleaned = _nli_hypothesis(
        "2.1-E1: Begründet die Arbeit ihre Methode (statt sie nur ohne Vergleich zu nennen)?"
    )
    assert "statt" not in cleaned and "ohne" not in cleaned

    doc = make_funnel_document()
    s1_str = make_s1_finding(
        "s1-str-partial",
        question_id="2.2-E1",
        is_core=False,
        is_exc=True,
        answer=Answer.FULFILLED,
        kind="STRENGTH",
        description="S1_STR_PARTIAL: Umfassende Validierung (statt nur Einzeltest)?",
        page=4,
        quote=(
            "Die Ergebnisse zeigen eine konsistente Verbesserung in allen vier "
            "untersuchten Blöcken."
        ),
    )
    provider = ScriptedP4Provider(
        g2a_by_claim={"S1_STR_PARTIAL": {"quote_supports_claim": "PARTIAL"}},
        g2b_by_claim={"S1_STR_PARTIAL": {"counter_found": False, "verdict": "NO_COUNTER_FOUND"}},
    )
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([s1_str], doc)
    g2 = asyncio.run(run_gate2(g1, doc, gateway, config, CallBudget(20, 100000)))
    st = g2.s1_statuses[0]
    assert st.effective_answer == Answer.PARTIAL
    assert st.gate_passed is False
    assert st.to_schicht1_gate_answer() == {
        "question_id": "2.2-E1",
        "gate": "2b",
        "status": "REJECTED",
        "quote_supports_claim": False,
    }


def test_gate2_model_unavailable_is_honest_and_never_promotes_A4_17_A4_18():
    doc = make_funnel_document()
    f = make_s1_finding(
        "s1-unavail", question_id="2.2-K1", is_core=True, answer=Answer.NOT_FULFILLED
    )
    provider = ScriptedP4Provider(fail_models={"mistral", "llama"})
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([f], doc)
    g2 = asyncio.run(run_gate2(g1, doc, gateway, config, CallBudget(20, 100000)))

    assert g2.unavailable_count == 1
    assert g2.nli_status == "NOT_RUN_UNAPPROVED"
    out_f = g2.findings[0]
    assert out_f.finding_state == FindingState.GATE2_UNAVAILABLE
    assert out_f.evidence_certainty == "UNCERTAIN"
    assert out_f.quote_supports_claim == "UNAVAILABLE"
    assert "GATE2_VERIFIER_UNAVAILABLE" in out_f.uncertainties
    assert g2.s1_statuses[0].status == "PENDING"
    assert g2.s1_statuses[0].gate_passed is False
    assert g2.s1_statuses[0].effective_answer == Answer.UNCLEAR


def test_gate2_with_approved_nli_and_s1_misinterpreted_downgrade_A4_18():
    class FakeNLI:
        model_id, revision, artifact_sha256, max_tokens = "fake-nli", "r1", "b" * 64, 512

        def count_tokens(self, premise, hypothesis):
            return (len(premise) + len(hypothesis)) // 4

        def predict(self, premise, hypothesis):
            return {"ENTAILMENT": 0.1, "NEUTRAL": 0.1, "CONTRADICTION": 0.8}

    doc = make_funnel_document()
    s1_exc = make_s1_finding(
        "s1-exc-mis",
        question_id="2.2-E1",
        is_core=False,
        is_exc=True,
        answer=Answer.FULFILLED,
        kind="STRENGTH",
        description="S1_MIS: Starke Kreuzvalidierung nachgewiesen.",
        page=3,
        quote=(
            "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
            "ohne Kreuzvalidierung."
        ),
    )
    provider = ScriptedP4Provider(
        g2a_by_claim={
            "S1_MIS": {
                "quote_supports_claim": "MISINTERPRETED",
                "rationale": "Zitat belegt das Gegenteil (ohne Kreuzvalidierung).",
            }
        }
    )
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([s1_exc], doc)
    g2 = asyncio.run(
        run_gate2(g1, doc, gateway, config, CallBudget(20, 100000), nli_backend=FakeNLI())
    )
    assert g2.nli_status == "CLASSIFIED"
    assert g2.s1_statuses[0].status == "REJECTED"
    assert g2.s1_statuses[0].effective_answer == Answer.UNCLEAR
    assert g2.s1_statuses[0].quote_supports_claim is False


def test_gate2b_failure_preserves_gate2a_verdict_and_records_g2b_stage():
    from app.llm.errors import LLMError

    class FailOnlyGate2bProvider(ScriptedP4Provider):
        async def complete(self, model, messages, output_schema, max_tokens, *, unload):
            props = list((output_schema or {}).get("properties", {}))
            if "counter_found" in props:
                raise LLMError(503, "GATE2B_UPSTREAM_DOWN")
            return await super().complete(model, messages, output_schema, max_tokens, unload=unload)

    doc = make_funnel_document()
    f = make_s2_finding(
        "f-g2b-fail",
        description="G2B_FAIL: Keine Kreuzvalidierung dokumentiert.",
        page=3,
        quote=(
            "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
            "ohne Kreuzvalidierung."
        ),
    )
    provider = FailOnlyGate2bProvider(
        g2a_by_claim={"G2B_FAIL": {"quote_supports_claim": "SUPPORTED"}}
    )
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([f], doc)
    g2 = asyncio.run(run_gate2(g1, doc, gateway, config, CallBudget(20, 100000)))

    out_f = g2.findings[0]
    assert out_f.finding_state == FindingState.GATE2_UNAVAILABLE
    assert out_f.evidence_certainty == "UNCERTAIN"
    # Gate 2a succeeded -> SUPPORTED verdict must be preserved instead of clobbered!
    assert out_f.quote_supports_claim == "SUPPORTED"
    assert "GATE2B_VERIFIER_UNAVAILABLE" in out_f.uncertainties
    (change,) = g2.s2_gate_changes
    assert change.stage == "G2B" and change.model_id == out_f.provenance[-1]["model_id"]
    assert any(ev.stage == "G2B" and ev.outcome == "UNAVAILABLE" for ev in g2.events)


def test_gate2b_verified_counter_quote_without_counter_verdict_stays_visible_V3():
    """V3: a Gate-1-verified counter passage is never dropped, even if the skeptic says none."""
    doc = make_funnel_document()
    finding = make_s2_finding(
        "f-unclaimed-counter",
        description="UNCLAIMED_COUNTER: Die Arbeit überdehnt ihre Generalisierung.",
        page=4,
        quote="Im Fazit wird daraus eine breite Übertragbarkeit auf sämtliche Branchen abgeleitet.",
    )
    provider = ScriptedP4Provider(
        g2a_by_claim={"UNCLAIMED_COUNTER": {"quote_supports_claim": "SUPPORTED"}},
        g2b_by_claim={
            "UNCLAIMED_COUNTER": {
                "counter_found": False,
                "verdict": "NO_COUNTER_FOUND",
                "rationale": "Keine Gegenstelle.",
                "counter_page": 5,
                "counter_quote": (
                    "eine Generalisierung auf andere Branchen wird ausdrücklich ausgeschlossen."
                ),
            }
        },
    )
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([finding], doc, page_map=SYNTHETIC_PAGE_MAP)
    g2 = asyncio.run(
        run_gate2(g1, doc, gateway, config, CallBudget(20, 100000), page_map=SYNTHETIC_PAGE_MAP)
    )
    result = {f.finding_id: f for f in g2.findings}["f-unclaimed-counter"]
    assert result.finding_state == FindingState.GATE2_CHALLENGED
    assert result.evidence_certainty == "UNCERTAIN"
    assert [ref.pdf_page for ref in result.counter_evidence] == [5]
    assert "GATE2B_VERIFIED_COUNTER_QUOTE_WITHOUT_VERDICT" in result.uncertainties


def test_skeptic_self_signal_is_attributed_to_model_and_still_challenges():
    doc = make_funnel_document()
    provider = ScriptedP4Provider(
        g2a_by_claim={
            "SELF_SCAN": {
                "quote_supports_claim": "SUPPORTED",
                "rationale": "Andere Arbeiten zeigen eine andere Verteilung.",
            }
        },
        g2b_by_claim={
            "SELF_SCAN": {
                "counter_found": False,
                "verdict": "NO_COUNTER_FOUND",
                "rationale": "Keine weitere Fundstelle.",
            }
        },
    )
    gateway, config = _gateway(provider)
    finding = make_s2_finding(description="SELF_SCAN: Keine Kreuzvalidierung.")
    g1 = evaluate_gate1([finding], doc, page_map=SYNTHETIC_PAGE_MAP)
    g2 = asyncio.run(
        run_gate2(g1, doc, gateway, config, CallBudget(20, 100000), page_map=SYNTHETIC_PAGE_MAP)
    )
    result = g2.findings[0]
    assert result.finding_state == FindingState.GATE2_CHALLENGED
    scans = {p["stage"]: p["injection_scan"] for p in result.provenance if "injection_scan" in p}
    assert scans["G2A"] == {
        "source": "MODEL_OUTPUT",
        "untrusted": True,
        "fields": ["rationale", "context_gap"],
        "signals": ["CROSS_ANALYSIS_ACCESS"],
        "matched_fields": ["rationale"],
    }
    assert scans["G2B"]["source"] == "MODEL_OUTPUT"
    assert scans["G2B"]["fields"] == ["rationale", "counter_quote"]
    assert not scans["G2B"]["signals"]


def test_stopped_reviewer_finding_without_question_id_is_in_the_gate_trail():
    doc = make_funnel_document()
    finding = make_s2_finding(
        "f-reviewer",
        kind="STRENGTH",
        description="REVIEWER_STOP: Die Arbeit verzichtet auf eine Baseline.",
        page=3,
        quote="Als Baseline diente eine logistische Regression mit einer Genauigkeit von 88,5 %.",
    ).model_copy(update={"layer": "S1", "module": "s1.reviewer", "question_id": ""})
    provider = ScriptedP4Provider(
        g2a_by_claim={
            "REVIEWER_STOP": {"quote_supports_claim": "MISINTERPRETED", "rationale": "Synthetisch"}
        }
    )
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([finding], doc)
    g2 = asyncio.run(run_gate2(g1, doc, gateway, config, CallBudget(20, 100000)))
    (change,) = g2.s2_gate_changes
    assert change.original_finding.finding_id == "f-reviewer"
    assert change.effective_state == "GATE2_STOPPED"
    assert change.reason_codes == ("MISINTERPRETED_QUOTE",)
