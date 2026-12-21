"""AP 0 tests: Unified Finding Contract v2, lifecycle state machine, v1->v2 migration, S3/S5."""

from __future__ import annotations

import pytest
from app.assessments.contracts import (
    STAGE_MAPPING_V_TO_GATE,
    Answer,
    FindingState,
    QuestionResult,
    UnifiedFinding,
    VersionManifest,
    migrate_unified_finding_v1_to_v2,
    transition_finding,
)
from app.assessments.finding_interfaces import S1GateReport, S1GateStatus
from pydantic import ValidationError


def _manifest() -> VersionManifest:
    return VersionManifest(
        document="a" * 64,
        catalog="0.2.0-entwurf",
        graph="g1",
        extractor="document-structure.v1",
        model="MOCK",
        prompt="p1",
        rules="gate1-hard.v1",
        method_profiles="draft.v1",
        reference_library="empty.v1",
    )


def _finding(**updates) -> UnifiedFinding:
    base = dict(
        schema_version="unified-finding.v2",
        finding_id="f-1",
        case_id="case-1",
        criterion_ids=["2.2"],
        layer="S2",
        module="s2.sachliche_analyse",
        kind="CRITICISM",
        description="Synthetischer Befund",
        rationale="Synthetische Begründung",
        potential_impact="Fachliche Einordnung durch Mensch",
        scientific_relevance="HIGH",
        evidence_certainty="UNCERTAIN",
        certainty_reason="Noch nicht durch Gate 2 geprüft.",
        provenance=[{"module": "s2.sachliche_analyse"}],
        versions=_manifest(),
    )
    base.update(updates)
    return UnifiedFinding(**base)


def test_v1_to_v2_migration_is_additive_and_conservative_A4_01():
    v1_payload = {
        "schema_version": "unified-finding.v1",
        "finding_id": "legacy-1",
        "case_id": "case-1",
        "criterion_ids": ["methodology"],
        "layer": "S1",
        "module": "legacy-agent",
        "kind": "CRITICISM",
        "description": "Legacy Beobachtung",
        "rationale": "Legacy Begründung",
        "potential_impact": "Prüfen",
        "relevance": "HIGH",
        "evidence_certainty": "LOW",
        "certainty_reason": "Legacy",
        "provenance": [{"module": "legacy-agent"}],
        "versions": _manifest().model_dump(),
    }
    # Legacy v1 still validates untouched.
    v1_obj = UnifiedFinding.model_validate(v1_payload)
    assert v1_obj.schema_version == "unified-finding.v1"
    assert v1_obj.scientific_relevance == "HIGH"
    assert v1_obj.certainty_v2 == "UNCERTAIN"

    # Explicit migration upgrades to v2 without losing fields or overstating certainty.
    v2_obj = migrate_unified_finding_v1_to_v2(v1_payload)
    assert v2_obj.schema_version == "unified-finding.v2"
    assert v2_obj.scientific_relevance == "HIGH"
    assert v2_obj.evidence_certainty == "UNCERTAIN"
    assert "MIGRATED_FROM_V1_CONTRACT" in v2_obj.uncertainties
    assert v2_obj.scientific_truth_verified is False


def test_relevance_and_certainty_are_strictly_independent_and_preset_stays_low():
    f = _finding(scientific_relevance="STRENGTH", kind="STRENGTH", evidence_certainty="CHALLENGED")
    assert f.scientific_relevance == "STRENGTH"
    assert f.evidence_certainty == "CHALLENGED"
    assert f.relevance == "HIGH"  # Legacy projection preserved

    with pytest.raises(ValidationError):
        _finding(preset_only=True, scientific_relevance="HIGH")
    with pytest.raises(ValidationError):
        _finding(style_only=True, scientific_relevance="MEDIUM")
    assert _finding(preset_only=True, scientific_relevance="LOW").relevance == "LOW"


def test_state_machine_enforces_allowed_transitions_and_authorized_stages_A4_02():
    f = _finding()
    assert f.finding_state == FindingState.RAW

    # Gate 3 cannot bypass Gate 1.
    with pytest.raises(ValueError, match="ILLEGAL_FINDING_TRANSITION"):
        transition_finding(
            f,
            FindingState.SYNTHESIZED,
            stage="G3",
            outcome="SYNTHESIZED",
            reason="bypass",
            verifier_version="test",
        )

    # Gate 2 cannot perform a Gate 1 transition.
    with pytest.raises(ValueError, match="UNAUTHORIZED_STAGE_TRANSITION"):
        transition_finding(
            f,
            FindingState.GATE1_PASSED,
            stage="G2A",
            outcome="PASSED",
            reason="wrong stage",
            verifier_version="test",
        )

    ev1 = transition_finding(
        f,
        FindingState.GATE1_PASSED,
        stage="G1",
        outcome="PASSED",
        reason="Gate 1 ok",
        verifier_version="gate1-hard.v1",
    )
    assert ev1.from_state == "RAW" and ev1.to_state == "GATE1_PASSED"

    ev2 = transition_finding(
        f,
        FindingState.GATE2_VERIFIED,
        stage="G2B",
        outcome="VERIFIED_INTERPRETED",
        reason="Gate 2 ok",
        verifier_version="gate2-skeptic.v1",
    )
    assert ev2.from_state == "GATE1_PASSED" and ev2.to_state == "GATE2_VERIFIED"

    ev3 = transition_finding(
        f,
        FindingState.SYNTHESIZED,
        stage="G3",
        outcome="SYNTHESIZED",
        reason="Gate 3 ok",
        verifier_version="gate3-synthesis.v1",
    )
    assert ev3.to_state == "SYNTHESIZED"

    # Terminal rejection cannot be revived by Gate 3.
    rejected = _finding(finding_id="f-rej")
    transition_finding(
        rejected,
        FindingState.GATE1_REJECTED,
        stage="G1",
        outcome="REJECTED",
        reason="hallucinated",
        verifier_version="gate1-hard.v1",
    )
    with pytest.raises(ValueError, match="ILLEGAL_FINDING_TRANSITION"):
        transition_finding(
            rejected,
            FindingState.SYNTHESIZED,
            stage="G3",
            outcome="SYNTHESIZED",
            reason="revive attempt",
            verifier_version="gate3-synthesis.v1",
        )


def test_v_to_gate_mapping_and_s3_return_report_A4_03_A4_04():
    assert STAGE_MAPPING_V_TO_GATE == {
        "V1": "G1",
        "V2": "G2A",
        "V3": "G2B",
        "V4": "G3",
        "V5": "G3",
    }
    report = S1GateReport(
        answers=[
            S1GateStatus(
                question_id="2.2-K1",
                criterion_id="2.2",
                original_answer=Answer.NOT_FULFILLED,
                effective_answer=Answer.NOT_FULFILLED,
                gate="2b",
                status="PASSED",
                gate_passed=True,
                is_core_question=True,
                reason="Gate 2b ohne Gegenbeleg bestanden.",
                rule_version="relevance-rules.v2",
            ),
            S1GateStatus(
                question_id="2.2-K2",
                criterion_id="2.2",
                original_answer=Answer.NOT_FULFILLED,
                effective_answer=Answer.UNCLEAR,
                gate="2b",
                status="UNCLEAR",
                gate_passed=False,
                counter_evidence_found=True,
                is_core_question=True,
                reason="Gegenbeleg gefunden -> unklar.",
                rule_version="relevance-rules.v2",
            ),
        ]
    )
    assert report.passed_ids() == {"2.2-K1"}

    # QuestionResult preserves P2 not_verifiable_reason additive field.
    qr = QuestionResult(
        case_id="case-1",
        question_id="4.1-K3",
        profile_version="0.2.0-entwurf",
        dimension="EXISTENCE",
        answer=Answer.NOT_VERIFIABLE,
        extraction_quality="INCOMPLETE",
        rationale="Layoutdaten fehlen",
        not_verifiable_reason="LAYOUT_DATA_UNAVAILABLE",
    )
    assert qr.not_verifiable_reason == "LAYOUT_DATA_UNAVAILABLE"
