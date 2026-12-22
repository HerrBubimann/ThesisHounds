"""Public assessment contracts. Raw assessment records must never be serialized here."""

from datetime import datetime
from typing import Literal

from app.assessments.diagnostics import ReviewFailure
from app.assessments.profile_registry import AssessmentProfile
from app.assessments.state import (
    AIReviewPhase,
    AIReviewState,
    AssessmentState,
    HumanReviewPhase,
    ReviewPhase,
)
from app.schemas.domain import StrictModel
from app.security.classification import Classification


class AssessmentSummaryResponse(StrictModel):
    id: str
    state: AssessmentState
    created_at: str
    updated_at: str
    work_type: Literal["PA1", "PA2", "BA"]
    document_id: str
    program: Literal["data_science_ai", "wirtschaftsinformatik"]
    cohort: str | None
    classification: Classification
    human_completed: bool
    ai_state: AIReviewState
    ai_released: bool
    # Set when the case fails its integrity check; its other fields are then unverified.
    integrity_error: str | None = None


class ReleasePrerequisites(StrictModel):
    human_review_submitted: bool
    ai_review_completed: bool
    document_and_catalog_match: bool
    human_release: bool


class AssessmentSecurityResponse(StrictModel):
    mode: str
    inference: str
    endpoint: str
    authorized_demo_models: list[str]
    external_research: Literal["DISABLED"]
    local_research: Literal["PUBLIC_SNAPSHOTS_ONLY"]
    real_documents_allowed: Literal[False]


class AssessmentStatusResponse(AssessmentSummaryResponse):
    expires_at: datetime
    mode: Literal["AI_ASSISTED", "MANUAL_ONLY"]
    human_state: HumanReviewPhase
    ai_phase: AIReviewPhase
    review_phase: ReviewPhase
    storage: Literal["VOLATILE_RAM_NO_RESTART_RECOVERY_NOT_TAMPER_PROOF"]
    human_import_pending: bool
    release_prerequisites: ReleasePrerequisites
    profile: AssessmentProfile
    document_version: str | None
    source_sha256: str | None
    architecture: str
    criterion_execution: dict[str, str]
    ai_execution_complete: bool
    analysis_complete: bool
    criteria_completed: int
    criteria_total: int
    deployment_mode: str
    supervisor_preset: Literal["neutral", "palleduhn_2026", "individuell"] = "neutral"
    public_research: Literal[False]
    ai_scoring: Literal[False]
    document_classification: Classification
    sperrvermerk_detected: bool
    institutional_rules: dict
    security: AssessmentSecurityResponse
    failure: ReviewFailure | None = None


class AssessmentReportResponse(StrictModel):
    label: Literal["Gutachtenentwurf", "Menschlich freigegeben"]
    text: str
    combined_result: dict
    classification: Classification
