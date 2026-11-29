"""Released provenance projection; history is copied without changing its scope."""

from __future__ import annotations

import json
from copy import deepcopy

from app.assessments.provenance import content_digest
from app.assessments.record import Assessment
from app.assessments.report import combined_view
from app.evaluation.metrics import feedback_metrics


def build_provenance(record: Assessment, *, analysis_complete: bool) -> dict:
    flat = [v for f in record.ai for v in [f, *f.supplemental]]
    return {
        **record.provenance_snapshot,
        "classification": record.classification,
        "current_document_matches_snapshot": content_digest(record.document.pages)
        == record.provenance_snapshot["document_version_sha256"],
        "ai_state": record.ai_state,
        "analysis_complete": analysis_complete,
        "adaptive_planning": record.ai[0].provenance.get("adaptive_planning")
        if record.ai
        else None,
        "findings": [
            {
                "finding_id": f.finding_id,
                "criterion_id": f.criterion_id,
                "provenance": f.provenance,
                "context": f.context_trace,
                "performance": f.performance,
                "verification_status": f.verification_status,
                "verification_rounds": f.verification_rounds,
                "escalation": f.escalation,
            }
            for f in flat
        ],
        "research_sources": list(record.research_manifest),
        "combined_result": combined_view(record),
        "human_decisions": list(record.decisions),
        "initial_human_review": json.loads(record.human_snapshot),
        "independent_ai_review_id": json.loads(record.ai_snapshot)["review_id"],
        "human_decision_ledger": deepcopy(record.decision_ledger),
        "finding_feedback": list(record.finding_feedback),
        "feedback_evaluation": feedback_metrics(record.finding_feedback, record.ai),
        "academic_decisions": list(record.academic_decisions),
        "reviewer_notes": deepcopy(record.reviewer_notes),
        "method_confirmations": deepcopy(record.method_confirmations),
        "review_sessions": deepcopy(record.review_sessions),
        "document_security_decisions": list(record.security_decisions),
        "model_calls": record.budget.calls,
        "observed_tokens": record.budget.observed_tokens,
        "reserved_tokens": record.budget.reserved_tokens,
        "unknown_token_calls": record.budget.unknown_token_calls,
        "dynamic_agent_count": sum(f.origin == "ADAPTIVE" for f in flat),
        "verification_round_count": sum(len(f.verification_rounds) for f in flat),
        "cross_assessment_aggregation": "DISABLED_NO_ORGANIZATIONAL_APPROVAL",
    }
