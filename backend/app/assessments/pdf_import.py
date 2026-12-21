"""Volatile PDF staging inside AssessmentWorkflow; no separate assessment or model runtime."""

import asyncio
import base64
import binascii
import hashlib
import re
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4

from app.assessments.provenance import content_digest
from app.assessments.schemas import AssessmentRequest
from app.assessments.study_detection import (
    StudyDetection,
    compare_selection,
    detect_study,
    suggest_profile,
)
from app.llm.errors import LLMError
from app.schemas.domain import StrictModel, now
from app.services.context_management import LocalContextIndex
from app.services.document_store import Document, require_test_upload_approval
from app.services.pdf_limits import MAX_PDF_BASE64_CHARS, PDF_IMPORT_ENVELOPE_BYTES
from app.services.pdf_security import extract_assessment_pdf
from pydantic import Field


class PDFImportRequest(StrictModel):
    assessment: AssessmentRequest
    # Keep envelope slack so near-boundary oversize returns the explicit 413 size error.
    content_base64: str = Field(
        min_length=1, max_length=MAX_PDF_BASE64_CHARS + PDF_IMPORT_ENVELOPE_BYTES
    )
    synthetic_or_authorized_public_test_data: bool


class PDFImportConfirmation(StrictModel):
    preview_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirmed: bool


class ImportPage(StrictModel):
    page: int
    status: str


class ImportSection(StrictModel):
    title: str
    level: int
    page: int
    start: int


class ImportChunk(StrictModel):
    id: str
    page: int
    start: int
    end: int
    reliable: bool


class ImportEvent(StrictModel):
    state: str
    processed_pages: int
    at: str


class PDFImportResponse(StrictModel):
    id: str
    state: str
    size_bytes: int
    attempt: int
    total_pages: int
    processed_pages: int
    text_pages: int
    unverifiable_pages: int
    complete: bool
    error_code: str | None
    preview_sha256: str | None
    assessment_id: str | None
    warnings: list[str]
    pages: list[ImportPage]
    sections: list[ImportSection]
    chunks: list[ImportChunk]
    history: list[ImportEvent]
    # Cover-page proposal for program, cohort and profile; offsets only, never text.
    study_detection: StudyDetection | None = None


@dataclass
class PDFImport:
    id: str
    request: AssessmentRequest
    profile_hash: str
    source_sha256: str
    approval_hash: str
    source: bytes = field(repr=False)
    size: int
    created_at: datetime = field(default_factory=now)
    state: str = "UPLOADED"
    attempt: int = 1
    total: int = 0
    processed: int = 0
    error: str | None = None
    document: Document | None = field(default=None, repr=False)
    sections: list = field(default_factory=list)
    chunks: list = field(default_factory=list)
    history: list = field(default_factory=list)
    preview_hash: str | None = None
    assessment_id: str | None = None
    summary: dict = field(default_factory=dict)
    detection: StudyDetection | None = None


ERROR_MESSAGES = {
    "PDF_SIGNATURE_OR_TRAILER_DENIED": "PDF-Signatur ungültig oder Datei beschädigt.",
    "PDF_PAGE_LIMIT": "Die PDF überschreitet die zugelassene Seitenzahl.",
    "PDF_ENCRYPTED": "Verschlüsselte oder passwortgeschützte PDFs sind gesperrt.",
    "PDF_ACTIVE_CONTENT": "Die PDF enthält gesperrte aktive oder eingebettete Inhalte.",
    "PDF_EXTRACTION_LIMIT": "Extraktionslimit überschritten. Nichts wurde abgeschnitten.",
    "PDF_OPERATION_LIMIT": "Eine PDF-Seite überschreitet das technische Verarbeitungslimit.",
    "PDF_IMPORT_TIMEOUT": "Zeitlimit überschritten. Ein neuer Versuch ist möglich.",
    "PDF_IMPORT_CANCELLED": "Verarbeitung abgebrochen. Ein neuer Versuch ist möglich.",
    "PDF_SECURITY_OR_PARSER_REJECTED": "PDF beschädigt oder technisch nicht sicher verarbeitbar.",
    "PDF_SECURITY_OR_PARSER_UNAVAILABLE": "Der begrenzte PDF-Worker ist nicht verfügbar.",
    "PDF_PREPARATION_LIMIT": "Die vollständige Abschnittsaufbereitung überschreitet ein Limit.",
}


class PDFImportWorkflow:
    """Methods use the owning workflow's ACL, task lifecycle, capacity and record creation."""

    def import_event(self, job, state):
        job.state = state
        job.history.append(
            {"state": state, "processed_pages": job.processed, "at": now().isoformat()}
        )

    def import_job(self, key, action="read"):
        self.access.require(key, action)
        self.cleanup()
        if key not in self.pdf_imports:
            raise LLMError(404, "PDF_IMPORT_NOT_FOUND")
        return self.pdf_imports[key]

    async def upload_pdf(self, payload):
        request = payload.assessment.model_copy(deep=True)
        profile = self._creation_profile(request)
        if not payload.synthetic_or_authorized_public_test_data:
            raise LLMError(403, "PDF_OPERATOR_APPROVAL_REQUIRED")
        if request.document_id != "synthetic-demo":
            raise LLMError(422, "PDF_IMPORT_DOCUMENT_SELECTION_INVALID")
        if self.settings.inference_mode == "local_pilot" and not (
            request.work_type == "PA1"
            and request.program == "data_science_ai"
            and profile.status == "EXPERIMENT"
            and profile.id == self.settings.pilot_profile_id
        ):
            raise LLMError(403, "CONTROLLED_PA1_PILOT_NOT_CONFIGURED")
        if len(payload.content_base64) > 4 * ((self.settings.pdf_import_max_bytes + 2) // 3):
            raise LLMError(413, "PDF_IMPORT_SIZE_LIMIT")
        try:
            data = base64.b64decode(payload.content_base64, validate=True)
        except (ValueError, binascii.Error):
            raise LLMError(422, "PDF_IMPORT_ENCODING_INVALID") from None
        if not 0 < len(data) <= self.settings.pdf_import_max_bytes:
            raise LLMError(413, "PDF_IMPORT_SIZE_LIMIT")
        sha = hashlib.sha256(data).hexdigest()
        try:
            approval = await asyncio.to_thread(
                require_test_upload_approval, self.settings.pilot_document_dir, sha
            )
        except (OSError, ValueError, KeyError, TypeError):
            raise LLMError(403, "PDF_OPERATOR_APPROVAL_REQUIRED") from None
        self._creation_profile(request)
        # Capacity is checked again after I/O. Duplicate retries return the existing owned job.
        for job in self.pdf_imports.values():
            if self.access.allows(job.id) and job.source_sha256 == sha and job.request == request:
                return self.import_status(job.id)
        staged = sum(j.state != "ADOPTED" for j in self.pdf_imports.values())
        if staged + len(self.records) >= self.config.limits.max_retained_runs:
            raise LLMError(429, "PDF_IMPORT_CAPACITY")
        key = str(uuid4())
        job = PDFImport(
            key,
            request,
            content_digest(profile.model_dump()),
            sha,
            content_digest(approval.model_dump(mode="json")),
            data,
            len(data),
        )
        self.access.create(key)
        self.pdf_imports[key] = job
        self.import_event(job, "UPLOADED")
        self.tasks[key] = asyncio.create_task(self.process_pdf(job))
        return self.import_status(key)

    async def process_pdf(self, job):
        try:
            self.import_event(job, "VALIDATING")
            if (
                not re.match(rb"%PDF-(?:1\.[0-7]|2\.0)(?:\s|$)", job.source[:16])
                or b"%%EOF" not in job.source[-1024:]
            ):
                raise ValueError("PDF_SIGNATURE_OR_TRAILER_DENIED")
            self.import_event(job, "QUEUED")
            async with self.pdf_import_slots:
                self.import_event(job, "VALIDATING")

                def progress(processed, total):
                    job.processed, job.total = processed, total
                    self.import_event(job, "EXTRACTING")

                extracted = await extract_assessment_pdf(
                    job.source,
                    max_pages=self.settings.pdf_import_max_pages,
                    deadline_seconds=self.settings.pdf_import_timeout_seconds,
                    progress=progress,
                )
                self.import_event(job, "STRUCTURING")
                pages = {int(p): text for p, text in extracted["pages"].items()}
                inspection = extracted["security_inspection"]
                statuses = inspection["page_status"]
                if set(pages) != set(range(1, job.total + 1)) or job.processed != job.total:
                    raise ValueError("PDF_SECURITY_OR_PARSER_REJECTED")
                complete = all(s == "TEXT_EXTRACTED" for s in statuses.values())
                warnings = list(extracted["warnings"])
                warnings.extend(
                    f"PAGE_{p}:{s}" for p, s in statuses.items() if s != "TEXT_EXTRACTED"
                )
                warnings.extend(
                    f"PAGE_{p}:{warning}"
                    for p, values in inspection.get("page_warnings", {}).items()
                    for warning in values
                )
                document = Document(
                    document_id="upload-" + job.source_sha256,
                    analysis_id=job.id,
                    classification="PUBLIC",
                    pages=pages,
                    complete=complete,
                    source_sha256=job.source_sha256,
                    digest=content_digest(pages),
                    extraction_version=extracted["parser"],
                    extraction_warnings=warnings,
                    security_inspection=inspection,
                    imported_at=now(),
                    parser_version=inspection["parser_version"],
                    structure_version="text-structure.v2",
                )
                if document.sperrvermerk.detected:
                    raise ValueError("PDF_SECURITY_OR_PARSER_REJECTED")
                job.detection = self.study_detection(job, pages, statuses)
                self.import_event(job, "PREPARING")
                # Same full-document index used by AI review, without identity masking for preview.
                # Synchronous bounded preparation leaves no copies in detached cancelled threads.
                with LocalContextIndex(document, pseudonymize=False) as index:
                    job.sections = list(index.structure.sections)
                    job.chunks = [
                        {
                            "id": c.id,
                            "page": c.page,
                            "start": c.start,
                            "end": c.end,
                            "reliable": c.reliable,
                        }
                        for c in index.chunks
                    ]
                    unreliable = [b for b in index.structure.blocks if not b.reliable]
                    if unreliable or inspection.get("page_warnings"):
                        document = document.model_copy(
                            update={
                                "complete": False,
                                "extraction_warnings": warnings
                                + [f"PAGE_{b.page}:{b.kind}_NOT_VERIFIABLE" for b in unreliable],
                            }
                        )
                        complete = False
                job.document = document
                job.preview_hash = self.import_binding(job)
                self.import_event(job, "PREVIEW_AVAILABLE" if complete else "PARTIALLY_PROCESSED")
        except asyncio.CancelledError:
            job.error = "PDF_IMPORT_CANCELLED"
            self.import_event(job, "CANCELLED")
            raise
        except TimeoutError:
            job.error = "PDF_IMPORT_TIMEOUT"
            self.import_event(job, "FAILED")
        except Exception as exc:
            # Never log or expose parser exceptions or document content.
            job.error = (
                str(exc)
                if str(exc) in ERROR_MESSAGES
                else "PDF_PREPARATION_LIMIT"
                if isinstance(exc, LLMError)
                else "PDF_SECURITY_OR_PARSER_REJECTED"
            )
            self.import_event(job, "FAILED")

    def study_detection(self, job, pages, statuses):
        detection = detect_study(pages, statuses)
        return detection.model_copy(
            update={
                "profile_suggestion": suggest_profile(
                    self.academic.registry, detection, job.request.work_type
                ),
                "selection_mismatch": compare_selection(
                    detection, job.request.program, job.request.cohort
                ),
            }
        )

    def import_status(self, key):
        job = self.import_job(key)
        document = job.document
        statuses = document.security_inspection.get("page_status", {}) if document else {}
        text_pages = (
            sum(s == "TEXT_EXTRACTED" for s in statuses.values())
            if document
            else job.summary.get("text_pages", 0)
        )
        return {
            "id": key,
            "state": job.state,
            "size_bytes": job.size,
            "attempt": job.attempt,
            "total_pages": job.total,
            "processed_pages": job.processed,
            "text_pages": text_pages,
            "unverifiable_pages": job.total - text_pages,
            "complete": bool(document.complete if document else job.summary.get("complete", False)),
            "error_code": job.error,
            "preview_sha256": job.preview_hash,
            "assessment_id": job.assessment_id,
            "warnings": list(document.extraction_warnings) if document else [],
            "pages": [{"page": int(p), "status": s} for p, s in statuses.items()],
            "sections": job.sections,
            "chunks": job.chunks,
            "history": job.history,
            "study_detection": job.detection,
        }

    def import_document(self, key):
        job = self.import_job(key)
        if job.document is None:
            raise LLMError(409, "PDF_PREVIEW_NOT_AVAILABLE")
        return job.document

    @staticmethod
    def import_binding(job):
        return content_digest(
            {
                "document": job.document.model_dump(mode="json"),
                "profile": job.profile_hash,
                "request": job.request.model_dump(),
                "chunks": job.chunks,
                "study_detection": job.detection.model_dump(mode="json") if job.detection else None,
            }
        )

    def import_original(self, key):
        job = self.import_job(key)
        document = self.import_document(key)
        if document.security_inspection.get("indicators"):
            raise LLMError(403, "ORIGINAL_PDF_NOT_CLEARED_FOR_PREVIEW")
        if hashlib.sha256(job.source).hexdigest() != document.source_sha256:
            raise LLMError(409, "DOCUMENT_VERSION_CHANGED")
        return job.source

    async def cancel_import(self, key):
        job = self.import_job(key, "process")
        task = self.tasks.get(key)
        if task and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            if job.state not in {"CANCELLED", "ADOPTED"}:
                job.error = "PDF_IMPORT_CANCELLED"
                self.import_event(job, "CANCELLED")
        return self.import_status(key)

    def retry_import(self, key):
        job = self.import_job(key, "process")
        if job.state not in {"FAILED", "CANCELLED"} or job.attempt >= 3:
            raise LLMError(409, "PDF_IMPORT_RETRY_NOT_ALLOWED")
        job.attempt += 1
        job.error, job.document, job.preview_hash = None, None, None
        job.sections, job.chunks, job.processed, job.total = [], [], 0, 0
        job.detection = None
        self.import_event(job, "QUEUED")
        self.tasks[key] = asyncio.create_task(self.process_pdf(job))
        return self.import_status(key)

    async def adopt_pdf(self, key, confirmation):
        job = self.import_job(key, "review")
        if job.state == "ADOPTED":
            return self.status(job.assessment_id)
        if not confirmation.confirmed or confirmation.preview_sha256 != job.preview_hash:
            raise LLMError(409, "PDF_PREVIEW_CONFIRMATION_REQUIRED")
        # There is no approved partial-document release policy: fail closed.
        if job.state != "PREVIEW_AVAILABLE" or not job.document or not job.document.complete:
            raise LLMError(409, "PDF_INCOMPLETE_ADOPTION_BLOCKED")
        if (
            self.import_binding(job) != job.preview_hash
            or hashlib.sha256(job.source).hexdigest() != job.source_sha256
        ):
            raise LLMError(409, "DOCUMENT_VERSION_CHANGED")
        try:
            approval = await asyncio.to_thread(
                require_test_upload_approval, self.settings.pilot_document_dir, job.source_sha256
            )
        except (OSError, ValueError, KeyError, TypeError):
            raise LLMError(403, "PDF_OPERATOR_APPROVAL_REQUIRED") from None
        # Recheck ACL, deletion, double adoption and current catalog after I/O.
        job = self.import_job(key, "review")
        if job.state == "ADOPTED":
            return self.status(job.assessment_id)
        profile = self._creation_profile(job.request)
        if (
            content_digest(profile.model_dump()) != job.profile_hash
            or content_digest(approval.model_dump(mode="json")) != job.approval_hash
        ):
            raise LLMError(409, "REVIEW_DOCUMENT_OR_PROFILE_CHANGED")
        if confirmation.preview_sha256 != job.preview_hash or job.state != "PREVIEW_AVAILABLE":
            raise LLMError(409, "PDF_PREVIEW_CONFIRMATION_REQUIRED")
        if (
            self.import_binding(job) != job.preview_hash
            or hashlib.sha256(job.source).hexdigest() != job.source_sha256
        ):
            raise LLMError(409, "DOCUMENT_VERSION_CHANGED")
        document = job.document.model_copy(update={"analysis_id": str(uuid4())}, deep=True)
        record = self._create_record(job.request, profile, document)
        self.records[record["id"]].original_pdf = job.source
        job.summary = {
            "text_pages": sum(
                s == "TEXT_EXTRACTED"
                for s in job.document.security_inspection["page_status"].values()
            ),
            "complete": job.document.complete,
        }
        job.assessment_id = record["id"]
        self.import_event(job, "ADOPTED")
        # Ownership transfers to the case; the staging object retains metadata only.
        job.source, job.document, job.chunks, job.sections = b"", None, [], []
        return record

    async def delete_import(self, key):
        self.import_job(key, "delete")
        # Erasure requires delete permission, not an additional process grant.
        task = self.tasks.get(key)
        if task and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        self.pdf_imports.pop(key, None)
        self.tasks.pop(key, None)
        self.access.remove(key)
