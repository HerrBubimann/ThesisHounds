"""Shared phase 2.3 input. Only explicit, located declarations are extracted."""

import re

from app.schemas.domain import StrictModel
from app.services.context_management import pseudonymize_identity_headers
from app.services.document_store import Document
from pydantic import Field


class CoreSpan(StrictModel):
    """One located passage of the research core (shape of the layer-1 ``ResearchCore`` span)."""

    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=1200)
    start: int | None = Field(default=None, ge=0)
    end: int | None = Field(default=None, gt=0)


class ResearchCoreInput(StrictModel):
    """Phase-2.3 research core (central extract). Field names match layer 1 ``ResearchCore``."""

    problem: list[CoreSpan] = Field(default_factory=list, max_length=10)
    ziel: list[CoreSpan] = Field(default_factory=list, max_length=10)
    hauptfragen: list[CoreSpan] = Field(default_factory=list, max_length=10)
    teilfragen: list[CoreSpan] = Field(default_factory=list, max_length=20)
    abgrenzung: list[CoreSpan] = Field(default_factory=list, max_length=10)

    def empty(self) -> bool:
        return not any(
            (self.problem, self.ziel, self.hauptfragen, self.teilfragen, self.abgrenzung)
        )


_LABELS = {
    "problemstellung": "problem",
    "problem": "problem",
    "zielsetzung": "ziel",
    "ziel": "ziel",
    "forschungsfrage": "hauptfragen",
    "hauptfrage": "hauptfragen",
    "teilfrage": "teilfragen",
    "unterfrage": "teilfragen",
    "abgrenzung": "abgrenzung",
}
_DECLARATION = re.compile(
    r"(?im)^[ \t]*(?:\d+(?:\.\d+)*\.?[ \t]+)?(?P<label>"
    + "|".join(_LABELS)
    + r")(?:[ \t]+\d+)?[ \t]*(?::[ \t]*(?:\r?\n[ \t]*)?|\r?\n[ \t]*)"
    + r"(?P<body>[^\r\n]{3,1200})(?=\r?$)"
)
_END_OF_BODY = re.compile(
    r"(?im)^(?:\d+\.?[ \t]+)?(?:fazit|schlussfolgerung|literaturverzeichnis|references)[ \t]*\r?$"
)


def extract_research_core(document: Document) -> ResearchCoreInput:
    masked, _ = pseudonymize_identity_headers(document)
    core = ResearchCoreInput()
    seen = set()
    for page, text in sorted(masked.pages.items()):
        stop = _END_OF_BODY.search(text)
        for match in _DECLARATION.finditer(text, 0, stop.start() if stop else len(text)):
            key = _LABELS[match["label"].lower()]
            spans = getattr(core, key)
            start, end = match.span("body")
            if key in {"hauptfragen", "teilfragen"}:
                question = text.find("?", start, end)
                if question < 0:
                    continue
                end = question + 1
            quote = text[start:end]
            if (
                (key, quote) in seen
                or len(spans) >= (20 if key == "teilfragen" else 10)
                or document.pages[page][start:end] != quote
            ):
                continue
            seen.add((key, quote))
            spans.append(CoreSpan(page=page, quote=quote, start=start, end=end))
        if stop:
            break
    return core
