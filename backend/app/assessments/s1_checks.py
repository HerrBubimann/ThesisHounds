"""Deterministic text measurements for layer 1 without layout data.

Positions are fractional PDF-page positions (page rank plus the share of the page text before the
offset). They are not printed page numbers and no total page count is ever used as an extent.
The text part is measured gross: figures, tables and other non-text space cannot be subtracted
from text alone. A gross value is an upper bound of the net value: it can prove "not above a
maximum" and "below a minimum", but never "reaches the minimum" while captions are inside.

``areas`` maps the catalog search areas (einleitung, grundlagen, hauptteil, fazit, ...) to text
ranges by the located chapter headings, so the model sees the chapter a question is about instead
of fixed PDF pages. ``find_quote`` locates a quote tolerant to whitespace, hyphenation and
typographic quotation marks (catalog ``belege.verifikation.zitat``).
"""

import random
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
# A numbered line whose "title" starts with a unit or amount is body text ("2.5 Mio. Euro"), not a
# heading. Headings are short and do not end like a sentence.
_NOT_A_TITLE = re.compile(
    r"^(?:Mio|Mrd|Tsd|Mill|Millionen|Milliarden|Euro|EUR|USD|Prozent|Prozentpunkte|Std|Stunden|"
    r"Tage|Wochen|Monate|Jahre|Seiten|Mal|Punkte|Stück|Personen|Mitarbeitende|Mitarbeiter|"
    r"cm|mm|km|kg|GB|MB|TB|Uhr)\b",
    re.I,
)
MAX_TITLE_WORDS = 14


def is_heading_title(title: str) -> bool:
    words = title.split()
    return (
        bool(words)
        and len(words) <= MAX_TITLE_WORDS
        and not _NOT_A_TITLE.match(title)
        and not re.search(r"[,;:]\s*$|[a-zäöüß]{2}\.$", title.strip())
    )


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
        matches = [
            m
            for m in _HEADING.finditer(text)
            if not m.group("tail") and is_heading_title(m.group("title"))
        ]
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


def toc_entries(pages: Mapping[int, str]) -> list[tuple[str, str, str, int, int, int]]:
    """Numbered contents lines (number, title, printed_page, pdf_page, start, end).

    Only lines before the first body heading count, so body text like "2.5 Mio. Euro 3" cannot
    enter the outline. An empty list means no usable table of contents.
    """
    body = body_headings(pages)
    stop = body[0].position if body else float(len(pages))
    found, seen = [], set()
    for page, text in sorted(pages.items()):
        for match in _HEADING.finditer(text):
            if position(pages, page, match.start()) >= stop:
                break
            number, title = match.group("number"), match.group("title").strip()
            tail = match.group("tail")
            if tail and is_heading_title(title) and number not in seen:
                seen.add(number)
                printed = tail.strip().lstrip(".\u2026 ").strip()
                found.append((number, title, printed, page, match.start(), match.end()))
    return found if len(found) >= 3 else []


def toc_numbers(pages: Mapping[int, str]) -> list[tuple[str, str, int, int, int]]:
    """Numbered contents lines (number, title, page, start, end) with a trailing page number."""
    return [
        (number, title, page, start, end)
        for number, title, _, page, start, end in toc_entries(pages)
    ]


MIN_SAMPLE_PARAGRAPH_CHARS = 60


def sample_paragraphs(
    pages: Mapping[int, str],
    ranges: tuple[tuple[int, int, int], ...],
    count: int,
    seed: int,
) -> tuple[tuple[int, int, int], ...]:
    """Reproducibly sample prose paragraphs from ``ranges`` (stichprobe_absaetze).

    Excludes bare headings and captions. Returns sorted (page, start, end) ranges. If fewer than
    ``count`` paragraphs qualify, returns all found; an empty tuple lets callers fall back.
    """
    candidates: list[tuple[int, int, int]] = []
    for page, start, end in ranges:
        text = pages.get(page, "")
        segment = text[start:end]
        for match in re.finditer(r"[^\n]+(?:\n(?!\s*\n)[^\n]+)*", segment):
            block = match.group().strip()
            if len(block) < MIN_SAMPLE_PARAGRAPH_CHARS:
                continue
            if CAPTION.match(block) or _HEADING.fullmatch(block):
                continue
            abs_start = start + match.start()
            abs_end = start + match.end()
            candidates.append((page, abs_start, abs_end))
    if not candidates:
        return ()
    if len(candidates) <= count:
        return tuple(candidates)
    chosen = random.Random(seed).sample(candidates, count)
    return tuple(sorted(chosen))


def outline(pages: Mapping[int, str]) -> dict[str, str]:
    """Heading number -> locator. The table of contents wins; body headings are the fallback."""
    toc = toc_numbers(pages)
    if toc:
        return {number: locator(page, start, end) for number, _, page, start, end in toc}
    return {h.number: locator(h.page, h.start, h.end) for h in body_headings(pages)}


# ----------------------------------------------------------------------------- search areas (B3)

GRUNDLAGEN_TITLE = re.compile(
    r"Grundlage|Theor|Stand der (?:Forschung|Technik|Literatur)|Begriff|Hintergrund|"
    r"Rahmen|Literatur(?:review|überblick|analyse)|Definition",
    re.I,
)
FAZIT_TITLE = re.compile(r"Fazit|Schluss|Zusammenfassung|Ausblick|Diskussion|Conclusion", re.I)


@dataclass(frozen=True)
class Area:
    """Text ranges (page, start, end) of one catalog search area.

    ``located`` is True only if the boundaries were found by headings. An unlocated area falls back
    to a broader range and can never support a negative answer.
    """

    name: str
    ranges: tuple[tuple[int, int, int], ...] = ()
    located: bool = False
    note: str = ""


def _ranges(pages: Mapping[int, str], begin: float, end: float) -> tuple[tuple[int, int, int], ...]:
    result = []
    for rank, (page, text) in enumerate(sorted(pages.items())):
        start = round(max(0.0, begin - rank) * len(text))
        stop = round(min(1.0, end - rank) * len(text))
        if 0 <= start < stop <= len(text):
            result.append((page, start, stop))
    return tuple(result)


def areas(pages: Mapping[int, str], complete: bool) -> dict[str, Area]:
    """Search areas of the catalog (``suchbereiche``) by located chapter headings."""
    if not pages:
        return {}
    total = float(len(pages))
    whole = Area("gesamt", _ranges(pages, 0.0, total), True)
    first = min(pages)
    result = {
        "gesamt": whole,
        "deckblatt": Area("deckblatt", ((first, 0, len(pages[first])),), True),
    }
    part = text_part(pages, complete)
    mains = [
        h
        for h in body_headings(pages)
        if h.top_level and part.begin is not None and part.begin <= h.position < (part.end or total)
    ]
    bib = heading_position(pages, "bibliography", after=part.begin if part.begin else -1.0)
    appendix = [
        position(pages, page, m.start())
        for page, text in sorted(pages.items())
        for m in APPENDIX.finditer(text)
        if part.end is not None and position(pages, page, m.start()) >= part.end
    ]
    if bib:
        bib_end = min([a for a in appendix if a > bib[0]] or [total])
        result["literaturverzeichnis"] = Area(
            "literaturverzeichnis", _ranges(pages, bib[0], bib_end), True
        )
    if appendix:
        result["anhang"] = Area("anhang", _ranges(pages, min(appendix), total), True)
    if not mains or not part.determinable:
        note = "chapters not located; whole document used"
        for name in ("verzeichnisse", "einleitung", "grundlagen", "hauptteil", "fazit"):
            result[name] = Area(name, whole.ranges, False, note)
        result.setdefault("literaturverzeichnis", Area("literaturverzeichnis", whole.ranges, False))
        result.setdefault("anhang", Area("anhang", (), False, "no appendix heading located"))
        return result
    bounds = [h.position for h in mains] + [part.end]
    chapter = {h.number: (bounds[i], bounds[i + 1]) for i, h in enumerate(mains)}
    result["verzeichnisse"] = Area("verzeichnisse", _ranges(pages, 1.0, part.begin), True)
    result["einleitung"] = Area("einleitung", _ranges(pages, *chapter[mains[0].number]), True)
    last = mains[-1]
    result["fazit"] = Area(
        "fazit",
        _ranges(pages, *chapter[last.number]),
        len(mains) > 1,
        "" if FAZIT_TITLE.search(last.title) else "last chapter used as conclusion",
    )
    inner = mains[1:-1]
    basics = [h for h in inner if GRUNDLAGEN_TITLE.search(h.title)]
    if basics:
        result["grundlagen"] = Area(
            "grundlagen",
            tuple(r for h in basics for r in _ranges(pages, *chapter[h.number])),
            True,
        )
        after = inner.index(basics[-1]) + 1
        main_part = [h for h in inner[after:] if h not in basics] or [
            h for h in inner if h not in basics
        ]
    else:
        result["grundlagen"] = Area(
            "grundlagen",
            tuple(r for h in inner[:1] for r in _ranges(pages, *chapter[h.number])),
            False,
            "no foundations chapter by title; second chapter used",
        )
        main_part = inner[1:] or inner
    result["hauptteil"] = Area(
        "hauptteil",
        tuple(r for h in main_part for r in _ranges(pages, *chapter[h.number])),
        bool(main_part) and bool(basics),
    )
    result.setdefault("literaturverzeichnis", Area("literaturverzeichnis", (), False))
    result.setdefault("anhang", Area("anhang", (), False, "no appendix heading located"))
    return result


# ----------------------------------------------------------------------------- quote matching

_TYPO = str.maketrans(
    {
        "„": '"',
        "“": '"',
        "”": '"',
        "»": '"',
        "«": '"',
        "‚": "'",
        "‘": "'",
        "’": "'",
        "›": "'",
        "‹": "'",
        "–": "-",
        "—": "-",
        "\u00a0": " ",
    }
)
_ABBREVIATIONS = re.compile(
    r"\b(?:z\.\s?B|d\.\s?h|u\.\s?a|vgl|bzw|ca|Nr|S|Abb|Tab|Kap|et al|usw|etc|ggf|evtl|bspw|"
    r"i\.\s?d\.\s?R|o\.\s?Ä|Hrsg|Aufl|Jg|Vol|Dr|Prof)\.",
    re.I,
)
MIN_QUOTE_CHARS = 30
MIN_QUOTE_WORDS = 5
MAX_QUOTE_SENTENCES = 3


def normalized(text: str) -> tuple[str, list[int]]:
    """Text with unified quotes/dashes, removed soft/line-end hyphens and collapsed whitespace.

    Returns the normalized text and, per normalized character, its offset in ``text``.
    """
    out: list[str] = []
    index: list[int] = []
    i, n = 0, len(text)
    while i < n:
        char = text[i]
        if char == "\u00ad":
            i += 1
            continue
        if char == "-" and 0 < i and text[i - 1].isalpha() and i + 1 < n and text[i + 1] in "\r\n":
            j = i + 1
            while j < n and text[j].isspace():
                j += 1
            if j < n and text[j].islower():
                i = j  # "Silben-\ntrennung" -> "Silbentrennung"
                continue
        char = char.translate(_TYPO)
        if char.isspace():
            if out and out[-1] == " ":
                i += 1
                continue
            char = " "
        lower = char.lower()
        out.append(lower if len(lower) == 1 else char)
        index.append(i)
        i += 1
    return "".join(out), index


def quote_problem(quote: str) -> str:
    """Why a quote cannot serve as evidence (empty if it can). Catalog: at most three sentences."""
    text = " ".join(quote.split())
    if len(text) < MIN_QUOTE_CHARS or len(text.split()) < MIN_QUOTE_WORDS:
        return f"quote shorter than {MIN_QUOTE_CHARS} characters or {MIN_QUOTE_WORDS} words"
    sentences = len(re.findall(r"[.!?](?:\s|$)", _ABBREVIATIONS.sub("", text)))
    if sentences > MAX_QUOTE_SENTENCES:
        return f"quote longer than {MAX_QUOTE_SENTENCES} sentences"
    return ""


def find_quote(
    pages: Mapping[int, str],
    quote: str,
    hint: int | None = None,
    allowed: tuple[tuple[int, int, int], ...] | None = None,
):
    """Locate a quote; returns (page, start, end) in original offsets or None.

    With ``allowed`` the match must lie inside one of the (page, start, end) ranges, i.e. inside
    the search area of the question. A match establishes the location only.
    """
    needle, _ = normalized(" ".join(quote.split()))
    needle = needle.strip()
    if quote_problem(quote) or not needle:
        return None
    order = ([hint] if hint in pages else []) + [p for p in sorted(pages) if p != hint]
    for page in order:
        haystack, index = normalized(pages[page])
        start = haystack.find(needle)
        while start >= 0:
            begin, end = index[start], index[start + len(needle) - 1] + 1
            if allowed is None or any(p == page and a <= begin and end <= b for p, a, b in allowed):
                return page, begin, end
            start = haystack.find(needle, start + 1)
    return None
