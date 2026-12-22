"""Explicit contracts for released reviews, reviewer actions and private history."""

from datetime import datetime
from typing import Any, Literal

from app.agents.s2.runner import S2Run
from app.assessments.contracts import UnifiedFinding, VerificationEvent
from app.assessments.diagnostics import ReviewFailure
from app.assessments.evidence_graph import EvidenceGraph
from app.assessments.finding_interfaces import RejectedAuditEntry, S2GateChange
from app.assessments.schemas import (
    AcademicDecision,
    AssessmentFinding,
    CriterionDecisionContent,
    CriterionReview,
    DocumentSecurityDecision,
    FindingFeedback,
    HumanReviewSubmission,
    MethodConfirmation,
    ReviewerNoteContent,
)
from app.assessments.state import AIReviewState
from app.schemas.domain import StrictModel
from app.security.classification import Classification
from app.security.document_security import SecurityFinding, SecurityState
from pydantic import Field, model_validator


class AcademicDecisionResponse(AcademicDecision):
    revision: int
    at: str


class CriterionDecisionResponse(CriterionDecisionContent):
    revision: int
    at: str


class FeedbackResponse(FindingFeedback):
    outcome: str
    error_category: str | None
    revision: int
    at: str
    analysis_id: str
    classification: Classification
    automatic_training: Literal[False]
    origin: Literal["HUMAN_CONFIRMED"]


class HumanFeedbackState(StrictModel):
    action: str
    correction: str | None
    supplements: list[str]
    classification: Classification


class FindingResponse(AssessmentFinding):
    human_approval: Literal["PENDING", "ACCEPTED", "REJECTED"] = "PENDING"
    information_origins: dict[str, str]
    feedback_history: list[FeedbackResponse]
    human_feedback_state: HumanFeedbackState
    supplemental: list["FindingResponse"] = Field(default_factory=list, max_length=6)


class DiscussionResponse(StrictModel):
    criterion_id: str
    question: str
    answer: str
    at: str
    processing: Literal["HUMAN_ONLY"] | None = None
    classification: Classification | None = None


class AuditResponse(StrictModel):
    sequence: int
    action: str
    at: str
    failure: ReviewFailure | None = None


class LedgerEntryResponse(StrictModel):
    sequence: int
    origin: str
    actor: str
    identity_verified: Literal[False]
    at: str
    binding: str
    previous_sha256: str | None
    content: dict
    integrity_sha256: str


class HumanReviewSnapshotResponse(StrictModel):
    schema_version: Literal["independent-review.v1"]
    review_id: str
    assessment_id: str
    origin: Literal["HUMAN_INITIAL_REVIEW"]
    revision: int
    document_id: str
    document_sha256: str
    document_version: str
    catalog_version: str
    catalog_sha256: str
    actor: str | None
    identity_verified: Literal[False]
    submitted_at: str
    content: HumanReviewSubmission
    storage: str
    integrity_sha256: str


class EmptyResponse(StrictModel):
    pass


class MappedReviewResponse(StrictModel):
    criterion_id: str
    # Unvalidated source values stay visible for human correction, including YAML dates/sets.
    extracted: dict[Any, Any] | None = None
    original_text: str | None = None
    form_values: CriterionReview | None = None
    requires_manual_completion: bool | None = None


class AmbiguousHeaderResponse(StrictModel):
    text: str
    candidates: list[str]


class DuplicateMappingResponse(StrictModel):
    criterion_id: str
    reason: Literal["DUPLICATE_MAPPING"]


class HumanImportResponse(StrictModel):
    source_sha256: str
    original_text: str
    mapped: list[MappedReviewResponse]
    unrecognized: list[Any]
    ambiguous: list[AmbiguousHeaderResponse | DuplicateMappingResponse]
    missing_required: list[str]
    warnings: list[str]
    status: Literal["PREVIEW_REQUIRES_HUMAN_CONFIRMATION"]
    model_used: Literal[False]
    classification: Classification
    import_id: str
    binding: str


class HumanReviewResponse(StrictModel):
    snapshot: HumanReviewSnapshotResponse
    imported: HumanImportResponse | EmptyResponse = Field(alias="import")


class DecisionHistoryResponse(StrictModel):
    initial_review: HumanReviewSnapshotResponse
    ai_review_id: str | None
    decisions: list[LedgerEntryResponse]
    storage: str


class DiscardImportResponse(StrictModel):
    status: Literal["DISCARDED"]


class ReviewerNoteResponse(ReviewerNoteContent):
    id: str
    revision: int
    at: str
    classification: Classification
    origin: Literal["HUMAN_CONFIRMED"]
    question_snapshot: dict | None


class MethodConfirmationResponse(MethodConfirmation):
    revision: int
    at: str
    classification: Classification


class ReviewTimeResponse(StrictModel):
    completed_sessions: int
    elapsed_seconds: float
    active: bool
    scope: Literal["EXPLICIT_POST_RELEASE_SESSIONS_NOT_ATTENTION_OR_TIME_SAVED"]
    human_time_saved_seconds: None


class ReviewSessionResponse(StrictModel):
    started_at: str
    ended_at: str
    elapsed_seconds: float
    closed_by: Literal["FINALIZATION"] | None = None


class ReviewerWorkspaceResponse(StrictModel):
    classification: Classification
    analysis_id: str
    document_id: str
    finding_groups: dict
    balanced_review: dict
    reproducibility: dict
    numerical: dict
    questions: list[dict]
    notes: list[ReviewerNoteResponse]
    method_confirmations: list[MethodConfirmationResponse]
    progress: dict[str, dict[str, bool | int]]
    review_time: ReviewTimeResponse
    automatic_grade_effect: Literal[False]


class CriterionComparisonResponse(StrictModel):
    criterion_id: str
    status: str
    agreement_basis: Literal["COARSE_CATEGORY_ONLY_NOT_SEMANTIC_OR_QUALITY_PROOF"]
    semantic_agreement: Literal["NOT_ESTABLISHED"]
    ai_state: str
    human: CriterionReview | None
    ai: FindingResponse | None
    supporting_evidence: list[dict]
    counterevidence: list[dict]
    guideline_source: str
    open_questions: list[str]


class ContextIssueResponse(StrictModel):
    finding_id: str
    reason: Literal[
        "NO_RETRIEVAL_HITS",
        "CONTEXT_BYTE_LIMIT",
        "MODEL_CONTEXT_LIMIT",
        "EXTRACTION_INCOMPLETE",
        "NO_CONTEXT",
    ]
    evidence_availability: Literal["NOT_VERIFIABLE", "UNCLEAR", "LOCATED_NOT_VALIDATED"]


class CriterionWorkResponse(StrictModel):
    criterion_id: str
    decision_saved: bool
    finding_ids: list[str]
    not_executed_finding_ids: list[str]
    unverified_finding_ids: list[str]
    conflicting_finding_ids: list[str]
    context_issues: list[ContextIssueResponse]


class ReviewWorklistResponse(StrictModel):
    criteria: list[CriterionWorkResponse]
    open_decisions: int
    extraction_incomplete: bool
    unverifiable_source_count: int
    scope: Literal["RELEASED_REVIEW_TASKS_NOT_SCIENTIFIC_COMPLETENESS"]


class ComparisonResponse(StrictModel):
    criteria: list[CriterionComparisonResponse]
    security_signals: list[str]
    routine_checks: dict
    source_checks: dict
    decisions: list[CriterionDecisionResponse]
    discussion: list[DiscussionResponse]
    audit: list[AuditResponse]
    classification: Classification
    coverage: dict
    review_worklist: ReviewWorklistResponse
    finding_feedback: list[FeedbackResponse]
    language_checks: list[dict]
    combined_result: dict
    retrieval_comparison: dict
    citation_style: dict
    scientific_consistency: dict
    feedback_evaluation: dict
    reviewer_workspace: ReviewerWorkspaceResponse
    scientific_evidence: "ScientificEvidenceResponse | None" = None


class AcademicChecksResponse(StrictModel):
    classification: Classification
    formal: dict
    citations: dict
    rules_status: str
    quality_review: Literal["HUMAN_REVIEW_REQUIRED"]
    external_requests: Literal[0]
    decisions: list[AcademicDecisionResponse]


class EvidenceResponse(StrictModel):
    finding: FindingResponse
    matched: bool
    page: int | None
    chapter: str | None
    block_id: str | None
    original_text: str | None
    quote: str | None
    source_start: int | None
    source_end: int | None
    extraction_warnings: list[str]
    classification: Classification
    document_id: str
    document_version: str
    source_sha256: str | None


class SecurityFindingResponse(SecurityFinding):
    human_review_status: Literal["PENDING", "HUMAN_REVIEWED"] = "PENDING"


class SecurityDecisionResponse(DocumentSecurityDecision):
    actor: str
    at: str
    classification: Classification
    confirmed_incident: Literal[False]


class DocumentSecurityResponse(StrictModel):
    version: str
    state: SecurityState
    findings: list[SecurityFindingResponse]
    capabilities: list[str]
    coverage: dict = {}
    decisions: list[SecurityDecisionResponse]
    automatic_grade_change: Literal[False]


class FindingProvenanceResponse(StrictModel):
    finding_id: str
    criterion_id: str
    provenance: dict
    context: dict
    performance: dict
    verification_status: str
    verification_rounds: list[dict]
    escalation: dict


class ProvenanceResponse(StrictModel):
    schema_version: Literal["assessment-provenance.v1"]
    created_at: str
    analysis_id: str
    document_id: str
    document_version_sha256: str
    source_pdf_sha256: str | None
    extraction_version: str | None
    parser_version: str | None
    imported_at: datetime | None
    security_inspection_sha256: str
    extraction_warnings: list[str]
    catalog_id: str
    catalog_version: str
    catalog_status: str
    catalog_sha256: str
    dhbw_guideline_snapshot: dict
    academic_context: dict
    supervisor_preset: Literal["neutral", "palleduhn_2026", "individuell"] = "neutral"
    application_version: str
    git_commit_sha: str | None
    git_evidence: str
    working_tree_state: Literal["UNKNOWN"]
    workflow_version: str
    architecture: str
    agent_configuration: dict
    execution_limits: dict
    exact_reproducibility: Literal["NOT_GUARANTEED"]
    automatic_training: Literal[False]
    retention: str
    bibliographic_snapshot: dict
    semantic_injection_check: dict | None = None
    s1_results_sha256: str | None = None
    classification: Classification
    current_document_matches_snapshot: bool
    ai_state: AIReviewState
    analysis_complete: bool
    adaptive_planning: dict | None
    s2_run_summary: dict | None = None
    quality_filter_summary: dict | None = None
    findings: list[FindingProvenanceResponse]
    research_sources: list[dict]
    combined_result: dict
    human_decisions: list[CriterionDecisionResponse]
    initial_human_review: HumanReviewSnapshotResponse
    independent_ai_review_id: str
    human_decision_ledger: list[LedgerEntryResponse]
    finding_feedback: list[FeedbackResponse]
    feedback_evaluation: dict
    academic_decisions: list[AcademicDecisionResponse]
    reviewer_notes: list[ReviewerNoteResponse]
    method_confirmations: list[MethodConfirmationResponse]
    review_sessions: list[ReviewSessionResponse]
    document_security_decisions: list[SecurityDecisionResponse]
    model_calls: int
    observed_tokens: int
    reserved_tokens: int
    unknown_token_calls: int
    dynamic_agent_count: int
    verification_round_count: int
    cross_assessment_aggregation: Literal["DISABLED_NO_ORGANIZATIONAL_APPROVAL"]


class ScientificReviewResponse(StrictModel):
    schema_version: Literal["scientific-review.v1"]
    case_id: str
    graph_id: str
    findings: list[UnifiedFinding]
    verification_events: list[VerificationEvent]
    invalid_finding_ids: list[str]
    groups: list[list[str]]
    synthesis: list[dict]
    semantic_truth_verified: Literal[False]
    automatic_grade_effect: Literal[False]


class HumanQuestion(StrictModel):
    question_id: str
    criterion_id: str
    criterion_name: str
    question: str
    not_applicable_if: str
    disposition: Literal["HUMAN_REQUIRED"]
    ai_answer_allowed: Literal[False]


class CatalogCriterion(StrictModel):
    criterion_id: str
    block_id: int
    name: str
    wording: str
    not_relevant_allowed: bool
    not_relevant_condition: str


class HumanQuestionsResponse(StrictModel):
    """The 13 human-only catalog questions and the 18 criteria. Static catalog text only."""

    work_type: str
    catalog_version: str
    questions: list[HumanQuestion]
    criteria: list[CatalogCriterion] = Field(default_factory=list)
    ai_answer_allowed: Literal[False]


class HumanAidInputSummary(StrictModel):
    """Metadata only; the stored human material is not echoed."""

    task_statement_present: bool
    supervisor_consent_present: bool
    plagiarism_items: int = Field(ge=0)
    classification: Classification


class HumanAidsResponse(StrictModel):
    """Deterministic hints for MENSCH questions, served after release. Never an answer."""

    version: str
    catalog_version: str
    aids: list[dict]
    disclaimer: str
    ai_answer_allowed: Literal[False]
    rule_input: Literal[False]
    model_calls: Literal[0]
    classification: Classification


class S1CounterEvidence(StrictModel):
    evidence_id: str
    page: int
    start: int
    end: int
    # Document text at the located span (location only; whether it answers the question is
    # not checked).
    quote: str


class S1GateChange(StrictModel):
    """Read-only gate-2 trail of one routed S1 answer (PI-01 transparency, no rule effect)."""

    question_id: str
    process: Literal["S1_GATE_2A", "S1_GATE_2B"]
    pre_gate_answer: str
    pre_gate_rationale: str = ""
    pre_gate_absence_reason: str = ""
    pre_gate_answer_source: Literal["RECORDED", "ROUTE_INVARIANT"]
    verdict: Literal[
        "SUPPORTED",
        "PARTIAL",
        "MISINTERPRETED",
        "NLI_CONTRADICTION",
        "COUNTER_LOCATED",
        "NO_COUNTER_IN_SENT_TEXT",
        "NOT_RUN",
        "NOT_RECORDED",
    ]
    gate_status: Literal["PASSED", "REJECTED", "PENDING"]
    post_gate_answer: str | None = None
    rule_gate_passed: bool
    reason_codes: list[
        Literal[
            "S1_G2A_PARTIAL",
            "S1_G2A_MISINTERPRETED",
            "S1_G2A_NLI_CONTRADICTION",
            "S1_G2B_COUNTER_QUOTE_LOCATED",
            "S1_G2A_REJECTED_VERDICT_NOT_RECORDED",
            "S1_GATE_2_NOT_RUN",
            "QUALITY_FILTER_GATE_NOT_PASSED",
            "ANSWER_CHANGED_WITHOUT_GATE_CODE",
        ]
    ] = Field(default_factory=list)
    counter_evidence: S1CounterEvidence | None = None
    gate_model_id: str | None = None
    gate_version: str = ""
    decided_at: str | None = None

    @model_validator(mode="after")
    def changes_carry_a_reason(self):
        # Invariant: a changed answer or a not-passed gate is never left without a fixed code.
        changed = self.post_gate_answer not in {None, self.pre_gate_answer}
        if (changed or not self.rule_gate_passed) and not self.reason_codes:
            raise ValueError("gate change without reason code")
        return self


class S1ResultsResponse(StrictModel):
    """Layer-1 results computed once in the independent AI review and served after release."""

    work_type: str
    catalog_version: str
    supervisor_preset: Literal["neutral", "palleduhn_2026", "individuell"]
    model_id: str
    question_coverage: list[dict]
    findings: list[UnifiedFinding]
    sub_checks: list[UnifiedFinding] = Field(default_factory=list)
    # Question id -> "2a" (strength candidate) or "2b" (NOT_FULFILLED core question).
    gate_routes: dict[str, Literal["2a", "2b"]] = Field(default_factory=dict)
    # Gate-2 model (another manufacturer) or None (gate 2 pending); one entry per routed answer.
    gate_model_id: str | None = None
    gate_report: list[dict] = Field(default_factory=list)
    gate_model_calls: int = Field(default=0, ge=0)
    notes: list[str] = Field(default_factory=list)
    model_calls: int = Field(default=0, ge=0)
    model_call_attempts: int = Field(default=0, ge=0)
    budget: dict
    measurements: dict[str, float]
    # Phase 2.3 verified research_core spans with explicit MODEL_INTERPRETATION provenance.
    research_core: dict = Field(default_factory=dict)
    # Standard rule after gate 2: counts and K.o./block candidates; tendencies hidden, no points.
    standard_rule: dict | None = None
    standard_rule_status: Literal["COMPUTED", "GATE_2_PENDING"]
    # QUALITY_FILTER_POST_GATE: the rule was recomputed on the shared Gate 1/2 statuses (A4-35).
    standard_rule_source: Literal["S1_EXECUTOR", "QUALITY_FILTER_POST_GATE"] = "S1_EXECUTOR"
    # Gate status per answer after the shared quality filter (P2 GateAnswer wire shape).
    quality_filter_gate_report: list[dict] = Field(default_factory=list)
    catalog_status: Literal["DRAFT_APPROVAL_REQUIRED"]
    automatic_grade_effect: Literal[False]
    classification: Classification
    # Relative deviation of the text-part extent from the work-type bounds (rule 4.4 input).
    scope_deviation: float | None = None
    s1_results_sha256: str | None = None
    # Recomputed after release with human G5 / 4.4-M1 inputs; None without such inputs.
    human_adjusted_rule: dict | None = None
    # Read-time gate-2 trail (original -> gate -> final, reason codes, counter passage).
    gate_changes: list[S1GateChange] = Field(default_factory=list)


class ScientificEvidenceResponse(StrictModel):
    graph: EvidenceGraph
    review: ScientificReviewResponse
    question_coverage: list[dict]
    job_coverage: dict
    catalog_status: Literal["DRAFT_APPROVAL_REQUIRED"]
    classification: Classification


class S2ResultsResponse(S2Run):
    """Layer-2 run (4 tracks) behind released(); raw findings plus their ledger eligibility."""

    gate_changes: list[S2GateChange] = Field(default_factory=list)
    gate1_rejections: list[RejectedAuditEntry] = Field(default_factory=list)
    adoptable_finding_ids: list[str] = Field(default_factory=list)
    assigned_to: dict[str, str] = Field(default_factory=dict)
    # Display-only suggestion (not preselected, not normative); the reviewer decides.
    suggested_criterion: dict[str, str] = Field(default_factory=dict)
    classification: Classification


class MethodCheckSummary(StrictModel):
    id: str
    dimension: Literal["EXISTENCE", "QUALITY", "CONSISTENCY"]
    severity: Literal["HIGH", "MEDIUM", "LOW", "INFO"]


class MethodCatalogEntry(StrictModel):
    """Single canonical method entry (interface S4, A3-20)."""

    id: str
    display_name: str
    domain: Literal["DS_TECH", "WI_EMPIRIE", "CROSS"]
    version: str
    approval_status: Literal["DRAFT", "APPROVED"]
    applicable_work_types: list[Literal["PA1", "PA2", "BA"]]
    criterion_ids: list[str]
    checks: list[MethodCheckSummary]
    pitfalls: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)


class MethodCatalogResponse(StrictModel):
    """Read-only S4 method list shared by Backend, Gate 1 severities, and P5 Cockpit (A3-20)."""

    schema_version: Literal["method-catalog.v1"] = "method-catalog.v1"
    registry_version: str
    methods: list[MethodCatalogEntry]
    all_draft_unapproved: bool = True
