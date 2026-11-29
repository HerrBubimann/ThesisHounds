"""Optimistic checks run synchronously with the corresponding history append."""

from app.llm.errors import LLMError


def require_revision(expected: int, current: int) -> None:
    if expected != current:
        raise LLMError(409, "REVIEW_REVISION_CONFLICT")
