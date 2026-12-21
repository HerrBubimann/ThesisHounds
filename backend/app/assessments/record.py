"""Scoped in-memory assessment data; no workflow or transport dependencies."""

from dataclasses import dataclass, field
from datetime import datetime

from app.assessments.data import (
    AcademicDecisionEntry,
    ActiveReviewSession,
    CriterionDecisionEntry,
    ReviewBundle,
    ReviewerNoteEntry,
    ReviewSession,
)
from app.assessments.diagnostics import ReviewFailure
from app.assessments.evidence_graph import EvidenceGraph
from app.assessments.profile_registry import AssessmentProfile
from app.assessments.schemas import AssessmentFinding, HumanReviewSubmission
from app.assessments.state import AIReviewState, HumanReviewPhase, TerminalState
from app.llm.gateway import CallBudget
from app.schemas.domain import now
from app.security.classification import Classification
from app.security.document_security import SecurityReport
from app.services.document_store import Document


@dataclass
class Assessment:
    id: str
    profile: AssessmentProfile
    document: Document
    budget: CallBudget
    created_at: datetime = field(default_factory=now)
    human: HumanReviewSubmission | None = None
    ai: list[AssessmentFinding] = field(default_factory=list)
    ai_state: AIReviewState = AIReviewState.PENDING
    failure: ReviewFailure | None = None
    ai_released: bool = False
    decisions: list[CriterionDecisionEntry] = field(default_factory=list)
    discussion: list[dict] = field(default_factory=list)
    audit: list[dict] = field(default_factory=list)
    terminal: TerminalState | None = None
    busy: bool = False
    classification: Classification = Classification.PUBLIC
    program: str = "data_science_ai"
    cohort: str | None = None
    institutional_rules: dict = field(default_factory=dict)
    academic_decisions: list[AcademicDecisionEntry] = field(default_factory=list)
    finding_feedback: list[dict] = field(default_factory=list)
    provenance_snapshot: dict = field(default_factory=dict)
    research_manifest: list[dict] = field(default_factory=list)
    architecture: str = "E"
    document_security: SecurityReport | None = None
    security_decisions: list[dict] = field(default_factory=list)
    semantic_security_checked: bool = False
    language_checks: list[dict] = field(default_factory=list)
    review_bundle: ReviewBundle | None = None
    combined_result: dict = field(default_factory=dict)
    reviewer_notes: list[ReviewerNoteEntry] = field(default_factory=list)
    method_confirmations: list[dict] = field(default_factory=list)
    review_sessions: list[ReviewSession] = field(default_factory=list)
    active_review_session: ActiveReviewSession | None = None
    mode: str = "AI_ASSISTED"
    confirmed_binding: str = ""
    human_snapshot: str = ""
    human_phase: HumanReviewPhase = HumanReviewPhase.PENDING
    ai_snapshot: str = ""
    human_import: dict = field(default_factory=dict)
    decision_ledger: list[dict] = field(default_factory=list)
    evidence_graph: EvidenceGraph | None = None
    scientific_review: dict = field(default_factory=dict)
    scientific_snapshot_hash: str = ""
    quality_filter: dict = field(default_factory=dict)
    # Layer-2 run (S2Run dump); independent AI branch, served only after release.
    s2_results: dict = field(default_factory=dict)
    prose_draft: dict = field(default_factory=dict)
    prose_draft_revisions: list[dict] = field(default_factory=list)
    review_job_id: str = ""
    academic_context: dict = field(default_factory=dict)
    # Layer-1 results, computed once in the independent AI review and served only after
    # release. s1_status: NOT_RUN | COMPLETED | FAILED | DISABLED.
    s1_results: dict = field(default_factory=dict)
    s1_status: str = "NOT_RUN"
    supervisor_preset: str = "neutral"
    # Reviewer-supplied aid material (task statement, consent text, plagiarism report). Human
    # material only: never part of the binding, the AI branch or the standard rule.
    human_aid_inputs: dict = field(default_factory=dict)
    original_pdf: bytes = field(default=b"", repr=False)
    # Per-case reference catalog draft (RAM only). Never part of binding, snapshots or AI.
    catalog_draft: dict = field(default_factory=dict, repr=False)
