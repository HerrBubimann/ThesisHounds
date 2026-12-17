"""Offline citation style presets and consistency measurements for layer 1 (text only).

Bibliography entries come from ``extract_citations``; in-text mentions are found here because the
shared extractor only knows the short ``(Autor 2024)`` form. Nothing here establishes that a source
supports a claim and nothing contacts a network: a match only links a mention to an entry.

Presets: ``neutral`` checks only that one style is used throughout. ``palleduhn_2026`` expects
Harvard (author-year) without footnotes. Deviations from a preset are preset-only findings and
never enter the standard rule.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import SimpleNamespace

from app.research.citations import extract_citations
from app.security.classification import Classification

HARVARD = "HARVARD"
NUMERIC = "NUMERIC"
FOOTNOTE = "FOOTNOTE"

CITATION_PRESETS: dict[str, dict] = {
    "neutral": {"expected": None, "forbidden": frozenset()},
    "palleduhn_2026": {"expected": HARVARD, "forbidden": frozenset({FOOTNOTE})},
}

_NAME = r"[A-ZÄÖÜ][\wÀ-ž'-]+"
_HARVARD = re.compile(
    rf"\((?:vgl\.\s*|siehe\s*)?(?P<author>{_NAME})(?:\s+et al\.|\s+u\.\s?a\.)?"
    rf"(?:\s*(?:&|und)\s*{_NAME})?,?\s+(?P<year>\d{{4}})[a-z]?"
    r"(?:,\s*S\.\s*\d+(?:\s*[-–]\s*\d+|\s*ff?\.)?)?\)"
)
_NUMERIC = re.compile(r"\[(?P<number>\d{1,3})(?:,\s*S\.\s*\d+)?\]")
_FOOTNOTE = re.compile(
    r"(?m)^\s*(?P<number>\d{1,3})\s+(?:Vgl\.|Vergleiche|Siehe|Ebd\.|a\. ?a\. ?O\.)"
)
_ENTRY_AUTHOR = re.compile(rf"(?:\[\d+\]\s*)?(?P<author>{_NAME})")
_ENTRY_YEAR = re.compile(r"\((?P<a>\d{4})[a-z]?\)|,\s*(?P<b>\d{4})[a-z]?\b")
_ENTRY_NUMBER = re.compile(r"^\s*\[(?P<number>\d+)\]")


@dataclass(frozen=True)
class Mention:
    style: str
    page: int
    start: int
    end: int
    author: str = ""
    year: int | None = None
    number: str = ""


@dataclass(frozen=True)
class Entry:
    id: str
    page: int
    start: int
    end: int
    author: str
    year: int | None
    number: str
    raw: str


def norm(text: str) -> str:
    return re.sub(r"[^\w]", "", text.casefold())


def bibliography(pages: Mapping[int, str]) -> list[Entry]:
    """Entries of the bibliography via the shared extractor, parsed a little more tolerantly."""
    document = SimpleNamespace(
        classification=Classification.RESTRICTED,  # offline, most restrictive default
        analysis_id="s1",
        document_id="s1",
        pages=dict(pages),
    )
    result = []
    for entry in extract_citations(document)["entries"]:
        raw = " ".join(entry.raw.split())
        author = _ENTRY_AUTHOR.match(raw)
        year = _ENTRY_YEAR.search(raw)
        number = _ENTRY_NUMBER.match(raw)
        result.append(
            Entry(
                entry.id,
                entry.page,
                entry.start,
                entry.end,
                author.group("author") if author else "",
                int(year.group("a") or year.group("b")) if year else None,
                number.group("number") if number else "",
                raw,
            )
        )
    return result


def bibliography_start(pages: Mapping[int, str]) -> tuple[int, int] | None:
    """(page, offset) of the bibliography heading, the last full-line match (not the contents)."""
    pattern = re.compile(
        r"(?im)^(?:#{1,3}\s*)?(?:Literaturverzeichnis|Quellenverzeichnis|References)\s*$"
    )
    found = None
    for page, text in sorted(pages.items()):
        for match in pattern.finditer(text):
            found = (page, match.start())
    return found


def mentions(pages: Mapping[int, str]) -> list[Mention]:
    """In-text citations before the bibliography heading, in document order."""
    stop = bibliography_start(pages)
    found = []
    for page, text in sorted(pages.items()):
        if stop and page > stop[0]:
            break
        if stop and page == stop[0]:
            text = text[: stop[1]]
        for match in _HARVARD.finditer(text):
            found.append(
                Mention(
                    HARVARD,
                    page,
                    match.start(),
                    match.end(),
                    author=match.group("author"),
                    year=int(match.group("year")),
                )
            )
        for match in _NUMERIC.finditer(text):
            found.append(
                Mention(NUMERIC, page, match.start(), match.end(), number=match.group("number"))
            )
        for match in _FOOTNOTE.finditer(text):
            found.append(
                Mention(FOOTNOTE, page, match.start(), match.end(), number=match.group("number"))
            )
    return found


def matches(mention: Mention, entry: Entry) -> bool:
    if mention.style == NUMERIC:
        return bool(mention.number) and mention.number == (entry.number or entry.id)
    if mention.style == HARVARD:
        return bool(entry.author) and (
            norm(mention.author) == norm(entry.author) and mention.year == entry.year
        )
    return False  # footnotes cannot be linked to an entry without parsing the footnote text


def styles(found: list[Mention]) -> set[str]:
    return {m.style for m in found}


def sort_violation(entries: list[Entry]) -> int | None:
    """Index of the first entry that breaks the order (numeric or alphabetical), else None."""
    if len(entries) < 2:
        return None
    if all(e.number for e in entries):
        keys = [int(e.number) for e in entries]
    else:
        keys = [(norm(e.author), e.year or 0) for e in entries]
    return next((i for i in range(1, len(keys)) if keys[i] < keys[i - 1]), None)


def preset_deviations(preset: str, found: list[Mention]) -> list[Mention]:
    """Mentions that break the style a preset expects. ``neutral`` expects nothing."""
    rule = CITATION_PRESETS.get(preset, CITATION_PRESETS["neutral"])
    if rule["expected"] is None:
        return []
    return [m for m in found if m.style in rule["forbidden"] or m.style != rule["expected"]]
