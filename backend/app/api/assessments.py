"""Explicit projections prevent independent review contents leaking through status APIs."""

import asyncio
import hashlib
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.assessments.catalog_import import (
    CatalogDraft,
    CatalogDraftUpdate,
    CatalogImportRequest,
)
from app.assessments.catalog_responses import PilotCatalogResponse, RulesResponse
from app.assessments.finding_interfaces import (
    CockpitFilterPackage,
    ProseDraftPayload,
    ProseDraftRequest,
    ProseDraftRevisionRequest,
    ProseDraftRevisionResponse,
)
from app.assessments.human_import import extract_review
from app.assessments.pdf_import import PDFImportConfirmation, PDFImportRequest, PDFImportResponse
from app.assessments.profile_registry import AssessmentProfile
from app.assessments.responses import (
    AssessmentReportResponse,
    AssessmentStatusResponse,
    AssessmentSummaryResponse,
)
from app.assessments.review_responses import (
    AcademicChecksResponse,
    AcademicDecisionResponse,
    ComparisonResponse,
    CriterionDecisionResponse,
    DecisionHistoryResponse,
    DiscardImportResponse,
    DiscussionResponse,
    DocumentSecurityResponse,
    EmptyResponse,
    EvidenceResponse,
    FeedbackResponse,
    HumanAidInputSummary,
    HumanAidsResponse,
    HumanImportResponse,
    HumanQuestionsResponse,
    HumanReviewResponse,
    MethodCatalogResponse,
    MethodConfirmationResponse,
    ProvenanceResponse,
    ReviewerNoteResponse,
    ReviewTimeResponse,
    S1ResultsResponse,
    S2ResultsResponse,
    ScientificEvidenceResponse,
)
from app.assessments.rubric_understanding import (
    AcademicContext,
    AssessmentContextResponse,
    ContextApproval,
    assessment_context_view,
    prepare_context,
)
from app.assessments.schemas import (
    AcademicDecision,
    AssessmentRequest,
    CriterionDecision,
    DiscussionRequest,
    DocumentSecurityDecision,
    ExplicitRelease,
    FindingFeedback,
    HumanAidInputs,
    HumanReviewImport,
    HumanReviewSubmission,
    MethodConfirmation,
    ReviewerNote,
    ReviewerTimeAction,
)
from app.knowledge.importer import ImportRejected
from app.llm.errors import LLMError
from app.services.document_store import (
    Document,
    load_pilot_preview,
    pilot_documents,
)
from app.workflows.assessment_workflow import AssessmentWorkflow

router = APIRouter(prefix="/api/v1/assessments", tags=["Synthetic assessment MVP"])


def get_assessments(request: Request) -> AssessmentWorkflow:
    return request.app.state.runtime.assessments


Dependency = Annotated[AssessmentWorkflow, Depends(get_assessments)]


class RulesPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    program: Literal["data_science_ai", "wirtschaftsinformatik"]
    cohort: str = Field(pattern=r"^(DS|WI)(23|24|25)$")
    work_type: Literal["PA1", "PA2", "BA"]


@router.get("", response_model=list[AssessmentSummaryResponse])
async def listing(service: Dependency):
    """ACL-filtered metadata only, including while independent contents are embargoed."""
    service.cleanup()
    rows = []
    fields = (
        "id",
        "state",
        "created_at",
        "updated_at",
        "work_type",
        "document_id",
        "program",
        "cohort",
        "classification",
        "human_completed",
        "ai_state",
        "ai_released",
    )
    for key in list(service.records):
        if service.access.allows(key):
            error = None
            try:
                row = service.status(key, include_analysis=False)
            except LLMError as exc:
                # One inconsistent case must stay visible and must not hide all others.
                if exc.status_code != 409:
                    raise
                error, row = exc.detail, service.unverified_status(key)
            rows.append({**{name: row[name] for name in fields}, "integrity_error": error})
    return sorted(rows, key=lambda row: row["created_at"], reverse=True)


@router.post("/rules-preview", response_model=RulesResponse, response_model_exclude_unset=True)
async def rules_preview(payload: RulesPreview, service: Dependency):
    return service.academic.rules(payload.program, payload.cohort, payload.work_type)


@router.get("/methods", response_model=MethodCatalogResponse)
async def method_catalog(service: Dependency):
    """Single canonical S4 method list readable by Cockpit & Intake (A3-20, no case data)."""
    entries = service.methods.catalog_list()
    return {
        "schema_version": "method-catalog.v1",
        "registry_version": service.methods.version,
        "methods": entries,
        "all_draft_unapproved": all(e["approval_status"] != "APPROVED" for e in entries),
    }


@router.get(
    "/pilot-documents", response_model=PilotCatalogResponse, response_model_exclude_unset=True
)
async def registered_documents(service: Dependency):
    try:
        return {
            "documents": await asyncio.to_thread(
                pilot_documents, service.settings.pilot_document_dir
            ),
            "profile_id": service.settings.pilot_profile_id,
            "inference_mode": service.settings.inference_mode,
        }
    except (OSError, ValueError, KeyError, TypeError):
        raise LLMError(503, "PILOT_CATALOG_UNAVAILABLE_OR_CHANGED") from None


@router.get("/profiles", response_model=list[AssessmentProfile], response_model_exclude_unset=True)
async def profiles(service: Dependency):
    return [
        p.model_dump()
        for p in service.profiles.profiles.values()
        if p.data_classification == "PUBLIC" and p.status != "CANDIDATE"
    ]


@router.post("", status_code=201, response_model=AssessmentStatusResponse)
async def create(payload: AssessmentRequest, service: Dependency):
    return await service.create_async(payload)


@router.post("/pdf-imports", status_code=202, response_model=PDFImportResponse)
async def upload_pdf(payload: PDFImportRequest, service: Dependency):
    return await service.upload_pdf(payload)


@router.get("/pdf-imports/{import_id}", response_model=PDFImportResponse)
async def pdf_import_status(import_id: UUID, service: Dependency):
    return service.import_status(str(import_id))


@router.get("/pdf-imports/{import_id}/document", response_model=Document)
async def pdf_import_document(import_id: UUID, service: Dependency):
    return service.import_document(str(import_id))


@router.get(
    "/pdf-imports/{import_id}/original-pdf",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
async def pdf_import_original(import_id: UUID, service: Dependency):
    return Response(
        service.import_original(str(import_id)),
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="review-document.pdf"'},
    )


@router.post("/pdf-imports/{import_id}/cancel", response_model=PDFImportResponse)
async def cancel_pdf_import(import_id: UUID, service: Dependency):
    return await service.cancel_import(str(import_id))


@router.post("/pdf-imports/{import_id}/retry", response_model=PDFImportResponse)
async def retry_pdf_import(import_id: UUID, service: Dependency):
    return service.retry_import(str(import_id))


@router.post("/pdf-imports/{import_id}/adopt", response_model=AssessmentStatusResponse)
async def adopt_pdf_import(import_id: UUID, payload: PDFImportConfirmation, service: Dependency):
    return await service.adopt_pdf(str(import_id), payload)


@router.delete("/pdf-imports/{import_id}", status_code=204)
async def delete_pdf_import(import_id: UUID, service: Dependency):
    await service.delete_import(str(import_id))


@router.post("/academic-context/template", response_model=AcademicContext)
async def academic_context_template(payload: AssessmentRequest, service: Dependency):
    profile = service._creation_profile(payload)
    return prepare_context(profile, payload.program, payload.cohort)


@router.post("/academic-context/approve", response_model=ContextApproval)
async def academic_context_approve(payload: AcademicContext, service: Dependency):
    # Permission is checked before looking up any operator configuration.
    from app.security.access_control import principal

    if "approve_rubric" not in principal().permissions:
        raise LLMError(403, "RUBRIC_APPROVAL_NOT_AUTHORIZED")
    try:
        profile = service.profiles.get(payload.profile_id, payload.work_type)
        return await asyncio.to_thread(service.academic_contexts.approve, payload, profile)
    except (OSError, ValueError, KeyError, TypeError):
        raise LLMError(409, "ACADEMIC_CONTEXT_NOT_APPROVED_OR_CHANGED") from None


@router.get("/{assessment_id}", response_model=AssessmentStatusResponse)
async def status(assessment_id: UUID, service: Dependency):
    return service.status(str(assessment_id))


@router.get("/{assessment_id}/academic-context", response_model=AssessmentContextResponse)
async def academic_context(assessment_id: UUID, service: Dependency):
    record = service.get(str(assessment_id))
    return assessment_context_view(record.academic_context, record.profile)


@router.get("/{assessment_id}/document", response_model=Document, response_model_exclude_unset=True)
async def document(assessment_id: UUID, service: Dependency):
    return service.get(str(assessment_id)).document.model_dump()


@router.get(
    "/{assessment_id}/original-pdf",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
async def original_pdf(assessment_id: UUID, service: Dependency):
    record = service.get(str(assessment_id))
    document = record.document.model_copy(deep=True)
    if record.original_pdf:
        if hashlib.sha256(record.original_pdf).hexdigest() != document.source_sha256:
            raise LLMError(409, "DOCUMENT_VERSION_CHANGED")
        if document.security_inspection.get("indicators"):
            raise LLMError(403, "ORIGINAL_PDF_NOT_CLEARED_FOR_PREVIEW")
        return Response(
            record.original_pdf,
            media_type="application/pdf",
            headers={"Content-Disposition": 'inline; filename="review-document.pdf"'},
        )
    if not document.source_sha256 or not service.settings.pilot_document_dir:
        raise LLMError(404, "ORIGINAL_PDF_NOT_AVAILABLE")
    try:
        # No PDF links, scripts or other suspicious objects reach the browser renderer.
        # No client-controlled filename, URL, classification or approval is accepted.
        data = await asyncio.to_thread(
            load_pilot_preview, service.settings.pilot_document_dir, document
        )
    except (OSError, ValueError, KeyError, TypeError):
        raise LLMError(403, "ORIGINAL_PDF_NOT_CLEARED_FOR_PREVIEW") from None
    # File I/O yielded control: deletion, ACL changes and live document changes must win.
    if service.get(str(assessment_id)).document != document:
        raise LLMError(409, "DOCUMENT_VERSION_CHANGED")
    return Response(
        data,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="review-document.pdf"'},
    )


@router.get(
    "/{assessment_id}/academic-checks",
    response_model=AcademicChecksResponse,
    response_model_exclude_unset=True,
)
async def academic_checks(assessment_id: UUID, service: Dependency):
    return service.academic_checks(str(assessment_id))


@router.post(
    "/{assessment_id}/academic-decisions",
    response_model=AcademicDecisionResponse,
    response_model_exclude_unset=True,
)
async def academic_decide(assessment_id: UUID, payload: AcademicDecision, service: Dependency):
    return service.academic_decide(str(assessment_id), payload)


@router.post("/{assessment_id}/human-review", response_model=AssessmentStatusResponse)
async def human_review(assessment_id: UUID, payload: HumanReviewSubmission, service: Dependency):
    return service.submit_human(str(assessment_id), payload)


@router.get(
    "/{assessment_id}/human-review",
    response_model=HumanReviewResponse,
    response_model_exclude_unset=True,
)
async def original_human_review(assessment_id: UUID, service: Dependency):
    return service.human_review(str(assessment_id))


@router.post("/{assessment_id}/human-review/start", response_model=AssessmentStatusResponse)
async def begin_human_review(assessment_id: UUID, service: Dependency):
    return service.begin_human(str(assessment_id))


@router.post(
    "/{assessment_id}/human-review/import-preview",
    response_model=HumanImportResponse,
    response_model_exclude_unset=True,
)
async def import_human_review(assessment_id: UUID, payload: HumanReviewImport, service: Dependency):
    service.access.require(str(assessment_id), "review")
    record = service.get(str(assessment_id))
    service.writable(record)
    if record.human:
        raise LLMError(409, "INITIAL_REVIEW_ALREADY_SUBMITTED")
    binding = record.confirmed_binding
    try:
        preview = await asyncio.to_thread(
            extract_review, payload, record.profile.model_copy(deep=True)
        )
    except ImportRejected:
        raise LLMError(422, "LOCAL_REVIEW_IMPORT_REJECTED") from None
    # Extraction yields control: recheck deletion, finalization and source binding.
    if service.get(str(assessment_id)).confirmed_binding != binding:
        raise LLMError(409, "REVIEW_DOCUMENT_OR_PROFILE_CHANGED")
    return service.import_human(str(assessment_id), preview)


@router.get(
    "/{assessment_id}/decision-ledger",
    response_model=DecisionHistoryResponse,
    response_model_exclude_unset=True,
)
async def decision_ledger(assessment_id: UUID, service: Dependency):
    return service.decision_history(str(assessment_id))


@router.get(
    "/{assessment_id}/human-review/import-preview",
    response_model=HumanImportResponse | EmptyResponse,
    response_model_exclude_unset=True,
)
async def human_import_preview(assessment_id: UUID, service: Dependency):
    return service.human_import_preview(str(assessment_id))


@router.delete(
    "/{assessment_id}/human-review/import-preview",
    response_model=DiscardImportResponse,
    response_model_exclude_unset=True,
)
async def discard_human_import(assessment_id: UUID, service: Dependency):
    return service.discard_human_import(str(assessment_id))


@router.post("/{assessment_id}/catalog-import-preview", response_model=CatalogDraft)
async def import_catalog(assessment_id: UUID, payload: CatalogImportRequest, service: Dependency):
    """Optional reviewer reference catalog; stays a per-case DRAFT and never reaches the AI."""
    return await service.import_catalog(str(assessment_id), payload)


@router.get(
    "/{assessment_id}/catalog-import-preview",
    response_model=CatalogDraft | EmptyResponse,
    response_model_exclude_unset=True,
)
async def catalog_draft(assessment_id: UUID, service: Dependency):
    return service.catalog_draft(str(assessment_id))


@router.post("/{assessment_id}/catalog-import-preview/edits", response_model=CatalogDraft)
async def update_catalog_draft(
    assessment_id: UUID, payload: CatalogDraftUpdate, service: Dependency
):
    return service.update_catalog_draft(str(assessment_id), payload)


@router.delete("/{assessment_id}/catalog-import-preview", response_model=DiscardImportResponse)
async def discard_catalog_draft(assessment_id: UUID, service: Dependency):
    return service.discard_catalog_draft(str(assessment_id))


@router.post("/{assessment_id}/ai-review", status_code=202, response_model=AssessmentStatusResponse)
async def ai_review(assessment_id: UUID, service: Dependency):
    return service.start_ai(str(assessment_id))


@router.post("/{assessment_id}/release", response_model=AssessmentStatusResponse)
async def release(assessment_id: UUID, payload: ExplicitRelease, service: Dependency):
    return service.release_ai(str(assessment_id))


@router.get(
    "/{assessment_id}/comparison",
    response_model=ComparisonResponse,
    response_model_exclude_unset=True,
)
async def comparison(assessment_id: UUID, service: Dependency):
    return service.comparison(str(assessment_id))


@router.get(
    "/{assessment_id}/scientific-evidence",
    response_model=ScientificEvidenceResponse,
)
async def scientific_evidence(assessment_id: UUID, service: Dependency):
    return service.scientific_evidence(str(assessment_id))


@router.get("/{assessment_id}/s1-results", response_model=S1ResultsResponse)
async def s1_results(assessment_id: UUID, service: Dependency):
    """Layer-1 results stored by the independent review; embargoed until release (read-only)."""
    return service.s1_results(str(assessment_id))


@router.get("/{assessment_id}/human-questions", response_model=HumanQuestionsResponse)
async def human_questions(assessment_id: UUID, service: Dependency):
    """The 13 human-only catalog questions and 18 criteria (static catalog text, no AI)."""
    return service.human_questions(str(assessment_id))


@router.put("/{assessment_id}/human-aids/inputs", response_model=HumanAidInputSummary)
async def human_aid_inputs(assessment_id: UUID, payload: HumanAidInputs, service: Dependency):
    """Store reviewer material for the MENSCH aids; never an AI or rule input."""
    return service.store_human_aid_inputs(str(assessment_id), payload)


@router.get("/{assessment_id}/human-aids", response_model=HumanAidsResponse)
async def human_aids(assessment_id: UUID, service: Dependency):
    """Deterministic hints for MENSCH questions; embargoed until release."""
    return service.human_aids(str(assessment_id))


@router.get(
    "/{assessment_id}/s2-results",
    response_model=S2ResultsResponse,
)
async def s2_results(assessment_id: UUID, service: Dependency):
    return service.s2_results_view(str(assessment_id))


@router.get(
    "/{assessment_id}/quality-filter",
    response_model=CockpitFilterPackage,
)
async def quality_filter(assessment_id: UUID, service: Dependency):
    return service.quality_filter_view(str(assessment_id))


@router.get(
    "/{assessment_id}/prose-draft",
    response_model=ProseDraftPayload,
)
async def get_prose_draft(assessment_id: UUID, service: Dependency):
    return service.prose_draft_view(str(assessment_id))


@router.post(
    "/{assessment_id}/prose-draft",
    response_model=ProseDraftPayload,
)
async def create_prose_draft(assessment_id: UUID, payload: ProseDraftRequest, service: Dependency):
    return await service.create_prose_draft(str(assessment_id), payload)


@router.post(
    "/{assessment_id}/prose-draft/revisions",
    response_model=ProseDraftRevisionResponse,
)
async def save_prose_draft_revision(
    assessment_id: UUID, payload: ProseDraftRevisionRequest, service: Dependency
):
    return service.save_prose_draft_revision(str(assessment_id), payload)


@router.get(
    "/{assessment_id}/provenance",
    response_model=ProvenanceResponse,
    response_model_exclude_unset=True,
)
async def provenance(assessment_id: UUID, service: Dependency):
    return service.provenance(str(assessment_id))


@router.post(
    "/{assessment_id}/finding-feedback",
    response_model=FeedbackResponse,
    response_model_exclude_unset=True,
)
async def finding_feedback(assessment_id: UUID, payload: FindingFeedback, service: Dependency):
    return service.feedback(str(assessment_id), payload)


@router.post(
    "/{assessment_id}/reviewer-notes",
    response_model=ReviewerNoteResponse,
    response_model_exclude_unset=True,
)
async def reviewer_notes(assessment_id: UUID, payload: ReviewerNote, service: Dependency):
    return service.reviewer_note(str(assessment_id), payload)


@router.post(
    "/{assessment_id}/review-methods",
    response_model=MethodConfirmationResponse,
    response_model_exclude_unset=True,
)
async def review_methods(assessment_id: UUID, payload: MethodConfirmation, service: Dependency):
    return service.confirm_method(str(assessment_id), payload)


@router.post(
    "/{assessment_id}/reviewer-time",
    response_model=ReviewTimeResponse,
    response_model_exclude_unset=True,
)
async def reviewer_time(assessment_id: UUID, payload: ReviewerTimeAction, service: Dependency):
    return service.reviewer_time(str(assessment_id), payload)


@router.get(
    "/{assessment_id}/document-security",
    response_model=DocumentSecurityResponse,
    response_model_exclude_unset=True,
)
async def document_security(assessment_id: UUID, service: Dependency):
    return service.security_findings(str(assessment_id))


@router.post(
    "/{assessment_id}/document-security/review",
    response_model=DocumentSecurityResponse,
    response_model_exclude_unset=True,
)
async def review_document_security(
    assessment_id: UUID, payload: DocumentSecurityDecision, service: Dependency
):
    return service.review_security(str(assessment_id), payload)


@router.post(
    "/{assessment_id}/discussion",
    response_model=DiscussionResponse,
    response_model_exclude_unset=True,
)
async def discussion(assessment_id: UUID, payload: DiscussionRequest, service: Dependency):
    return await service.discuss(str(assessment_id), payload)


@router.get(
    "/{assessment_id}/findings/{finding_id}/evidence",
    response_model=EvidenceResponse,
    response_model_exclude_unset=True,
)
async def evidence(assessment_id: UUID, finding_id: UUID, service: Dependency):
    return service.evidence(str(assessment_id), str(finding_id))


@router.post(
    "/{assessment_id}/decisions",
    response_model=CriterionDecisionResponse,
    response_model_exclude_unset=True,
)
async def decide(assessment_id: UUID, payload: CriterionDecision, service: Dependency):
    return service.decide(str(assessment_id), payload)


@router.get(
    "/{assessment_id}/decisions",
    response_model=list[CriterionDecisionResponse],
    response_model_exclude_unset=True,
)
async def decision_entries(assessment_id: UUID, service: Dependency):
    return service.decision_entries(str(assessment_id))


@router.post("/{assessment_id}/manual-review", response_model=AssessmentStatusResponse)
async def manual_review(assessment_id: UUID, payload: ExplicitRelease, service: Dependency):
    return service.acknowledge_manual_review(str(assessment_id))


@router.get("/{assessment_id}/draft", response_model=AssessmentReportResponse)
async def draft(assessment_id: UUID, service: Dependency):
    return service.draft(str(assessment_id))


@router.post("/{assessment_id}/finalize", response_model=AssessmentReportResponse)
async def finalize(assessment_id: UUID, payload: ExplicitRelease, service: Dependency):
    return service.finalize(str(assessment_id))


@router.post("/{assessment_id}/cancel", response_model=AssessmentStatusResponse)
async def cancel(assessment_id: UUID, service: Dependency):
    return await service.cancel(str(assessment_id))


@router.delete("/{assessment_id}", status_code=204)
async def delete(assessment_id: UUID, service: Dependency) -> None:
    await service.delete(str(assessment_id))
