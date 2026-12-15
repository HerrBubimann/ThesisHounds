"""Comparison projection of independently completed and released reviews."""

from __future__ import annotations

from copy import deepcopy

from app.assessments.comparison import compare
from app.assessments.coverage import assessment_coverage, criterion_states, review_worklist
from app.assessments.evidence_view import finding_view
from app.assessments.record import Assessment
from app.assessments.report import combined_view
from app.assessments.routine_checks import inventory
from app.assessments.scientific_consistency import consistency_map
from app.assessments.workspace_view import build_workspace
from app.evaluation.metrics import feedback_metrics
from app.security.injection_detection import detect_injection
from app.services.document_intelligence import structure_document


def build_comparison(record: Assessment, citations: dict) -> dict:
    human = {c.criterion_id: c for c in record.human.criteria}
    ai = {f.criterion_id: f for f in record.ai}
    states = criterion_states(record.profile, record.ai, record.ai_state)
    coverage = assessment_coverage(record, citations)
    return {
        "criteria": [
            {
                "criterion_id": c.id,
                "status": compare(human[c.id], ai[c.id])
                if c.id in ai and c.id in human
                else "AI_ADDITIONAL_FINDING"
                if c.id in ai
                else "HUMAN_ADDITIONAL_FINDING"
                if c.id in human
                else "NOT_ASSESSABLE",
                "agreement_basis": "COARSE_CATEGORY_ONLY_NOT_SEMANTIC_OR_QUALITY_PROOF",
                "semantic_agreement": "NOT_ESTABLISHED",
                "ai_state": states[c.id],
                "human": human[c.id].model_dump() if c.id in human else None,
                "ai": finding_view(record, ai[c.id]) if c.id in ai else None,
                "supporting_evidence": deepcopy(ai[c.id].supporting_evidence) if c.id in ai else [],
                "counterevidence": deepcopy(ai[c.id].contradicting_evidence) if c.id in ai else [],
                "guideline_source": c.source,
                "open_questions": list(ai[c.id].open_questions) if c.id in ai else [],
            }
            for c in record.profile.criteria
        ],
        "security_signals": detect_injection("\n".join(record.document.pages.values())),
        "routine_checks": inventory(record.document),
        "source_checks": {**citations, "citations": citations["references"]},
        "decisions": list(record.decisions),
        "discussion": list(record.discussion),
        "audit": list(record.audit),
        "classification": record.classification,
        "coverage": coverage,
        "review_worklist": review_worklist(record, coverage),
        "finding_feedback": list(record.finding_feedback),
        "language_checks": list(record.language_checks),
        "combined_result": combined_view(record),
        "retrieval_comparison": deepcopy(
            record.review_bundle["results"]["retrieval"] if record.review_bundle else {}
        ),
        "citation_style": deepcopy(
            record.review_bundle["results"]["citation_style"] if record.review_bundle else {}
        ),
        "scientific_consistency": consistency_map(
            record.document, structure_document(record.document), record.ai
        ),
        "feedback_evaluation": feedback_metrics(record.finding_feedback, record.ai),
        "reviewer_workspace": build_workspace(record),
    }
