"""Offline in-text citation parsing, presets and consistency measurements for layer 1 (text only).

Bibliography entries come from ``extract_citations``; in-text mentions are found here because the
shared extractor only knows the short ``(Autor 2024)`` form. Nothing here establishes that a source
supports a claim and nothing contacts a network: a match only links a mention to an entry.

Recognised forms (one ``Mention`` per cited work, also inside multiple citations):
- ``HARVARD``: author-year in parentheses, ``(Müller 2020, S. 5)``,
  ``(vgl. Meier 2019; Schulz 2021)``
- ``HARVARD_BRACKET``: the Palleduhn form, ``[Müller (2020), S. 5]``,
  ``[Meier (2019); Schulz (2021)]``
- ``NUMERIC``: ``[12]``, ``[3, S. 4]``
- ``FOOTNOTE``: footnote lines that start with a number and ``Vgl.``/``Ebd.``

Presets: ``neutral`` checks only that one style is used throughout. ``palleduhn_2026`` expects an
author-year style without footnotes. Deviations from a preset are preset-only findings and never
enter the standard rule. (Named ``citation_mentions`` to stay apart from the CSL bridge in
``app.services.citation_style``.)
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import SimpleNamespace

from app.research.citations import extract_citations
from app.security.classification import Classification

HARVARD = "HARVARD"
HARVARD_BRACKET = "HARVARD_BRACKET"
NUMERIC = "NUMERIC"
FOOTNOTE = "FOOTNOTE"
AUTHOR_YEAR = frozenset({HARVARD, HARVARD_BRACKET})

CITATION_PRESETS: dict[str, dict] = {
    "neutral": {"expected": None, "forbidden": frozenset()},
    # SCRUM-20 Kap. 9.3.1: author (year) in square brackets with page, no footnotes.
    "palleduhn_2026": {
        "expected": frozenset({HARVARD_BRACKET}),
        "forbidden": frozenset({FOOTNOTE, NUMERIC}),
    },
}

_PARTICLE = r"(?:(?:van|von|de|del|der|den|la|le|zu|zum|zur)\s+)"
_WORD = r"[A-ZÄÖÜ][\wÀ-ž'-]+"
_NAME = rf"(?:o\.\s*V\.|{_PARTICLE}*{_WORD}(?:\s+{_PARTICLE}*{_WORD}){{0,2}})"
_PAGE = r"(?:,?\s*(?:(?:S\.|p\.|pp\.)\s*\d+|:\s*\d+)(?:\s*[-–]\s*\d+|\s*ff?\.)?)"
# One cited work inside a parenthesis or bracket group, e.g. "vgl. Müller et al. 2020, S. 5"
# or "Müller (2020), S. 5". The year may stand in its own parentheses (Palleduhn form).
_PART = re.compile(
    rf"^(?:vgl\.|siehe|s\.|so auch|ähnlich)?\s*(?P<author>{_NAME})"
    rf"(?:\s+et\s+al\.|\s+u\.\s?a\.)?(?:\s*(?:&|und|/)\s*{_NAME})*"
    r",?\s*\(?(?P<year>(?:19|20)\d{2})(?P<suffix>[a-z])?\)?"
    rf"(?P<page>{_PAGE})?\s*$"
)
_NARRATIVE = re.compile(
    rf"(?<![(\[\w])(?P<author>{_NAME})"
    rf"(?:\s+et\s+al\.|\s+u\.\s?a\.)?(?:\s*(?:&|und)\s*{_NAME})?"
    rf"\s*\((?P<year>(?:19|20)\d{{2}})(?P<suffix>[a-z])?(?P<page>{_PAGE})?\)"
)
_LEADING_FUNC = re.compile(
    r"^(?:Wie|Im|In|Am|Bei|Laut|Nach|Gemäß|Siehe|Vgl\.?|Der|Die|Das|Ein|Eine|Für|Mit|"
    r"Auch|Und|Oder|Aber|Denn|Weil|Sowie|Gegenüber|Entsprechend|Analog)\s+"
)
_NON_AUTHOR = frozenset(
    {
        "stand",
        "jahr",
        "jahre",
        "jahren",
        "bericht",
        "studie",
        "version",
        "kapitel",
        "tabelle",
        "abbildung",
        "zeitraum",
        "datum",
        "abgabe",
        "projekt",
        "analyse",
        "modell",
        "methode",
        "ergebnis",
        "beispiel",
        "strategie",
        "richtlinie",
        "verordnung",
        "gesetz",
        "quelle",
        "quellen",
        "monographie",
        "sammelband",
        "zeitschrift",
        "konferenz",
    }
)
_GROUPS = {
    HARVARD: re.compile(r"\((?P<body>[^()\n]{4,300})\)"),
    HARVARD_BRACKET: re.compile(r"\[(?P<body>[^\[\]\n]{4,300})\]"),
}
_NUMERIC = re.compile(
    r"(?<![\w])\[(?P<nums>\d{1,3}(?:\s*(?:[-–]|,)\s*\d{1,3})*)"
    r"(?P<page>,\s*(?:S\.|p{1,2}\.)\s*\d+(?:\s*[-–]\s*\d+)?)?\]"
)
_FOOTNOTE = re.compile(
    r"(?m)^\s*(?P<number>\d{1,3})\s+(?:Vgl\.|Vergleiche|Siehe|Ebd\.|a\. ?a\. ?O\.)"
)
_ENTRY_AUTHOR = re.compile(rf"(?:\[\d+\]\s*)?(?P<author>{_NAME})")
_ENTRY_YEAR = re.compile(
    r"\((?P<a>(?:19|20)\d{2})(?P<sa>[a-z])?\)|,\s*(?P<b>(?:19|20)\d{2})(?P<sb>[a-z])?\b"
)
_ENTRY_NUMBER = re.compile(r"^\s*\[(?P<number>\d+)\]")
_CONTINUATION = re.compile(
    r"^(?:https?://|www\.|doi:|10\.\d{4,}|ISBN|ISSN|In:\s|S\.\s*\d|pp?\.\s*\d|Vol\.|Jg\.|"
    r"Aufl\.|Abgerufen|Zugriff|Online|Retrieved|[a-zäöüß])",
)


@dataclass(frozen=True)
class Mention:
    style: str
    page: int
    start: int
    end: int
    author: str = ""
    year: int | None = None
    number: str = ""
    has_page: bool = False
    year_suffix: str = ""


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
    year_suffix: str = ""


def norm(text: str) -> str:
    return re.sub(r"[^\w]", "", text.casefold())


def _parse_entry(eid: str, page: int, start: int, end: int, raw: str) -> Entry:
    cleaned = " ".join(raw.split())
    author = _ENTRY_AUTHOR.match(cleaned)
    year = _ENTRY_YEAR.search(cleaned)
    number = _ENTRY_NUMBER.match(cleaned)
    return Entry(
        eid,
        page,
        start,
        end,
        author.group("author") if author else "",
        int(year.group("a") or year.group("b")) if year else None,
        number.group("number") if number else "",
        cleaned,
        (year.group("sa") or year.group("sb") or "") if year else "",
    )


def bibliography(pages: Mapping[int, str]) -> list[Entry]:
    """Entries of the bibliography via the shared extractor, merging PDF-wrapped continuations."""
    document = SimpleNamespace(
        classification=Classification.RESTRICTED,  # offline, most restrictive default
        analysis_id="s1",
        document_id="s1",
        pages=dict(pages),
    )
    result: list[Entry] = []
    for raw_entry in extract_citations(document)["entries"]:
        parsed = _parse_entry(
            raw_entry.id, raw_entry.page, raw_entry.start, raw_entry.end, raw_entry.raw
        )
        # PDF extraction often drops hanging indentation; merge unambiguous continuation lines
        # (URL, DOI, ISBN, page range or lowercase wrap) back into the preceding entry.
        if (
            result
            and not parsed.number
            and parsed.year is None
            and _CONTINUATION.match(parsed.raw)
            and raw_entry.page == result[-1].page
        ):
            prev = result[-1]
            result[-1] = _parse_entry(
                prev.id, prev.page, prev.start, raw_entry.end, prev.raw + " " + parsed.raw
            )
            continue
        result.append(parsed)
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


def _author_year(text: str, page: int) -> list[Mention]:
    """Author-year mentions (parenthetical, bracket and narrative); multiple citations split."""
    found: list[Mention] = []
    taken: list[tuple[int, int]] = []
    for style in (HARVARD_BRACKET, HARVARD):
        for group in _GROUPS[style].finditer(text):
            if any(a <= group.start() < b for a, b in taken):
                continue  # e.g. the "(2020)" inside "[Müller (2020)]"
            offset = group.start("body")
            parts = []
            for raw in re.finditer(r"[^;]+", group.group("body")):
                if match := _PART.match(raw.group().strip()):
                    parts.append((raw, match))
            if not parts:
                continue
            taken.append(group.span())
            for raw, match in parts:
                lead = len(raw.group()) - len(raw.group().lstrip())
                found.append(
                    Mention(
                        style,
                        page,
                        offset + raw.start() + lead,
                        offset + raw.start() + lead + len(raw.group().strip()),
                        author=match.group("author"),
                        year=int(match.group("year")),
                        has_page=bool(match.group("page")),
                        year_suffix=match.group("suffix") or "",
                    )
                )
    for match in _NARRATIVE.finditer(text):
        if any(a <= match.start() < b or a < match.end() <= b for a, b in taken):
            continue
        author = match.group("author")
        start = match.start()
        while lead := _LEADING_FUNC.match(author):
            start += lead.end()
            author = author[lead.end() :]
        if not author or author.casefold() in _NON_AUTHOR:
            continue
        # Skip bibliography-like lines "Author (2024): Title" if encountered before heading.
        tail = text[match.end() : match.end() + 2]
        if tail.startswith(":"):
            continue
        found.append(
            Mention(
                HARVARD,
                page,
                start,
                match.end(),
                author=author,
                year=int(match.group("year")),
                has_page=bool(match.group("page")),
                year_suffix=match.group("suffix") or "",
            )
        )
    return found


def _expand_numeric(spec: str) -> list[str]:
    numbers: list[str] = []
    for token in spec.split(","):
        token = token.strip()
        if "-" in token or "–" in token:
            parts = re.split(r"[-–]", token, maxsplit=1)
            lo, hi = int(parts[0].strip()), int(parts[1].strip())
            if lo <= hi <= lo + 10:
                numbers.extend(str(n) for n in range(lo, hi + 1))
            else:
                numbers.extend([str(lo), str(hi)])
        elif token.isdigit():
            numbers.append(token)
    return numbers


def mentions(pages: Mapping[int, str]) -> list[Mention]:
    """In-text citations before the bibliography heading, in document order."""
    stop = bibliography_start(pages)
    found = []
    for page, text in sorted(pages.items()):
        if stop and page > stop[0]:
            break
        if stop and page == stop[0]:
            text = text[: stop[1]]
        found += _author_year(text, page)
        for match in _NUMERIC.finditer(text):
            has_page = bool(match.group("page"))
            for number in _expand_numeric(match.group("nums")):
                found.append(
                    Mention(
                        NUMERIC,
                        page,
                        match.start(),
                        match.end(),
                        number=number,
                        has_page=has_page,
                    )
                )
        for match in _FOOTNOTE.finditer(text):
            found.append(
                Mention(FOOTNOTE, page, match.start(), match.end(), number=match.group("number"))
            )
    return sorted(found, key=lambda m: (m.page, m.start))


def matches(mention: Mention, entry: Entry) -> bool:
    if mention.style == NUMERIC:
        return bool(mention.number) and mention.number == (entry.number or entry.id)
    if mention.style in AUTHOR_YEAR:
        if not entry.author or mention.year != entry.year:
            return False
        if mention.year_suffix and entry.year_suffix and mention.year_suffix != entry.year_suffix:
            return False
        return norm(mention.author) == norm(entry.author)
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
    return [m for m in found if m.style in rule["forbidden"] or m.style not in rule["expected"]]
