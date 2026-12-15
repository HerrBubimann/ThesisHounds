"""Offline research contracts. No automatic labels, training, scoring or external calls."""

import random
from collections import Counter
from itertools import combinations
from typing import Literal

from app.schemas.domain import StrictModel
from pydantic import Field, StrictBool, model_validator


class CalibrationPartition(StrictModel):
    protocol_id: str = Field(min_length=1, max_length=100)
    calibration_document_sha256: list[str] = Field(min_length=1, max_length=1000)
    evaluation_document_sha256: list[str] = Field(min_length=1, max_length=1000)
    anchor_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    frozen_before_evaluation: Literal[True]

    @model_validator(mode="after")
    def disjoint(self):
        import re

        for rows in (self.calibration_document_sha256, self.evaluation_document_sha256):
            if len(set(rows)) != len(rows) or any(
                not re.fullmatch(r"[0-9a-f]{64}", value) for value in rows
            ):
                raise ValueError("INVALID_OR_DUPLICATE_DOCUMENT_HASH")
        if set(self.calibration_document_sha256) & set(self.evaluation_document_sha256):
            raise ValueError("CALIBRATION_TEST_LEAKAGE")
        return self


def validate_calibration(partition, context, evaluation_hashes):
    from app.assessments.provenance import content_digest

    partition = CalibrationPartition.model_validate(partition.model_dump())
    anchors = context["context"]["anchors"]
    if not anchors or content_digest(anchors) != partition.anchor_sha256:
        raise ValueError("ANCHORS_CHANGED_AFTER_PROTOCOL_FREEZE")
    if not set(evaluation_hashes) <= set(partition.evaluation_document_sha256):
        raise ValueError("EVALUATION_OUTSIDE_FROZEN_PARTITION")
    if any(
        a["source_document_sha256"] not in partition.calibration_document_sha256 for a in anchors
    ):
        raise ValueError("ANCHOR_NOT_FROM_CALIBRATION_PARTITION")


class ReferenceRating(StrictModel):
    document_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    criterion_id: str = Field(min_length=1, max_length=40)
    rater_id: str = Field(min_length=1, max_length=100)
    value: str | None = Field(default=None, max_length=80)
    rationale: str = Field(min_length=1, max_length=1000)
    original_references: list[str] = Field(default_factory=list, max_length=12)
    independent_before_ai: Literal[True]


class InterraterStudy(StrictModel):
    protocol_id: str = Field(min_length=1, max_length=100)
    dataset_kind: Literal["SYNTHETIC", "APPROVED_RESEARCH_TEST_DATA"]
    profile_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    levels: list[str] = Field(min_length=2, max_length=20)
    scale: Literal["NOMINAL", "ORDINAL"]
    ratings: list[ReferenceRating] = Field(max_length=10000)
    # Adjudication never replaces independent source ratings.
    adjudication_notes: list[str] = Field(default_factory=list, max_length=1000)
    unresolved_disagreements: list[str] = Field(default_factory=list, max_length=1000)

    @model_validator(mode="after")
    def unambiguous(self):
        keys = [(r.document_sha256, r.criterion_id, r.rater_id) for r in self.ratings]
        if len(set(keys)) != len(keys) or len(set(self.levels)) != len(self.levels):
            raise ValueError("DUPLICATE_REFERENCE_OR_LEVEL")
        if any(r.value is not None and r.value not in self.levels for r in self.ratings):
            raise ValueError("UNKNOWN_RATING_LEVEL_NA_MUST_BE_NULL")
        return self


def cohen_kappa(pairs, levels, *, weights=None):
    """Disagreement form of Cohen's kappa; undefined marginals return None."""
    if weights not in {None, "linear", "quadratic"} or len(set(levels)) != len(levels):
        raise ValueError("INVALID_KAPPA_DESIGN")
    if len(levels) < 2 or any(a not in levels or b not in levels for a, b in pairs):
        raise ValueError("INVALID_KAPPA_LEVELS")
    n = len(pairs)
    if n < 2:
        return None
    indices = {value: i for i, value in enumerate(levels)}

    def distance(a, b):
        d = abs(indices[a] - indices[b]) / (len(levels) - 1)
        return d**2 if weights == "quadratic" else d if weights == "linear" else float(a != b)

    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    observed = sum(distance(a, b) for a, b in pairs) / n
    expected = sum(first[a] * second[b] * distance(a, b) for a in levels for b in levels) / n**2
    return 1 - observed / expected if expected else None


def nominal_alpha(units):
    """Krippendorff nominal alpha with missing ratings and varying raters per unit."""
    units = [[v for v in rows if v is not None] for rows in units]
    units = [rows for rows in units if len(rows) >= 2]
    counts = Counter(v for rows in units for v in rows)
    n = sum(counts.values())
    if n < 2:
        return None
    observed = (
        sum(
            sum(a != b for i, a in enumerate(rows) for j, b in enumerate(rows) if i != j)
            / (len(rows) - 1)
            for rows in units
        )
        / n
    )
    expected = sum(a * (n - a) for a in counts.values()) / (n * (n - 1))
    return 1 - observed / expected if expected else None


def interrater_report(study, *, bootstrap_samples=400, seed=1729):
    study = InterraterStudy.model_validate(study.model_dump())
    if not 20 <= bootstrap_samples <= 5000:
        raise ValueError("BOUNDED_BOOTSTRAP_REQUIRED")
    results = []
    for criterion in sorted({r.criterion_id for r in study.ratings}):
        rows = [r for r in study.ratings if r.criterion_id == criterion]
        matrix = {}
        for row in rows:
            matrix.setdefault(row.document_sha256, {})[row.rater_id] = row.value
        pair_reports = []
        for first, second in combinations(sorted({r.rater_id for r in rows}), 2):
            pairs = [
                (r[first], r[second])
                for r in matrix.values()
                if r.get(first) is not None and r.get(second) is not None
            ]
            weights = "quadratic" if study.scale == "ORDINAL" else None
            value = cohen_kappa(pairs, study.levels, weights=weights)
            rng, estimates = random.Random(seed), []
            if len(pairs) >= 2:
                for _ in range(bootstrap_samples):
                    sample = rng.choices(pairs, k=len(pairs))
                    estimate = cohen_kappa(sample, study.levels, weights=weights)
                    if estimate is not None:
                        estimates.append(estimate)
            estimates.sort()
            ci = (
                [estimates[int((len(estimates) - 1) * p)] for p in (0.025, 0.975)]
                if (len(pairs) >= 5 and len(estimates) >= bootstrap_samples * 0.8)
                else None
            )
            pair_reports.append(
                {
                    "raters": [first, second],
                    "paired_documents": len(pairs),
                    "cohen_kappa": value,
                    "weights": weights,
                    "bootstrap_ci95": ci,
                    "bootstrap_valid_replicates": len(estimates),
                    "uncertainty_status": "PERCENTILE_DOCUMENT_BOOTSTRAP"
                    if ci
                    else "INSUFFICIENT_SAMPLE_OR_DEGENERATE_MARGINALS",
                }
            )
        results.append(
            {
                "criterion_id": criterion,
                "documents": len(matrix),
                "ratings": len(rows),
                "missing_ratings": sum(r.value is None for r in rows),
                "pairs": pair_reports,
                "krippendorff_alpha_nominal": nominal_alpha(
                    [list(r.values()) for r in matrix.values()]
                )
                if study.scale == "NOMINAL"
                else None,
                "alpha_status": "NOMINAL_ONLY"
                if study.scale == "NOMINAL"
                else "ORDINAL_ALPHA_NOT_IMPLEMENTED_USE_WEIGHTED_KAPPA",
                "icc": None,
                "icc_status": "REQUIRES_INTERVAL_SCALE_AND_EXPLICIT_DESIGN",
            }
        )
    return {
        "protocol_id": study.protocol_id,
        "dataset_kind": study.dataset_kind,
        "profile_sha256": study.profile_sha256,
        "criteria": results,
        "adjudication_notes": study.adjudication_notes,
        "unresolved_disagreements": study.unresolved_disagreements,
        "expert_validity_established": False,
        "identity_evidence": "OPERATOR_DECLARED",
    }


class ComplementarityFinding(StrictModel):
    document_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    criterion_id: str = Field(min_length=1, max_length=40)
    finding_id: str = Field(min_length=1, max_length=100)
    origin: Literal["AI_ONLY", "HUMAN_ONLY", "BOTH"]
    correct: StrictBool | None = None
    relevant: StrictBool | None = None
    novel: StrictBool | None = None
    is_paraphrase: StrictBool = False
    independent_adjudicator_ids: list[str] = Field(min_length=1, max_length=10)
    source_rater_ids: list[str] = Field(default_factory=list, max_length=10)
    rationale: str = Field(min_length=1, max_length=1000)
    original_references: list[str] = Field(default_factory=list, max_length=12)
    counterevidence: list[str] = Field(default_factory=list, max_length=12)
    helpful_question: StrictBool | None = None
    final_report_improved: StrictBool | None = None

    @model_validator(mode="after")
    def independent(self):
        if set(self.independent_adjudicator_ids) & set(self.source_rater_ids):
            raise ValueError("COMPLEMENTARITY_REQUIRES_INDEPENDENT_ADJUDICATION")
        if (self.novel and self.is_paraphrase) or (self.novel and self.origin != "AI_ONLY"):
            raise ValueError("PARAPHRASE_OR_KNOWN_FINDING_CANNOT_BE_NEW_AI_INSIGHT")
        if self.correct and not self.original_references:
            raise ValueError("CORRECT_FINDING_REQUIRES_ORIGINAL_REFERENCES")
        return self


def complementarity_report(findings, *, protocol_id, dataset_kind):
    if not protocol_id.strip() or dataset_kind not in {"SYNTHETIC", "APPROVED_RESEARCH_TEST_DATA"}:
        raise ValueError("APPROVED_RESEARCH_PROTOCOL_REQUIRED")
    rows = [ComplementarityFinding.model_validate(r) for r in findings]
    keys = [(r.document_sha256, r.criterion_id, r.finding_id) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("DUPLICATE_COMPLEMENTARITY_FINDING")
    return {
        "protocol_id": protocol_id,
        "dataset_kind": dataset_kind,
        "documents": len({r.document_sha256 for r in rows}),
        "findings": len(rows),
        "additional_correct_relevant_novel": sum(
            r.origin == "AI_ONLY"
            and r.correct is True
            and r.relevant is True
            and r.novel is True
            and not r.is_paraphrase
            for r in rows
        ),
        "new_unjustified_criticism": sum(
            r.origin == "AI_ONLY" and r.correct is False for r in rows
        ),
        "human_only": sum(r.origin == "HUMAN_ONLY" for r in rows),
        "already_known": sum(r.origin == "BOTH" or r.is_paraphrase for r in rows),
        "pending_adjudications": sum(
            r.correct is None or r.relevant is None or r.novel is None for r in rows
        ),
        "dimensions": {
            key: Counter(str(getattr(r, key)) for r in rows)
            for key in ("correct", "relevant", "novel", "helpful_question", "final_report_improved")
        },
        "expert_validity_established": False,
    }
