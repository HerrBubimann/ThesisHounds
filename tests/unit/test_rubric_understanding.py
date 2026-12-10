"""Synthetic operator configuration; no real approvals or student data."""

import json

import pytest
from app.assessments.profile_registry import ProfileRegistry
from app.assessments.provenance import content_digest
from app.assessments.rubric_understanding import (
    AcademicContextRegistry,
    EvaluationAnchor,
    Expectation,
    criterion_context,
    prepare_context,
    review_context,
    validate_context,
)
from app.llm.errors import LLMError
from app.security.access_control import Principal, current_principal

from tests.fixtures import CONFIG


def profile():
    return ProfileRegistry(CONFIG / "assessment_profiles").get("pa1-example", "PA1")


def approve(registry, context, catalog):
    token = current_principal.set(
        Principal("synthetic-authority", permissions=frozenset({"approve_rubric"}))
    )
    try:
        return registry.approve(context, catalog)
    finally:
        current_principal.reset(token)


def test_preparation_is_document_independent_lossless_and_never_approved(tmp_path):
    p = profile()
    context = prepare_context(p, "data_science_ai", "DS25")
    assert len(context.interpretations) == len(p.criteria)
    assert all(r.human_approval_status == "PENDING" for r in context.interpretations)
    assert not context.expectations and not context.anchors
    assert context.academic_level == "UNSPECIFIED_REQUIRES_HUMAN"
    result = AcademicContextRegistry(tmp_path).resolve(p, "data_science_ai", "DS25")
    assert review_context(result, p) == context
    assert result["approval"] is None
    assert criterion_context(result, p, "methodology")["automatic_grade_conversion"] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("cohort", "DS24"),
        ("program", "wirtschaftsinformatik"),
        ("work_type", "BA"),
        ("profile_version", "future"),
        ("profile_sha256", "0" * 64),
    ],
)
def test_expectation_scope_never_falls_back_to_other_level_or_cohort(field, value):
    p = profile()
    changed = prepare_context(p, "data_science_ai", "DS25").model_copy(update={field: value})
    with pytest.raises(ValueError, match="SCOPE_MISMATCH"):
        validate_context(changed, p, "data_science_ai", "DS25")


def test_approval_is_authorized_persisted_versioned_and_hash_bound(tmp_path):
    p, registry = profile(), AcademicContextRegistry(tmp_path)
    context = prepare_context(p)
    with pytest.raises(LLMError, match="NOT_AUTHORIZED"):
        registry.approve(context, p)
    context.version = "research.v1"
    context.expectations = [
        Expectation(
            criterion_id="methodology",
            aspect="TRACEABILITY",
            description="Synthetische Empfehlung",
            source="Synthetic methodological recommendation",
            kind="METHODOLOGICAL_RECOMMENDATION",
        )
    ]
    receipt = approve(registry, context, p)
    assert approve(registry, context, p) == receipt
    payload = AcademicContextRegistry(tmp_path).resolve(p, "data_science_ai", None)
    assert payload["status"] == "HUMAN_APPROVED"
    assert review_context(payload, p).expectations
    assert all(r.human_approval_status == "PENDING" for r in context.interpretations)
    changed = context.model_copy(deep=True)
    changed.interpretations[0].required_evidence.append("Additional candidate")
    with pytest.raises(ValueError, match="VERSION_IMMUTABLE"):
        approve(registry, changed, p)
    changed.version = "research.v2"
    approve(registry, changed, p)
    with pytest.raises(ValueError, match="AMBIGUOUS"):
        registry.resolve(p, "data_science_ai", None)


def test_catalog_mutations_and_unapproved_extensions_are_rejected(tmp_path):
    p, registry = profile(), AcademicContextRegistry(tmp_path)
    context = prepare_context(p)
    approve(registry, context, p)
    changed = p.model_copy(deep=True)
    changed.criteria[0].weight = 42
    with pytest.raises(ValueError, match="SCOPE_MISMATCH"):
        registry.resolve(changed, "data_science_ai", None)
    context.interpretations[0].criterion_description = "Injected new criterion"
    with pytest.raises(ValueError, match="CANNOT_CHANGE"):
        approve(registry, context, p)
    payload = AcademicContextRegistry(tmp_path / "empty").resolve(p, "data_science_ai", None)
    payload["context"]["interpretations"][0]["required_evidence"].append("Unapproved requirement")
    with pytest.raises(ValueError, match="UNAPPROVED"):
        review_context(payload, p)


def test_no_criteria_added_no_forged_source_no_private_context(tmp_path):
    p, registry = profile(), AcademicContextRegistry(tmp_path)
    context = prepare_context(p)
    context.interpretations[0].criterion_id = "new"
    with pytest.raises(ValueError, match="EXACT_CATALOG"):
        approve(registry, context, p)
    context = prepare_context(p)
    context.expectations = [
        Expectation(
            criterion_id="literature",
            aspect="LITERATURE",
            description="Candidate",
            source="Not the criterion source",
            kind="CONFIRMED_CRITERION",
        )
    ]
    with pytest.raises(ValueError, match="CRITERION_SOURCE"):
        approve(registry, context, p)
    private = p.model_copy(update={"data_classification": "RESTRICTED"})
    with pytest.raises(LLMError, match="PRIVATE"):
        approve(registry, prepare_context(private), private)
    official = p.model_copy(
        update={"status": "APPROVED", "approved_by": "synthetic", "approved_at": "2026-12-10"}
    )
    with pytest.raises(ValueError, match="APPROVED_UNDERSTANDING"):
        registry.resolve(official, "data_science_ai", None)


def test_tampered_receipts_context_and_forged_pending_payload_fail_closed(tmp_path):
    p, registry = profile(), AcademicContextRegistry(tmp_path)
    receipt = approve(registry, prepare_context(p), p)
    path = tmp_path / f"context-{receipt.content_sha256}.json"
    value = json.loads(path.read_text("utf-8"))
    value["academic_level"] = "Injected"
    path.write_text(json.dumps(value), "utf-8")
    with pytest.raises(ValueError, match="INTEGRITY"):
        registry.resolve(p, "data_science_ai", None)
    payload = AcademicContextRegistry(tmp_path / "empty").resolve(p, "data_science_ai", None)
    payload["status"] = "unknown"
    with pytest.raises(ValueError, match="UNKNOWN"):
        review_context(payload, p)


def test_anchors_are_nonofficial_calibration_only_and_opt_in(tmp_path):
    p, registry = profile(), AcademicContextRegistry(tmp_path)
    context = prepare_context(p)
    context.anchors = [
        EvaluationAnchor(
            id="anchor",
            criterion_id="literature",
            label="NOT_ASSESSABLE",
            description="Synthetisches Beispiel, keine Originalbelege vorhanden.",
            example_id="synthetic-calibration",
            example_sha256=content_digest("calibration"),
            source_document_sha256="1" * 64,
            example_text="calibration",
            example_rationale="Synthetische Begründung, keine fachliche Freigabe.",
        )
    ]
    approve(registry, context, p)
    result = registry.resolve(p, "data_science_ai", None)
    assert not criterion_context(result, p, "literature")["anchors"]
    assert criterion_context(result, p, "literature", include_anchors=True)["anchors"]
    assert not criterion_context(result, p, "literature")["catalog_is_official"]


def test_interpretation_cannot_hide_anchor_text_or_cross_criterion_examples(tmp_path):
    p, registry = profile(), AcademicContextRegistry(tmp_path)
    context = prepare_context(p)
    context.interpretations[0].evaluation_anchors = ["Hidden few-shot text"]
    with pytest.raises(ValueError, match="SAME_CRITERION"):
        approve(registry, context, p)
    assert not list(tmp_path.iterdir())


def test_oversized_approved_context_is_rejected_before_writing(tmp_path):
    p, registry = profile(), AcademicContextRegistry(tmp_path)
    context = prepare_context(p)
    for row in context.interpretations:
        row.expected_observations = ["x" * 600] * 12
        row.required_evidence = ["x" * 600] * 12
        row.interpretation_boundaries = ["x" * 600] * 12
        row.non_applicable_conditions = ["x" * 600] * 12
        row.common_misinterpretations = ["x" * 600] * 12
        row.applicable_methods = ["x" * 600] * 12
    context.anchors = [
        EvaluationAnchor(
            id=f"anchor-{i}",
            criterion_id=p.criteria[0].id,
            label="NOT_ASSESSABLE",
            description="x" * 600,
            example_id=f"synthetic-{i}",
            source_document_sha256="1" * 64,
            example_text="x" * 1800,
            example_sha256=content_digest("x" * 1800),
            example_rationale="x" * 600,
        )
        for i in range(30)
    ]
    assert len(context.model_dump_json(indent=2).encode("utf-8")) > 200_000
    with pytest.raises(ValueError, match="STORAGE_LIMIT"):
        approve(registry, context, p)
    assert not list(tmp_path.iterdir())


def test_registry_rejects_misnamed_approval_and_oversized_file(tmp_path):
    p, registry = profile(), AcademicContextRegistry(tmp_path)
    receipt = approve(registry, prepare_context(p), p)
    path = tmp_path / f"approval-{receipt.content_sha256}.json"
    path.rename(tmp_path / f"approval-{'0' * 64}.json")
    with pytest.raises(ValueError, match="APPROVAL_MISMATCH"):
        registry.resolve(p, "data_science_ai", None)
    large = tmp_path / "large.json"
    large.write_text("x" * 200001, "utf-8")
    with pytest.raises(ValueError, match="INVALID_ACADEMIC"):
        registry._read(large)
