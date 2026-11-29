"""Allowlisted failure metadata, never exception messages, class names or tracebacks."""

from enum import StrEnum
from uuid import UUID, uuid4

from app.llm.errors import LLMError
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class ReviewErrorCode(StrEnum):
    TIMEOUT = "REVIEW_TIMEOUT"
    RESOURCE_LIMIT = "REVIEW_RESOURCE_LIMIT"
    POLICY_BLOCKED = "REVIEW_POLICY_BLOCKED"
    INVALID_REQUEST = "REVIEW_INVALID_REQUEST"
    INVALID_OUTPUT = "REVIEW_INVALID_OUTPUT"
    MODEL_ERROR = "REVIEW_MODEL_ERROR"
    MODEL_UNAVAILABLE = "REVIEW_MODEL_UNAVAILABLE"
    INTEGRITY_FAILED = "REVIEW_INTEGRITY_FAILED"
    INTERNAL_ERROR = "REVIEW_INTERNAL_ERROR"
    MULTIPLE_FAILURES = "REVIEW_MULTIPLE_FAILURES"


class ReviewFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    code: ReviewErrorCode
    id: UUID = Field(default_factory=uuid4)


def failure_code(error: Exception) -> ReviewErrorCode:
    if isinstance(error, ExceptionGroup):
        codes = {failure_code(child) for child in error.exceptions}
        return codes.pop() if len(codes) == 1 else ReviewErrorCode.MULTIPLE_FAILURES
    if isinstance(error, TimeoutError):
        return ReviewErrorCode.TIMEOUT
    if isinstance(error, ValidationError):
        return ReviewErrorCode.INVALID_OUTPUT
    if isinstance(error, LLMError):
        return {
            403: ReviewErrorCode.POLICY_BLOCKED,
            409: ReviewErrorCode.INTEGRITY_FAILED,
            422: ReviewErrorCode.INVALID_REQUEST,
            429: ReviewErrorCode.RESOURCE_LIMIT,
            502: ReviewErrorCode.MODEL_ERROR,
            503: ReviewErrorCode.MODEL_UNAVAILABLE,
            504: ReviewErrorCode.TIMEOUT,
        }.get(error.status_code, ReviewErrorCode.INTERNAL_ERROR)
    return ReviewErrorCode.INTERNAL_ERROR


def review_failure(error: Exception) -> ReviewFailure:
    return ReviewFailure(code=failure_code(error))
