"""Internal record shapes. These dictionaries are never public response contracts."""

from typing import Any, Literal, NotRequired, TypedDict

from app.assessments.schemas import AssessmentFinding, DecisionResolution


class CriterionDecisionEntry(TypedDict):
    criterion_id: str
    include_ai_finding: bool
    conclusion: str
    rationale: str
    include_finding_ids: list[str]
    include_s2_finding_ids: NotRequired[list[str]]
    resolution: DecisionResolution | None
    revision: int
    at: str


class AcademicDecisionEntry(TypedDict):
    finding_id: str
    decision: Literal["ACCEPTED", "REJECTED"]
    rationale: str
    revision: int
    at: str


class ReviewerNoteEntry(TypedDict):
    note_id: str | None
    criterion_id: str
    finding_id: str | None
    question_id: str | None
    text: str
    include_in_draft: bool
    id: str
    revision: int
    at: str
    classification: Literal["RESTRICTED"]
    origin: Literal["HUMAN_CONFIRMED"]
    question_snapshot: dict[str, Any] | None


class ActiveReviewSession(TypedDict):
    at: str
    monotonic: float
    owner: str


class ReviewSession(TypedDict):
    started_at: str
    ended_at: str
    elapsed_seconds: float
    closed_by: NotRequired[Literal["FINALIZATION"]]


class ReviewTimeSummary(TypedDict):
    completed_sessions: int
    elapsed_seconds: float
    active: bool
    scope: Literal["EXPLICIT_POST_RELEASE_SESSIONS_NOT_ATTENTION_OR_TIME_SAVED"]
    human_time_saved_seconds: None


class CheckExecution(TypedDict):
    status: Literal["COMPLETED", "FAILED_REQUIRES_HUMAN"]
    required: bool
    seconds: float
    result_status: str | list[str]


class ReviewResults(TypedDict):
    scientific_review: list[AssessmentFinding]
    academic: dict[str, Any]
    language: list[dict[str, Any]] | dict[str, Any]
    retrieval: dict[str, Any]
    citation_style: dict[str, Any]
    numerical: dict[str, Any]


class ReviewBundle(TypedDict):
    results: ReviewResults
    execution: dict[str, CheckExecution]
    document_sha256: str
    profile_sha256: str
    analysis_id: str
    document_id: str
    automatic_grade_effect: Literal[False]
