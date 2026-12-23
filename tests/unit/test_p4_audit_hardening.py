"""Regression tests for the P4 audit hardening (Gate 1-3, colloquium, ledger, prose, pages)."""

from __future__ import annotations

import asyncio

import pytest
from app.assessments.contracts import (
    Answer,
    FindingState,
    VerificationEvent,
)
from app.assessments.gate1 import evaluate_gate1
from app.assessments.gate2 import run_gate2
from app.assessments.gate3 import _deduplicate_findings, validate_colloquium_fairness
from app.assessments.prose_drafter import (
    AdoptedLedgerItem,
    DraftSectionInput,
    DraftSentenceInput,
    ledger_basis_digest,
    novelty_flags,
    parse_human_revision,
    validate_human_revision,
    validate_prose_draft,
)
from app.assessments.quality_funnel import funnel_states, run_quality_funnel
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway
from app.services.document_store import Document
from app.validation.evidence_validator import (
    check_evidence_tolerant,
    derive_printed_page_map,
    is_substantive_quote,
)

from tests.fixtures import CONFIG
from tests.fixtures.p4_fixtures import (
    ScriptedP4Provider,
    make_funnel_document,
    make_s1_finding,
    make_s2_finding,
)

TRUE_QUOTE = (
    "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz ohne Kreuzvalidierung."
)


def _gateway(provider: ScriptedP4Provider) -> tuple[LLMGateway, RuntimeConfig]:
    config = RuntimeConfig(CONFIG)
    return LLMGateway(config.models, {"ollama": provider}, config.policy), config


# --- Gate 1 -------------------------------------------------------------------------------


def test_regel_no_on_core_question_never_bypasses_gate2_or_becomes_verified_hard():
    doc = make_funnel_document()
    regel_no = make_s1_finding("regel-no", method="REGEL", quote=TRUE_QUOTE, page=3)
    regel_absent = make_s1_finding(
        "regel-absent",
        question_id="4.2-K1",
        criterion_id="4.2",
        method="REGEL",
        claim_type="ABSENCE",
        quote="",
        page=None,
        search_scope=["gesamt"],
        absence_reason="Kein Verzeichnis gefunden.",
    )
    regel_yes = make_s1_finding(
        "regel-yes",
        question_id="4.4-K2",
        criterion_id="4.4",
        method="REGEL",
        answer=Answer.FULFILLED,
        kind="OBSERVATION",
        quote=TRUE_QUOTE,
        page=3,
    )
    result = evaluate_gate1([regel_no, regel_yes, regel_absent], doc)
    by_id = {f.finding_id: f for f in result.findings}
    statuses = {s.question_id: s for s in result.s1_statuses}
    # A core "nein" must pass the 2b counter-evidence check before it can become a KO candidate.
    assert by_id["regel-no"].gate_route == "GATE_2B"
    assert statuses["2.2-K1"].gate_passed is False
    # A failed search is never hard evidence.
    assert by_id["regel-absent"].gate_route == "GATE_2B"
    assert by_id["regel-absent"].evidence_certainty == "UNCERTAIN"
    # Positive deterministic rules keep their direct path.
    assert by_id["regel-yes"].gate_route == "DIRECT_GATE_3"


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("a", False),
        ("Die", False),
        ("und die", False),
        ("Experteninterviews", True),
        ("ohne Kreuzvalidierung", True),
    ],
)
def test_substantive_quote_minimum(quote, expected):
    assert is_substantive_quote(quote) is expected


def test_trivial_quotes_are_rejected_by_gate1_with_reason_code():
    doc = make_funnel_document()
    check = check_evidence_tolerant(doc, 3, "Die")
    assert check.status == "REJECTED"
    assert check.reason_code == "QUOTE_TOO_SHORT"
    result = evaluate_gate1([make_s2_finding("short", quote="Die", page=3)], doc)
    assert not result.findings
    assert [e.reason_code for e in result.rejected_entries] == ["QUOTE_TOO_SHORT"]


# --- Gate 2 -------------------------------------------------------------------------------


def test_unknown_producer_manufacturer_fails_closed_without_model_call():
    doc = make_funnel_document()
    finding = make_s2_finding(
        "unknown-producer",
        description="TRUE_HIT: Keine Kreuzvalidierung trotz interner Datengrundlage.",
        quote=TRUE_QUOTE,
        manufacturer="unknown",
        model_id="not-in-registry",
    )
    provider = ScriptedP4Provider()
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([finding], doc)
    g2 = asyncio.run(run_gate2(g1, doc, gateway, config, CallBudget(10, 50000)))
    out = {f.finding_id: f for f in g2.findings}["unknown-producer"]
    assert out.finding_state == FindingState.GATE2_UNAVAILABLE
    assert any(n.startswith("GATE2_PRODUCER_MANUFACTURER_UNKNOWN") for n in g2.notices)
    assert provider.calls == []


def test_misinterpreted_s1_finding_stays_visible_as_unclear():
    doc = make_funnel_document()
    s1 = make_s1_finding(
        "s1-misinterp",
        description="MISINTERP_S1: Keine Kreuzvalidierung dokumentiert",
        quote=TRUE_QUOTE,
    )
    provider = ScriptedP4Provider(
        g2a_by_claim={
            "MISINTERP_S1": {
                "quote_supports_claim": "MISINTERPRETED",
                "rationale": "Das Zitat trägt die Aussage nicht.",
            }
        }
    )
    gateway, config = _gateway(provider)
    g1 = evaluate_gate1([s1], doc)
    assert g1.findings[0].gate_route == "GATE_2AB"
    g2 = asyncio.run(run_gate2(g1, doc, gateway, config, CallBudget(10, 50000)))
    kept = {f.finding_id: f for f in g2.findings}
    # A schicht-1 answer is never silently dropped: it stays visible and marked unclear.
    assert "s1-misinterp" in kept
    assert kept["s1-misinterp"].finding_state == FindingState.GATE2_STOPPED
    assert "GATE2A_MISINTERPRETED_S1_UNCLEAR" in kept["s1-misinterp"].uncertainties


# --- Gate 3 -------------------------------------------------------------------------------


def test_s2_duplicate_never_overwrites_s1_relevance_or_certainty():
    doc = make_funnel_document()
    s1 = make_s1_finding("s1-dup", quote=TRUE_QUOTE)
    s2 = make_s2_finding(
        "s2-dup", description="Keine Kreuzvalidierung dokumentiert", quote=TRUE_QUOTE
    )
    g1 = evaluate_gate1([s1, s2], doc)
    by_id = {f.finding_id: f for f in g1.findings}
    # Make the S2 duplicate deliberately divergent on both axes.
    by_id["s2-dup"].scientific_relevance = "LOW"
    by_id["s2-dup"].evidence_certainty = "UNCERTAIN"
    by_id["s1-dup"].evidence_certainty = "VERIFIED_INTERPRETED"  # as after Gate 2a
    before = by_id["s1-dup"].model_copy(deep=True)
    assert before.evidence_certainty != "UNCERTAIN"
    merged, count = _deduplicate_findings(list(g1.findings))
    assert count == 1
    rep = next(f for f in merged if f.finding_id == "s1-dup")
    assert rep.scientific_relevance == before.scientific_relevance
    assert rep.evidence_certainty == before.evidence_certainty
    assert any(r.finding_id == "s2-dup" and r.type == "DUPLICATES" for r in rep.related_findings)
    assert any(u.startswith("S2_DUPLICATE_RELEVANCE_DIFFERS:s2-dup") for u in rep.uncertainties)
    assert any(u.startswith("S2_DUPLICATE_MORE_CAUTIOUS:s2-dup") for u in rep.uncertainties)


def test_no_findings_yield_no_template_colloquium_questions():
    doc = make_funnel_document()
    pkg = asyncio.run(run_quality_funnel([], doc, work_type="BA"))
    assert pkg.colloquium_questions == []
    assert any(n.startswith("COLLOQUIUM_BELOW_GUIDELINE:0<") for n in pkg.audit_protocol.notices)


@pytest.mark.parametrize(
    "question",
    [
        "Ist es nicht so, dass die Stichprobe zu klein war?",
        "Warum haben Sie nicht die naheliegende Baseline verwendet?",
        "Wie erklären Sie diesen Fehler in Kapitel 3?",
        "Welche Gründe gab es für die Stichprobe, nicht wahr?",
    ],
)
def test_suggestive_colloquium_questions_fail_fairness(question):
    fair, issues = validate_colloquium_fairness(question)
    assert not fair
    assert "SUGGESTIVE_OR_PRESUPPOSING_QUESTION" in issues


def test_open_colloquium_question_passes_fairness():
    fair, issues = validate_colloquium_fairness(
        "Welche Überlegungen haben Sie bei der Wahl der Stichprobengröße geleitet?"
    )
    assert fair, issues


def test_funnel_states_cover_rejected_stopped_and_merged_duplicates():
    package = {
        "block_cards": [
            {
                "block_id": 2,
                "entries": [
                    {
                        "finding": {
                            "finding_id": "rep",
                            "finding_state": "SYNTHESIZED",
                            "related_findings": [{"finding_id": "dup", "type": "DUPLICATES"}],
                        }
                    }
                ],
            }
        ],
        "audit_protocol": {
            "verification_events": [{"finding_id": "dup", "to_state": "GATE1_PASSED"}],
            "rejected_entries": [
                {"source_finding_id": "halluc", "rejected_at_gate": "G1"},
                {"source_finding_id": "misread", "rejected_at_gate": "G2A"},
            ],
        },
    }
    states = funnel_states(package)
    assert states == {
        "dup": "SYNTHESIZED",
        "rep": "SYNTHESIZED",
        "halluc": "GATE1_REJECTED",
        "misread": "GATE2_STOPPED",
    }
    assert funnel_states(None) == {}


# --- Contracts ----------------------------------------------------------------------------


def _event(stage: str, **extra) -> VerificationEvent:
    return VerificationEvent(
        finding_id="f",
        finding_version=1,
        stage=stage,
        outcome="SUPPORTED",
        verifier_version="v",
        input_hash="0" * 64,
        reason="r",
        timestamp="2026-01-01T00:00:00+00:00",
        **extra,
    )


def test_legacy_verification_stages_project_onto_gate_axis():
    assert _event("V1").gate_stage == "G1"
    assert _event("V2").gate_stage == "G2A"
    assert _event("V3").gate_stage == "G2B"
    assert _event("V5").gate_stage == "G3"
    assert _event("G1_RECHECK").gate_stage == "G1_RECHECK"
    with pytest.raises(ValueError):
        _event("V2", gate_stage="G3")


# --- Prose drafter ------------------------------------------------------------------------


def _items() -> list[AdoptedLedgerItem]:
    return [
        AdoptedLedgerItem(
            finding_id="F-1",
            criterion_id="methodology",
            block_id=2,
            resolution="ADOPT_AI",
            source_basis="ADOPT_AI",
            statement="Die Auswertung verzichtet auf eine Kreuzvalidierung.",
            rationale="Interner Datensatz ohne Kreuzvalidierung.",
        )
    ]


def test_ai_prose_new_content_and_new_evaluations_are_flagged():
    corpus = "Die Auswertung verzichtet auf eine Kreuzvalidierung."
    assert "NEW_EVALUATION" in novelty_flags(
        "Die Auswertung ist insgesamt hervorragend gelungen.", corpus
    )
    assert "NOVEL_CONTENT" in novelty_flags(
        "Zusätzlich fehlen Interviewleitfaden, Transkriptionsregeln und Kodierschema.", corpus
    )
    assert novelty_flags("Die Auswertung verzichtet auf eine Kreuzvalidierung.", corpus) == []

    doc = make_funnel_document()
    sections = [
        DraftSectionInput(
            section_id="block_2",
            sentences=[
                DraftSentenceInput(
                    text="Die Auswertung ist insgesamt hervorragend gelungen.",
                    finding_ids=["F-1"],
                )
            ],
        )
    ]
    payload = validate_prose_draft(sections, _items(), [], doc, case_id="c", mode="AI_PROSE")
    sentence = payload.sections[1].sentences[0]
    assert sentence.status == "FLAGGED_GUARDRAIL"
    assert any("NEW_EVALUATION" in w for w in sentence.warnings)
    assert payload.requires_human_cleanup is True
    assert payload.ledger_basis_sha256 == ledger_basis_digest(_items(), [])


def test_human_revision_is_parsed_and_validated_against_the_ledger():
    doc = make_funnel_document()
    text = (
        "## 2. Fachliche Qualität, Argumentation und Methodik\n"
        "Die Auswertung verzichtet auf eine Kreuzvalidierung. [F-1] [PRÜFHINWEIS]\n"
        "Ein Satz ohne Befundbezug.\n"
        "Verworfene Kritik bleibt erhalten. [F-REJ]\n"
        "## Eigene Überschrift\n"
        "## Zusammenfassende Beurteilung\n"
        "[Abschließende Gesamtwürdigung und Notenvergabe erfolgen ausschließlich durch die "
        "Gutachter:in.]\n"
    )
    sections, warnings = parse_human_revision(text)
    block2 = next(s for s in sections if s.section_id == "block_2")
    assert [s.finding_ids for s in block2.sentences] == [["F-1"], [], ["F-REJ"]]
    assert "[PRÜFHINWEIS]" not in block2.sentences[0].text
    assert any(w.startswith("UNKNOWN_SECTION_HEADING") for w in warnings)

    payload = validate_human_revision(
        text, _items(), ["F-REJ"], doc, case_id="c", classification="RESTRICTED", revision=2
    )
    assert payload.mode == "HUMAN_REVISED"
    assert payload.rendered_text == text  # reviewer wording stays authoritative
    assert payload.unlinked_sentence_count == 2
    assert payload.requires_human_cleanup is True
    assert any("Verworfener Befund" in w for w in payload.warnings)
    statuses = [s.status for s in payload.sections[1].sentences]
    assert statuses == ["VERIFIED_LINKED", "UNLINKED_REQUIRES_HUMAN", "FLAGGED_GUARDRAIL"]


def test_human_revision_rechecks_inline_quotes_through_gate1():
    doc = make_funnel_document()
    text = (
        "## 2. Fachliche Qualität, Argumentation und Methodik\n"
        "Die Arbeit schreibt auf Seite 3 „Die Kreuzvalidierung wurde zehnfach durchgeführt“. "
        "[F-1]\n"
    )
    payload = validate_human_revision(
        text, _items(), [], doc, case_id="c", classification="RESTRICTED", revision=1
    )
    assert payload.gate1_recheck_passed is False
    assert payload.sections[1].sentences[0].status == "UNVERIFIED_CITATION"


# --- Printed page labels ------------------------------------------------------------------


def _doc(pages: dict[int, str]) -> Document:
    return Document(
        document_id="pages",
        analysis_id="pages",
        classification="PUBLIC",
        pages=pages,
        complete=True,
        source_sha256="b" * 64,
    )


def test_printed_page_map_from_consistent_footer_offset():
    doc = _doc(
        {
            1: "Titelblatt\nSynthetische Arbeit",
            2: "Inhaltsverzeichnis\n1 Einleitung\nii",
            3: "1 Einleitung\nText der Einleitung.\n1",
            4: "2 Methodik\nText der Methodik.\n- 2 -",
            5: "3 Ergebnisse\nText der Ergebnisse.\nSeite 3",
        }
    )
    assert derive_printed_page_map(doc) == {2: "ii", 3: "1", 4: "2", 5: "3"}


def test_printed_page_map_fails_closed_for_identity_or_inconsistent_numbers():
    identity = _doc({1: "Text\n1", 2: "Text\n2", 3: "Text\n3"})
    assert derive_printed_page_map(identity) == {}
    inconsistent = _doc({1: "Text\n7", 2: "Text\n3", 3: "Text\n12"})
    assert derive_printed_page_map(inconsistent) == {}
    assert derive_printed_page_map(_doc({1: "Kein Seitenlabel", 2: "Auch keins"})) == {}
