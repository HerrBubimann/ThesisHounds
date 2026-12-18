"""Status projection of an already authorized, integrity-checked assessment."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from app.assessments.coverage import criterion_states
from app.assessments.state import assessment_state, review_phase

if TYPE_CHECKING:
    from app.assessments.record import Assessment
    from app.config import Settings
    from app.core.configuration import RuntimeConfig


def build_status(
    record: Assessment, settings: Settings, config: RuntimeConfig, *, analysis_complete: bool
) -> dict:
    # Explicit projection: no model/human text, findings, raw errors or draft.
    return {
        "id": record.id,
        "failure": record.failure.model_dump(mode="json") if record.failure else None,
        "mode": record.mode,
        "human_state": "HUMAN_REVIEW_SUBMITTED" if record.human else record.human_phase,
        "ai_phase": {
            "PENDING": "AI_REVIEW_PENDING",
            "RUNNING": "AI_REVIEW_IN_PROGRESS",
            "COMPLETED": "AI_REVIEW_COMPLETED",
            "FAILED": "AI_REVIEW_FAILED",
            "CANCELLED": "AI_REVIEW_CANCELLED",
        }[record.ai_state],
        "review_phase": review_phase(record),
        "storage": "VOLATILE_RAM_NO_RESTART_RECOVERY_NOT_TAMPER_PROOF",
        "human_import_pending": bool(record.human_import and not record.human),
        "release_prerequisites": {
            "human_review_submitted": bool(record.human_snapshot),
            "ai_review_completed": bool(record.ai_snapshot),
            "document_and_catalog_match": True,
            "human_release": record.ai_released,
        },
        "created_at": record.created_at.isoformat(),
        "expires_at": (
            record.created_at + timedelta(seconds=config.limits.retention_seconds)
        ).isoformat(),
        "updated_at": record.audit[-1]["at"] if record.audit else record.created_at.isoformat(),
        "state": assessment_state(record),
        "work_type": record.profile.work_type,
        "profile": record.profile.model_dump(),
        "document_id": record.document.document_id,
        "document_version": record.provenance_snapshot.get("document_version_sha256"),
        "source_sha256": record.document.source_sha256,
        "architecture": record.architecture,
        "criterion_execution": criterion_states(record.profile, record.ai, record.ai_state)
        if record.ai_released
        else {
            c.id: "FAILED"
            if record.ai_state in {"FAILED", "CANCELLED"}
            else "COMPLETED_EMBARGOED"
            if record.ai_state == "COMPLETED"
            else "PENDING"
            for c in record.profile.criteria
        },
        "human_completed": record.human is not None,
        "ai_state": record.ai_state,
        "ai_released": record.ai_released,
        "ai_execution_complete": record.ai_state == "COMPLETED",
        "analysis_complete": analysis_complete,
        "criteria_completed": len(record.ai) if record.ai_released else 0,
        "criteria_total": len(record.profile.criteria),
        "deployment_mode": settings.deployment_mode,
        "supervisor_preset": record.supervisor_preset,
        "public_research": False,
        "ai_scoring": False,
        "classification": record.classification,
        "document_classification": record.document.classification,
        "sperrvermerk_detected": record.document.sperrvermerk.detected,
        "program": record.program,
        "cohort": record.cohort,
        "institutional_rules": record.institutional_rules,
        "security": {
            "mode": settings.security_mode.value,
            "inference": settings.inference_label,
            "endpoint": str(settings.inference_base_url)
            if settings.inference_mode == "local_pilot"
            else "in-process://demo",
            "authorized_demo_models": [m.id for m in config.models.enabled()],
            "external_research": "DISABLED",
            "local_research": "PUBLIC_SNAPSHOTS_ONLY",
            "real_documents_allowed": False,
        },
    }
