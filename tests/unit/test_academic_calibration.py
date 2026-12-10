"""Hand-computed and synthetic research tests, never human study results."""

import pytest
from app.assessments.provenance import content_digest
from app.evaluation.academic_calibration import (
    CalibrationPartition,
    ComplementarityFinding,
    InterraterStudy,
    cohen_kappa,
    complementarity_report,
    interrater_report,
    nominal_alpha,
    validate_calibration,
)
from pydantic import ValidationError


def test_kappa_known_values_weighting_and_degenerate_marginals():
    pairs = [("a", "a"), ("a", "b"), ("b", "b"), ("b", "b")]
    assert cohen_kappa(pairs, ["a", "b"]) == pytest.approx(0.5)
    assert cohen_kappa([("a", "b"), ("b", "a")], ["a", "b"]) == -1
    assert cohen_kappa([("a", "a")] * 5, ["a", "b"]) is None
    assert cohen_kappa([], ["a", "b"]) is None
    pairs = [("a", "a"), ("b", "c"), ("c", "c")]
    # Linear Do=1/6, De=1/2; quadratic Do=1/12, De=5/12.
    assert cohen_kappa(pairs, ["a", "b", "c"], weights="linear") == pytest.approx(2 / 3)
    assert cohen_kappa(pairs, ["a", "b", "c"], weights="quadratic") == pytest.approx(0.8)
    with pytest.raises(ValueError):
        cohen_kappa(pairs, ["a", "b"], weights="unsupported")
    with pytest.raises(ValueError):
        cohen_kappa(pairs, ["a", "b"])


def test_nominal_alpha_uses_coincidences_with_missing_and_multiple_raters():
    # 8 usable ratings; observed disagreement 1/4; expected disagreement 30/56.
    assert nominal_alpha([["a", "a"], ["a", "b"], ["b", "b"], ["b", "b"]]) == pytest.approx(
        1 - 0.25 / (30 / 56)
    )
    assert nominal_alpha([["a", "a", None], ["b", "b", "b"]]) == 1
    assert nominal_alpha([[None, "a"], ["a"]]) is None
    assert nominal_alpha([["a", "a"], ["a", "a"]]) is None


def study(scale="NOMINAL"):
    return InterraterStudy(
        protocol_id="synthetic-test-only",
        dataset_kind="SYNTHETIC",
        profile_sha256="1" * 64,
        levels=["a", "b"],
        scale=scale,
        ratings=[
            {
                "document_sha256": content_digest(index),
                "criterion_id": "method",
                "rater_id": rater,
                "value": value,
                "rationale": "Synthetische Begründung",
                "independent_before_ai": True,
            }
            for index in range(10)
            for rater, value in (
                ("r1", "a" if index < 5 else "b"),
                ("r2", "a" if index < 4 else "b"),
                ("r3", None if index == 0 else "a" if index < 5 else "b"),
            )
        ],
        unresolved_disagreements=["synthetic unresolved item"],
    )


def test_interrater_reports_per_criterion_n_missing_uncertainty_and_preserves_disagreement():
    s = study()
    result = interrater_report(s, bootstrap_samples=100)
    criterion = result["criteria"][0]
    assert criterion["documents"] == 10 and criterion["ratings"] == 30
    assert criterion["missing_ratings"] == 1 and len(criterion["pairs"]) == 3
    assert criterion["pairs"][0]["bootstrap_ci95"] is not None
    assert result["unresolved_disagreements"] == s.unresolved_disagreements
    assert result["expert_validity_established"] is False
    assert interrater_report(study("ORDINAL"))["criteria"][0]["icc"] is None
    assert interrater_report(study("ORDINAL"))["criteria"][0]["krippendorff_alpha_nominal"] is None
    with pytest.raises(ValueError, match="BOUNDED"):
        interrater_report(s, bootstrap_samples=1)
    changed = s.model_copy(deep=True)
    changed.ratings.append(changed.ratings[0])
    with pytest.raises(ValueError, match="DUPLICATE"):
        interrater_report(changed)
    changed = s.model_copy(deep=True)
    changed.ratings[0].value = "NOT_APPLICABLE"
    with pytest.raises(ValueError, match="UNKNOWN_RATING"):
        interrater_report(changed)


def test_calibration_freeze_rejects_leakage_and_changed_anchors():
    anchors = [{"source_document_sha256": "1" * 64}]
    partition = CalibrationPartition(
        protocol_id="synthetic",
        calibration_document_sha256=["1" * 64],
        evaluation_document_sha256=["2" * 64],
        anchor_sha256=content_digest(anchors),
        frozen_before_evaluation=True,
    )
    validate_calibration(partition, {"context": {"anchors": anchors}}, ["2" * 64])
    with pytest.raises(ValueError, match="LEAKAGE"):
        CalibrationPartition.model_validate(
            partition.model_dump() | {"evaluation_document_sha256": ["1" * 64]}
        )
    with pytest.raises(ValueError, match="INVALID_OR_DUPLICATE"):
        CalibrationPartition.model_validate(
            partition.model_dump() | {"evaluation_document_sha256": ["invalid"]}
        )
    with pytest.raises(ValueError, match="ANCHORS_CHANGED"):
        validate_calibration(partition, {"context": {"anchors": []}}, ["2" * 64])
    with pytest.raises(ValueError, match="OUTSIDE"):
        validate_calibration(partition, {"context": {"anchors": anchors}}, ["3" * 64])
    other = [{"source_document_sha256": "3" * 64}]
    changed = partition.model_copy(update={"anchor_sha256": content_digest(other)})
    with pytest.raises(ValueError, match="ANCHOR_NOT_FROM"):
        validate_calibration(changed, {"context": {"anchors": other}}, ["2" * 64])


def finding(**updates):
    return {
        "document_sha256": "1" * 64,
        "criterion_id": "method",
        "finding_id": "f1",
        "origin": "AI_ONLY",
        "correct": True,
        "relevant": True,
        "novel": True,
        "independent_adjudicator_ids": ["synthetic-independent"],
        "source_rater_ids": ["synthetic-source"],
        "rationale": "Synthetisches Testurteil",
        "original_references": ["Synthetischer Originalbeleg, S. 2"],
        **updates,
    }


def test_complementarity_does_not_infer_truth_novelty_or_agreement():
    rows = [
        finding(),
        finding(finding_id="f2", origin="HUMAN_ONLY", novel=False),
        finding(finding_id="f3", origin="BOTH", novel=False),
        finding(finding_id="f4", correct=False, relevant=False, novel=False),
        finding(finding_id="f5", correct=None, relevant=None, novel=None),
    ]
    result = complementarity_report(rows, protocol_id="synthetic", dataset_kind="SYNTHETIC")
    assert result["additional_correct_relevant_novel"] == 1
    assert result["new_unjustified_criticism"] == 1 and result["human_only"] == 1
    assert result["pending_adjudications"] == 1 and result["already_known"] == 1
    assert not result["expert_validity_established"]
    for changed in [
        finding(is_paraphrase=True),
        finding(origin="BOTH"),
        finding(independent_adjudicator_ids=["synthetic-source"]),
        finding(original_references=[]),
    ]:
        with pytest.raises(ValidationError):
            ComplementarityFinding.model_validate(changed)
    with pytest.raises(ValueError, match="DUPLICATE"):
        complementarity_report([rows[0], rows[0]], protocol_id="p", dataset_kind="SYNTHETIC")
    with pytest.raises(ValueError, match="PROTOCOL"):
        complementarity_report([], protocol_id="", dataset_kind="SYNTHETIC")
