"""Typed review phases and transitions; disclosure checks remain in the workflow."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Literal

from app.llm.errors import LLMError

if TYPE_CHECKING:
    from app.assessments.record import Assessment


class AIReviewState(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class HumanReviewPhase(StrEnum):
    PENDING = "HUMAN_REVIEW_PENDING"
    IN_PROGRESS = "HUMAN_REVIEW_IN_PROGRESS"
    SUBMITTED = "HUMAN_REVIEW_SUBMITTED"


class TerminalState(StrEnum):
    FINALIZED = "FINALIZED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


AssessmentState = Literal[
    "PROFILE_SELECTED",
    "INDEPENDENT_REVIEWS_RUNNING",
    "AI_REVIEW_COMPLETED",
    "HUMAN_REVIEW_COMPLETED",
    "READY_FOR_COMPARISON",
    "DISCUSSION_IN_PROGRESS",
    "READY_FOR_FINALIZATION",
    "FINALIZED",
    "FAILED",
    "CANCELLED",
]
ReviewPhase = Literal[
    "HUMAN_REVIEW_PENDING",
    "AI_REVIEW_PENDING",
    "AWAITING_REVIEW_RELEASE",
    "COMPARISON_UNLOCKED",
    "DISCUSSION_IN_PROGRESS",
    "HUMAN_FINAL_REVIEW",
    "FINALIZED",
]
AIReviewPhase = Literal[
    "AI_REVIEW_PENDING",
    "AI_REVIEW_IN_PROGRESS",
    "AI_REVIEW_COMPLETED",
    "AI_REVIEW_FAILED",
    "AI_REVIEW_CANCELLED",
]


def transition_ai(record: Assessment, target: AIReviewState) -> None:
    allowed = {
        AIReviewState.PENDING: {AIReviewState.RUNNING},
        AIReviewState.RUNNING: {
            AIReviewState.PENDING,  # Semantic security review interrupted the first attempt.
            AIReviewState.COMPLETED,
            AIReviewState.FAILED,
            AIReviewState.CANCELLED,
        },
    }
    if record.terminal or target not in allowed.get(record.ai_state, set()):
        raise LLMError(409, "INVALID_AI_REVIEW_TRANSITION")
    record.ai_state = target


def decisions_complete(record: Assessment) -> bool:
    actual = {d["criterion_id"] for d in record.decisions}
    required = {c.id for c in record.profile.criteria if c.required}
    return bool(record.human_snapshot and actual) and required <= actual <= {
        c.id for c in record.profile.criteria
    }


def assessment_state(record: Assessment) -> AssessmentState:
    if record.terminal:
        return record.terminal
    if decisions_complete(record):
        return "READY_FOR_FINALIZATION"
    if record.discussion:
        return "DISCUSSION_IN_PROGRESS"
    if record.ai_released:
        return "READY_FOR_COMPARISON"
    if record.human:
        return "HUMAN_REVIEW_COMPLETED"
    if record.ai_state == AIReviewState.COMPLETED:
        return "AI_REVIEW_COMPLETED"
    if record.ai_state == AIReviewState.RUNNING:
        return "INDEPENDENT_REVIEWS_RUNNING"
    return "PROFILE_SELECTED"


def review_phase(record: Assessment) -> ReviewPhase:
    if record.terminal == TerminalState.FINALIZED:
        return "FINALIZED"
    if (record.mode == "MANUAL_ONLY" and record.human) or decisions_complete(record):
        return "HUMAN_FINAL_REVIEW"
    if record.discussion:
        return "DISCUSSION_IN_PROGRESS"
    if record.ai_released:
        return "COMPARISON_UNLOCKED"
    if record.human and record.ai_state == AIReviewState.COMPLETED:
        return "AWAITING_REVIEW_RELEASE"
    if not record.human:
        return "HUMAN_REVIEW_PENDING"
    return "AI_REVIEW_PENDING"
