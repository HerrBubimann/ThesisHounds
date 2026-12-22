"""Reviewer notes and explicit sessions; workflow callers enforce ACL and disclosure gates."""

import time
from copy import deepcopy
from typing import Any
from uuid import uuid4

from app.assessments.data import ReviewerNoteEntry, ReviewSession, ReviewTimeSummary
from app.assessments.integrity import event, ledger
from app.assessments.record import Assessment
from app.assessments.revisions import require_revision
from app.assessments.schemas import ReviewerNote, ReviewerTimeAction
from app.llm.errors import LLMError
from app.schemas.domain import now
from app.security.access_control import principal
from app.security.classification import combine


def add_note(
    record: Assessment, note: ReviewerNote, questions: list[dict[str, Any]], *, store=None
) -> ReviewerNoteEntry:
    # Direct service calls and model_copy updates must obey the same input contract as HTTP.
    note = ReviewerNote.model_validate(note.model_dump())
    if len(record.reviewer_notes) >= 100:
        raise LLMError(429, "REVIEWER_NOTE_LIMIT")
    if note.criterion_id not in {c.id for c in record.profile.criteria}:
        raise LLMError(422, "REVIEWER_NOTE_CRITERION_DENIED")
    previous = next((n for n in reversed(record.reviewer_notes) if n["id"] == note.note_id), None)
    if note.note_id and (previous is None or previous["criterion_id"] != note.criterion_id):
        raise LLMError(422, "REVIEWER_NOTE_REVISION_DENIED")
    require_revision(note.expected_revision, previous["revision"] if previous else 0)
    if note.finding_id and not any(
        f.finding_id == note.finding_id and f.criterion_id == note.criterion_id
        for p in record.ai
        for f in [p, *p.supplemental]
    ):
        raise LLMError(422, "REVIEWER_NOTE_FINDING_DENIED")
    by_id = {q["id"]: q for q in questions}
    if note.question_id and (
        note.question_id not in by_id
        or by_id[note.question_id]["criterion_id"] != note.criterion_id
    ):
        raise LLMError(422, "REVIEWER_NOTE_QUESTION_DENIED")
    entry = ReviewerNoteEntry(
        note_id=note.note_id,
        criterion_id=note.criterion_id,
        finding_id=note.finding_id,
        question_id=note.question_id,
        text=note.text,
        include_in_draft=note.include_in_draft,
        id=note.note_id or str(uuid4()),
        revision=len(record.reviewer_notes) + 1,
        at=now().isoformat(),
        classification="RESTRICTED",
        origin="HUMAN_CONFIRMED",
        question_snapshot=deepcopy(by_id.get(note.question_id)) if note.question_id else None,
    )
    ledger(record, "HUMAN_REVIEWER_NOTE", entry, store=store)
    record.reviewer_notes.append(entry)
    record.classification = combine(record.classification, "RESTRICTED")
    event(record, "HUMAN_REVIEWER_NOTE")
    return deepcopy(entry)


def time_summary(record: Assessment) -> ReviewTimeSummary:
    return ReviewTimeSummary(
        completed_sessions=len(record.review_sessions),
        elapsed_seconds=sum(s["elapsed_seconds"] for s in record.review_sessions),
        active=record.active_review_session is not None,
        scope="EXPLICIT_POST_RELEASE_SESSIONS_NOT_ATTENTION_OR_TIME_SAVED",
        human_time_saved_seconds=None,
    )


def close_session(record: Assessment, *, finalized: bool = False) -> None:
    active = record.active_review_session
    if active is None:
        return
    session = ReviewSession(
        started_at=active["at"],
        ended_at=now().isoformat(),
        elapsed_seconds=max(0.0, time.monotonic() - active["monotonic"]),
    )
    if finalized:
        session["closed_by"] = "FINALIZATION"
    record.review_sessions.append(session)
    record.active_review_session = None


def update_time(record: Assessment, action: ReviewerTimeAction) -> ReviewTimeSummary:
    action = ReviewerTimeAction.model_validate(action.model_dump())
    owner = principal().subject
    if action.action == "START":
        if record.active_review_session or len(record.review_sessions) >= 100:
            raise LLMError(409, "REVIEW_SESSION_ACTIVE_OR_LIMIT")
        record.active_review_session = {
            "at": now().isoformat(),
            "monotonic": time.monotonic(),
            "owner": owner,
        }
    else:
        if not record.active_review_session or record.active_review_session["owner"] != owner:
            raise LLMError(409, "NO_OWN_ACTIVE_REVIEW_SESSION")
        close_session(record)
    record.classification = combine(record.classification, "RESTRICTED")
    event(record, "HUMAN_REVIEW_TIME_" + action.action)
    return time_summary(record)
