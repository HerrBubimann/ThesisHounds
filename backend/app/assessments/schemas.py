from typing import Literal
from uuid import uuid4

from app.assessments.error_taxonomy import ScientificErrorClass
from app.schemas.domain import CompactSchemaModel, StrictModel
from pydantic import ConfigDict, Field, model_validator

Judgment = Literal["POSITIVE", "MIXED", "NEGATIVE", "NOT_ASSESSABLE"]
DecisionResolution = Literal[
    "KEEP_HUMAN", "ADOPT_AI", "MERGE", "CORRECT_AI", "REJECT_AI", "FURTHER_REVIEW", "LEAVE_OPEN"
]


class AssessmentRequest(StrictModel):
    profile_confirmed: Literal[True]
    mode: Literal["AI_ASSISTED", "MANUAL_ONLY"] = "AI_ASSISTED"
    work_type: Literal["PA1", "PA2", "BA"]
    profile_id: str = Field(min_length=1, max_length=40)
    document_id: str = Field(
        default="synthetic-demo", pattern=r"^(synthetic-demo|pilot-[0-9a-f]{64})$"
    )
    program: Literal["data_science_ai", "wirtschaftsinformatik"] = "data_science_ai"
    cohort: str | None = Field(default=None, pattern=r"^(DS|WI)[0-9]{2}$")
    # Supervisor preset for layer 1; bound into the case snapshot at creation.
    supervisor_preset: Literal["neutral", "palleduhn_2026", "individuell"] = "neutral"


class HumanInput(StrictModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AcademicDecision(HumanInput):
    finding_id: str = Field(min_length=1, max_length=100)
    decision: Literal["ACCEPTED", "REJECTED"]
    rationale: str = Field(min_length=1, max_length=1000)


class CriterionReview(HumanInput):
    criterion_id: str = Field(min_length=1, max_length=40)
    judgment: Judgment
    observations: str = Field(min_length=1, max_length=1000)
    strengths: str = Field(default="", max_length=600)
    weaknesses: str = Field(default="", max_length=600)
    rationale: str = Field(min_length=1, max_length=1000)
    open_questions: str = Field(default="", max_length=600)
    references: str = Field(default="", max_length=600)
    assessability: Literal["APPLICABLE", "NOT_APPLICABLE", "INSUFFICIENT_INFORMATION"] = (
        "APPLICABLE"
    )

    @model_validator(mode="after")
    def unassessable_is_not_an_adverse_judgment(self):
        if self.assessability != "APPLICABLE" and self.judgment != "NOT_ASSESSABLE":
            raise ValueError("NON_APPLICABLE_CRITERIA_REQUIRE_NOT_ASSESSABLE")
        return self


class HumanQuestionAnswer(HumanInput):
    """Human answer to one of the 13 MENSCH catalog questions (independent initial review).

    Stays in the human snapshot. It is never shown to or used by the independent AI branch;
    only after release may 4.4-M1 enter the human-adjusted standard rule as consent.
    """

    question_id: str = Field(min_length=1, max_length=20)
    answer: Literal["ja", "nein", "unklar", "nicht_anwendbar"]
    note: str = Field(default="", max_length=600)


Tendency = Literal["--", "-", "o", "+", "++"]


class CatalogCriterionReview(HumanInput):
    """Optional human view of one of the 18 DHBW catalog criteria (G5, independent review)."""

    criterion_id: str = Field(min_length=1, max_length=10)
    tendency: Tendency | None = None
    not_relevant: bool = False
    note: str = Field(default="", max_length=600)

    @model_validator(mode="after")
    def not_relevant_has_no_tendency(self):
        if self.not_relevant and self.tendency is not None:
            raise ValueError("NOT_RELEVANT_CRITERION_HAS_NO_TENDENCY")
        return self


# Sections of the DHBW review form (= blocks 1-4 of the scientific catalog). A regression
# test keeps this aligned with Prüffragen/thesishounds_kriterienkatalog.yaml.
FeedbackSection = Literal["1", "2", "3", "4"]


class SectionFeedback(HumanInput):
    section_id: FeedbackSection
    remarks: str = Field(min_length=1, max_length=4000)


class ReviewerFeedback(HumanInput):
    """Free-text reviewer feedback. Human review content only; never enters the AI branch."""

    general: str = Field(default="", max_length=4000)
    sections: list[SectionFeedback] = Field(default_factory=list, max_length=4)

    @model_validator(mode="after")
    def one_remark_per_section(self):
        ids = [s.section_id for s in self.sections]
        if len(ids) != len(set(ids)):
            raise ValueError("DUPLICATE_FEEDBACK_SECTION")
        return self


class HumanReviewSubmission(StrictModel):
    criteria: list[CriterionReview] = Field(min_length=1, max_length=6)
    feedback: ReviewerFeedback | None = None
    release: Literal[True]
    import_id: str | None = Field(default=None, max_length=100)
    import_confirmed: Literal[True] | None = None
    # Layer 1 (catalog 4/18/126): optional, validated against the catalog in integrity.
    question_answers: list[HumanQuestionAnswer] = Field(default_factory=list, max_length=13)
    catalog_criteria: list[CatalogCriterionReview] = Field(default_factory=list, max_length=18)


class PlagiarismReportItem(HumanInput):
    passage: str = Field(min_length=1, max_length=800)
    source: str = Field(default="", max_length=300)
    similarity: float | None = Field(default=None, ge=0, le=100)


class HumanAidInputs(HumanInput):
    """Reviewer-supplied material for the MENSCH questions (Aufgabe 2 aids).

    Stored in the case only; never part of the binding, the AI prompts or the standard rule.
    The derived hints are shown after release and never answer a MENSCH question.
    """

    task_statement: str = Field(default="", max_length=8000)
    supervisor_consent_text: str = Field(default="", max_length=4000)
    plagiarism_report: list[PlagiarismReportItem] = Field(default_factory=list, max_length=200)
    synthetic_or_authorized_public_test_data: Literal[True]


class HumanReviewImport(StrictModel):
    format: Literal["json", "pdf", "docx", "yaml"]
    content_base64: str = Field(min_length=1, max_length=900_000)
    synthetic_or_authorized_public_test_data: Literal[True]


class AIObservation(CompactSchemaModel):
    judgment: Judgment
    abstention: (
        Literal[
            "INSUFFICIENT_EVIDENCE",
            "OUTSIDE_MODEL_COMPETENCE",
            "NOT_ASSESSABLE",
            "MANUAL_REVIEW_REQUIRED",
        ]
        | None
    ) = None
    kind: Literal[
        "STRENGTH",
        "WEAKNESS",
        "FORMAL_ISSUE",
        "SOURCE_ISSUE",
        "OPEN_QUESTION",
        "UNVERIFIABLE",
        "SECURITY_INCIDENT",
        "METHOD_CONCERN",
        "IMPROVEMENT_SUGGESTION",
    ]
    description: str = Field(min_length=1, max_length=600)
    rationale: str = Field(min_length=1, max_length=600)
    strengths: str = Field(default="", max_length=400)
    weaknesses: str = Field(default="", max_length=400)
    page: int | None = Field(default=None, ge=1)
    quote: str = Field(default="", max_length=800)
    uncertainty: Literal["LOW", "HIGH", "UNKNOWN"] = "UNKNOWN"
    claim_type: Literal["TEXT", "ABSENCE"] = "TEXT"
    required_context: list[int] = Field(default_factory=list, max_length=100)
    supporting_passages: list["EvidencePassage"] = Field(default_factory=list, max_length=4)
    relationships: list["ScientificRelationship"] = Field(default_factory=list, max_length=4)
    scientific_claims: list["ScientificClaim"] = Field(default_factory=list, max_length=6)

    @model_validator(mode="after")
    def abstention_is_not_criticism(self):
        if self.abstention and self.judgment != "NOT_ASSESSABLE":
            raise ValueError("Abstention requires NOT_ASSESSABLE")
        return self


class EvidencePassage(StrictModel):
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=800)


class ScientificClaim(StrictModel):
    category: Literal[
        "FACTUAL_ASSERTION",
        "HYPOTHESIS",
        "OWN_RESULT",
        "CONCLUSION",
        "METHODOLOGICAL_ASSUMPTION",
        "GENERALIZATION",
        "LITERATURE_BASED",
    ]
    statement: str = Field(min_length=1, max_length=600)
    passage: EvidencePassage
    support: list[EvidencePassage] = Field(default_factory=list, max_length=4)
    counterevidence: list[EvidencePassage] = Field(default_factory=list, max_length=4)
    citation_ids: list[str] = Field(default_factory=list, max_length=6)
    concern: Literal[
        "NONE",
        "MISSING_EVIDENCE",
        "POSSIBLE_FACTUAL_ERROR",
        "MISSING_CONTEXT",
        "OVERGENERALIZATION",
    ] = "NONE"
    rationale: str = Field(min_length=1, max_length=600)


class ScientificRelationship(StrictModel):
    source: Literal[
        "PROBLEM",
        "PROCEDURE",
        "QUESTION",
        "HYPOTHESIS",
        "SOURCE",
        "DATASET",
        "EXPERIMENT",
        "OBJECTIVE",
        "THEORY",
        "PRIOR_WORK",
        "METHOD",
        "DATA",
        "ANALYSIS",
        "RESULTS",
        "DISCUSSION",
        "LIMITATIONS",
        "CONCLUSION",
    ]
    target: Literal[
        "PROBLEM",
        "PROCEDURE",
        "QUESTION",
        "HYPOTHESIS",
        "SOURCE",
        "DATASET",
        "EXPERIMENT",
        "OBJECTIVE",
        "THEORY",
        "PRIOR_WORK",
        "METHOD",
        "DATA",
        "ANALYSIS",
        "RESULTS",
        "DISCUSSION",
        "LIMITATIONS",
        "CONCLUSION",
    ]
    relation: Literal[
        "ALIGNED",
        "POSSIBLE_CONTRADICTION",
        "UNANSWERED",
        "UNSUPPORTED_CONCLUSION",
        "NOT_ASSESSABLE",
    ]
    rationale: str = Field(min_length=1, max_length=400)
    passages: list[EvidencePassage] = Field(default_factory=list, max_length=4)


class AdversarialChallenge(StrictModel):
    verdict: Literal["SUPPORTED", "UNSUPPORTED", "UNCERTAIN"]
    rationale: str = Field(min_length=1, max_length=600)
    counterargument: str = Field(default="", max_length=600)
    missing_context: bool = False
    proposed_correction: str = Field(default="", max_length=600)
    counter_page: int | None = Field(default=None, ge=1)
    counter_quote: str = Field(default="", max_length=800)


class AssessmentFinding(AIObservation):
    data_classification: Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"] = "RESTRICTED"
    finding_id: str = Field(default_factory=lambda: str(uuid4()))
    assessment_id: str
    criterion_id: str
    category: str
    model_id: str
    manufacturer: str
    agent_id: str
    reviewer_model: str | None = None
    evidence_status: Literal[
        "QUOTE_MATCHED", "UNVERIFIED", "REJECTED", "CONTEXT_REQUIRED", "ABSENCE_UNPROVEN"
    ] = "UNVERIFIED"
    sources: list[dict] = Field(default_factory=list)
    human_approval: Literal["PENDING"] = "PENDING"
    chapter: str | None = None
    block_id: str | None = None
    source_start: int | None = None
    source_end: int | None = None
    evidence_detail: str = ""
    model_digest: str = ""
    mocked: bool = True
    routing: dict = Field(default_factory=dict)
    verification_status: Literal[
        "NOT_REQUESTED", "MODEL_SUPPORTED", "UNRESOLVED", "CHALLENGED", "UNAVAILABLE"
    ] = "NOT_REQUESTED"
    verification_rounds: list[dict] = Field(default_factory=list, max_length=2)
    conflict: bool = False
    origin: Literal["MANDATORY", "ADAPTIVE"] = "MANDATORY"
    supplemental: list["AssessmentFinding"] = Field(default_factory=list, max_length=6)
    evidence_quality: Literal[
        "DIRECT_EVIDENCE",
        "MULTIPLE_EVIDENCE",
        "INFERRED",
        "CONTRADICTORY",
        "INSUFFICIENT",
        "NOT_ASSESSABLE",
    ] = "NOT_ASSESSABLE"
    supporting_evidence: list[dict] = Field(default_factory=list)
    contradicting_evidence: list[dict] = Field(default_factory=list)
    relationship_checks: list[dict] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    unverifiable_aspects: list[str] = Field(default_factory=list)
    context_trace: dict = Field(default_factory=dict)
    escalation: dict = Field(default_factory=dict)
    performance: dict = Field(default_factory=dict)
    provenance: dict = Field(default_factory=dict)
    claim_checks: list[dict] = Field(default_factory=list)
    debate_summary: dict = Field(default_factory=dict)
    # Scientific quality gate (technical validation, not a truth guarantee).
    document_hash: str = ""
    security_status: str = "NOT_EVALUATED"
    quality_gate: dict = Field(default_factory=dict)
    independent_verification: dict = Field(default_factory=dict)
    nli: dict = Field(default_factory=dict)
    counter_evidence: dict = Field(default_factory=dict)
    error_candidates: list[str] = Field(default_factory=list)


class FindingFeedback(HumanInput):
    finding_id: str = Field(min_length=1, max_length=100)
    action: Literal[
        "ACCEPT",
        "REJECT",
        "CORRECT",
        "SUPPLEMENT",
        "NOT_RELEVANT",
        "INSUFFICIENT_EVIDENCE",
        "MANUAL_REVIEW_REQUIRED",
    ]
    reason: (
        Literal[
            "WRONG_STATEMENT",
            "MISSING_CONTEXT",
            "WRONG_CRITERION",
            "SOURCE_ERROR",
            "UNJUSTIFIED_CRITICISM",
            "INSUFFICIENT_EVIDENCE",
            "DUPLICATE",
            "FACTUAL_ERROR",
        ]
        | None
    ) = None
    rationale: str = Field(min_length=1, max_length=1000)
    correction: str = Field(default="", max_length=1600)
    # Optional structured scientific error class assigned by the human reviewer.
    error_class: ScientificErrorClass | None = None


class DiscussionRequest(HumanInput):
    criterion_id: str = Field(min_length=1, max_length=40)
    question: str = Field(min_length=1, max_length=1000)


class DiscussionOutput(StrictModel):
    answer: str = Field(min_length=1, max_length=1800)


class CriterionDecisionContent(HumanInput):
    criterion_id: str = Field(min_length=1, max_length=40)
    include_ai_finding: bool  # Deliberately no preselected agreement.
    conclusion: str = Field(min_length=1, max_length=1000)
    rationale: str = Field(min_length=1, max_length=1000)
    include_finding_ids: list[str] = Field(default_factory=list, max_length=7)
    resolution: DecisionResolution | None = None


class CriterionDecision(CriterionDecisionContent):
    expected_revision: int = Field(default=0, ge=0, strict=True)


class ExplicitRelease(StrictModel):
    confirmed: Literal[True]


class DocumentSecurityDecision(HumanInput):
    finding_ids: list[str] = Field(max_length=200)
    allow_public_processing: bool
    rationale: str = Field(min_length=1, max_length=1000)
    confirmed: Literal[True]


class ReviewerNoteContent(HumanInput):
    note_id: str | None = Field(default=None, max_length=100)
    criterion_id: str = Field(min_length=1, max_length=40)
    finding_id: str | None = Field(default=None, max_length=100)
    question_id: str | None = Field(default=None, max_length=100)
    text: str = Field(min_length=1, max_length=2000)
    include_in_draft: bool = False


class ReviewerNote(ReviewerNoteContent):
    expected_revision: int = Field(default=0, ge=0, strict=True)


class MethodConfirmation(StrictModel):
    criterion_id: str = Field(min_length=1, max_length=40)
    family: Literal[
        "MACHINE_LEARNING",
        "DEEP_LEARNING",
        "STATISTICS",
        "QUALITATIVE",
        "EXPERT_INTERVIEWS",
        "LITERATURE_REVIEW",
        "SOFTWARE_ENGINEERING",
        "DATA_ENGINEERING",
        "ECONOMIC_ANALYSIS",
        "QUANTITATIVE_SURVEY",
        "CONTENT_ANALYSIS",
        "SYSTEMATIC_REVIEW",
        "DESIGN_SCIENCE",
        "CASE_STUDY",
        "EXPERIMENT",
        "UTILITY_ANALYSIS",
        "SOFTWARE_PROTOTYPE",
        "MIXED_METHODS",
    ]
    evidence: list[EvidencePassage] = Field(min_length=1, max_length=3)
    confirmed_applied: Literal[True]


class ReviewerTimeAction(StrictModel):
    action: Literal["START", "STOP"]
