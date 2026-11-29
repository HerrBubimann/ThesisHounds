"""Released findings and original text evidence; never a disclosure gate."""

from __future__ import annotations

from app.assessments.feedback import feedback_state
from app.assessments.record import Assessment
from app.assessments.schemas import AssessmentFinding
from app.llm.errors import LLMError
from app.services.document_intelligence import structure_document


def finding_view(record: Assessment, finding: AssessmentFinding) -> dict:
    decisions = [d for d in record.decisions if d["criterion_id"] == finding.criterion_id]
    status = "PENDING"
    if decisions:
        decision = decisions[-1]
        approved = set(decision.get("include_finding_ids", []))
        if decision["include_ai_finding"]:
            primary = next(f for f in record.ai if f.criterion_id == finding.criterion_id)
            approved.add(primary.finding_id)
        status = "ACCEPTED" if finding.finding_id in approved else "REJECTED"
    return {
        **finding.model_dump(exclude={"supplemental"}),
        "human_approval": status,
        "information_origins": {
            "description": "UNVERIFIED_FINDING_PROPOSAL",
            "rationale": "MODEL_INTERPRETATION",
            "evidence_status": "DETERMINISTIC_CHECK",
            "human_approval": "HUMAN_CONFIRMED" if status != "PENDING" else "PENDING",
        },
        "feedback_history": [
            e for e in record.finding_feedback if e["finding_id"] == finding.finding_id
        ],
        "human_feedback_state": feedback_state(record, finding.finding_id),
        "supplemental": [finding_view(record, f) for f in finding.supplemental],
    }


def build_evidence(record: Assessment, finding_id: str) -> dict:
    assessment_id = record.id
    findings = [v for f in record.ai for v in [f, *f.supplemental]]
    finding = next((f for f in findings if f.finding_id == finding_id), None)
    if finding is None or finding.assessment_id != assessment_id:
        raise LLMError(404, "Befund nicht gefunden.")
    structure = structure_document(record.document)
    block = structure.locate(finding.page, finding.quote)
    page_text = record.document.pages.get(finding.page or 0, "")
    matched = bool(
        finding.evidence_status == "QUOTE_MATCHED"
        and finding.quote.strip()
        and page_text.count(finding.quote) == 1
    )
    start = page_text.index(finding.quote) if matched else None
    end = start + len(finding.quote) if matched else None
    return {
        "finding": finding_view(record, finding),
        "matched": matched,
        "page": finding.page if matched else None,
        "chapter": block.chapter if matched and block else None,
        "block_id": block.id if matched and block else None,
        "original_text": block.text
        if matched and block
        else page_text[max(0, start - 200) : end + 200]
        if matched
        else None,
        "quote": finding.quote if matched else None,
        "source_start": start,
        "source_end": end,
        "extraction_warnings": structure.warnings,
        "classification": record.classification,
        "document_id": record.document.document_id,
        "document_version": record.provenance_snapshot["document_version_sha256"],
        "source_sha256": record.document.source_sha256,
    }
