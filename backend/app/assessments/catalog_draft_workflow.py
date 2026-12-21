"""Per-case catalog draft inside AssessmentWorkflow: ACL, writability and events are reused.

The draft is a human-side reference only. It is never added to the confirmed binding, the
review snapshots, the AI request context or any log, and it is erased with the case.
"""

import asyncio
from uuid import uuid4

from app.assessments.catalog_import import (
    CatalogDraft,
    CatalogDraftUpdate,
    apply_update,
    extract_catalog,
)
from app.knowledge.importer import ImportRejected
from app.llm.errors import LLMError
from app.security.classification import Classification, combine

PUBLIC_CODES = {"CATALOG_OCR_REQUIRED", "CATALOG_STRUCTURE_NOT_RECOGNIZED"}


class CatalogDraftWorkflow:
    """Methods use the owning workflow's access control, record lookup and audit events."""

    def _catalog_record(self, assessment_id):
        self.access.require(assessment_id, "review")
        record = self.get(assessment_id)
        self.writable(record)
        return record

    async def import_catalog(self, assessment_id, payload):
        record = self._catalog_record(assessment_id)
        binding = record.confirmed_binding
        try:
            content = await asyncio.to_thread(extract_catalog, payload, self.scientific_catalog)
        except ImportRejected as exc:
            # Fixed reason codes only; parser exceptions never reach responses or logs.
            code = str(exc) if str(exc) in PUBLIC_CODES else "CATALOG_IMPORT_REJECTED"
            raise LLMError(422, code) from None
        # Extraction yields control: recheck ACL, deletion, finalization and source binding.
        record = self._catalog_record(assessment_id)
        if record.confirmed_binding != binding:
            raise LLMError(409, "REVIEW_DOCUMENT_OR_PROFILE_CHANGED")
        draft = CatalogDraft(
            draft_id=str(uuid4()),
            status="DRAFT",
            approval="REQUIRES_SUBJECT_APPROVAL",
            active=False,
            model_used=False,
            classification="RESTRICTED",
            binding=binding,
            revision=1,
            **content,
        )
        record.catalog_draft = draft.model_dump(mode="json")
        record.classification = combine(record.classification, Classification.RESTRICTED)
        self.event(record, "CATALOG_DRAFT_IMPORTED")
        return draft.model_dump(mode="json")

    def catalog_draft(self, assessment_id):
        self.access.require(assessment_id, "review")
        stored = self.get(assessment_id).catalog_draft
        return CatalogDraft.model_validate(stored).model_dump(mode="json") if stored else {}

    def update_catalog_draft(self, assessment_id, update: CatalogDraftUpdate):
        record = self._catalog_record(assessment_id)
        if not record.catalog_draft:
            raise LLMError(404, "CATALOG_DRAFT_NOT_FOUND")
        draft = CatalogDraft.model_validate(record.catalog_draft)
        if update.revision != draft.revision:
            raise LLMError(409, "CATALOG_DRAFT_REVISION_CONFLICT")
        if draft.binding != record.confirmed_binding:
            raise LLMError(409, "REVIEW_DOCUMENT_OR_PROFILE_CHANGED")
        try:
            draft = apply_update(draft, update)
        except ValueError as exc:
            raise LLMError(422, str(exc)) from None
        record.catalog_draft = draft.model_dump(mode="json")
        self.event(record, "CATALOG_DRAFT_EDITED")
        return record.catalog_draft

    def discard_catalog_draft(self, assessment_id):
        record = self._catalog_record(assessment_id)
        record.catalog_draft = {}
        self.event(record, "CATALOG_DRAFT_DISCARDED")
        return {"status": "DISCARDED"}
