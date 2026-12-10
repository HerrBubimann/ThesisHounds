"""Document-independent rubric preparation; only explicitly approved extensions are active.

No student document, human first review, network client or model is accepted here.
The operator registry stores PUBLIC configuration, never assessment contents.
"""

import json
from pathlib import Path
from typing import Annotated, Literal

from app.assessments.profile_registry import AssessmentProfile
from app.assessments.provenance import content_digest
from app.llm.errors import LLMError
from app.schemas.domain import StrictModel, now
from app.security.access_control import principal
from pydantic import ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(min_length=1, max_length=600)]


class CriterionUnderstanding(StrictModel):
    criterion_id: str
    criterion_version: str
    official_source: str
    criterion_description: str
    expected_observations: list[Text] = Field(max_length=12)
    required_evidence: list[Text] = Field(max_length=12)
    applicable_methods: list[Text] = Field(default_factory=list, max_length=12)
    academic_level: str
    interpretation_boundaries: list[Text] = Field(max_length=12)
    non_applicable_conditions: list[Text] = Field(default_factory=list, max_length=12)
    common_misinterpretations: list[Text] = Field(default_factory=list, max_length=12)
    evaluation_anchors: list[Text] = Field(default_factory=list, max_length=12)
    human_approval_status: Literal["PENDING", "APPROVED"] = "PENDING"


class Expectation(StrictModel):
    criterion_id: str
    aspect: Literal[
        "INDEPENDENCE",
        "METHOD_DEPTH",
        "LITERATURE",
        "TRACEABILITY",
        "ARGUMENTATION",
        "EVALUATION",
        "FORMALITIES",
    ]
    description: str = Field(min_length=1, max_length=600)
    source: str = Field(min_length=1, max_length=300)
    kind: Literal["CONFIRMED_CRITERION", "METHODOLOGICAL_RECOMMENDATION"]


class EvaluationAnchor(StrictModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")
    criterion_id: str
    label: Literal[
        "CONVINCING",
        "PARTLY_CONVINCING",
        "SUBSTANTIAL_WEAKNESSES",
        "NOT_ASSESSABLE",
        "NOT_APPLICABLE",
    ]
    description: str = Field(min_length=1, max_length=600)
    example_id: str = Field(min_length=1, max_length=100)
    example_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_document_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    example_text: str = Field(min_length=1, max_length=1800)
    example_rationale: str = Field(min_length=1, max_length=600)
    # These are qualitative research labels, never an official grade conversion.
    dataset_split: Literal["CALIBRATION"] = "CALIBRATION"

    @model_validator(mode="after")
    def example_integrity(self):
        if content_digest(self.example_text) != self.example_sha256:
            raise ValueError("CALIBRATION_EXAMPLE_CHANGED")
        return self


class AcademicContext(StrictModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    schema_version: Literal["academic-context.v1"] = "academic-context.v1"
    version: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,39}$")
    profile_id: str
    profile_version: str
    profile_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    work_type: Literal["PA1", "PA2", "BA"]
    program: Literal["data_science_ai", "wirtschaftsinformatik"]
    cohort: str | None = Field(default=None, pattern=r"^(DS|WI)[0-9]{2}$")
    academic_level: str = Field(default="UNSPECIFIED_REQUIRES_HUMAN", max_length=200)
    data_classification: Literal["PUBLIC"] = "PUBLIC"
    interpretations: list[CriterionUnderstanding] = Field(min_length=1, max_length=6)
    expectations: list[Expectation] = Field(default_factory=list, max_length=42)
    anchors: list[EvaluationAnchor] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def unique(self):
        ids = [row.criterion_id for row in self.interpretations]
        if len(set(ids)) != len(ids):
            raise ValueError("DUPLICATE_CRITERION_INTERPRETATION")
        if len({a.id for a in self.anchors}) != len(self.anchors):
            raise ValueError("DUPLICATE_ANCHOR")
        if any(row.criterion_id not in ids for row in [*self.expectations, *self.anchors]):
            raise ValueError("CONTEXT_CANNOT_CREATE_CRITERIA")
        for row in self.interpretations:
            allowed = {a.id for a in self.anchors if a.criterion_id == row.criterion_id}
            if (
                len(set(row.evaluation_anchors)) != len(row.evaluation_anchors)
                or not set(row.evaluation_anchors) <= allowed
            ):
                raise ValueError("INTERPRETATION_ANCHORS_MUST_REFERENCE_SAME_CRITERION")
        return self


def prepare_context(profile, program="data_science_ai", cohort=None):
    """Lossless restatement only; no inferred academic differences or added requirements."""
    profile = AssessmentProfile.model_validate(profile.model_dump(mode="json"))
    return AcademicContext(
        version="catalog-restatement.v1",
        profile_id=profile.id,
        profile_version=profile.version,
        profile_sha256=content_digest(profile.model_dump()),
        work_type=profile.work_type,
        program=program,
        cohort=cohort,
        interpretations=[
            CriterionUnderstanding(
                criterion_id=c.id,
                criterion_version=profile.version,
                official_source=c.source,
                criterion_description=c.description,
                expected_observations=[c.description],
                required_evidence=[c.expected_evidence],
                academic_level="UNSPECIFIED_REQUIRES_HUMAN",
                interpretation_boundaries=[c.instructions],
            )
            for c in profile.criteria
        ],
    )


def validate_context(context, profile, program, cohort):
    """Revalidate model_copy mutations too; bind all criteria, weights and instructions."""
    context = AcademicContext.model_validate(context.model_dump(mode="json"))
    expected = prepare_context(profile, program, cohort)
    fields = ("profile_id", "profile_version", "profile_sha256", "work_type", "program", "cohort")
    if any(getattr(context, f) != getattr(expected, f) for f in fields):
        raise ValueError("ACADEMIC_CONTEXT_SCOPE_MISMATCH")
    criteria = {c.id: c for c in profile.criteria}
    if {r.criterion_id for r in context.interpretations} != set(criteria):
        raise ValueError("CONTEXT_MUST_COVER_EXACT_CATALOG")
    for row in context.interpretations:
        criterion = criteria[row.criterion_id]
        if (row.criterion_description, row.official_source, row.criterion_version) != (
            criterion.description,
            criterion.source,
            profile.version,
        ) or row.academic_level != context.academic_level:
            raise ValueError("CONTEXT_CANNOT_CHANGE_CRITERION_OR_LEVEL")
    for row in context.expectations:
        if row.kind == "CONFIRMED_CRITERION" and row.source != criteria[row.criterion_id].source:
            raise ValueError("BINDING_EXPECTATION_REQUIRES_CRITERION_SOURCE")
    return context


class ContextApproval(StrictModel):
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    approved_by: str = Field(min_length=1, max_length=100)
    approved_at: str = Field(min_length=1, max_length=60)
    authority: Literal["approve_rubric"] = "approve_rubric"


class AcademicContextRegistry:
    """Append-only PUBLIC operator configuration; private/SSO admission remains external."""

    def __init__(self, directory: Path):
        self.directory = directory

    def _read(self, path):
        if path.is_symlink() or path.stat().st_size > 200_000:
            raise ValueError("INVALID_ACADEMIC_CONTEXT_FILE")
        return json.loads(path.read_text(encoding="utf-8"))

    def _approved(self):
        if self.directory.is_symlink():
            raise ValueError("INVALID_ACADEMIC_CONTEXT_DIRECTORY")
        rows = []
        for path in sorted(self.directory.glob("approval-*.json")):
            approval = ContextApproval.model_validate(self._read(path))
            if path.name != f"approval-{approval.content_sha256}.json":
                raise ValueError("ACADEMIC_CONTEXT_APPROVAL_MISMATCH")
            context = AcademicContext.model_validate(
                self._read(self.directory / f"context-{approval.content_sha256}.json")
            )
            if content_digest(context.model_dump()) != approval.content_sha256 or any(
                r.human_approval_status != "APPROVED" for r in context.interpretations
            ):
                raise ValueError("ACADEMIC_CONTEXT_INTEGRITY_FAILED")
            rows.append((context, approval))
        return rows

    def approve(self, context, profile):
        actor = principal()
        if "approve_rubric" not in actor.permissions:
            raise LLMError(403, "RUBRIC_APPROVAL_NOT_AUTHORIZED")
        if profile.data_classification != "PUBLIC":
            raise LLMError(403, "PRIVATE_ACADEMIC_CONTEXT_NOT_RELEASED")
        context = validate_context(context, profile, context.program, context.cohort)
        for row in context.interpretations:
            row.human_approval_status = "APPROVED"
        if len(context.model_dump_json(indent=2).encode("utf-8")) > 200_000:
            raise ValueError("ACADEMIC_CONTEXT_EXCEEDS_STORAGE_LIMIT")
        digest = content_digest(context.model_dump())
        for previous, approval in self._approved():
            if (previous.profile_id, previous.program, previous.cohort, previous.version) == (
                context.profile_id,
                context.program,
                context.cohort,
                context.version,
            ):
                if approval.content_sha256 == digest:
                    return approval
                raise ValueError("ACADEMIC_CONTEXT_VERSION_IMMUTABLE")
        approval = ContextApproval(
            content_sha256=digest, approved_by=actor.subject, approved_at=now().isoformat()
        )
        self.directory.mkdir(parents=True, exist_ok=True)
        # Exclusive writes prevent overwriting previous content. Approval is written last.
        for name, value in (
            (f"context-{digest}.json", context),
            (f"approval-{digest}.json", approval),
        ):
            path = self.directory / name
            if path.exists():
                if self._read(path) != value.model_dump():
                    raise ValueError("ACADEMIC_CONTEXT_VERSION_IMMUTABLE")
                continue
            with path.open("x", encoding="utf-8") as handle:
                handle.write(value.model_dump_json(indent=2))
        return approval

    def resolve(self, profile, program, cohort):
        matches = [
            (c, a)
            for c, a in self._approved()
            if (c.profile_id, c.profile_version, c.program, c.cohort)
            == (profile.id, profile.version, program, cohort)
        ]
        if len(matches) > 1:
            raise ValueError("AMBIGUOUS_ACADEMIC_CONTEXT_REQUIRES_RECONCILIATION")
        if matches:
            context, approval = matches[0]
            context = validate_context(context, profile, program, cohort)
            return {
                "status": "HUMAN_APPROVED",
                "context": context.model_dump(),
                "approval": approval.model_dump(),
            }
        if profile.status == "APPROVED":
            raise ValueError("APPROVED_CATALOG_REQUIRES_APPROVED_UNDERSTANDING")
        return {
            "status": "CATALOG_RESTATEMENT_ONLY",
            "context": prepare_context(profile, program, cohort).model_dump(),
            "approval": None,
        }


def review_context(payload, profile):
    """Validate the frozen workflow snapshot, never accept model-authored policy changes."""
    context = AcademicContext.model_validate(payload["context"])
    context = validate_context(context, profile, context.program, context.cohort)
    if payload["status"] == "CATALOG_RESTATEMENT_ONLY":
        if context != prepare_context(profile, context.program, context.cohort):
            raise ValueError("UNAPPROVED_INTERPRETATION_DENIED")
        if profile.status == "APPROVED" or payload.get("approval") is not None:
            raise ValueError("APPROVED_UNDERSTANDING_REQUIRED")
    elif payload["status"] == "HUMAN_APPROVED":
        approval = ContextApproval.model_validate(payload["approval"])
        if content_digest(context.model_dump()) != approval.content_sha256 or any(
            r.human_approval_status != "APPROVED" for r in context.interpretations
        ):
            raise ValueError("ACADEMIC_CONTEXT_INTEGRITY_FAILED")
    else:
        raise ValueError("UNKNOWN_ACADEMIC_CONTEXT_STATUS")
    return context


def project_criterion_context(context, profile, status, criterion_id, *, include_anchors=False):
    """Project a previously validated review-local context; never reload operator files."""
    row = next(r for r in context.interpretations if r.criterion_id == criterion_id)
    interpretation = row.model_dump()
    if not include_anchors:
        interpretation["evaluation_anchors"] = []
    return {
        "version": context.version,
        "status": status,
        "catalog_is_official": profile.status == "APPROVED",
        "interpretation": interpretation,
        "expectations": [
            r.model_dump() for r in context.expectations if r.criterion_id == criterion_id
        ],
        "anchors": [r.model_dump() for r in context.anchors if r.criterion_id == criterion_id]
        if include_anchors
        else [],
        "recommendations_are_binding": False,
        "automatic_grade_conversion": False,
    }


def criterion_context(payload, profile, criterion_id, *, include_anchors=False):
    return project_criterion_context(
        review_context(payload, profile),
        profile,
        payload["status"],
        criterion_id,
        include_anchors=include_anchors,
    )


def assessment_context_view(payload, profile):
    """Same frozen standards for the human assessor, without calibration examples or AI data."""
    context = review_context(payload, profile)
    return {
        "version": context.version,
        "status": payload["status"],
        "catalog_is_official": profile.status == "APPROVED",
        "academic_level": context.academic_level,
        "criteria": [
            {
                "criterion_id": c.id,
                "interpretation": project_criterion_context(
                    context, profile, payload["status"], c.id
                )["interpretation"],
                "expectations": [
                    r.model_dump() for r in context.expectations if r.criterion_id == c.id
                ],
            }
            for c in profile.criteria
        ],
    }


class HumanCriterionContext(StrictModel):
    criterion_id: str
    interpretation: CriterionUnderstanding
    expectations: list[Expectation]


class AssessmentContextResponse(StrictModel):
    version: str
    status: Literal["CATALOG_RESTATEMENT_ONLY", "HUMAN_APPROVED"]
    catalog_is_official: bool
    academic_level: str
    criteria: list[HumanCriterionContext]
