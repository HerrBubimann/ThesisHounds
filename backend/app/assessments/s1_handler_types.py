"""Shared types of the layer-1 rule handlers (kept apart so handler modules do not import cycles)."""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field

from app.assessments.contracts import Answer
from app.assessments.s1_inputs import NotVerifiableReason, S1Inputs

TermFilter = Callable[[list[str]], Awaitable[set[str]]]


def locator(page: int, start: int, end: int) -> str:
    return f"s1:{page}:{start}:{end}"


@dataclass(frozen=True)
class Outcome:
    answer: Answer
    rationale: str
    evidence_ids: tuple[str, ...] = ()
    search_scope: tuple[str, ...] = ()
    reason: NotVerifiableReason | None = None
    measurement: float | None = None
    # Set by the registry for handler answers; empty for model answers and honest gaps.
    rule_version: str = ""


@dataclass(frozen=True)
class LanguageStats:
    status: str
    errors: int = 0
    errors_raw: int = 0
    filtered: int = 0
    pages_checked: int = 0
    pages_total: int = 0
    complete: bool = False
    evidence_ids: tuple[str, ...] = field(default_factory=tuple)

    @property
    def rate(self) -> float | None:
        return self.errors / self.pages_checked if self.pages_checked else None


@dataclass(frozen=True)
class HandlerContext:
    inputs: S1Inputs
    params: Mapping[str, object]
    language: LanguageStats | None = None
    work_type: str = ""
    preset: str = "neutral"


def unverifiable(reason: NotVerifiableReason, text: str) -> Outcome:
    return Outcome(Answer.NOT_VERIFIABLE, text, reason=reason)


def absent(ctx: HandlerContext, scope: tuple[str, ...], what: str) -> Outcome:
    """Nothing found. Absence is never proven by a failed search, lost extraction is not a no."""
    if not ctx.inputs.extraction_complete:
        return unverifiable(NotVerifiableReason.EXTRACTION_UNRELIABLE, "Extraction is incomplete")
    return Outcome(
        Answer.UNCLEAR, f"{what} not found; absence is not proven", search_scope=scope
    )
