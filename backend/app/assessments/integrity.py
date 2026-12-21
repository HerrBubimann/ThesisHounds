"""Live integrity checks and scoped review history; no cached authorization decisions."""

import json
from copy import deepcopy

from app.assessments.catalog import default_catalog
from app.assessments.diagnostics import ReviewFailure
from app.assessments.provenance import content_digest
from app.assessments.record import Assessment
from app.assessments.schemas import HumanReviewSubmission
from app.llm.errors import LLMError
from app.schemas.domain import now
from app.security.access_control import principal


def scientific_snapshot_payload(record) -> dict:
    """Content bound by ``scientific_snapshot_hash`` (layer-1/2 results only when present)."""
    payload = {
        "graph": record.evidence_graph.model_dump() if record.evidence_graph else None,
        "review": record.scientific_review,
        "quality_filter": record.quality_filter,
    }
    if record.s2_results:
        payload["s2_results"] = record.s2_results
    if getattr(record, "s1_results", None):
        payload["s1_results"] = record.s1_results
    return payload


def binding_data(record):
    return {
        "document": record.document.model_dump(mode="json"),
        "catalog": record.profile.model_dump(),
        "rules": record.institutional_rules,
        "academic_context": record.academic_context,
        "mode": record.mode,
    }


def binding(record):
    return content_digest(binding_data(record))


def validate_binding(record):
    binding = binding_data(record)
    if not record.confirmed_binding or content_digest(binding) != record.confirmed_binding:
        raise LLMError(409, "REVIEW_DOCUMENT_OR_PROFILE_CHANGED")
    previous = None
    for sequence, entry in enumerate(record.decision_ledger, 1):
        value = {k: v for k, v in entry.items() if k != "integrity_sha256"}
        if (
            entry["sequence"] != sequence
            or entry["previous_sha256"] != previous
            or entry["binding"] != record.confirmed_binding
            or content_digest(value) != entry["integrity_sha256"]
        ):
            raise LLMError(409, "LEDGER_INTEGRITY_FAILED")
        previous = entry["integrity_sha256"]
    if record.evidence_graph:
        record.evidence_graph.require_document(record.document)
    if (
        record.scientific_snapshot_hash
        and content_digest(scientific_snapshot_payload(record)) != record.scientific_snapshot_hash
    ):
        raise LLMError(409, "SCIENTIFIC_SNAPSHOT_INTEGRITY_FAILED")
    if not (record.human_snapshot or record.ai_snapshot):
        return
    # Reuse hashes only within this synchronous check; every request rechecks live content.
    document_sha256 = content_digest(binding["document"])
    catalog_sha256 = content_digest(binding["catalog"])
    for origin, serialized, content in (
        (
            "HUMAN_INITIAL_REVIEW",
            record.human_snapshot,
            record.human.model_dump() if record.human else None,
        ),
        (
            "AI_INDEPENDENT_REVIEW",
            record.ai_snapshot,
            [f.model_dump() for f in record.ai] if record.ai else None,
        ),
    ):
        if serialized:
            value = json.loads(serialized)
            integrity = value.pop("integrity_sha256")
            if content_digest(value) != integrity or content_digest(
                value["content"]
            ) != content_digest(content):
                raise LLMError(409, "INDEPENDENT_REVIEW_INTEGRITY_FAILED")
            if (
                value["assessment_id"] != record.id
                or value["origin"] != origin
                or value["document_sha256"] != document_sha256
                or value["catalog_sha256"] != catalog_sha256
            ):
                raise LLMError(409, "INDEPENDENT_REVIEW_BINDING_FAILED")


def validate_human(record, submission):
    # Revalidate at the service boundary too (model_copy does not validate updates).
    submission = HumanReviewSubmission.model_validate(submission.model_dump())
    actual = [c.criterion_id for c in submission.criteria]
    allowed = {c.id for c in record.profile.criteria}
    required = {c.id for c in record.profile.criteria if c.required}
    if len(actual) != len(set(actual)) or not required <= set(actual) <= allowed:
        raise LLMError(422, "Pflichtkriterien fehlen oder Kriterien sind ungültig.")
    try:
        default_catalog().validate_human_inputs(
            submission.question_answers, submission.catalog_criteria
        )
    except ValueError:
        raise LLMError(422, "HUMAN_CATALOG_INPUT_INVALID") from None
    return submission


def ledger(record, origin, content, *, store=None):
    previous = record.decision_ledger[-1]["integrity_sha256"] if record.decision_ledger else None
    entry = {
        "sequence": len(record.decision_ledger) + 1,
        "origin": origin,
        "actor": principal().subject,
        "identity_verified": False,
        "at": now().isoformat(),
        "binding": record.confirmed_binding,
        "previous_sha256": previous,
        "content": deepcopy(content),
    }
    entry["integrity_sha256"] = content_digest(entry)
    if store:
        store.append_decision(record.id, entry, len(record.decision_ledger))
    record.decision_ledger.append(entry)


def event(record: Assessment, action: str, *, failure: ReviewFailure | None = None):
    # Event metadata only. Human content remains in the scoped record, never a log.
    entry = {"sequence": len(record.audit) + 1, "action": action, "at": now().isoformat()}
    if failure:
        entry["failure"] = failure.model_dump(mode="json")
    record.audit.append(entry)
