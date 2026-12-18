"""Layer-1 handlers for outline, abbreviations, writing perspective, quotations and figure sources.

Same rules as ``s1_doc_handlers``: a located span establishes the location only, a failed search
stays UNCLEAR, and NOT_FULFILLED needs located evidence of the defect (``violated``).
"""

import re

from app.assessments.contracts import Answer
from app.assessments.s1_checks import (
    FAZIT_TITLE,
    GRUNDLAGEN_TITLE,
    body_headings,
    captions,
    chapter_lengths,
    outline,
    position,
    text_part,
    text_part_ranges,
)
from app.assessments.s1_doc_handlers import _brutto, _part
from app.assessments.s1_handler_types import (
    HandlerContext,
    Outcome,
    absent,
    locator,
    unverifiable,
    violated,
)
from app.assessments.s1_inputs import NotVerifiableReason
from app.research import citation_mentions as cs
from app.services.language_tool import QUOTED

MAX_EVIDENCE = 20


def _in_text_part(ctx: HandlerContext):
    """(page -> (start, end)) of the delimited text part, or an honest NOT_VERIFIABLE outcome."""
    if not ctx.inputs.extraction_complete:
        return unverifiable(NotVerifiableReason.EXTRACTION_UNRELIABLE, "Extraction is incomplete")
    ranges = text_part_ranges(ctx.inputs.pages, ctx.inputs.extraction_complete)
    if not ranges:
        return unverifiable(
            NotVerifiableReason.CONTEXT_INCOMPLETE, "Text part cannot be delimited by headings"
        )
    return ranges


# ------------------------------------------------------------------------------------ outline (1.3)


def handle_subsections(ctx: HandlerContext) -> Outcome:
    """1.3-K2: every divided level has at least two subsections.

    The numbering comes from the table of contents (body headings only as fallback), and numbered
    lines that read like amounts ("2.5 Mio. Euro") are no headings (M6).
    """
    numbers = outline(ctx.inputs.pages)
    scope = ("verzeichnisse",)
    if not numbers:
        return absent(ctx, scope, "Numbered headings")
    children: dict[str, set[str]] = {}
    for number in numbers:
        if "." in number:
            children.setdefault(number.rsplit(".", 1)[0], set()).add(number)
    single = sorted(parent for parent, kids in children.items() if len(kids) == 1)
    if single:
        evidence = tuple(numbers[next(iter(children[p]))] for p in single[:MAX_EVIDENCE])
        return violated(
            ctx,
            "Single subsection under "
            + ", ".join(f"{p} (only {next(iter(children[p]))})" for p in single),
            evidence,
            scope,
            "Located outline has a level with only one subsection",
            float(len(single)),
        )
    evidence = tuple(numbers[n] for n in sorted(numbers)[:MAX_EVIDENCE])
    return Outcome(
        Answer.FULFILLED,
        f"Every divided level has two or more subsections ({len(numbers)} numbered headings)",
        evidence,
        scope,
        None,
        0.0,
    )


def handle_main_part_share(ctx: HandlerContext) -> Outcome:
    """1.3-E3: the analysis/main part is at least as long as the foundation chapters together.

    Chapters are classified by their titles (first chapter: introduction, last: conclusion).
    """
    part = _part(ctx)
    if isinstance(part, Outcome):
        return part
    chapters = chapter_lengths(ctx.inputs.pages, part, mode="top")
    scope = ("verzeichnisse",)
    if len(chapters) < 3:
        return absent(ctx, scope, "At least three main chapters")
    inner = chapters[1:-1] if FAZIT_TITLE.search(chapters[-1][0].title) else chapters[1:]
    basics = [(h, n) for h, n in inner if GRUNDLAGEN_TITLE.search(h.title)]
    main = [(h, n) for h, n in inner if (h, n) not in basics]
    if not basics or not main:
        return Outcome(
            Answer.UNCLEAR,
            "Foundation or main chapters not identifiable by their titles",
            tuple(locator(h.page, h.start, h.end) for h, _ in chapters[:MAX_EVIDENCE]),
            scope,
        )
    basic_pages, main_pages = sum(n for _, n in basics), sum(n for _, n in main)
    ratio = round(main_pages / basic_pages, 3) if basic_pages else 0.0
    evidence = tuple(locator(h.page, h.start, h.end) for h, _ in basics + main)
    text = (
        f"main part {main_pages:g} pages ({', '.join(h.number for h, _ in main)}), foundations "
        f"{basic_pages:g} pages ({', '.join(h.number for h, _ in basics)}). {_brutto(part)}"
    )
    if part.captions:
        return Outcome(Answer.UNCLEAR, "Brutto-Hinweis: " + text, evidence, scope, None, ratio)
    if ratio >= 1:
        return Outcome(Answer.FULFILLED, text, evidence, scope, None, ratio)
    reason = "Measured main part shorter than foundations"
    return violated(ctx, text, evidence, scope, reason, ratio)


# --------------------------------------------------------------------------- abbreviations (4.2-E2)

ABBREVIATION_LIST = re.compile(
    r"(?im)^(?:#{1,3}\s*)?(?:Abkürzungsverzeichnis|Abkürzungen|Akronymverzeichnis"
    r"|List of Abbreviations)\s*$"
)
_ABBREVIATION = re.compile(r"\b[A-ZÄÖÜ][A-ZÄÖÜ0-9&]{1,5}s?\b")
_ROMAN = re.compile(r"^[IVXLC]+$")


def handle_abbreviations(ctx: HandlerContext) -> Outcome:
    """4.2-E2: every technical abbreviation used at least twice in the text part is listed."""
    ranges = _in_text_part(ctx)
    if isinstance(ranges, Outcome):
        return ranges
    pages = ctx.inputs.pages
    used: dict[str, list[str]] = {}
    for page, (start, end) in sorted(ranges.items()):
        for match in _ABBREVIATION.finditer(pages[page], start, end):
            token = match.group().rstrip("s") if match.group().endswith("s") else match.group()
            if not _ROMAN.match(token):
                used.setdefault(token, []).append(locator(page, match.start(), match.end()))
    used = {t: spots for t, spots in used.items() if len(spots) >= 2}
    scope = ("verzeichnisse", "gesamt")
    if not used:
        return absent(ctx, scope, "Abbreviations used repeatedly")
    heading = next(
        (
            (page, match)
            for page, text in sorted(pages.items())
            for match in ABBREVIATION_LIST.finditer(text)
        ),
        None,
    )
    if heading is None:
        return Outcome(
            Answer.UNCLEAR,
            f"{len(used)} abbreviations used; no list of abbreviations located",
            tuple(spots[0] for spots in list(used.values())[:MAX_EVIDENCE]),
            scope,
        )
    page, match = heading
    begin = position(pages, page, match.end())
    following = [h.position for h in body_headings(pages) if h.position > begin]
    part = text_part(pages, ctx.inputs.extraction_complete)
    stop = min(following + [part.begin or float(len(pages))])
    listing = " ".join(
        text[max(0, round((begin - rank) * len(text))) : round(min(1.0, stop - rank) * len(text))]
        for rank, (_, text) in enumerate(sorted(pages.items()))
        if rank + 1 > begin and rank < stop
    )
    missing = sorted(t for t in used if not re.search(rf"\b{re.escape(t)}\b", listing))
    measurement = round(1 - len(missing) / len(used), 3)
    if not missing:
        return Outcome(
            Answer.FULFILLED,
            f"All {len(used)} repeatedly used abbreviations are in the list",
            (locator(page, match.start(), match.end()),),
            scope,
            None,
            measurement,
        )
    return violated(
        ctx,
        f"Abbreviations used but not listed: {missing[:30]}",
        (locator(page, match.start(), match.end()),)
        + tuple(used[t][0] for t in missing[: MAX_EVIDENCE - 1]),
        scope,
        "Located abbreviations are missing from the located list",
        measurement,
    )


# ----------------------------------------------------------------------------- perspective (4.3-E2)

FIRST_PERSON = re.compile(r"\b(?:ich|wir|mich|mir|mein\w*|uns|unser\w*)\b", re.I)


def handle_perspective(ctx: HandlerContext) -> Outcome:
    """4.3-E2 (Palleduhn Kap. 8.1.2): no first person singular or plural in the text part.

    Only the delimited text part is checked, so declarations, preface and appendices (interview
    transcripts) are excluded; quoted passages are excluded as well (H3).
    """
    ranges = _in_text_part(ctx)
    if isinstance(ranges, Outcome):
        return ranges
    part = text_part(ctx.inputs.pages, ctx.inputs.extraction_complete)
    hits = []
    counts: dict[str, int] = {}
    for page, (start, end) in sorted(ranges.items()):
        text = ctx.inputs.pages[page]
        quoted = [m.span() for m in QUOTED.finditer(text)]
        for match in FIRST_PERSON.finditer(text, start, end):
            if any(a <= match.start() and match.end() <= b for a, b in quoted):
                continue
            word = match.group().lower()
            counts[word] = counts.get(word, 0) + 1
            hits.append(locator(page, match.start(), match.end()))
    scope = ("gesamt",)
    if not hits:
        # The evidence is the checked range (catalog belege.bereich): its two boundary headings.
        return Outcome(
            Answer.FULFILLED,
            "No first-person form in the text part outside quotations "
            "(checked range: first main chapter to bibliography/appendix)",
            part.evidence,
            scope,
            None,
            0.0,
        )
    listing = ", ".join(f"{word}={n}" for word, n in sorted(counts.items()))
    return violated(
        ctx,
        f"First-person forms in the text part outside quotations: {listing}",
        tuple(hits[:MAX_EVIDENCE]),
        scope,
        "Located first-person forms in the text part",
        float(len(hits)),
    )


# ------------------------------------------------------------------------------ quotations (4.5-K3)

MIN_QUOTE_WORDS = 8
_PAGE_REF = re.compile(r"S\.\s*\d+|p\.\s*\d+")


def handle_literal_quotes(ctx: HandlerContext) -> Outcome:
    """4.5-K3: marked literal quotations carry a page reference.

    Only quotations in quotation marks can be found; unmarked literal quotes stay invisible, so
    the best answer is PARTIAL. Footnote styles keep the page in the footnote and stay UNCLEAR.
    """
    ranges = _in_text_part(ctx)
    if isinstance(ranges, Outcome):
        return ranges
    pages = ctx.inputs.pages
    quotes = []
    for page, (start, end) in sorted(ranges.items()):
        for match in QUOTED.finditer(pages[page], start, end):
            if len(match.group().split()) >= MIN_QUOTE_WORDS:
                quotes.append((page, match))
    scope = ("gesamt",)
    if not quotes:
        return absent(ctx, scope, "Literal quotations in quotation marks")
    if any(m.style == cs.FOOTNOTE for m in cs.mentions(pages)):
        return Outcome(
            Answer.UNCLEAR,
            f"{len(quotes)} quotations; footnote citations keep the page in the footnote",
            tuple(locator(p, m.start(), m.end()) for p, m in quotes[:MAX_EVIDENCE]),
            scope,
        )
    missing = [
        (page, m)
        for page, m in quotes
        if not _PAGE_REF.search(pages[page][m.end() : m.end() + 120].split("\n\n")[0])
    ]
    share = round(1 - len(missing) / len(quotes), 3)
    if missing:
        return violated(
            ctx,
            f"{len(missing)} of {len(quotes)} literal quotations without page reference",
            tuple(locator(p, m.start(), m.end()) for p, m in missing[:MAX_EVIDENCE]),
            scope,
            "Located quotations without a page reference in the following citation",
            share,
        )
    return Outcome(
        Answer.PARTIAL,
        f"All {len(quotes)} marked quotations carry a page reference; unmarked literal quotes "
        "cannot be detected from text",
        tuple(locator(p, m.start(), m.end()) for p, m in quotes[:MAX_EVIDENCE]),
        scope,
        None,
        share,
    )


# -------------------------------------------------------------------------- figure sources (4.5-E2)

SOURCE_NOTE = re.compile(
    r"Quelle\s*:|In Anlehnung an|Eigene Darstellung|Eigene Abbildung|Source\s*:|nach\s+\[?[A-ZÄÖÜ]",
    re.I,
)


def handle_figure_sources(ctx: HandlerContext) -> Outcome:
    """4.5-E2: every figure/table caption carries a source note (or marks itself as own work)."""
    ranges = _in_text_part(ctx)
    if isinstance(ranges, Outcome):
        return ranges
    pages = ctx.inputs.pages
    found = [c for c in captions(pages) if c["page"] in ranges]
    scope = ("gesamt",)
    if not found:
        return absent(ctx, scope, "Figure or table captions")
    without = []
    for caption in found:
        text = pages[caption["page"]]
        near = text[max(0, caption["start"] - 200) : caption["end"] + 200]
        if not SOURCE_NOTE.search(near):
            without.append(caption)
    share = round(1 - len(without) / len(found), 3)
    if not without:
        return Outcome(
            Answer.FULFILLED,
            f"All {len(found)} captions carry a source note or mark own work",
            tuple(locator(c["page"], c["start"], c["end"]) for c in found[:MAX_EVIDENCE]),
            scope,
            None,
            share,
        )
    # A caption without a note may be the author's own figure: candidate only.
    return Outcome(
        Answer.UNCLEAR,
        f"Candidate: {len(without)} of {len(found)} captions without source note",
        tuple(locator(c["page"], c["start"], c["end"]) for c in without[:MAX_EVIDENCE]),
        scope,
        None,
        share,
    )
