"""Deterministic text measurements for layer 1 without layout data.

Positions are fractional PDF-page positions (page rank plus the share of the page text before the
offset). They are not printed page numbers and no total page count is ever used as an extent.
The text part is measured gross: figures, tables and other non-text space cannot be subtracted
from text alone. Callers must treat a gross value as an upper bound and never as a violation.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from app.knowledge.formal import HEADINGS

CAPTION = re.compile(
    r"(?im)^\s*(?P<kind>Abbildung|Abb\.|Tabelle|Tab\.)\s*(?P<number>\d+)\s*[:.\-–]?\s*(?P<title>.*)$"
)
LIST_ENTRY_PAGE = re.compile(r"[\s.\u2026]+\d{1,3}\s*$")
_HEADING = re.compile(
    r"(?m)^(?P<number>\d+(?:\.\d+){0,3})\.?[ \t]+(?P<title>[A-ZÄÖÜ][^\n]{2,90}?)"
    r"(?P<tail>[ \t.\u2026]+\d+)?[ \t]*$"
)
APPENDIX = re.compile(r"(?im)^(?:#{1,3}\s*)?(?:Anhang|Anlage)\s+(?P<label>[A-Z]|\d+)\b[^\n]*$")


@dataclass(frozen=True)
class Heading:
    number: str
    title: str
    page: int
    start: int
    end: int
    position: float

    @property
    def top_level(self) -> bool:
        return "." not in self.number


def ranks(pages: Mapping[int, str]) -> dict[int, int]:
    return {page: index for index, page in enumerate(sorted(pages))}


def position(pages: Mapping[int, str], page: int, offset: int) -> float:
    return ranks(pages)[page] + offset / max(len(pages[page]), 1)


def body_headings(pages: Mapping[int, str]) -> list[Heading]:
    """Numbered headings of the body, without contents lines.

    Contents lines carry a trailing page number or form a block of adjacent heading lines on the
    page that holds the contents heading (or a long block). Both are skipped.
    """
    contents = re.compile(r"(?im)^\s*(?:#{1,3}\s*)?(?:" + HEADINGS["contents"] + r")\s*$")
    seen: set[str] = set()
    found = []
    for page, text in sorted(pages.items()):
        matches = [m for m in _HEADING.finditer(text) if not m.group("tail")]
        blocks, previous = [], None
        for match in matches:
            if previous is not None and match.start() == previous.end() + 1:
                blocks[-1].append(match)
            else:
                blocks.append([match])
            previous = match
        skipped = {
            id(m)
            for block in blocks
            if len(block) >= 3 and (len(block) >= 6 or contents.search(text))
            for m in block
        }
        for match in matches:
            number = match.group("number")
            if id(match) in skipped or number in seen:
                continue
            seen.add(number)
            found.append(
                Heading(
                    number,
                    match.group("title").strip(),
                    page,
                    match.start(),
                    match.end(),
                    position(pages, page, match.start()),
                )
            )
    return sorted(found, key=lambda h: h.position)


def heading_position(pages: Mapping[int, str], key: str, after: float = -1.0):
    """Position and span of the last full-line match of a standard heading (not the contents)."""
    pattern = re.compile(r"(?im)^(?:#{1,3}\s*)?(?:" + HEADINGS[key] + r")\s*$")
    found = None
    for page, text in sorted(pages.items()):
        for match in pattern.finditer(text):
            pos = position(pages, page, match.start())
            if pos > after:
                found = (pos, page, match.start(), match.end())
    return found


def locator(page: int, start: int, end: int) -> str:
    return f"s1:{page}:{start}:{end}"


def captions(pages: Mapping[int, str], stop: float | None = None) -> list[dict]:
    """Figure and table captions in the body. Lines with a trailing page number are list entries."""
    found = []
    for page, text in sorted(pages.items()):
        for match in CAPTION.finditer(text):
            if stop is not None and position(pages, page, match.start()) >= stop:
                continue
            if LIST_ENTRY_PAGE.search(match.group(0)) and len(match.group("title")) > 3:
                continue
            kind = "FIGURE" if match.group("kind").lower().startswith("abb") else "TABLE"
            found.append(
                {
                    "kind": kind,
                    "number": int(match.group("number")),
                    "title": match.group("title").strip(),
                    "page": page,
                    "start": match.start(),
                    "end": match.end(),
                }
            )
    return found


@dataclass(frozen=True)
class TextPart:
    """Gross extent from the first main chapter to the bibliography or appendix heading."""

    begin: float | None = None
    end: float | None = None
    evidence: tuple[str, ...] = ()
    captions: int = 0
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def determinable(self) -> bool:
        return self.begin is not None and self.end is not None and self.end > self.begin

    @property
    def gross_pages(self) -> float | None:
        return round(self.end - self.begin, 2) if self.determinable else None


def text_part(pages: Mapping[int, str], complete: bool) -> TextPart:
    headings = body_headings(pages)
    mains = [h for h in headings if h.top_level]
    if not mains:
        return TextPart(notes=("no numbered main chapter found",))
    first = mains[0]
    ends = [
        found
        for key in ("bibliography",)
        if (found := heading_position(pages, key, after=first.position))
    ]
    appendix = [
        (position(pages, page, m.start()), page, m.start(), m.end())
        for page, text in sorted(pages.items())
        for m in APPENDIX.finditer(text)
        if position(pages, page, m.start()) > first.position
    ]
    candidates = sorted(ends + appendix)
    evidence = [locator(first.page, first.start, first.end)]
    if candidates:
        end_pos, page, start, end = candidates[0]
        evidence.append(locator(page, start, end))
        notes = ()
    else:
        end_pos = float(len(pages))
        notes = ("no bibliography or appendix heading; the end of the document was used",)
        if not complete:
            return TextPart(first.position, None, tuple(evidence), notes=notes)
    inside = [
        c
        for c in captions(pages)
        if first.position <= position(pages, c["page"], c["start"]) < end_pos
    ]
    return TextPart(first.position, end_pos, tuple(evidence), len(inside), notes)


def chapter_lengths(pages: Mapping[int, str], part: TextPart, *, mode: str):
    """Gross length in pages per heading inside the text part.

    ``top``: main chapters up to the next main chapter. ``leaf``: sections without subsections up
    to the next heading of any level (a parent that only holds subsections has no text of its own).
    """
    inside = [h for h in body_headings(pages) if part.begin <= h.position < part.end]
    if mode == "top":
        inside = [h for h in inside if h.top_level]
    result = []
    for index, heading in enumerate(inside):
        following = inside[index + 1].position if index + 1 < len(inside) else part.end
        has_child = any(o.number.startswith(heading.number + ".") for o in inside[index + 1 :])
        if mode == "leaf" and has_child:
            continue
        result.append((heading, round(following - heading.position, 2)))
    return result


def text_part_ranges(pages: Mapping[int, str], complete: bool) -> dict[int, tuple[int, int]]:
    """Original-page offsets inside a delimited text part; no all-page fallback."""
    part = text_part(pages, complete)
    if not part.determinable or part.notes:
        return {}
    result = {}
    for rank, (page, text) in enumerate(sorted(pages.items())):
        start = round(max(0, part.begin - rank) * len(text))
        end = round(min(1, part.end - rank) * len(text))
        if 0 <= start < end <= len(text):
            result[page] = (start, end)
    return result
