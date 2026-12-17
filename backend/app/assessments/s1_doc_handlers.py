"""Rule handlers of layer 1 for cover, text part, lists, citations and the source list (text only).

Rules for every handler here:
- A located quote or heading establishes the location only.
- Nothing returns NOT_FULFILLED: a measured deviation or a failed search is a candidate (UNCLEAR)
  until the rule and its threshold are approved (TODO(OF-14)). Lost extraction is NOT_VERIFIABLE.
- The text part is measured gross. A gross value is an upper bound: it can prove "not above the
  maximum" but never "reaches the minimum" without reliable layout measurements.
- The total page count of the PDF is never used as an extent.
"""

import re

from app.assessments.contracts import Answer
from app.assessments.s1_checks import (
    APPENDIX,
    CAPTION,
    LIST_ENTRY_PAGE,
    TextPart,
    captions,
    chapter_lengths,
    heading_position,
    position,
    text_part,
)
from app.assessments.s1_handler_types import (
    HandlerContext,
    Outcome,
    absent,
    locator,
    unverifiable,
)
from app.assessments.s1_inputs import NotVerifiableReason
from app.research import citation_style as cs

MAX_EVIDENCE = 20

# ----------------------------------------------------------------------------- cover (4.1-K1)

COVER_FIELDS: dict[str, str] = {
    "Thema der Arbeit": r"\bThema\b|\bTitel\b",
    "Art der Arbeit": (
        r"Projektarbeit|Bachelorarbeit|Bachelor[- ]Thesis|Praxisarbeit|Studienarbeit|\bPA\s?[12]\b"
    ),
    "Hochschule": r"DHBW|Duale Hochschule|Hochschule",
    "Standort": r"Standort|Campus|Mosbach|Heilbronn|Bad Mergentheim",
    "Studiengang": r"Studiengang|Fakultät|Bachelor of",
    "Studienrichtung": r"Studienrichtung|Vertiefung|Schwerpunkt",
    "Kurs": r"\bKurs\b|Jahrgang",
    "Verfasser*in": r"Verfasser|\bAutor|vorgelegt von|\bName\s*:",
    "Ausbildungsbetrieb": r"Ausbildungsbetrieb|Dualer Partner|Unternehmen|\bFirma\b",
    "Wissenschaftliche Betreuung": (
        r"Wissenschaftlich\w*\s+(?:Betreu|Gutacht)|Erstgutachter|Erstprüfer"
        r"|Betreuer\w*(?!.*(?:Betrieb|Unternehmen|Firma))"
    ),
    "Betriebliche Betreuung": (
        r"Betrieblich\w*\s+Betreu|Betreuer\w*\s+im\s+(?:Unternehmen|Betrieb)|Fachbetreu"
    ),
    "Bearbeitungszeitraum": (
        r"Bearbeitungszeitraum|\bZeitraum\b"
        r"|\d{1,2}\.\d{1,2}\.\d{2,4}\s*(?:-|–|bis)\s*\d{1,2}\.\d{1,2}\.\d{2,4}"
    ),
    "Abgabedatum": r"Abgabe(?:datum|termin)?|eingereicht am",
    "Studienjahr": r"Studienjahr|Semester",
    "Praxisphase": r"Praxisphase|Theoriephase|Praxismodul",
    "Zweitgutachtung": r"Zweitgutacht\w*|Zweitprüfer\w*",
}
MATRIKEL = re.compile(r"(?i)\bMatrikel\w*|\bMatr\.?\s?-?\s?Nr\b")


def cover_matches(page_text: str) -> tuple[dict[str, tuple[int, int]], list[tuple[int, int]]]:
    """Cover fields (first line that names them) and Matrikel hits as (start, end) per label."""
    lines = [(m.start(), m.end(), m.group()) for m in re.finditer(r"[^\r\n]+", page_text)]
    found: dict[str, tuple[int, int]] = {}
    for label, pattern in COVER_FIELDS.items():
        for start, end, line in lines:
            if re.search(pattern, line, re.I):
                found[label] = (start, end)
                break
    if "Thema der Arbeit" not in found:
        # Fallback: the first line of at least three words that names no other field.
        for start, end, line in lines:
            others = (p for lab, p in COVER_FIELDS.items() if lab != "Thema der Arbeit")
            if len(line.split()) >= 3 and not any(re.search(p, line, re.I) for p in others):
                found["Thema der Arbeit"] = (start, end)
                break
    matrikel = [(m.start(), m.end()) for m in MATRIKEL.finditer(page_text)]
    return found, matrikel


def handle_cover(ctx: HandlerContext) -> Outcome:
    fields = ctx.params.get("deckblatt_pflichtangaben")
    if not fields:
        return unverifiable(
            NotVerifiableReason.OPEN_PARAMETER, "Parameter deckblatt_pflichtangaben is open"
        )
    unknown = [f for f in fields if f not in COVER_FIELDS]
    if unknown:
        return unverifiable(
            NotVerifiableReason.OPEN_PARAMETER, f"No detection rule for cover fields: {unknown}"
        )
    pages = ctx.inputs.pages
    if not pages:
        return unverifiable(NotVerifiableReason.EXTRACTION_UNRELIABLE, "No page text")
    page = min(pages)
    found, matrikel = cover_matches(pages[page])
    present = [f for f in fields if f in found]
    missing = [f for f in fields if f not in found]
    evidence = tuple(locator(page, *found[f]) for f in present)
    evidence += tuple(locator(page, *span) for span in matrikel[:1])
    scope = ("deckblatt",)
    text = (
        f"{len(present)} of {len(fields)} cover fields located by label; "
        f"missing: {missing or 'none'}"
    )
    if matrikel:
        text += "; a matriculation number label is on the cover (not allowed)"
    measurement = float(len(present))
    if not present:
        outcome = absent(ctx, scope, "Cover fields")
        return Outcome(outcome.answer, text, evidence, scope, outcome.reason, measurement)
    answer = Answer.FULFILLED if not missing and not matrikel else Answer.PARTIAL
    return Outcome(
        answer, text + "; a label match gives the location only", evidence, scope, None, measurement
    )


# ----------------------------------------------------------------------------- text part (4.4, 1.3)


def _part(ctx: HandlerContext) -> TextPart | Outcome:
    if ctx.params.get("textteil_definition") is None:
        return unverifiable(
            NotVerifiableReason.OPEN_PARAMETER, "Parameter textteil_definition is open"
        )
    if not ctx.inputs.extraction_complete:
        return unverifiable(NotVerifiableReason.EXTRACTION_UNRELIABLE, "Extraction is incomplete")
    part = text_part(ctx.inputs.pages, ctx.inputs.extraction_complete)
    if not part.determinable:
        return unverifiable(
            NotVerifiableReason.CONTEXT_INCOMPLETE,
            "Text part cannot be delimited: "
            + "; ".join(part.notes or ("boundaries not located",)),
        )
    return part


def _brutto(part: TextPart) -> str:
    base = f"text part {part.gross_pages} pages gross (PDF-page share, not printed page numbers)"
    return (
        base + f"; {part.captions} figure/table captions inside; deduction not determinable. "
        "The gross value is an upper bound only, even without captions"
    )


def handle_textteil_defined(ctx: HandlerContext) -> Outcome:
    part = _part(ctx)
    if isinstance(part, Outcome):
        return part
    scope = ("verzeichnisse", "gesamt")
    return Outcome(
        Answer.UNCLEAR,
        "Brutto-Hinweis: " + _brutto(part),
        part.evidence,
        scope,
        None,
        part.gross_pages,
    )


def _extent(ctx: HandlerContext):
    limits = ctx.params.get("umfang_seiten")
    pair = limits.get(ctx.work_type) if isinstance(limits, dict) else None
    if not pair or len(pair) != 2:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "Extent for the work type is open")
    part = _part(ctx)
    return part if isinstance(part, Outcome) else (part, float(pair[0]), float(pair[1]))


def handle_extent_minimum(ctx: HandlerContext) -> Outcome:
    result = _extent(ctx)
    if isinstance(result, Outcome):
        return result
    part, low, _ = result
    gross, scope = part.gross_pages, ("gesamt",)
    if gross < low:
        text = f"Candidate: even the gross value is below the minimum {low:g}. "
    else:
        text = (
            f"Brutto-Hinweis: the gross value reaches the minimum {low:g}; "
            "the net value is unknown. "
        )
    return Outcome(Answer.UNCLEAR, text + _brutto(part), part.evidence, scope, None, gross)


def handle_extent_maximum(ctx: HandlerContext) -> Outcome:
    result = _extent(ctx)
    if isinstance(result, Outcome):
        return result
    part, _, high = result
    gross, scope = part.gross_pages, ("gesamt",)
    if gross <= high:  # net <= gross, so the upper bound is enough
        return Outcome(
            Answer.FULFILLED,
            f"{_brutto(part)}; maximum {high:g} not exceeded",
            part.evidence,
            scope,
            None,
            gross,
        )
    kind = "Brutto-Hinweis: gross value above"
    return Outcome(
        Answer.UNCLEAR,
        f"{kind} the maximum {high:g}. {_brutto(part)}",
        part.evidence,
        scope,
        None,
        gross,
    )


def handle_chapter_share(ctx: HandlerContext) -> Outcome:
    """1.3-E2: no main chapter above max_anteil_hauptkapitel of the text part."""
    limit = ctx.params.get("max_anteil_hauptkapitel")
    part = _part(ctx)
    if isinstance(part, Outcome):
        return part
    if limit is None:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "max_anteil_hauptkapitel is open")
    chapters = chapter_lengths(ctx.inputs.pages, part, mode="top")
    if not chapters:
        return absent(ctx, ("verzeichnisse",), "Main chapters")
    heading, length = max(chapters, key=lambda item: item[1])
    share = round(length / part.gross_pages, 3)
    evidence = part.evidence + (locator(heading.page, heading.start, heading.end),)
    text = (
        f"Brutto-Hinweis: largest main chapter {heading.number} has {share:.0%} of the "
        f"text part; limit {float(limit):.0%}. {_brutto(part)}"
    )
    return Outcome(Answer.UNCLEAR, text, evidence, ("verzeichnisse",), None, share)


def handle_section_length(ctx: HandlerContext) -> Outcome:
    """1.3-E4: every section without subsections reaches min_seiten_unterabschnitt."""
    minimum = ctx.params.get("min_seiten_unterabschnitt")
    part = _part(ctx)
    if isinstance(part, Outcome):
        return part
    if minimum is None:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "min_seiten_unterabschnitt is open")
    sections = chapter_lengths(ctx.inputs.pages, part, mode="leaf")
    if not sections:
        return absent(ctx, ("verzeichnisse",), "Numbered sections")
    short = [(h, n) for h, n in sections if n < float(minimum)]
    shortest = min(n for _, n in sections)
    evidence = part.evidence + tuple(
        locator(h.page, h.start, h.end) for h, _ in (short or sections)[:MAX_EVIDENCE]
    )
    listing = ", ".join(f"{h.number} ({n:g})" for h, n in short) or "none gross"
    text = f"Brutto-Hinweis: sections below {float(minimum):g} pages: {listing}. {_brutto(part)}"
    return Outcome(Answer.UNCLEAR, text, evidence, ("verzeichnisse",), None, shortest)


# ----------------------------------------------------------------------------- lists (4.2)

KIND_LIST = {"FIGURE": "figures", "TABLE": "tables"}


def handle_figure_table_lists(ctx: HandlerContext) -> Outcome:
    """4.2-K3: a list of figures/tables exists for every kind that has captions."""
    found = captions(ctx.inputs.pages)
    if not found:
        return absent(ctx, ("verzeichnisse",), "Figure or table captions")
    kinds = sorted({c["kind"] for c in found})
    evidence, have = [], []
    for kind in kinds:
        first = next(c for c in found if c["kind"] == kind)
        evidence.append(locator(first["page"], first["start"], first["end"]))
        heading = heading_position(ctx.inputs.pages, KIND_LIST[kind])
        if heading:
            have.append(kind)
            evidence.append(locator(heading[1], heading[2], heading[3]))
    scope = ("verzeichnisse",)
    text = f"Kinds with captions: {kinds}; with list heading: {have}"
    if len(have) == len(kinds):
        return Outcome(Answer.FULFILLED, text, tuple(evidence), scope, None, 1.0)
    share = len(have) / len(kinds)
    if have:
        return Outcome(Answer.PARTIAL, text, tuple(evidence), scope, None, share)
    return Outcome(Answer.UNCLEAR, "Candidate: " + text, tuple(evidence), scope, None, share)


def handle_list_entries(ctx: HandlerContext) -> Outcome:
    """4.2-E1: number and title of the list entries match the captions. Pages stay unchecked."""
    pages = ctx.inputs.pages
    part = text_part(pages, ctx.inputs.extraction_complete)
    if part.begin is None:
        return unverifiable(NotVerifiableReason.CONTEXT_INCOMPLETE, "Text part start not located")
    listed: dict[tuple[str, int], tuple[str, str]] = {}
    body: dict[tuple[str, int], tuple[str, str]] = {}
    for page, text in sorted(pages.items()):
        for match in CAPTION.finditer(text):
            kind = "FIGURE" if match.group("kind").lower().startswith("abb") else "TABLE"
            title = LIST_ENTRY_PAGE.sub("", match.group("title")).strip()
            key = (kind, int(match.group("number")))
            # Everything before the text part is a list entry, everything after is a caption.
            target = listed if position(pages, page, match.start()) < part.begin else body
            target.setdefault(key, (cs.norm(title), locator(page, match.start(), match.end())))
    scope = ("verzeichnisse", "gesamt")
    if not listed or not body:
        return absent(ctx, scope, "List entries and captions")

    def same(a: str, b: str) -> bool:  # a list title may keep a trailing page number
        return bool(a) and bool(b) and (a.startswith(b) or b.startswith(a))

    wrong = sorted(k for k in listed if k not in body or not same(body[k][0], listed[k][0]))
    missing = sorted(k for k in body if k not in listed)
    evidence = tuple(v[1] for v in list(listed.values())[:MAX_EVIDENCE])
    total = len(set(listed) | set(body))
    share = round(1 - len(set(wrong) | set(missing)) / max(total, 1), 3)
    if not wrong and not missing:
        text = (
            "Numbers and titles of the list entries match the captions; "
            "page numbers not checked (layout data unavailable)"
        )
        return Outcome(Answer.PARTIAL, text, evidence, scope, None, share)
    text = (
        f"Candidate: entries not matching their caption: {wrong}; captions without entry: {missing}"
    )
    return Outcome(Answer.UNCLEAR, text, evidence, scope, None, share)


def handle_appendix_references(ctx: HandlerContext) -> Outcome:
    """4.2-E3: appendices are numbered and every one is referenced in the text."""
    pages = ctx.inputs.pages
    found = [
        (page, m)
        for page, text in sorted(pages.items())
        for m in APPENDIX.finditer(text)
        if not LIST_ENTRY_PAGE.search(m.group(0))
    ]
    scope = ("verzeichnisse", "anhang", "gesamt")
    if not found:
        return absent(ctx, scope, "Numbered appendix headings")
    first = min(position(pages, page, m.start()) for page, m in found)
    body = "\n".join(t for p, t in sorted(pages.items()) if position(pages, p, 0) + 1 <= first)
    labels = sorted({m.group("label") for _, m in found})
    unreferenced = [
        label
        for label in labels
        if not re.search(rf"(?:Anhang|Anlage)\s+{re.escape(label)}\b", body)
    ]
    evidence = tuple(locator(p, m.start(), m.end()) for p, m in found[:MAX_EVIDENCE])
    measurement = round(1 - len(unreferenced) / len(labels), 3)
    if not unreferenced:
        return Outcome(
            Answer.FULFILLED,
            f"Appendices {labels} are numbered and referenced before the appendix",
            evidence,
            scope,
            None,
            measurement,
        )
    return Outcome(
        Answer.UNCLEAR,
        f"Candidate: appendices without reference in the text: {unreferenced}",
        evidence,
        scope,
        None,
        measurement,
    )


def handle_bibliography_format(ctx: HandlerContext) -> Outcome:
    """4.2-E4: entries parse as one style and follow the order of that style."""
    entries = cs.bibliography(ctx.inputs.pages)
    scope = ("literaturverzeichnis",)
    if len(entries) < 2:
        return absent(ctx, scope, "At least two bibliography entries")
    unparsed = [e for e in entries if not (e.author and e.year) and not e.number]
    broken = cs.sort_violation(entries)
    evidence = tuple(locator(e.page, e.start, e.end) for e in entries[:MAX_EVIDENCE])
    measurement = round(1 - len(unparsed) / len(entries), 3)
    if not unparsed and broken is None:
        text = (
            f"{len(entries)} entries parse as one style and are in order; typography is not checked"
        )
        return Outcome(Answer.FULFILLED, text, evidence, scope, None, measurement)
    parts = []
    if unparsed:
        parts.append(f"{len(unparsed)} entries not parsable")
    if broken is not None:
        parts.append(f"order broken at entry {broken + 1}")
    return Outcome(
        Answer.UNCLEAR, "Candidate: " + "; ".join(parts), evidence, scope, None, measurement
    )


# ----------------------------------------------------------------------------- citations (4.5)


def _mention_evidence(items):
    return tuple(locator(m.page, m.start, m.end) for m in items[:MAX_EVIDENCE])


def handle_mentions_have_entries(ctx: HandlerContext) -> Outcome:
    """4.5-K1: every in-text citation has an entry. A match links mention and entry only."""
    entries, found = cs.bibliography(ctx.inputs.pages), cs.mentions(ctx.inputs.pages)
    scope = ("gesamt", "literaturverzeichnis")
    if not entries:
        return absent(ctx, scope, "Bibliography entries")
    matchable = [m for m in found if m.style != cs.FOOTNOTE]
    footnotes = [m for m in found if m.style == cs.FOOTNOTE]
    if not matchable:
        return (
            absent(ctx, scope, "Author-year or numeric citations")
            if not footnotes
            else Outcome(
                Answer.UNCLEAR,
                "Only footnote citations found; they cannot be linked to entries",
                _mention_evidence(footnotes),
                scope,
            )
        )
    unmatched = [m for m in matchable if not any(cs.matches(m, e) for e in entries)]
    measurement = round(1 - len(unmatched) / len(matchable), 3)
    if unmatched:
        names = ", ".join(sorted({m.author or f"[{m.number}]" for m in unmatched}))
        return Outcome(
            Answer.UNCLEAR,
            f"Candidate: {len(unmatched)} of {len(matchable)} citations without entry ({names})",
            _mention_evidence(unmatched),
            scope,
            None,
            measurement,
        )
    text = f"All {len(matchable)} citations link to a bibliography entry"
    if footnotes:
        return Outcome(
            Answer.PARTIAL,
            text + f"; {len(footnotes)} footnote citations not linked",
            _mention_evidence(matchable),
            scope,
            None,
            measurement,
        )
    return Outcome(Answer.FULFILLED, text, _mention_evidence(matchable), scope, None, measurement)


def handle_citation_consistency(ctx: HandlerContext) -> Outcome:
    """4.5-K2: one citation style throughout. Presets do not change this answer."""
    found = cs.mentions(ctx.inputs.pages)
    scope = ("gesamt",)
    if not found:
        return absent(ctx, scope, "Citations")
    used = sorted(cs.styles(found))
    examples = [next(m for m in found if m.style == style) for style in used]
    if len(used) == 1:
        return Outcome(
            Answer.FULFILLED,
            f"One citation style used throughout: {used[0]} ({len(found)} citations)",
            _mention_evidence(examples),
            scope,
            None,
            1.0,
        )
    return Outcome(
        Answer.UNCLEAR,
        f"Candidate: styles mixed: {used}",
        _mention_evidence(examples),
        scope,
        None,
        float(len(used)),
    )


def handle_entries_are_cited(ctx: HandlerContext) -> Outcome:
    """4.5-E1: every bibliography entry is cited at least once."""
    entries, found = cs.bibliography(ctx.inputs.pages), cs.mentions(ctx.inputs.pages)
    scope = ("gesamt", "literaturverzeichnis")
    if not entries:
        return absent(ctx, scope, "Bibliography entries")
    uncited = [e for e in entries if not any(cs.matches(m, e) for m in found)]
    evidence = tuple(locator(e.page, e.start, e.end) for e in (uncited or entries)[:MAX_EVIDENCE])
    measurement = round(1 - len(uncited) / len(entries), 3)
    footnotes = any(m.style == cs.FOOTNOTE for m in found)
    if not uncited:
        return Outcome(
            Answer.FULFILLED,
            f"All {len(entries)} entries are cited",
            evidence,
            scope,
            None,
            measurement,
        )
    note = "; footnote citations are not linked, so the list may be too long" if footnotes else ""
    return Outcome(
        Answer.UNCLEAR,
        f"Candidate: {len(uncited)} of {len(entries)} entries without citation{note}",
        evidence,
        scope,
        None,
        measurement,
    )


# ----------------------------------------------------------------------------- sources (3.1)


def negative_hits(entries, words) -> list:
    pattern = re.compile("|".join(rf"(?<!\w){re.escape(w)}(?!\w)" for w in words), re.I)
    return [e for e in entries if pattern.search(e.raw)]


def handle_scientific_share(ctx: HandlerContext) -> Outcome:
    """3.1-K2: Python counts and applies the negative list; classifying the rest stays open."""
    words = ctx.params.get("quellen_negativliste")
    if not words:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "quellen_negativliste is open")
    entries = cs.bibliography(ctx.inputs.pages)
    scope = ("literaturverzeichnis",)
    if not entries:
        return absent(ctx, scope, "Bibliography entries")
    hits = negative_hits(entries, words)
    upper = round(1 - len(hits) / len(entries), 3)
    minimum = ctx.params.get("min_anteil_wiss_quellen")
    evidence = tuple(locator(e.page, e.start, e.end) for e in (hits or entries)[:MAX_EVIDENCE])
    text = (
        f"{len(entries)} entries, {len(hits)} on the negative list; "
        f"the scientific share is at most {upper:.0%}. "
        "Classifying the remaining entries is still open"
    )
    if minimum is not None and upper < float(minimum):
        text = f"Candidate: even the upper bound is below {float(minimum):.0%}. " + text
    return Outcome(Answer.UNCLEAR, text, evidence, scope, None, upper)
