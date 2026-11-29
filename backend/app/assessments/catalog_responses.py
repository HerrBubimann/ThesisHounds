"""Contracts for registered public test documents and institutional rule previews."""

from typing import Literal

from app.knowledge.schemas import InstitutionalProfile, Rule, SourceDocument
from app.schemas.domain import StrictModel
from app.security.classification import Classification


class PilotDocumentResponse(StrictModel):
    document_id: str
    source_sha256: str
    pages: int


class PilotCatalogResponse(StrictModel):
    documents: list[PilotDocumentResponse]
    profile_id: str | None
    inference_mode: Literal["mock", "local_pilot"]


class ResolvedRuleResponse(Rule):
    active: bool
    hierarchy: int
    status: Literal["ACTIVE", "MANUAL_REVIEW_REQUIRED"]


class RuleConflictResponse(StrictModel):
    key: str
    rule_ids: list[str]
    status: Literal["HUMAN_RESOLVED", "OPEN"]
    selected_rule: str | None


class RulesResponse(StrictModel):
    status: Literal["ACTIVE", "MANUAL_REVIEW_REQUIRED"]
    profile: InstitutionalProfile | None
    rules: list[ResolvedRuleResponse]
    sources: list[SourceDocument]
    conflicts: list[RuleConflictResponse]
    reason: str | None = None
    classification: Classification | None = None
