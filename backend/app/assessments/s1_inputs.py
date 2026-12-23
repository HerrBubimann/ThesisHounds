"""Inputs of layer 1 (S1): shared evidence model from P1 and gate status from P4.

Layer 1 reads only the base extract, ``research_core`` and ``extraction_warnings``. It never reads
layer-2 edges or human review inputs, so none of those fields exist here.
Until P1/P4 deliver, the models are filled from synthetic mocks (``tests/fixtures/synthetic``).
"""

from collections.abc import Iterable
from enum import StrEnum
from typing import Literal

from app.assessments.contracts import Answer
from app.schemas.domain import StrictModel
from pydantic import Field


class NotVerifiableReason(StrEnum):
    """Mirror of ``nicht_pruefbar_gruende`` in the catalog (a test keeps both in sync)."""

    LAYOUT_DATA_UNAVAILABLE = "LAYOUT_DATA_UNAVAILABLE"
    LOCKED_APPENDIX = "LOCKED_APPENDIX"
    EXTRACTION_UNRELIABLE = "EXTRACTION_UNRELIABLE"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    RULE_NOT_APPROVED = "RULE_NOT_APPROVED"
    OPEN_PARAMETER = "OPEN_PARAMETER"
    CONTEXT_INCOMPLETE = "CONTEXT_INCOMPLETE"
    SERVICE_DISABLED = "SERVICE_DISABLED"
    # A model call failed or returned invalid output: the question was not run.
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    # The layer-1 call or token budget was exhausted: the question was not run.
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    NO_HANDLER = "NO_HANDLER"


# Reasons that mean "not run" rather than "checked and not verifiable" (coverage NOT_RUN).
NOT_RUN_REASONS = frozenset(
    {NotVerifiableReason.MODEL_UNAVAILABLE, NotVerifiableReason.BUDGET_EXHAUSTED}
)


class FiveValue(StrEnum):
    """W1: the five values for rule and cockpit. The code keeps the seven states."""

    JA = "ja"
    NEIN = "nein"
    UNKLAR = "unklar"
    NICHT_ANWENDBAR = "nicht_anwendbar"
    NICHT_PRUEFBAR = "nicht_pruefbar"


# TODO(W1): proposal. PARTIAL and CONTRADICTORY need a human look and count as unclear.
SEVEN_TO_FIVE: dict[str, FiveValue] = {
    "FULFILLED": FiveValue.JA,
    "NOT_FULFILLED": FiveValue.NEIN,
    "PARTIAL": FiveValue.UNKLAR,
    "CONTRADICTORY": FiveValue.UNKLAR,
    "UNCLEAR": FiveValue.UNKLAR,
    "NOT_APPLICABLE": FiveValue.NICHT_ANWENDBAR,
    "NOT_VERIFIABLE": FiveValue.NICHT_PRUEFBAR,
}


def to_five_values(answer) -> FiveValue:
    return SEVEN_TO_FIVE[str(answer)]


class S1Module(StrEnum):
    """Fixed module names of S1 findings (``UnifiedFinding.module``)."""

    REGEL = "s1.regel"
    KI = "s1.ki"
    KI_REGEL = "s1.ki_regel"
    PALLEDUHN_STIL = "s1.palleduhn_stil"
    PRESET = "s1.preset"


class ExtractionWarning(StrEnum):
    """Fixed warning codes expected from P1. TODO(P1): confirm the final code list."""

    LOCKED_APPENDIX = "LOCKED_APPENDIX"
    EXTRACTION_UNRELIABLE = "EXTRACTION_UNRELIABLE"
    CONTEXT_INCOMPLETE = "CONTEXT_INCOMPLETE"
    LAYOUT_DATA_UNAVAILABLE = "LAYOUT_DATA_UNAVAILABLE"
    OCR_NOT_EXECUTED = "OCR_NOT_EXECUTED"
    TABLES_UNVERIFIED = "TABLES_UNVERIFIED"


WARNING_TO_REASON: dict[str, NotVerifiableReason] = {
    ExtractionWarning.LOCKED_APPENDIX: NotVerifiableReason.LOCKED_APPENDIX,
    ExtractionWarning.EXTRACTION_UNRELIABLE: NotVerifiableReason.EXTRACTION_UNRELIABLE,
    ExtractionWarning.CONTEXT_INCOMPLETE: NotVerifiableReason.CONTEXT_INCOMPLETE,
    ExtractionWarning.LAYOUT_DATA_UNAVAILABLE: NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
    ExtractionWarning.OCR_NOT_EXECUTED: NotVerifiableReason.EXTRACTION_UNRELIABLE,
    ExtractionWarning.TABLES_UNVERIFIED: NotVerifiableReason.EXTRACTION_UNRELIABLE,
    # Free-text warnings that ``Document.extraction_warnings`` already produces today.
    "TEXT_ONLY_NO_OCR_OR_LAYOUT_GUARANTEE": NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
    "TABLE_AND_PAGE_LAYOUT_UNVERIFIED": NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
}


def reasons_for(warnings: Iterable[str]) -> set[NotVerifiableReason]:
    """Map warning codes (also ``CODE: text`` strings) to not-verifiable reasons."""
    found = set()
    for warning in warnings:
        code = str(warning).split(":", 1)[0].strip()
        if code in WARNING_TO_REASON:
            found.add(WARNING_TO_REASON[code])
    return found


class Span(StrictModel):
    page: int = Field(ge=1)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=1)


class ResearchCore(StrictModel):
    """Problem, goal, main and sub questions, delimitation; each with page, offset and quote."""

    problem: list[Span] = Field(default_factory=list)
    ziel: list[Span] = Field(default_factory=list)
    hauptfragen: list[Span] = Field(default_factory=list)
    teilfragen: list[Span] = Field(default_factory=list)
    abgrenzung: list[Span] = Field(default_factory=list)


class LayoutMetrics(StrictModel):
    """Deterministic PDF layout indicators extracted by bounded pypdf (Phase 2.1, 0 LLM)."""

    version: str = "pypdf-layout.v1"
    printed_pages: dict[int, str] = Field(default_factory=dict)
    body_font: str = ""
    body_font_family: str = ""
    body_font_share: float = Field(default=0.0, ge=0.0, le=1.0)
    body_size_pt: float | None = Field(default=None, gt=0.0)
    body_size_share: float = Field(default=0.0, ge=0.0, le=1.0)
    line_spacing: float | None = Field(default=None, gt=0.0)
    margin_left_cm: float | None = Field(default=None, ge=0.0)
    margin_top_cm: float | None = Field(default=None, ge=0.0)
    margin_bottom_cm: float | None = Field(default=None, ge=0.0)
    image_area_by_page: dict[int, float] = Field(default_factory=dict)
    images_total: int = Field(default=0, ge=0)
    images_framed: int = Field(default=0, ge=0)
    text_run_pages: int = Field(default=0, ge=0)


class S1Inputs(StrictModel):
    pages: dict[int, str]
    research_core: ResearchCore = Field(default_factory=ResearchCore)
    extraction_warnings: list[str] = Field(default_factory=list)
    extraction_complete: bool = False
    # Hash-bound at the case snapshot (default neutral).
    supervisor_preset: Literal["neutral", "palleduhn_2026", "individuell"] = "neutral"
    layout_metrics: LayoutMetrics | None = None


# Machine-readable gate-2 outcome (transparency only, never read by the standard rule):
# the model verdict of 2a, the deterministic NLI override, or what 2b located.
GateVerdict = Literal[
    "SUPPORTED",
    "PARTIAL",
    "MISINTERPRETED",
    "NLI_CONTRADICTION",
    "COUNTER_LOCATED",
    "NO_COUNTER_IN_SENT_TEXT",
    "NOT_RUN",
]


class GateAnswer(StrictModel):
    question_id: str = Field(min_length=1)
    # Gate 2a (strength candidates) or 2b (NOT_FULFILLED core questions), run by P4.
    gate: Literal["2a", "2b"] | None = None
    status: Literal["PASSED", "REJECTED", "PENDING"] = "PENDING"
    # Added by P4 (gate 2a); None means not yet evaluated.
    quote_supports_claim: bool | None = None
    # Frozen layer-1 answer before gate 2 changed it (typed, never parsed from the rationale).
    # None only in results stored before this field existed.
    pre_gate_answer: Answer | None = None
    pre_gate_rationale: str = ""
    pre_gate_absence_reason: str = ""
    decided_at: str | None = None
    verdict: GateVerdict = "NOT_RUN"
    # 2b COUNTER_LOCATED: locator of the located counter passage (also the last evidence id).
    counter_evidence_id: str = Field(default="", max_length=64)


class GateReport(StrictModel):
    """Gate 2a/2b results per question (P4). Gate 1 (Python evidence check) runs in S1 itself.

    The standard rule counts an answer routed to gate 2 only if it PASSED here; every other
    answer counts once it passed gate 1.
    """

    answers: list[GateAnswer] = Field(default_factory=list)

    def passed(self) -> set[str]:
        return {a.question_id for a in self.answers if a.status == "PASSED"}
