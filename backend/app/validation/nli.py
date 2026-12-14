"""Local natural language inference as additional evidence, never as proof of truth.

Premise = original document text. Hypothesis = the AI-generated claim. A label
describes the textual relation between the two, not scientific correctness.
Inputs that do not fit the model context are refused, never silently truncated.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Literal, Protocol

from pydantic import Field

from app.schemas.domain import StrictModel

NLILabel = Literal["ENTAILMENT", "NEUTRAL", "CONTRADICTION"]
NLI_LABELS: tuple[NLILabel, ...] = ("ENTAILMENT", "NEUTRAL", "CONTRADICTION")

_NUMBER = re.compile(r"(?<![\w.,])[-+]?\d+(?:\.\d{3})*(?:[.,]\d+)?")
_NEGATION = re.compile(
    r"\b(?:nicht|kein(?:e[mnrs]?)?|ohne|niemals|nie|not|no|never|without|neither|nor|none)\b",
    re.I,
)
_QUALIFIER = re.compile(
    r"\b(?:nur|lediglich|ausschlie(?:ß|ss)lich|wenn|falls|sofern|unter der Bedingung|"
    r"only|solely|if|unless|provided that|in case)\b",
    re.I,
)
_TEMPORAL = re.compile(r"\b(?:19|20)\d{2}\b")


class NLIBackend(Protocol):
    """Local classifier; implementations must not use network access or tools."""

    model_id: str
    revision: str
    artifact_sha256: str
    max_tokens: int

    def count_tokens(self, premise: str, hypothesis: str) -> int: ...

    def predict(self, premise: str, hypothesis: str) -> dict[str, float]: ...


class NLIWindowResult(StrictModel):
    start: int
    end: int
    label: NLILabel
    scores: dict[str, float]


class NLIResult(StrictModel):
    status: Literal["CLASSIFIED", "UNAVAILABLE", "INPUT_TOO_LONG", "EMPTY_INPUT"]
    label: NLILabel | None = None
    windows: list[NLIWindowResult] = Field(default_factory=list)
    deterministic_flags: list[str] = Field(default_factory=list)
    model_id: str | None = None
    revision: str | None = None
    artifact_sha256: str | None = None
    premise_page: int | None = None
    premise_start: int | None = None
    premise_end: int | None = None
    # Raw softmax outputs are not calibrated probabilities and not evidence of truth.
    score_calibrated: Literal[False] = False
    scientific_truth_verified: Literal[False] = False
    note: str = "NLI_IS_ADDITIONAL_EVIDENCE_ONLY"


def _readings(raw: str) -> frozenset[Decimal]:
    """All plausible numeric readings of one token ('1.200' may be 1200 or 1.2)."""
    options = []
    if "," in raw:  # German: '.' thousands, ',' decimal.
        options.append(raw.replace(".", "").replace(",", "."))
    else:
        options.append(raw)  # English decimal point
        if re.fullmatch(r"[-+]?[1-9]\d{0,2}(?:\.\d{3})+", raw):
            options.append(raw.replace(".", ""))  # German thousands separator
    values = set()
    for option in options:
        try:
            values.add(Decimal(option).normalize())
        except InvalidOperation:
            continue
    return frozenset(values)


def _numbers(text: str) -> list[frozenset[Decimal]]:
    return [r for r in (_readings(raw) for raw in _NUMBER.findall(text)) if r]


def deterministic_flags(premise: str, hypothesis: str) -> list[str]:
    """Cheap exact checks that complement, and never replace, the NLI model."""
    flags = []
    p_numbers = set().union(*_numbers(premise))
    if any(not (reading & p_numbers) for reading in _numbers(hypothesis)):
        flags.append("HYPOTHESIS_NUMBER_NOT_IN_PREMISE")
    if bool(_NEGATION.search(premise)) != bool(_NEGATION.search(hypothesis)):
        flags.append("NEGATION_ASYMMETRY")
    if _QUALIFIER.search(premise) and not _QUALIFIER.search(hypothesis):
        flags.append("PREMISE_QUALIFIER_DROPPED")
    if set(_TEMPORAL.findall(hypothesis)) - set(_TEMPORAL.findall(premise)):
        flags.append("HYPOTHESIS_YEAR_NOT_IN_PREMISE")
    return flags


def premise_windows(text: str, size: int, overlap: int) -> list[tuple[int, int]]:
    """Overlapping character windows that cover the whole premise."""
    if size <= overlap or overlap < 0:
        raise ValueError("NLI_WINDOW_CONFIG")
    if len(text) <= size:
        return [(0, len(text))]
    windows, pos = [], 0
    while True:
        end = min(len(text), pos + size)
        windows.append((pos, end))
        if end == len(text):
            return windows
        pos = end - overlap


def check_entailment(
    backend: NLIBackend | None,
    premise: str,
    hypothesis: str,
    *,
    page: int | None = None,
    premise_start: int | None = None,
    window_chars: int = 900,
    overlap_chars: int = 150,
) -> NLIResult:
    flags = deterministic_flags(premise, hypothesis)
    base = {"premise_page": page, "premise_start": premise_start}
    if not premise.strip() or not hypothesis.strip():
        return NLIResult(status="EMPTY_INPUT", deterministic_flags=flags, **base)
    if backend is None:
        return NLIResult(status="UNAVAILABLE", deterministic_flags=flags, **base)
    identity = {
        "model_id": backend.model_id,
        "revision": backend.revision,
        "artifact_sha256": backend.artifact_sha256,
    }
    windows = []
    for start, end in premise_windows(premise, window_chars, overlap_chars):
        chunk = premise[start:end]
        if backend.count_tokens(chunk, hypothesis) > backend.max_tokens:
            return NLIResult(status="INPUT_TOO_LONG", deterministic_flags=flags, **identity, **base)
        scores = backend.predict(chunk, hypothesis)
        label = max(NLI_LABELS, key=lambda name: scores.get(name, 0.0))
        windows.append(
            NLIWindowResult(
                start=start,
                end=end,
                label=label,
                scores={name: float(scores.get(name, 0.0)) for name in NLI_LABELS},
            )
        )
    labels = {w.label for w in windows}
    if "CONTRADICTION" in labels and "ENTAILMENT" not in labels:
        overall: NLILabel = "CONTRADICTION"
    elif "ENTAILMENT" in labels and "CONTRADICTION" not in labels:
        overall = "ENTAILMENT"
    else:
        overall = "NEUTRAL"
        if len(labels) > 1:
            flags.append("MIXED_WINDOW_LABELS")
    return NLIResult(
        status="CLASSIFIED",
        label=overall,
        windows=windows,
        deterministic_flags=flags,
        premise_end=(premise_start or 0) + len(premise) if premise_start is not None else None,
        **identity,
        **base,
    )


def nli_requires_attention(result: NLIResult) -> bool:
    """True when a human should look at the claim/evidence relation before adoption."""
    return (
        result.status != "CLASSIFIED"
        or result.label != "ENTAILMENT"
        or bool(result.deterministic_flags)
    )


class TransformersNLIBackend:  # pragma: no cover - requires approved local weights and torch
    """Adapter for a digest-verified local MNLI/XNLI snapshot. Labels come from its config."""

    def __init__(self, model):
        self.model = model
        self.model_id, self.revision = model.model_id, model.revision
        self.artifact_sha256, self.max_tokens = model.artifact_sha256, model.max_tokens
        if set(model.labels.values()) != {"entailment", "neutral", "contradiction"}:
            raise ValueError("NLI_LABEL_MAPPING_DENIED")

    def count_tokens(self, premise: str, hypothesis: str) -> int:
        return self.model.count_tokens(premise, hypothesis)

    def predict(self, premise: str, hypothesis: str) -> dict[str, float]:
        raw = self.model.scores(premise, hypothesis)
        return {name.upper(): raw[name] for name in raw}
