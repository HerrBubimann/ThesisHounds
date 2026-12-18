import json
from pathlib import Path

import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.contracts import Answer, QuestionResult, UnifiedFinding, VersionManifest
from app.assessments.s1_inputs import (
    ExtractionWarning,
    GateReport,
    NotVerifiableReason,
    S1Inputs,
    reasons_for,
)
from app.config import Settings
from pydantic import ValidationError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic"
CATALOG = ScientificCatalog()


def load(name):
    data = json.loads((FIXTURES / name).read_text("utf-8"))
    data.pop("_comment")
    return data


def test_catalog_has_aspects_reasons_relevance_rules_and_presets():
    data = CATALOG.data
    assert CATALOG.version == "0.3.1-entwurf"
    assert all(q["pruefaspekt"] in data["meta"]["dimensionen"] for q in CATALOG.questions.values())
    assert set(data["nicht_pruefbar_gruende"]["gruende"]) == {r.value for r in NotVerifiableReason}
    assert data["relevance_rules"]["version"] == "relevance-rules.v2"
    assert set(data["relevance_rules"]["gate_2"]) >= {"2a", "2b"}
    r3 = next(r for r in data["relevance_rules"]["regeln"] if r["id"] == "R3")
    assert r3["relevanz"] == "MEDIUM"  # H4: excellence findings are MEDIUM, not LOW
    assert {r["id"] for r in data["relevance_rules"]["regeln"]} == {f"R{i}" for i in range(1, 7)}
    assert [p["id"] for p in data["presets"]["eintraege"]] == [
        "neutral",
        "palleduhn_2026",
        "individuell",
    ]
    assert data["presets"]["standard"] == "neutral"


def test_method_distribution_after_w3_keeps_126_and_13_human_questions():
    from collections import Counter

    counts = Counter(q["methode"] for q in CATALOG.questions.values())
    assert counts == {"REGEL": 20, "KI+REGEL": 19, "KI": 74, "MENSCH": 13}
    assert sum(counts.values()) == 126  # TODO(W3): 4.3-E2 moved from KI to KI+REGEL


def test_catalog_identity_and_human_only_disposition_are_unchanged_without_flag():
    assert Settings(_env_file=None).enable_s1_executor is False
    for work_type in ("PA1", "PA2", "BA"):
        rows = CATALOG.coverage(work_type)
        assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
        assert sum(r["disposition"] == "BLOCKED_APPROVAL" for r in rows) == 113
        assert len(rows) == 126 and all(r["answer"] is None for r in rows)


def test_no_palleduhn_original_text_markers_in_catalog():
    # Own wording only; SCRUM-20 chapter references, approval still open (no original text).
    deltas = CATALOG.data["palleduhn_deltas"]
    assert deltas["status"] == "vorschlag"
    assert {d["id"] for d in deltas["eintraege"]} == {f"D{i:02}" for i in range(1, 16)}
    assert {d["kategorie"] for d in deltas["eintraege"]} == {"!", "?", "Stil"}
    covered_criteria = {d["frage_id"].split("-", 1)[0] for d in deltas["eintraege"]}
    assert {
        "1.1",
        "1.3",
        "2.2",
        "2.6",
        "3.1",
        "4.1",
        "4.2",
        "4.3",
        "4.4",
        "4.5",
    } <= covered_criteria
    assert all(d["kapitel"].startswith("Kap.") and d["formulierung"] for d in deltas["eintraege"])
    assert not any("originaltext" in d or "zitat" in d for d in deltas["eintraege"])


def test_human_question_export_has_exactly_the_13_catalog_questions():
    rows = CATALOG.human_questions("BA")
    expected = {q for q, v in CATALOG.questions.items() if v["methode"] == "MENSCH"}
    assert len(rows) == 13 and {r["question_id"] for r in rows} == expected
    assert all(r["ai_answer_allowed"] is False and r["question"] for r in rows)
    with pytest.raises(ValueError):
        CATALOG.human_questions("MA")


def test_human_questions_can_never_get_a_validated_ai_result():
    human = next(q for q, v in CATALOG.questions.items() if v["methode"] == "MENSCH")
    result = QuestionResult(
        case_id="case",
        question_id=human,
        profile_version=CATALOG.version,
        dimension="QUALITY",
        rationale="synthetic",
    )
    with pytest.raises(ValueError):
        CATALOG.validate_result(result)


def finding(**updates):
    base = dict(
        finding_id="f1",
        case_id="c",
        criterion_ids=["1.1"],
        layer="S1",
        module="s1.regel",
        kind="OBSERVATION",
        description="d",
        rationale="r",
        potential_impact="i",
        relevance="LOW",
        evidence_certainty="LOW",
        certainty_reason="x",
        provenance=[{"layer": "S1"}],
        versions=VersionManifest(**{k: "v" for k in VersionManifest.model_fields}),
    )
    return UnifiedFinding(**{**base, **updates})


def test_unified_finding_additions_are_backward_compatible():
    old = finding()
    assert (old.question_id, old.is_core_question, old.preset_only) == ("", None, False)
    again = UnifiedFinding.model_validate(old.model_dump())  # round trip like verification.py
    assert again == old
    assert finding(question_id="1.1-K1", is_core_question=True).is_core_question is True


def test_preset_only_findings_must_stay_low_relevance():
    assert finding(preset_only=True).relevance == "LOW"
    with pytest.raises(ValidationError):
        finding(preset_only=True, relevance="HIGH")


def test_question_result_reason_field_is_optional_and_nicht_pruefbar_is_not_no():
    result = QuestionResult(
        case_id="c",
        question_id="4.1-K3",
        profile_version=CATALOG.version,
        dimension="CONSISTENCY",
        answer=Answer.NOT_VERIFIABLE,
        rationale="no layout",
        not_verifiable_reason="LAYOUT_DATA_UNAVAILABLE",
    )
    assert result.answer != Answer.NOT_FULFILLED
    assert CATALOG.validate_result(result).not_verifiable_reason == "LAYOUT_DATA_UNAVAILABLE"


def test_warning_code_mapping_and_mock_inputs():
    assert reasons_for([ExtractionWarning.LOCKED_APPENDIX]) == {NotVerifiableReason.LOCKED_APPENDIX}
    assert reasons_for(["EXTRACTION_UNRELIABLE: scan"]) == {
        NotVerifiableReason.EXTRACTION_UNRELIABLE
    }
    assert reasons_for(["TEXT_ONLY_NO_OCR_OR_LAYOUT_GUARANTEE"]) == {
        NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE
    }
    assert reasons_for(["UNKNOWN_CODE"]) == set()
    raw = load("s1_research_core.json")
    inputs = S1Inputs.model_validate({**raw, "pages": {int(k): v for k, v in raw["pages"].items()}})
    assert inputs.supervisor_preset == "neutral"
    for span in inputs.research_core.problem + inputs.research_core.ziel:
        assert inputs.pages[span.page][span.start : span.end] == span.quote


def test_gate_report_exposes_only_passed_answers():
    gate = GateReport.model_validate(load("s1_gate_status.json"))
    assert gate.passed() == {"1.1-K1", "1.1-K2"}
    assert next(a for a in gate.answers if a.question_id == "1.1-K3").quote_supports_claim is False


def test_inputs_have_no_field_for_human_or_layer_two_data():
    assert set(S1Inputs.model_fields) == {
        "pages",
        "research_core",
        "extraction_warnings",
        "extraction_complete",
        "supervisor_preset",
        "layout_metrics",
    }


def test_seven_states_map_to_five_values_and_nicht_pruefbar_is_never_no():
    from app.assessments.s1_inputs import FiveValue, to_five_values

    mapped = {a: to_five_values(a) for a in Answer}
    assert set(mapped) == set(Answer) and len(set(mapped.values())) == 5
    assert mapped[Answer.NOT_VERIFIABLE] == FiveValue.NICHT_PRUEFBAR != FiveValue.NEIN
    assert mapped[Answer.FULFILLED] == FiveValue.JA
    assert mapped[Answer.NOT_FULFILLED] == FiveValue.NEIN
    assert {mapped[a] for a in (Answer.PARTIAL, Answer.CONTRADICTORY, Answer.UNCLEAR)} == {
        FiveValue.UNKLAR
    }


def test_context_incomplete_is_a_fixed_warning_code_and_reason():
    assert reasons_for(["CONTEXT_INCOMPLETE"]) == {NotVerifiableReason.CONTEXT_INCOMPLETE}
    assert "CONTEXT_INCOMPLETE" in CATALOG.data["nicht_pruefbar_gruende"]["gruende"]


def test_s1_module_names_are_fixed():
    from app.assessments.s1_inputs import S1Module

    assert {m.value for m in S1Module} == {
        "s1.regel",
        "s1.ki",
        "s1.ki_regel",
        "s1.palleduhn_stil",
        "s1.preset",
    }  # H5: the advisory pre-check of human questions was removed


def test_preset_fixture_matches_the_catalog_and_the_snapshot_binding():
    data = load("s1_preset.json")
    presets = CATALOG.data["presets"]
    assert data["preset_ids"] == [p["id"] for p in presets["eintraege"]]
    assert data["default"] == presets["standard"] == "neutral"
    options = {o["id"] for o in presets["fragezeichen_optionen"]["eintraege"]}
    chosen = next(
        p for p in presets["eintraege"] if p["id"] == data["case_snapshot"]["supervisor_preset"]
    )
    assert set(data["options"]) == options == set(chosen["optionen"])
    inputs = S1Inputs(pages={1: "x"}, supervisor_preset=data["case_snapshot"]["supervisor_preset"])
    assert inputs.supervisor_preset == "palleduhn_2026"
    with pytest.raises(ValidationError):
        S1Inputs(pages={1: "x"}, supervisor_preset="unbekannt")


def test_finding_with_gate_fixture_is_a_valid_unified_finding_for_p4():
    data = load("s1_finding_with_gate.json")
    parsed = UnifiedFinding.model_validate(data["finding"])
    assert parsed.layer == "S1" and parsed.question_id == "1.1-K1" and parsed.is_core_question
    from app.assessments.s1_inputs import GateAnswer, S1Module

    assert parsed.module in {m.value for m in S1Module}
    gate = GateAnswer.model_validate(data["gate_status"])
    assert gate.question_id == parsed.question_id and gate.quote_supports_claim is True
    assert gate.gate == "2b" and parsed.kind == "CRITICISM" and parsed.relevance == "HIGH"
    assert parsed.versions.catalog == CATALOG.version
