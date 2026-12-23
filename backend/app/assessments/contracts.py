"""Versioned scientific contracts; these never contain grades or human review inputs.

Contract v2 extends v1 additively so legacy records and V1-V5 projections remain valid:
- ``scientific_relevance`` (HIGH/MEDIUM/LOW/STRENGTH) is strictly separated from
  ``evidence_certainty`` (VERIFIED_HARD/VERIFIED_INTERPRETED/CHALLENGED/UNCERTAIN/NOT_ASSESSABLE).
- State transitions follow an explicit, stage-authorized lifecycle state machine.
- ``VerificationEvent`` records are append-only across legacy V1-V5 and Gate 1-3 stages.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from app.assessments.provenance import content_digest
from app.schemas.domain import StrictModel, now
from pydantic import Field, model_validator


class Answer(StrEnum):
    FULFILLED = "FULFILLED"
    PARTIAL = "PARTIAL"
    NOT_FULFILLED = "NOT_FULFILLED"
    CONTRADICTORY = "CONTRADICTORY"
    UNCLEAR = "UNCLEAR"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_VERIFIABLE = "NOT_VERIFIABLE"


class FindingState(StrEnum):
    """Explicit lifecycle states of a finding through Gates 1-3 (A4-02)."""

    RAW = "RAW"
    GATE1_PASSED = "GATE1_PASSED"
    GATE1_REJECTED = "GATE1_REJECTED"
    GATE1_UNCLEAR = "GATE1_UNCLEAR"
    GATE1_NOT_VERIFIABLE = "GATE1_NOT_VERIFIABLE"
    GATE2_VERIFIED = "GATE2_VERIFIED"
    GATE2_CHALLENGED = "GATE2_CHALLENGED"
    GATE2_STOPPED = "GATE2_STOPPED"
    GATE2_UNAVAILABLE = "GATE2_UNAVAILABLE"
    SYNTHESIZED = "SYNTHESIZED"


ScientificRelevance = Literal["HIGH", "MEDIUM", "LOW", "STRENGTH"]
LegacyRelevance = Literal["LOW", "MEDIUM", "HIGH"]
EvidenceCertaintyV2 = Literal[
    "VERIFIED_HARD",
    "VERIFIED_INTERPRETED",
    "CHALLENGED",
    "UNCERTAIN",
    "NOT_ASSESSABLE",
]
EvidenceCertainty = Literal[
    "VERIFIED_HARD",
    "VERIFIED_INTERPRETED",
    "CHALLENGED",
    "UNCERTAIN",
    "NOT_ASSESSABLE",
    "LOW",
    "MEDIUM",
    "HIGH",
]
QuoteSupportVerdict = Literal[
    "SUPPORTED",
    "PARTIAL",
    "MISINTERPRETED",
    "NOT_EVALUATED",
    "UNAVAILABLE",
]
GateRoute = Literal[
    "PENDING",
    "GATE_2A",
    "GATE_2B",
    "GATE_2AB",
    "DIRECT_GATE_3",
    "REJECTED_GATE_1",
    "UNCLEAR_GATE_1",
    "NOT_VERIFIABLE_GATE_1",
]
VerificationStage = Literal[
    "V1",
    "V2",
    "V3",
    "V4",
    "V5",
    "G1",
    "G2A",
    "G2B",
    "G3",
    "G1_RECHECK",
]

# Allowed finding lifecycle transitions (A4-02). Terminal rejections cannot be revived.
ALLOWED_TRANSITIONS: dict[FindingState, frozenset[FindingState]] = {
    FindingState.RAW: frozenset(
        {
            FindingState.GATE1_PASSED,
            FindingState.GATE1_REJECTED,
            FindingState.GATE1_UNCLEAR,
            FindingState.GATE1_NOT_VERIFIABLE,
        }
    ),
    FindingState.GATE1_PASSED: frozenset(
        {
            FindingState.GATE2_VERIFIED,
            FindingState.GATE2_CHALLENGED,
            FindingState.GATE2_STOPPED,
            FindingState.GATE2_UNAVAILABLE,
            FindingState.SYNTHESIZED,
        }
    ),
    FindingState.GATE1_UNCLEAR: frozenset({FindingState.SYNTHESIZED}),
    FindingState.GATE1_NOT_VERIFIABLE: frozenset({FindingState.SYNTHESIZED}),
    FindingState.GATE1_REJECTED: frozenset(),
    FindingState.GATE2_VERIFIED: frozenset({FindingState.SYNTHESIZED}),
    FindingState.GATE2_CHALLENGED: frozenset({FindingState.SYNTHESIZED}),
    FindingState.GATE2_UNAVAILABLE: frozenset({FindingState.SYNTHESIZED}),
    FindingState.GATE2_STOPPED: frozenset(),
    FindingState.SYNTHESIZED: frozenset(),
}

# Which pipeline stage is authorized to trigger a transition into each target state (A4-02).
STAGE_TARGETS: dict[str, frozenset[FindingState]] = {
    "G1": frozenset(
        {
            FindingState.GATE1_PASSED,
            FindingState.GATE1_REJECTED,
            FindingState.GATE1_UNCLEAR,
            FindingState.GATE1_NOT_VERIFIABLE,
        }
    ),
    "G2A": frozenset(
        {
            FindingState.GATE2_VERIFIED,
            FindingState.GATE2_CHALLENGED,
            FindingState.GATE2_STOPPED,
            FindingState.GATE2_UNAVAILABLE,
        }
    ),
    "G2B": frozenset(
        {
            FindingState.GATE2_VERIFIED,
            FindingState.GATE2_CHALLENGED,
            FindingState.GATE2_UNAVAILABLE,
        }
    ),
    "G3": frozenset({FindingState.SYNTHESIZED}),
}

# Mapping between legacy V1-V5 stages and v1.3 3-Gate stages (A4-03).
STAGE_MAPPING_V_TO_GATE: dict[str, str] = {
    "V1": "G1",
    "V2": "G2A",
    "V3": "G2B",
    "V4": "G3",
    "V5": "G3",
}


class EvidenceRef(StrictModel):
    """Structured text/page anchor; a quote match establishes location only."""

    span_id: str = ""
    pdf_page: int | None = Field(default=None, ge=1)
    printed_page: str | None = None
    start: int | None = Field(default=None, ge=0)
    end: int | None = Field(default=None, ge=0)
    quote: str = Field(default="", max_length=1200)
    match_mode: Literal[
        "EXACT",
        "NORMALIZED",
        "MASKED_HEADER",
        "SCOPE_VERIFIED",
        "UNVERIFIED",
    ] = "UNVERIFIED"
    reliable_extraction: bool = True
    note: str = ""


class PanelSummary(StrictModel):
    """Qualitative consensus/dissent text from the optional 3-perspective panel (A4-28).

    Never stores vote counts (e.g. '3/3'): the 3 perspectives share one model with role prompts
    and are explicitly not independent reviewers.
    """

    enabled: bool = False
    same_model_role_perspectives: Literal[True] = True
    independent_reviewers: Literal[False] = False
    vote_counting_disabled: Literal[True] = True
    model_id: str = ""
    consensus_text: str = ""
    dissent_text: str = ""
    perspectives: dict[Literal["methodik", "praxis", "fach"], str] = Field(default_factory=dict)
    open_questions: list[str] = Field(default_factory=list)


class QuestionResult(StrictModel):
    schema_version: Literal["question-result.v1"] = "question-result.v1"
    case_id: str = Field(min_length=1)
    question_id: str = Field(min_length=1)
    profile_version: str = Field(min_length=1)
    dimension: Literal["EXISTENCE", "QUALITY", "CONSISTENCY"]
    applicability: Literal["APPLICABLE", "NOT_APPLICABLE", "UNCERTAIN"] = "UNCERTAIN"
    answer: Answer = Answer.UNCLEAR
    search_scope: list[str] = Field(default_factory=list)
    extraction_quality: Literal["SUFFICIENT", "INCOMPLETE", "UNREADABLE"] = "INCOMPLETE"
    absence_reason: str = ""
    evidence_ids: list[str] = Field(default_factory=list)
    counter_evidence_ids: list[str] = Field(default_factory=list)
    rule_version: str = ""
    rationale: str = Field(min_length=1)
    # Additive (S1): fester Grund aus catalog.nicht_pruefbar_gruende. Bleibt leer, sofern
    # die Antwort nicht NOT_VERIFIABLE ist. Der Executor erzwingt ihn, das Modell nicht.
    not_verifiable_reason: str = ""

    @model_validator(mode="after")
    def evidence_semantics(self):
        if self.extraction_quality != "SUFFICIENT" and self.answer not in {
            Answer.NOT_VERIFIABLE,
            Answer.NOT_APPLICABLE,
            Answer.UNCLEAR,
        }:
            raise ValueError("Insufficient extraction cannot establish an answer")
        if self.answer == Answer.NOT_FULFILLED and not (
            self.search_scope and self.absence_reason and self.rule_version
        ):
            raise ValueError("Negative findings require a reviewed scope, reason and rule")
        if self.answer == Answer.NOT_APPLICABLE:
            if not (self.applicability == "NOT_APPLICABLE" and self.rule_version):
                raise ValueError("N/A requires a justified applicability rule")
        elif self.applicability == "NOT_APPLICABLE":
            raise ValueError("Inconsistent applicability")
        if self.answer in {Answer.FULFILLED, Answer.PARTIAL} and not self.evidence_ids:
            raise ValueError("Positive answers require evidence")
        if self.answer == Answer.CONTRADICTORY and not (
            self.evidence_ids and self.counter_evidence_ids
        ):
            raise ValueError("Contradiction requires both sides")
        return self


class VersionManifest(StrictModel):
    document: str = Field(min_length=1)
    catalog: str = Field(min_length=1)
    graph: str = Field(min_length=1)
    extractor: str = Field(min_length=1)
    model: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    rules: str = Field(min_length=1)
    method_profiles: str = Field(min_length=1)
    reference_library: str = Field(min_length=1)


class FindingRelation(StrictModel):
    finding_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    type: Literal["DUPLICATES", "CONTRADICTS", "REFINES", "SUPPORTS"]


def normalize_certainty_v2(value: str) -> EvidenceCertaintyV2:
    """Conservatively map legacy LOW/MEDIUM/HIGH certainty values onto the 5-state v2 axis."""
    if value in {
        "VERIFIED_HARD",
        "VERIFIED_INTERPRETED",
        "CHALLENGED",
        "UNCERTAIN",
        "NOT_ASSESSABLE",
    }:
        return value  # type: ignore[return-value]
    # Legacy v1 values never proved Gate 1/2 verification; map conservatively to UNCERTAIN.
    return "UNCERTAIN"


def to_legacy_relevance(value: ScientificRelevance) -> LegacyRelevance:
    """Project 4-value v2 scientific_relevance onto the 3-value v1 field for legacy readers."""
    return "HIGH" if value == "STRENGTH" else value


class UnifiedFinding(StrictModel):
    schema_version: Literal["unified-finding.v1", "unified-finding.v2"] = "unified-finding.v1"
    finding_id: str = Field(min_length=1)
    case_id: str = Field(min_length=1)
    version: int = Field(default=1, ge=1)
    criterion_ids: list[str] = Field(min_length=1)
    layer: Literal["S1", "S2"]
    module: str = Field(min_length=1)
    kind: Literal["STRENGTH", "CRITICISM", "QUESTION", "OBSERVATION"]
    description: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    potential_impact: str = Field(min_length=1)
    relevance: LegacyRelevance | None = "MEDIUM"
    severity: Literal["HIGH", "MEDIUM", "LOW", "INFO"] | None = None
    severity_source: Literal["METHOD_PROFILE", "MODULE_DEFAULT"] | None = None
    claim_tracing_status: str | None = None
    calculation: dict | None = None
    citation_ids: list[str] = Field(default_factory=list)

    evidence_certainty: EvidenceCertainty = "UNCERTAIN"
    certainty_reason: str = Field(min_length=1)
    uncertainties: list[str] = Field(default_factory=list)
    applicability: Literal["APPLICABLE", "NOT_APPLICABLE", "UNCERTAIN"] = "UNCERTAIN"
    verification_status: Literal[
        "PENDING", "SUPPORTED", "CHALLENGED", "UNRESOLVED", "INVALID", "NOT_VERIFIABLE"
    ] = "PENDING"
    evidence_ids: list[str] = Field(default_factory=list)
    counter_evidence_ids: list[str] = Field(default_factory=list)
    related_findings: list[FindingRelation] = Field(default_factory=list)
    provenance: list[dict] = Field(min_length=1)
    versions: VersionManifest
    colloquium_question: str = ""
    # --- Additive v2 fields (A4-01, P2 W8 alignment) ---
    # question_id/is_core_question/preset_only are the layer-1 fields (TODO(W8): names to be
    # confirmed with stakeholders); defaults keep stored findings round-trip valid.
    scientific_relevance: ScientificRelevance | None = None
    relevance_rule_id: str = ""
    relevance_rule_version: str = ""
    question_id: str = ""
    is_core_question: bool | None = None
    preset_only: bool = False
    style_only: bool = False
    block_id: int | None = Field(default=None, ge=1, le=4)
    primary_evidence: list[EvidenceRef] = Field(default_factory=list)
    counter_evidence: list[EvidenceRef] = Field(default_factory=list)
    quote_supports_claim: QuoteSupportVerdict = "NOT_EVALUATED"
    panel_consensus: PanelSummary | None = None
    finding_state: FindingState = FindingState.RAW
    gate_route: GateRoute = "PENDING"
    scientific_truth_verified: Literal[False] = False

    @model_validator(mode="after")
    def enforce_contract_invariants(self):
        if self.relevance is None and self.scientific_relevance is None:
            if (
                self.layer != "S2"
                or self.finding_state != FindingState.RAW
                or self.question_id
                or self.preset_only
                or self.style_only
            ):
                raise ValueError("Only raw S2 inputs may await relevance")
            return self
        if self.scientific_relevance is None:
            if self.preset_only or self.style_only:
                self.scientific_relevance = self.relevance
            else:
                self.scientific_relevance = (
                    "STRENGTH" if self.kind == "STRENGTH" else self.relevance
                )
        else:
            self.relevance = to_legacy_relevance(self.scientific_relevance)
        if (self.preset_only or self.style_only) and (
            self.scientific_relevance != "LOW" or self.relevance != "LOW"
        ):
            raise ValueError("Preset-only and style-only findings must always have LOW relevance")
        return self

    @property
    def certainty_v2(self) -> EvidenceCertaintyV2:
        return normalize_certainty_v2(self.evidence_certainty)


class VerificationEvent(StrictModel):
    finding_id: str
    finding_version: int = Field(ge=1)
    stage: VerificationStage
    outcome: str = Field(min_length=1)
    verifier_version: str = Field(min_length=1)
    input_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    reason: str = Field(min_length=1)
    timestamp: str
    # Additive v2 lifecycle audit fields (A4-02).
    from_state: str = ""
    to_state: str = ""
    actor: str = ""
    # Unified Gate stage (G1/G2A/G2B/G3/G1_RECHECK); legacy V1-V5 events are projected via
    # STAGE_MAPPING_V_TO_GATE so the audit trail of both pipelines reads on one axis (A4-02).
    gate_stage: str = ""

    @model_validator(mode="after")
    def derive_gate_stage(self):
        expected = STAGE_MAPPING_V_TO_GATE.get(self.stage, self.stage)
        if self.gate_stage and self.gate_stage != expected:
            raise ValueError("gate_stage must match STAGE_MAPPING_V_TO_GATE")
        self.gate_stage = expected
        return self


def transition_finding(
    finding: UnifiedFinding,
    to_state: FindingState,
    *,
    stage: Literal["G1", "G2A", "G2B", "G3"],
    outcome: str,
    reason: str,
    verifier_version: str,
    actor: str = "",
) -> VerificationEvent:
    """Apply an authorized finding state transition and return an append-only VerificationEvent."""
    current = finding.finding_state
    if to_state not in ALLOWED_TRANSITIONS.get(current, frozenset()):
        raise ValueError(f"ILLEGAL_FINDING_TRANSITION:{current}->{to_state}")
    if to_state not in STAGE_TARGETS.get(stage, frozenset()):
        raise ValueError(f"UNAUTHORIZED_STAGE_TRANSITION:{stage}->{to_state}")
    finding.finding_state = to_state
    return VerificationEvent(
        finding_id=finding.finding_id,
        finding_version=finding.version,
        stage=stage,
        outcome=outcome,
        verifier_version=verifier_version,
        input_hash=content_digest(finding.model_dump()),
        reason=reason,
        timestamp=now().isoformat(),
        from_state=str(current),
        to_state=str(to_state),
        actor=actor or stage,
    )


def migrate_unified_finding_v1_to_v2(payload: dict) -> UnifiedFinding:
    """Losslessly upgrade a stored unified-finding.v1 payload to unified-finding.v2 (A4-01)."""
    data = dict(payload)
    original_certainty = str(data.get("evidence_certainty", "UNCERTAIN"))
    migrated_certainty = normalize_certainty_v2(original_certainty)
    data["schema_version"] = "unified-finding.v2"
    data["evidence_certainty"] = migrated_certainty
    if not data.get("scientific_relevance"):
        data["scientific_relevance"] = (
            "STRENGTH" if data.get("kind") == "STRENGTH" else data.get("relevance", "MEDIUM")
        )
    if original_certainty in {"LOW", "MEDIUM", "HIGH"}:
        uncertainties = list(data.get("uncertainties", []))
        if "MIGRATED_FROM_V1_CONTRACT" not in uncertainties:
            uncertainties.append("MIGRATED_FROM_V1_CONTRACT")
        data["uncertainties"] = uncertainties
    return UnifiedFinding.model_validate(data)
