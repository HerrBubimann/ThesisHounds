"""Live integrity checks and scoped review history; no cached authorization decisions."""

import json
from copy import deepcopy

from app.assessments.catalog import default_catalog
from app.assessments.diagnostics import ReviewFailure
from app.assessments.provenance import content_digest
from app.assessments.record import Assessment
from app.assessments.schemas import HumanReviewSubmission
from app.assessments.state import TerminalState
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


# Recorded human acts and the ledger entries they must match one to one.
_LEDGER_BACKED = {
    "DISCUSSION": "discussion",
    "HUMAN_ACADEMIC_DECISION": "academic_decisions",
    "HUMAN_DOCUMENT_SECURITY_REVIEW": "security_decisions",
    "HUMAN_FINAL_REVIEW": "decisions",
    "HUMAN_FINDING_FEEDBACK": "finding_feedback",
    "HUMAN_METHOD_CONFIRMATION": "method_confirmations",
    "HUMAN_REVIEWER_NOTE": "reviewer_notes",
}


def release_proof(record) -> dict:
    """What a release approves: both frozen reviews and the scientific evidence state."""
    return {
        "human_snapshot_sha256": content_digest(record.human_snapshot),
        "ai_snapshot_sha256": content_digest(record.ai_snapshot),
        "scientific_snapshot_sha256": record.scientific_snapshot_hash,
    }


def require_ledgered_ai_review(record) -> None:
    """The snapshot to be released is the one recorded when the AI review completed."""
    if content_digest(record.ai_snapshot) not in [
        e["content"].get("snapshot_sha256")
        for e in record.decision_ledger
        if e["origin"] == "AI_INDEPENDENT_REVIEW"
    ]:
        raise LLMError(409, "LEDGER_STATE_MISMATCH")


def ai_review_entry(ai_snapshot: str) -> dict:
    return {
        "review_id": json.loads(ai_snapshot)["review_id"],
        "snapshot_sha256": content_digest(ai_snapshot),
    }


def validate_ledger_evidence(record, store=None):
    """No effective release, decision or finalization without its ledger entry.

    Detects lost, removed or bypassed entries, also at the end of the chain. This is no
    protection against code that can write the record, the ledger and the store alike.
    """
    if store is not None:
        last = record.decision_ledger[-1]["integrity_sha256"] if record.decision_ledger else None
        if store.decision_head(record.id) != (len(record.decision_ledger), last):
            raise LLMError(409, "LEDGER_HEAD_MISMATCH")
    entries: dict[str, list] = {}
    for entry in record.decision_ledger:
        entries.setdefault(entry["origin"], []).append(entry["content"])
    for origin, attribute in _LEDGER_BACKED.items():
        recorded = entries.get(origin, [])
        if origin == "HUMAN_FINAL_REVIEW":
            recorded = [content["decision"] for content in recorded]
        if content_digest(recorded) != content_digest(getattr(record, attribute)):
            raise LLMError(409, "LEDGER_STATE_MISMATCH")
    if record.human_snapshot and content_digest(record.human_snapshot) not in [
        content.get("snapshot_sha256") for content in entries.get("HUMAN_INITIAL_REVIEW", [])
    ]:
        raise LLMError(409, "LEDGER_STATE_MISMATCH")
    if record.ai_released and entries.get("AI_RELEASE", [None])[-1] != release_proof(record):
        raise LLMError(409, "LEDGER_STATE_MISMATCH")
    if "AI_RELEASE" in entries and not record.ai_released:
        raise LLMError(409, "LEDGER_STATE_MISMATCH")
    # In both directions: an approved case can neither be faked nor silently reopened.
    approved = [e["origin"] for e in record.decision_ledger[-1:]] == ["FINAL_HUMAN_APPROVAL"]
    if (record.terminal == TerminalState.FINALIZED) != approved:
        raise LLMError(409, "LEDGER_STATE_MISMATCH")


def validate_binding(record, store=None):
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
    if record.human_snapshot or record.ai_snapshot:
        _validate_snapshots(record, binding)
    validate_ledger_evidence(record, store)


def _validate_snapshots(record, binding):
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
