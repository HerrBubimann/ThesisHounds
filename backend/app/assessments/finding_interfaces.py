"""Typed S3 (P2/P3 -> P4 -> P2) and S5 (P4 -> P5 Cockpit) interface contracts.

All models are strict, content-bounded, and never carry AI grades or unapproved scores.
"""

from __future__ import annotations

from typing import Annotated, Literal

from app.assessments.contracts import (
    Answer,
    EvidenceCertaintyV2,
    EvidenceRef,
    PanelSummary,
    QuoteSupportVerdict,
    ScientificRelevance,
    UnifiedFinding,
    VerificationEvent,
)
from app.schemas.domain import StrictModel
from app.security.classification import Classification
from app.validation.assessment_language import check_generated
from pydantic import Field, model_validator

# --------------------------------------------------------------------------- S3 Input Contracts

S1ModuleName = Literal[
    "s1.regel",
    "s1.ki",
    "s1.ki_regel",
    "s1.palleduhn_stil",
    "s1.preset",
]
S2ModuleName = Literal[
    "s2.claim_tracing",
    "s2.sachliche_analyse",
    "s2.roter_faden",
    "s2.methoden_advocatus",
    "s2.zahlen_konsistenz",
    "s2.staerken",
    "s2.literatur_pflicht",
    "s2.literatur_aktualitaet",
    "s2.literatur_gegenpositionen",
]
ClaimTracingStatus = Literal[
    "widersprochen",
    "neu_im_fazit",
    "ungedeckt",
    "ueberdehnt",
    "nur_uebernommen",
    "teilweise_gedeckt",
    "gedeckt",
    "nicht_pruefbar",
]


class CalculationClaim(StrictModel):
    """Structured arithmetic assertion verified deterministically with Decimal in Gate 1 (A4-08)."""

    operation: Literal["ratio_percent", "sum_percent", "sum", "difference", "mean"]
    operands: list[str] = Field(min_length=1, max_length=30)
    claimed_value: str = Field(min_length=1, max_length=40)
    expected_total: str | None = Field(default=None, max_length=40)
    tolerance: str = Field(default="0.5", max_length=20)
    require_operands_in_text: bool = True


MAX_SUPPORTING_QUOTES = 50
MAX_QUOTE_CHARS = 1200


class S3RawFinding(StrictModel):
    """Canonical finding input from Layer 1 (P2) or Layer 2 (P3) entering Gate 1 (S3)."""

    finding_id: str = Field(min_length=1, max_length=120)
    case_id: str = Field(min_length=1, max_length=120)
    layer: Literal["S1", "S2"]
    module: str = Field(min_length=1, max_length=100)
    criterion_ids: list[str] = Field(min_length=1, max_length=6)
    kind: Literal["STRENGTH", "CRITICISM", "QUESTION", "OBSERVATION"] = "CRITICISM"
    description: str = Field(min_length=1, max_length=1200)
    rationale: str = Field(min_length=1, max_length=1600)
    potential_impact: str = Field(
        default="Fachliche Einordnung und Gewichtung erfolgen durch die Gutachter:in.",
        max_length=600,
    )
    # Optional primary quote/page location (S1 absence/measurement findings may omit quote).
    page: int | None = Field(default=None, ge=1)
    printed_page: str | None = Field(default=None, max_length=32)
    quote: str = Field(default="", max_length=MAX_QUOTE_CHARS)
    counter_quotes: list[dict] = Field(default_factory=list, max_length=8)
    # Layer-1 rules may cite up to 50 locators (measurements list every checked page).
    supporting_quotes: list[dict] = Field(default_factory=list, max_length=MAX_SUPPORTING_QUOTES)
    claim_type: Literal["TEXT", "ABSENCE", "MEASUREMENT"] = "TEXT"
    # S1 metadata (from P2 catalog).
    question_id: str = Field(default="", max_length=40)
    is_core_question: bool | None = None
    is_excellence_question: bool | None = None
    is_ko_trigger: bool = False
    s1_answer: Answer | None = None
    s1_method: Literal["REGEL", "KI", "KI+REGEL"] | None = None
    # Gate-2 route decided by P2's executor (s1_executor.gate_route). "NONE" = executor did not
    # route the answer; None = no executor decision available (P4 fallback routing applies).
    s1_gate_route: Literal["2a", "2b", "NONE"] | None = None
    not_verifiable_reason: str = ""
    search_scope: list[str] = Field(default_factory=list, max_length=40)
    # Not narrower than the layer-1 model answer it carries (KiAnswer.reasoning: 800).
    absence_reason: str = Field(default="", max_length=1600)
    extraction_quality: Literal["SUFFICIENT", "INCOMPLETE", "UNREADABLE"] = "SUFFICIENT"
    preset_only: bool = False
    style_only: bool = False
    # S2 metadata (from P3 agents / method profiles).
    severity_source: Literal["METHOD_PROFILE", "MODULE_DEFAULT"] | None = None
    severity: Literal["HIGH", "MEDIUM", "LOW", "INFO"] | None = None
    claim_tracing_status: ClaimTracingStatus | None = None
    # Set by Python from verified locations, never by the model: does the finding concern the
    # central argument (research question, conclusion, basis of a central claim)? None = unknown.
    centrality: Literal["CENTRAL", "LOCAL"] | None = None
    block_id: int | None = Field(default=None, ge=1, le=4)
    # Optional deterministic checks in Gate 1.
    calculation: CalculationClaim | None = None
    citation_ids: list[str] = Field(default_factory=list, max_length=20)
    # Provenance of the generating module/model.
    model_id: str = Field(default="deterministic", max_length=80)
    manufacturer: str = Field(default="deterministic", max_length=80)
    model_digest: str = Field(default="DETERMINISTIC", max_length=120)
    prompt_version: str = Field(default="unknown", max_length=80)
    # Layer-1 versions carry the catalog digest ("0.3.1-entwurf@sha256:<64 hex>").
    catalog_version: str = Field(default="0.2.0-entwurf", max_length=160)
    rule_version: str = Field(default="", max_length=160)
    measurement: float | None = None
    colloquium_hint: str = Field(default="", max_length=400)
    extra_provenance: dict = Field(default_factory=dict)

    def unified_fields(self) -> dict:
        return dict(
            severity=self.severity,
            severity_source=self.severity_source,
            claim_tracing_status=self.claim_tracing_status,
            calculation=self.calculation.model_dump() if self.calculation else None,
            citation_ids=list(self.citation_ids),
        )

    @model_validator(mode="after")
    def separate_layers(self):
        if self.layer == "S2" and self.module.startswith("s2."):
            check_generated(
                [
                    self.description,
                    self.rationale,
                    self.potential_impact,
                    self.absence_reason,
                    self.colloquium_hint,
                    self.extra_provenance,
                ]
            )
        if (
            self.layer == "S2"
            and self.module.startswith("s2.")
            and (
                self.s1_answer
                or self.s1_method
                or self.question_id
                or self.is_core_question is not None
                or self.is_excellence_question is not None
                or self.is_ko_trigger
                or self.s1_gate_route
            )
        ):
            raise ValueError("S2_CANNOT_ANSWER_S1")
        return self


class ClaimTracingEntry(StrictModel):
    """Atomic claim from Layer 2 Claim-Tracing linked to 2.3-K1/K4/E3 in Gate 3 (CT-03, A4-21)."""

    claim_id: str = Field(min_length=1, max_length=80)
    statement: str = Field(min_length=1, max_length=800)
    claim_type: Literal[
        "Antwort",
        "Ergebnis",
        "Bewertung",
        "Kausal",
        "Empfehlung",
        "Verallgemeinerung",
        "Beitrag",
    ]
    expression_strength: Literal["stark", "mittel", "vorsichtig"] = "mittel"
    status: ClaimTracingStatus
    page: int = Field(ge=1)
    printed_page: str | None = None
    quote: str = Field(min_length=1, max_length=1200)
    evidence_chain: list[dict] = Field(default_factory=list, max_length=12)
    # Backward search: rounds run, search terms requested by the model, and the located end
    # points (table, figure, data statement, bibliography entry). Locations only, no support.
    trace_rounds: int = Field(default=0, ge=0, le=3)
    follow_up_searches: list[str] = Field(default_factory=list, max_length=8)
    origins: list[dict] = Field(default_factory=list, max_length=8)
    origin_status: Literal["", "LOCATED", "NOT_LOCATED"] = ""
    # Nouns of the claim that occur nowhere before the conclusion (complete word comparison).
    absent_terms: list[str] = Field(default_factory=list, max_length=8)
    # Repeated judgements of the same passages in another order (CT-04).
    stability: Literal["", "SINGLE_RUN", "STABLE", "UNSTABLE", "DETERMINISTIC"] = ""
    observed_statuses: list[ClaimTracingStatus] = Field(default_factory=list, max_length=3)
    limitations_checked: bool = False
    finding_id: str | None = None
    # V10: why a claim is "nicht_pruefbar". EXTRACTION_INCOMPLETE is extraction loss
    # (NOT_VERIFIABLE); the other reasons mean the search did not settle the claim (UNCLEAR).
    # CONCLUSION_TRUNCATED only occurs in runs before s2-layer.v2. Empty for every other status.
    status_reason: Literal[
        "",
        "EXTRACTION_INCOMPLETE",
        "CONCLUSION_TRUNCATED",
        "NO_TRACE_RETURNED",
        "TRACE_LEVEL_GAP",
        "SEARCH_WITHOUT_HIT",
        "SEARCH_UNCONFIRMED",
        "UNSTABLE_ACROSS_RUNS",
    ] = ""


# ------------------------------------------------------------------ S3 Return Contract (P4 -> P2)


class S1GateStatus(StrictModel):
    """Gate status returned per S1 answer to P2's standard_rule (A4-04, P2-compatible)."""

    question_id: str = Field(min_length=1)
    criterion_id: str = Field(min_length=1)
    # Finding the status belongs to, so Gate 2 updates the right occurrence when a question
    # appears more than once (V1). Empty for statuses built outside Gate 1.
    finding_id: str = ""
    original_answer: Answer
    effective_answer: Answer
    gate: Literal["1", "2a", "2b"] = "1"
    status: Literal["PASSED", "REJECTED", "PENDING", "UNCLEAR", "NOT_VERIFIABLE"] = "PENDING"
    gate_passed: bool = False
    quote_supports_claim: bool | None = None
    quote_support_verdict: QuoteSupportVerdict = "NOT_EVALUATED"
    counter_evidence_found: bool = False
    is_core_question: bool = False
    is_excellence_question: bool = False
    is_ko_trigger: bool = False
    preset_only: bool = False
    style_only: bool = False
    measurement: float | None = None
    reason: str = Field(min_length=1)
    rule_version: str = Field(min_length=1)

    def to_schicht1_gate_answer(self) -> dict:
        """Project onto schicht-1 ``s1_inputs.GateAnswer`` wire shape (A4-04)."""
        mapped_status: Literal["PASSED", "REJECTED", "PENDING"] = (
            "PASSED" if self.gate_passed else "PENDING" if self.status == "PENDING" else "REJECTED"
        )
        return {
            "question_id": self.question_id,
            "gate": self.gate if self.gate in {"2a", "2b"} else None,
            "status": mapped_status,
            "quote_supports_claim": self.quote_supports_claim,
        }


class S1GateReport(StrictModel):
    """Collection of S1 gate statuses consumed by P2's standard_rule (A4-04)."""

    schema_version: Literal["s1-gate-report.v1"] = "s1-gate-report.v1"
    answers: list[S1GateStatus] = Field(default_factory=list)

    def passed_ids(self) -> set[str]:
        return {a.question_id for a in self.answers if a.gate_passed}

    def to_schicht1_gate_report(self) -> dict:
        """Project onto schicht-1 ``s1_inputs.GateReport`` wire shape (A4-04)."""
        return {"answers": [a.to_schicht1_gate_answer() for a in self.answers]}


def merge_s1_statuses(statuses: list[S1GateStatus]) -> list[S1GateStatus]:
    """One conservative status per question (V1), in first-seen order.

    A question that occurs more than once only counts as gated when every occurrence passed
    with the same effective answer. Diverging answers (e.g. "nein" and "ja") become UNCLEAR,
    so a "nein" never disappears behind a later "ja".
    """
    groups: dict[str, list[S1GateStatus]] = {}
    for item in statuses:
        groups.setdefault(item.question_id, []).append(item)
    merged: list[S1GateStatus] = []
    for items in groups.values():
        if len(items) == 1:
            merged.append(items[0])
            continue
        answers = {item.effective_answer for item in items}
        agree = len(answers) == 1
        passed = agree and all(item.gate_passed for item in items)
        base = next((item for item in items if not item.gate_passed), items[0])
        merged.append(
            base.model_copy(
                update={
                    "finding_id": "",
                    "gate_passed": passed,
                    "effective_answer": base.effective_answer if agree else Answer.UNCLEAR,
                    "status": base.status if agree else "UNCLEAR",
                    "counter_evidence_found": any(i.counter_evidence_found for i in items),
                    "measurement": next(
                        (i.measurement for i in items if i.measurement is not None), None
                    ),
                    "reason": base.reason
                    if agree
                    else "Mehrere Befunde zu derselben Frage mit abweichender Antwort; "
                    "bleibt unklar.",
                }
            )
        )
    return merged


# ------------------------------------------------------------------ S5 Cockpit Contracts (P4 -> P5)


class RejectedAuditEntry(StrictModel):
    """Non-finding audit record for Gate-rejected items (A4-11).

    Deliberately omits description/rationale/relevance so rejected hallucinations never render
    as active findings in the Cockpit.
    """

    audit_entry_id: str = Field(min_length=1)
    entry_type: Literal["GATE_REJECTION"] = "GATE_REJECTION"
    source_finding_id: str = Field(min_length=1)
    layer: Literal["S1", "S2"]
    module: str = Field(min_length=1)
    criterion_ids: list[str] = Field(default_factory=list)
    question_id: str = ""
    rejected_at_gate: Literal["G1", "G2A", "G1_RECHECK"]
    reason_code: Literal[
        "HALLUCINATED_QUOTE",
        "QUOTE_TOO_SHORT",
        "WRONG_PAGE",
        "PAGE_MAPPING_CONFLICT",
        "CALCULATION_MISMATCH",
        "UNKNOWN_CITATION_ID",
        "INVALID_SEARCH_SCOPE",
        "MISINTERPRETED_QUOTE",
        "SCOPE_MISMATCH",
        "UNVERIFIED_SYNTHESIS_QUOTE",
    ]
    reason_detail: str = Field(min_length=1)
    claimed_page: int | None = None
    rule_version: str = Field(min_length=1)
    timestamp: str


class CrossFindingConflict(StrictModel):
    """Explicit S1/S2 or intra-layer conflict preserved without overwriting either side (A4-20)."""

    conflict_id: str = Field(min_length=1)
    block_id: int = Field(ge=1, le=4)
    criterion_id: str = Field(min_length=1)
    finding_a_id: str = Field(min_length=1)
    finding_a_layer: Literal["S1", "S2"]
    finding_b_id: str = Field(min_length=1)
    finding_b_layer: Literal["S1", "S2"]
    conflict_type: Literal["S1_VS_S2", "OPPOSING_POLARITY", "CLAIM_TRACING_VS_S1"]
    summary: str = Field(min_length=1)
    human_resolution_required: Literal[True] = True


class ClaimTracingLink(StrictModel):
    """Gate-3 link from Claim-Tracing evidence map to 2.3-K1/K4/E3 without S1 pre-fill (A4-21)."""

    claim_id: str = Field(min_length=1)
    finding_id: str | None = None
    target_question_ids: list[Literal["2.3-K1", "2.3-K4", "2.3-E3"]] = Field(min_length=1)
    claim_status: ClaimTracingStatus
    claim_type: str
    statement: str = Field(min_length=1)
    evidence: EvidenceRef
    s1_conflict_detected: bool = False
    pre_filled_s1: Literal[False] = False
    note: str = "Verknüpfung in Gate 3 (CT-03); Schicht 1 wurde nicht vorbefüllt."


class BlockCardEntry(StrictModel):
    """One finding displayed inside a Block Card with strictly separated axes (A4-22)."""

    finding: UnifiedFinding
    scientific_relevance: ScientificRelevance
    evidence_certainty: EvidenceCertaintyV2
    collapsed_by_default: bool = False
    display_group: Literal["ACTIVE", "CHALLENGED_OR_UNCERTAIN", "NOT_ASSESSABLE"] = "ACTIVE"


class BlockCard(StrictModel):
    """Prioritized Block Card (Blocks 1-4); contains no prose draft and no grade (A4-22)."""

    block_id: int = Field(ge=1, le=4)
    block_name: str = Field(min_length=1)
    entries: list[BlockCardEntry] = Field(default_factory=list)
    conflicts: list[CrossFindingConflict] = Field(default_factory=list)
    claim_tracing_links: list[ClaimTracingLink] = Field(default_factory=list)
    sort_policy: Literal["NEUTRAL_RELEVANCE_CERTAINTY_PAGE_NO_TENDENCY"] = (
        "NEUTRAL_RELEVANCE_CERTAINTY_PAGE_NO_TENDENCY"
    )
    prose_draft_present: Literal[False] = False


class ColloquiumQuestion(StrictModel):
    """Fair, open oral-defense question with Gate-1-verified page reference (A4-25, A4-26)."""

    question_id: str = Field(min_length=1)
    block_id: int = Field(ge=1, le=4)
    question: str = Field(min_length=10, max_length=600)
    rationale: str = Field(min_length=1, max_length=500)
    source_finding_ids: list[str] = Field(default_factory=list)
    evidence: EvidenceRef
    gate1_rechecked: bool = True
    fairness_checks_passed: bool = True
    guideline_note: Literal["RICHTWERT_KEINE_PFLICHTFRAGE"] = "RICHTWERT_KEINE_PFLICHTFRAGE"


class PanelReport(StrictModel):
    """Optional 3-perspective panel output (default OFF, text-only dissent, A4-27, A4-28)."""

    enabled: bool = False
    feature_flag: Literal["ENABLE_PERSPECTIVE_PANEL"] = "ENABLE_PERSPECTIVE_PANEL"
    same_model_role_perspectives: Literal[True] = True
    independent_reviewers: Literal[False] = False
    vote_counting_disabled: Literal[True] = True
    model_id: str = ""
    findings_analyzed: list[str] = Field(default_factory=list)
    summaries: dict[str, PanelSummary] = Field(default_factory=dict)
    value_add_metrics: dict = Field(default_factory=dict)


class StandardRuleCriterionView(StrictModel):
    """Per-criterion standard-rule projection; hides tendency while show_tendency=False (A4-23)."""

    criterion_id: str = Field(min_length=1)
    block_id: int = Field(ge=1, le=4)
    status: Literal["TENDENCY", "RANGE", "OPEN", "NO_TENDENCY", "NOT_RELEVANT", "HIDDEN"]
    tendency: str | None = None
    low: str | None = None
    high: str | None = None
    k_n: int = Field(default=0, ge=0)
    k_yes_min: int = Field(default=0, ge=0)
    k_yes_max: int = Field(default=0, ge=0)
    e_n: int = Field(default=0, ge=0)
    e_yes_min: int = Field(default=0, ge=0)
    e_yes_max: int = Field(default=0, ge=0)
    unclear_ids: list[str] = Field(default_factory=list)
    # "Kandidat extremer Mangel" (G8): the K.o. condition holds in every reading, exactly as
    # in block_ko_candidates. A K.o. that only holds for some unclear answers is ko_possible.
    ko_candidate: bool = False
    # Fields of P2's CriterionResult (standard_rule.py), projected unchanged.
    ko_certain: bool = False
    ko_possible: bool = False
    rule: str = ""
    form: str = ""
    counts_text: str = ""
    notes: list[str] = Field(default_factory=list)


class StandardRuleSummary(StrictModel):
    """Post-Gate-1/2b view of P2's standard rule (OF-10 show_tendency Default OFF; G12 OFF)."""

    work_type: Literal["PA1", "PA2", "BA"]
    rule_version: str = Field(min_length=1)
    bridge_version: str = ""
    catalog_version: str = ""
    # NO_LAYER1_INPUT: no layer-1 answer reached the gates, so nothing was counted.
    input_status: Literal["COMPUTED", "NO_LAYER1_INPUT"] = "COMPUTED"
    notes: list[str] = Field(default_factory=list)
    show_tendency: bool = False
    tendency_hidden: bool = True
    points: None = None
    automatic_grade_effect: Literal[False] = False
    criteria: list[StandardRuleCriterionView] = Field(default_factory=list)
    # Criteria with a certain K.o. per block (G8 candidate) ...
    block_ko_candidates: dict[int, list[str]] = Field(default_factory=dict)
    # ... and, separately, criteria whose K.o. is only possible (unclear answers) (V7).
    block_ko_possible: dict[int, list[str]] = Field(default_factory=dict)


class S2GateChange(StrictModel, frozen=True):
    """Display-only snapshot before Gate 3, never a ledger input."""

    original_finding: UnifiedFinding
    injection_scans: dict[Literal["G2A", "G2B"], dict] = Field(default_factory=dict)
    original_state: Literal["GATE1_PASSED"]
    effective_state: str
    stage: Literal["G2A", "G2B"]
    outcome: str
    reason_codes: tuple[
        Literal[
            "MISINTERPRETED_QUOTE",
            "PARTIAL_2A",
            "COUNTER_LOCATED",
            "COUNTER_REJECTED",
            "SECURITY_SIGNAL_G2A_MODEL_OUTPUT",
            "SECURITY_SIGNAL_G2B_MODEL_OUTPUT",
            "SKEPTIC_UNCERTAIN",
            "VERIFIER_UNAVAILABLE",
            "MODEL_SUPPORTED",
            "NO_COUNTER_IN_SCOPE",
            "PRIOR_COUNTER_REVIEW",
        ],
        ...,
    ] = Field(min_length=1)
    reason: str
    timestamp: str
    model_id: str | None
    model_digest: str | None
    verifier_version: str
    primary_evidence: list[EvidenceRef]
    counter_evidence: list[EvidenceRef]


class AuditProtocol(StrictModel):
    """Traceable Gate 1-3 audit protocol (A4-11, A4-17, A4-24)."""

    schema_version: Literal["quality-audit-protocol.v1"] = "quality-audit-protocol.v1"
    relevance_rule_version: str
    total_raw_findings: int = Field(ge=0)
    gate1_passed: int = Field(ge=0)
    gate1_rejected: int = Field(ge=0)
    gate1_unclear: int = Field(ge=0)
    gate1_not_verifiable: int = Field(ge=0)
    gate2_routed: int = Field(ge=0)
    gate2_verified: int = Field(ge=0)
    gate2_challenged: int = Field(ge=0)
    gate2_stopped: int = Field(ge=0)
    gate2_unavailable: int = Field(ge=0)
    gate3_merged_duplicates: int = Field(ge=0)
    gate3_conflicts_marked: int = Field(ge=0)
    gate1_recheck_loops: int = Field(default=0, ge=0)
    rejected_entries: list[RejectedAuditEntry] = Field(default_factory=list)
    s2_gate_changes: list[S2GateChange] = Field(default_factory=list)
    notices: list[str] = Field(default_factory=list)
    verification_events: list[VerificationEvent] = Field(default_factory=list)
    nli_status: Literal["NOT_RUN_UNAPPROVED", "CLASSIFIED", "UNAVAILABLE"] = "NOT_RUN_UNAPPROVED"


# ------------------------------------------------------------------ AP 5 Prose Draft Contracts


class ProseSentence(StrictModel):
    """Single prose sentence linked to adopted Decision-Ledger finding IDs (A4-29)."""

    sentence_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    finding_ids: list[str] = Field(default_factory=list)
    has_valid_finding_ids: bool = False
    status: Literal[
        "VERIFIED_LINKED",
        "UNLINKED_REQUIRES_HUMAN",
        "FLAGGED_GUARDRAIL",
        "UNVERIFIED_CITATION",
    ] = "UNLINKED_REQUIRES_HUMAN"
    citations: list[EvidenceRef] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ProseSection(StrictModel):
    """One section structured along Palleduhn Kap. 3.5 without Palleduhn original text (A4-33)."""

    section_id: Literal["block_1", "block_2", "block_3", "block_4", "summary"]
    heading: str = Field(min_length=1)
    sentences: list[ProseSentence] = Field(default_factory=list)


class ProseDraftPayload(StrictModel):
    """Post-ledger prose draft with sentence-level finding-ID traceability (A4-29..A4-33)."""

    schema_version: Literal["prose-draft.v1"] = "prose-draft.v1"
    case_id: str = Field(min_length=1)
    mode: Literal["AI_PROSE", "DETERMINISTIC_FALLBACK", "HUMAN_REVISED"] = "DETERMINISTIC_FALLBACK"
    model_id: str | None = None
    model_digest: str | None = None
    revision: int = Field(default=1, ge=1)
    # Digest of the adopted ledger items + exclusions the draft was built from. A draft whose
    # basis no longer matches the current Decision Ledger is stale and is never served (A4-30).
    ledger_basis_sha256: str = ""
    adopted_finding_ids: list[str] = Field(default_factory=list)
    excluded_finding_ids: list[str] = Field(default_factory=list)
    sections: list[ProseSection] = Field(default_factory=list)
    rendered_text: str = ""
    unlinked_sentence_count: int = Field(default=0, ge=0)
    flagged_sentence_count: int = Field(default=0, ge=0)
    gate1_recheck_passed: bool = True
    requires_human_cleanup: bool = False
    warnings: list[str] = Field(default_factory=list)
    no_grade_verified: bool = True
    automatic_grade_effect: Literal[False] = False
    classification: Classification = Classification.RESTRICTED


class ProseDraftRequest(StrictModel):
    """Explicit opt-in request to generate a post-ledger prose draft."""

    use_ai_texter: bool = False
    fallback_to_deterministic: bool = True


class ProseDraftRevisionRequest(StrictModel):
    """Reviewer edit to the draft, recorded append-only in the Decision Ledger (A4-32)."""

    expected_revision: int = Field(default=0, ge=0, strict=True)
    updated_text: str = Field(min_length=1, max_length=40_000)
    rationale: str = Field(min_length=1, max_length=1000)
    # V9: section IDs are short (block_1..block_4, summary); each entry is bounded too.
    edited_sections: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(
        default_factory=list, max_length=10
    )

    @model_validator(mode="after")
    def non_blank_text(self):
        if not self.updated_text.strip() or not self.rationale.strip():
            raise ValueError("Draft revision requires non-empty text and rationale")
        return self


class ProseDraftRevisionResponse(StrictModel):
    revision: int = Field(ge=1)
    previous_sha256: str | None = None
    updated_sha256: str
    edited_sections: list[str]
    rationale: str
    at: str
    classification: Classification
    ledger_sequence: int = Field(ge=1)
    # Deterministic validation of the human-revised text against the current ledger (A4-29/A4-24).
    unlinked_sentence_count: int = Field(default=0, ge=0)
    flagged_sentence_count: int = Field(default=0, ge=0)
    gate1_recheck_passed: bool = True
    requires_human_cleanup: bool = False


class S2Artifacts(StrictModel):
    schema_version: Literal["s2-artifacts.v1"] = "s2-artifacts.v1"
    claim_map: list[ClaimTracingEntry] = Field(default_factory=list)
    question_coverage: dict = Field(default_factory=dict)
    thread_map: dict = Field(default_factory=dict)
    method_memo: dict = Field(default_factory=dict)
    literature: dict[str, dict] = Field(default_factory=dict)
    agent_status: dict[str, str] = Field(default_factory=dict)
    verified_truth: Literal[False] = False


class CockpitFilterPackage(StrictModel):
    """Complete S5 payload delivered to P5 Cockpit strictly behind released() (A4-05)."""

    schema_version: Literal["quality-filter-cockpit.v1"] = "quality-filter-cockpit.v1"
    case_id: str = Field(min_length=1)
    work_type: Literal["PA1", "PA2", "BA"]
    s2_artifacts: S2Artifacts | None = None
    block_cards: list[BlockCard] = Field(min_length=4, max_length=4)
    colloquium_questions: list[ColloquiumQuestion] = Field(default_factory=list)
    audit_protocol: AuditProtocol
    panel: PanelReport | None = None
    claim_tracing_links: list[ClaimTracingLink] = Field(default_factory=list)
    s1_gate_report: S1GateReport = Field(default_factory=S1GateReport)
    standard_rule_summary: StandardRuleSummary
    prose_draft: ProseDraftPayload | None = None
    # True when a stored draft exists but was built from an older Decision Ledger state; the
    # stale draft is withheld and must be regenerated (A4-30).
    prose_draft_stale: bool = False
    draft_revisions: list[ProseDraftRevisionResponse] = Field(default_factory=list)
    classification: Classification
    semantic_truth_verified: Literal[False] = False
    automatic_grade_effect: Literal[False] = False
