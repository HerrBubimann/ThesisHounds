"""Local provenance snapshots. Configuration traceability is not exact reproducibility."""

import copy
import hashlib
import json
import os
import re

from app.schemas.domain import now


def content_digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def review_snapshot(record, origin, content, *, actor=None):
    """Serialized immutable value in the existing scoped RAM store, not archival proof."""
    from uuid import uuid4

    value = {
        "schema_version": "independent-review.v1",
        "review_id": str(uuid4()),
        "assessment_id": record.id,
        "origin": origin,
        "revision": 1,
        "document_id": record.document.document_id,
        "document_sha256": content_digest(record.document.model_dump(mode="json")),
        "document_version": content_digest(record.document.pages),
        "catalog_version": record.profile.version,
        "catalog_sha256": content_digest(record.profile.model_dump()),
        "actor": actor,
        "identity_verified": False,
        "submitted_at": now().isoformat(),
        "content": content,
        "storage": "VOLATILE_RAM_NO_RESTART_RECOVERY_NOT_TAMPER_PROOF",
    }
    value["integrity_sha256"] = content_digest(value)
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def snapshot(record, config):
    sha = os.getenv("THESISHOUNDS_GIT_SHA", "")
    return {
        "schema_version": "assessment-provenance.v1",
        "created_at": now().isoformat(),
        "analysis_id": record.id,
        "document_id": record.document.document_id,
        "document_version_sha256": content_digest(record.document.pages),
        "source_pdf_sha256": record.document.source_sha256,
        "extraction_version": record.document.extraction_version,
        "parser_version": record.document.parser_version,
        "imported_at": record.document.imported_at,
        "security_inspection_sha256": content_digest(record.document.security_inspection),
        "extraction_warnings": list(record.document.extraction_warnings),
        "catalog_id": record.profile.id,
        "catalog_version": record.profile.version,
        "catalog_status": record.profile.status,
        "catalog_sha256": content_digest(record.profile.model_dump()),
        "dhbw_guideline_snapshot": copy.deepcopy(record.institutional_rules),
        "academic_context": copy.deepcopy(record.academic_context),
        "supervisor_preset": record.supervisor_preset,
        "application_version": "0.2.0",
        "git_commit_sha": sha if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha) else None,
        "git_evidence": "OPERATOR_REPORTED_NOT_INDEPENDENTLY_VERIFIED"
        if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha)
        else "UNKNOWN",
        "working_tree_state": "UNKNOWN",
        "workflow_version": "scientific-review.v4",
        "architecture": record.architecture,
        "agent_configuration": config.agents.model_dump(),
        "execution_limits": config.limits.model_dump(),
        "exact_reproducibility": "NOT_GUARANTEED",
        "automatic_training": False,
        "retention": "SCOPED_IN_MEMORY_SAME_TTL_AS_ASSESSMENT_NO_RESTART_RECOVERY",
    }
