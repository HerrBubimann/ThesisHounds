"""Versioned scientific contracts; these never contain grades or human review inputs."""

from enum import StrEnum
from typing import Literal

from app.schemas.domain import StrictModel
from pydantic import Field, model_validator


class Answer(StrEnum):
    FULFILLED = "FULFILLED"
    PARTIAL = "PARTIAL"
    NOT_FULFILLED = "NOT_FULFILLED"
    CONTRADICTORY = "CONTRADICTORY"
    UNCLEAR = "UNCLEAR"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_VERIFIABLE = "NOT_VERIFIABLE"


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


class UnifiedFinding(StrictModel):
    schema_version: Literal["unified-finding.v1"] = "unified-finding.v1"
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
    relevance: Literal["LOW", "MEDIUM", "HIGH"]
    evidence_certainty: Literal["LOW", "MEDIUM", "HIGH"]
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
    # Additive (S1, TODO(W8): Feldnamen mit Stakeholdern bestätigen). Defaults halten
    # gespeicherte Befunde und die Round-Trip-Validierung in verification.py gültig.
    question_id: str = ""
    is_core_question: bool | None = None
    preset_only: bool = False

    @model_validator(mode="after")
    def preset_findings_stay_low(self):
        if self.preset_only and self.relevance != "LOW":
            raise ValueError("Preset-only findings are always LOW relevance")
        return self


class VerificationEvent(StrictModel):
    finding_id: str
    finding_version: int = Field(ge=1)
    stage: Literal["V1", "V2", "V3", "V4", "V5"]
    outcome: str = Field(min_length=1)
    verifier_version: str = Field(min_length=1)
    input_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    reason: str = Field(min_length=1)
    timestamp: str
