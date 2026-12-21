"""Released provenance projection; history is copied without changing its scope."""

from __future__ import annotations

import json
from copy import deepcopy

from app.assessments.provenance import content_digest
from app.assessments.record import Assessment
from app.assessments.report import combined_view
from app.evaluation.metrics import feedback_metrics


def _s2_summary(s2_results: dict) -> dict | None:
    if not s2_results:
        return None
    agents = s2_results.get("agents") or []
    return {
        "schema_version": s2_results.get("schema_version"),
        "layer_version": s2_results.get("layer_version"),
        "status": s2_results.get("status"),
        "model_id": s2_results.get("model_id"),
        "manufacturer": s2_results.get("manufacturer"),
        "research_core_source": s2_results.get("research_core_source"),
        "model_calls": s2_results.get("model_calls", 0),
        "findings_count": len(s2_results.get("findings") or []),
        "graph_edges_count": len(s2_results.get("graph_edges") or []),
        "agent_statuses": {a["module"]: a["status"] for a in agents if "module" in a},
    }


def _quality_filter_summary(quality_filter: dict, prose_draft: dict | None) -> dict | None:
    if not quality_filter:
        return None
    proto = quality_filter.get("audit_protocol") or {}
    panel = quality_filter.get("panel_report") or {}
    return {
        "schema_version": quality_filter.get("schema_version"),
        "relevance_rule_version": proto.get("relevance_rule_version"),
        "total_raw_findings": proto.get("total_raw_findings", 0),
        "gate1_passed": proto.get("gate1_passed", 0),
        "gate1_rejected": proto.get("gate1_rejected", 0),
        "gate2_routed": proto.get("gate2_routed", 0),
        "gate2_verified": proto.get("gate2_verified", 0),
        "gate2_challenged": proto.get("gate2_challenged", 0),
        "gate2_stopped": proto.get("gate2_stopped", 0),
        "gate2_unavailable": proto.get("gate2_unavailable", 0),
        "gate3_merged_duplicates": proto.get("gate3_merged_duplicates", 0),
        "gate3_conflicts_marked": proto.get("gate3_conflicts_marked", 0),
        "nli_status": proto.get("nli_status"),
        "panel_enabled": bool(panel.get("enabled", False)),
        "prose_draft_mode": prose_draft.get("mode") if prose_draft else None,
    }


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
        "s2_run_summary": _s2_summary(record.s2_results),
        "quality_filter_summary": _quality_filter_summary(
            record.quality_filter, record.prose_draft or None
        ),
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
