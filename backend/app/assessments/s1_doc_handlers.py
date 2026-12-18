"""Rule handlers of layer 1 for cover, text part, lists, citations and the source list (text only).

Rules for every handler here:
- A located quote or heading establishes the location only.
- NOT_FULFILLED only through ``violated``: located evidence or a complete measurement shows the
  defect, with search scope, reason and rule version, and only with complete extraction (B1).
  A failed search stays UNCLEAR (``absent``); lost extraction is NOT_VERIFIABLE.
- The text part is measured gross. A gross value is an upper bound of the net value: it proves
  "not above the maximum" and "below the minimum". Without figure/table captions inside the text
  part gross equals net by the catalog definition (``textteil_definition.zaehlung``).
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
    violated,
)
from app.assessments.s1_inputs import NotVerifiableReason
from app.research import citation_mentions as cs

MAX_EVIDENCE = 20

# ----------------------------------------------------------------------------- cover (4.1-K1)

# Detection patterns for the cover fields of SCRUM-20 (Palleduhn Kap. 7.1.3). The required list is
# the catalog parameter ``deckblatt_pflichtangaben``; a listed field without a pattern here makes
# 4.1-K1 NOT_VERIFIABLE instead of guessing. E-mail fields are matched to distinct addresses.
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
COVER_FIELDS: dict[str, str] = {
    "DHBW-Name": r"DHBW|Duale Hochschule",
    "Art der Arbeit": (
        r"Projektarbeit|Bachelorarbeit|Bachelor[- ]Thesis|Praxisarbeit|Studienarbeit"
        r"|Seminararbeit|\bPA\s?[12]\b"
    ),
    "Titel": r"\bThema\b|\bTitel\b",
    "Verfasser*in": r"Verfasser|\bAutor|vorgelegt von|eingereicht von|\bName\s*:",
    "Studiengang": r"Studiengang|Bachelor of",
    "Bearbeitungszeitraum": (
        r"Bearbeitungszeitraum|\bZeitraum\b"
        r"|\d{1,2}\.\d{1,2}\.\d{2,4}\s*(?:-|–|bis)\s*\d{1,2}\.\d{1,2}\.\d{2,4}"
    ),
    "Kurs": r"\bKurs\b",
    "Studiengangsleitung": r"Studiengangsleit\w*",
    "Wissenschaftliche Betreuung": (
        r"Wissenschaftlich\w*\s+(?:Betreu|Gutacht)|Erstgutachter|Erstprüfer"
        r"|Betreuer\w*(?!.*(?:Betrieb|Unternehmen|Firma))"
    ),
    "Unternehmen": r"Ausbildungsbetrieb|Dualer Partner|Unternehmen\b|\bFirma\b",
    "Unternehmensadresse": r"\b\d{5}\s+[A-ZÄÖÜ][\wäöüß-]+|Straße|Str\.",
    "Unternehmensbetreuung": (
        r"Betrieblich\w*\s+Betreu|Betreuer\w*\s+im\s+(?:Unternehmen|Betrieb)|Fachbetreu"
        r"|Unternehmensbetreu\w*"
    ),
    "E-Mail wissenschaftliche Betreuung": EMAIL.pattern,
    "E-Mail Unternehmensbetreuung": EMAIL.pattern,
    "Sperrvermerk": r"Sperrvermerk",
}
MATRIKEL = re.compile(r"(?i)\bMatrikel\w*|\bMatr\.?\s?-?\s?Nr\b")


_EMAIL_OWNER = {
    "E-Mail wissenschaftliche Betreuung": "Wissenschaftliche Betreuung",
    "E-Mail Unternehmensbetreuung": "Unternehmensbetreuung",
}


def cover_matches(page_text: str, fields) -> dict[str, tuple[int, int]]:
    """Cover fields (first line that names them) as (start, end) per label.

    E-mail fields are paired with the nearest address on or after their supervisor line so a
    student's own e-mail address is never silently mistaken for a supervisor's address.
    """
    lines = [(m.start(), m.end(), m.group()) for m in re.finditer(r"[^\r\n]+", page_text)]
    found: dict[str, tuple[int, int]] = {}
    for label in fields:
        if label.startswith("E-Mail"):
            continue
        for start, end, line in lines:
            if re.search(COVER_FIELDS[label], line, re.I):
                found[label] = (start, end)
                break
    email_spans = [m.span() for m in EMAIL.finditer(page_text)]
    used_emails: set[tuple[int, int]] = set()
    for label in fields:
        if not label.startswith("E-Mail"):
            continue
        owner = _EMAIL_OWNER.get(label)
        anchor = found.get(owner) if owner else None
        chosen = None
        if anchor is not None:
            # Prefer an e-mail on the same line or shortly after the corresponding supervisor.
            after = [s for s in email_spans if s not in used_emails and s[0] >= anchor[0]]
            if after:
                chosen = after[0]
        if chosen is None and owner not in found:
            remaining = [s for s in email_spans if s not in used_emails]
            if remaining:
                chosen = remaining[0]
        if chosen is not None:
            found[label] = chosen
            used_emails.add(chosen)
    if "Titel" in fields and "Titel" not in found:
        # Fallback: the first line of at least three words that names no other field.
        others = [COVER_FIELDS[f] for f in fields if f != "Titel"]
        for start, end, line in lines:
            if len(line.split()) >= 3 and not any(re.search(p, line, re.I) for p in others):
                found["Titel"] = (start, end)
                break
    return found


def handle_cover(ctx: HandlerContext) -> Outcome:
    """4.1-K1: required cover fields by label. The matriculation number is a separate sub-check."""
    fields = ctx.params.get("deckblatt_pflichtangaben")
    if not fields:
        return unverifiable(
            NotVerifiableReason.OPEN_PARAMETER,
            "Parameter deckblatt_pflichtangaben is open (field list from SCRUM-20 not adopted)",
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
    found = cover_matches(pages[page], fields)
    present = [f for f in fields if f in found]
    missing = [f for f in fields if f not in found]
    evidence = tuple(locator(page, *found[f]) for f in present)
    scope = ("deckblatt",)
    text = (
        f"{len(present)} of {len(fields)} cover fields located by label; "
        f"missing: {missing or 'none'}; a label match gives the location only"
    )
    measurement = float(len(present))
    if not present:
        outcome = absent(ctx, scope, "Cover fields")
        return Outcome(outcome.answer, text, evidence, scope, outcome.reason, measurement)
    # A missing label is a failed search, so it is PARTIAL (counted as unclear), never a "no".
    answer = Answer.FULFILLED if not missing else Answer.PARTIAL
    return Outcome(answer, text, evidence, scope, None, measurement)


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
    if not part.captions:
        return base + "; no figure/table captions inside, so gross equals net"
    return (
        base + f"; {part.captions} figure/table captions inside; deduction not determinable, "
        "the gross value is an upper bound only"
    )


def handle_textteil_defined(ctx: HandlerContext) -> Outcome:
    """4.4-K1: the text part can be delimited by the catalog definition (M10)."""
    part = _part(ctx)
    if isinstance(part, Outcome):
        if part.reason == NotVerifiableReason.CONTEXT_INCOMPLETE:
            # The delimitation is the question itself: a failed search is UNCLEAR.
            return Outcome(Answer.UNCLEAR, part.rationale, (), ("verzeichnisse", "gesamt"))
        return part
    return Outcome(
        Answer.FULFILLED,
        "Text part delimited from the first main chapter to the bibliography or appendix; "
        + _brutto(part),
        part.evidence,
        ("verzeichnisse", "gesamt"),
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
    if gross < low:  # net <= gross < minimum
        return violated(
            ctx,
            f"The text part is below the minimum {low:g}: {_brutto(part)}",
            part.evidence,
            scope,
            "Measured extent (an upper bound) is below the minimum",
            gross,
        )
    if not part.captions:
        return Outcome(
            Answer.FULFILLED,
            f"Minimum {low:g} reached: {_brutto(part)}",
            part.evidence,
            scope,
            None,
            gross,
        )
    text = f"Brutto-Hinweis: the gross value reaches the minimum {low:g}; the net value is unknown"
    return Outcome(Answer.UNCLEAR, f"{text}. {_brutto(part)}", part.evidence, scope, None, gross)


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
    if not part.captions:
        return violated(
            ctx,
            f"The text part exceeds the maximum {high:g}: {_brutto(part)}",
            part.evidence,
            scope,
            "Measured extent without figures/tables is above the maximum",
            gross,
        )
    return Outcome(
        Answer.UNCLEAR,
        f"Brutto-Hinweis: gross value above the maximum {high:g}. {_brutto(part)}",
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
        f"largest main chapter {heading.number} has {share:.0%} of the text part; "
        f"limit {float(limit):.0%}. {_brutto(part)}"
    )
    scope = ("verzeichnisse",)
    if part.captions:
        return Outcome(Answer.UNCLEAR, "Brutto-Hinweis: " + text, evidence, scope, None, share)
    if share <= float(limit):
        return Outcome(Answer.FULFILLED, text, evidence, scope, None, share)
    return violated(ctx, text, evidence, scope, "Measured chapter share above the limit", share)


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
    scope = ("verzeichnisse",)
    if short:  # a gross length below the minimum proves the net length is below it, too
        listing = ", ".join(f"{h.number} ({n:g})" for h, n in short)
        return violated(
            ctx,
            f"Sections below {float(minimum):g} pages: {listing}. {_brutto(part)}",
            evidence,
            scope,
            "Measured section length (an upper bound) below the minimum",
            shortest,
        )
    text = f"All sections reach {float(minimum):g} pages gross. {_brutto(part)}"
    # Only sections that actually contain a figure/table caption have an unknown net deduction.
    body_caps = [
        position(ctx.inputs.pages, c["page"], c["start"])
        for c in captions(ctx.inputs.pages)
        if part.begin <= position(ctx.inputs.pages, c["page"], c["start"]) < part.end
    ]
    leaf_bounds = []
    for idx, (h, _) in enumerate(sections):
        nxt = sections[idx + 1][0].position if idx + 1 < len(sections) else part.end
        leaf_bounds.append((h.position, nxt))
    has_caption_in_leaf = any(a <= cp < b for a, b in leaf_bounds for cp in body_caps)
    if has_caption_in_leaf:
        return Outcome(Answer.UNCLEAR, "Brutto-Hinweis: " + text, evidence, scope, None, shortest)
    return Outcome(Answer.FULFILLED, text, evidence, scope, None, shortest)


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
    # The missing list is a failed heading search: candidate only.
    return Outcome(Answer.UNCLEAR, "Candidate: " + text, tuple(evidence), scope, None, share)


def handle_list_entries(ctx: HandlerContext) -> Outcome:
    """4.2-E1: number, title, continuous numbering and (when layout data exists) page match."""
    pages = ctx.inputs.pages
    part = text_part(pages, ctx.inputs.extraction_complete)
    if part.begin is None:
        return unverifiable(NotVerifiableReason.CONTEXT_INCOMPLETE, "Text part start not located")
    listed: dict[tuple[str, int], tuple[str, str, str | None]] = {}
    body: dict[tuple[str, int], tuple[str, str, int]] = {}
    duplicate_body: list[tuple[str, int]] = []
    for page, text in sorted(pages.items()):
        for match in CAPTION.finditer(text):
            kind = "FIGURE" if match.group("kind").lower().startswith("abb") else "TABLE"
            raw_title = match.group("title")
            page_match = LIST_ENTRY_PAGE.search(raw_title)
            listed_page = (
                page_match.group(0).strip().lstrip(".\u2026 ").strip() if page_match else None
            )
            title = LIST_ENTRY_PAGE.sub("", raw_title).strip()
            key = (kind, int(match.group("number")))
            # Everything before the text part is a list entry, everything after is a caption.
            if position(pages, page, match.start()) < part.begin:
                listed.setdefault(
                    key, (cs.norm(title), locator(page, match.start(), match.end()), listed_page)
                )
            else:
                if key in body:
                    duplicate_body.append(key)
                body.setdefault(
                    key, (cs.norm(title), locator(page, match.start(), match.end()), page)
                )
    scope = ("verzeichnisse", "gesamt")
    if not listed or not body:
        return absent(ctx, scope, "List entries and captions")

    def same(a: str, b: str) -> bool:
        if not a or not b:
            return False
        if a == b:
            return True
        return min(len(a), len(b)) >= 6 and (a.startswith(b) or b.startswith(a))

    wrong = sorted(k for k in listed if k not in body or not same(body[k][0], listed[k][0]))
    missing = sorted(k for k in body if k not in listed)
    # Continuous numbering check per kind (1..N without gaps).
    numbering_gaps = []
    for kind in sorted({k[0] for k in body}):
        nums = sorted(num for k, num in body if k == kind)
        expected = list(range(1, len(nums) + 1))
        if nums != expected:
            numbering_gaps.append((kind, nums))
    # Printed page check when layout metrics are available.
    printed_map = ctx.inputs.layout_metrics.printed_pages if ctx.inputs.layout_metrics else {}
    page_mismatches = []
    pages_checked = False
    if printed_map:
        pages_checked = True
        for key, (_, _, listed_page) in listed.items():
            if key in body and listed_page:
                actual_printed = printed_map.get(body[key][2])
                if actual_printed and actual_printed.strip() != listed_page.strip():
                    page_mismatches.append((key, listed_page, actual_printed))
    total = len(set(listed) | set(body))
    defects = len(set(wrong) | set(missing) | {m[0] for m in page_mismatches}) + len(numbering_gaps)
    share = round(max(0.0, 1 - defects / max(total, 1)), 3)
    if (
        not wrong
        and not missing
        and not numbering_gaps
        and not duplicate_body
        and not page_mismatches
    ):
        evidence = tuple(v[1] for v in list(listed.values())[:MAX_EVIDENCE])
        if pages_checked:
            return Outcome(
                Answer.FULFILLED,
                "Numbers, titles, continuous numbering and printed page numbers match the captions",
                evidence,
                scope,
                None,
                share,
            )
        text = (
            "Numbers, titles and continuous numbering of the list entries match the captions; "
            "page numbers not checked (layout data unavailable)"
        )
        return Outcome(Answer.PARTIAL, text, evidence, scope, None, share)
    evidence = tuple(
        (
            [listed[k][1] for k in wrong if k in listed]
            + [body[k][1] for k in missing]
            + [listed[m[0]][1] for m in page_mismatches if m[0] in listed]
            + [body[k][1] for k in duplicate_body if k in body]
            + [body[k][1] for k in body if any(k[0] == g[0] for g in numbering_gaps)]
        )[:MAX_EVIDENCE]
    )
    parts = []
    if wrong:
        parts.append(f"entries not matching caption: {wrong}")
    if missing:
        parts.append(f"captions without entry: {missing}")
    if numbering_gaps:
        parts.append(f"non-continuous numbering: {numbering_gaps}")
    if duplicate_body:
        parts.append(f"duplicate caption numbers: {duplicate_body}")
    if page_mismatches:
        parts.append(f"page number mismatches: {page_mismatches}")
    return violated(
        ctx,
        "; ".join(parts),
        evidence,
        scope,
        "Located list entries, numbering or page numbers disagree with captions",
        share,
    )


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
    # A missing reference is a failed search (references may be worded differently).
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
    measurement = round(1 - len(unparsed) / len(entries), 3)
    if not unparsed and broken is None:
        text = (
            f"{len(entries)} entries parse as one style and are in order; typography is not checked"
        )
        evidence = tuple(locator(e.page, e.start, e.end) for e in entries[:MAX_EVIDENCE])
        return Outcome(Answer.FULFILLED, text, evidence, scope, None, measurement)
    if broken is not None and not unparsed:
        pair = entries[broken - 1 : broken + 1]
        return violated(
            ctx,
            f"Order broken at entry {broken + 1} ({pair[0].author} before {pair[1].author})",
            tuple(locator(e.page, e.start, e.end) for e in pair),
            scope,
            "Located entries are out of the order of the citation style",
            measurement,
        )
    evidence = tuple(locator(e.page, e.start, e.end) for e in unparsed[:MAX_EVIDENCE])
    return Outcome(
        Answer.UNCLEAR,
        f"Candidate: {len(unparsed)} entries not parsable, so the order cannot be checked",
        evidence,
        scope,
        None,
        measurement,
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
        text = f"{len(unmatched)} of {len(matchable)} citations without entry ({names})"
        if all(e.number or (e.author and e.year) for e in entries):
            return violated(
                ctx,
                text,
                _mention_evidence(unmatched),
                scope,
                "Located citations have no matching entry in a fully parsed bibliography",
                measurement,
            )
        return Outcome(
            Answer.UNCLEAR,
            f"Candidate: {text}; some entries are not parsable",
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
    counts = {style: sum(m.style == style for m in found) for style in used}
    examples = [m for style in used for m in [m for m in found if m.style == style][:3]]
    if len(used) == 1:
        return Outcome(
            Answer.FULFILLED,
            f"One citation style used throughout: {used[0]} ({len(found)} citations)",
            _mention_evidence(examples),
            scope,
            None,
            1.0,
        )
    text = f"Styles mixed: {counts}"
    if sum(n >= 2 for n in counts.values()) >= 2:  # a single stray hit may be a parsing artefact
        return violated(
            ctx,
            text,
            _mention_evidence(examples),
            scope,
            "At least two citation styles each located repeatedly",
            float(len(used)),
        )
    return Outcome(
        Answer.UNCLEAR,
        "Candidate: " + text,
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
    # A missing citation is a failed search (narrative citations are not parsed): candidate only.
    return Outcome(
        Answer.UNCLEAR,
        f"Candidate: {len(uncited)} of {len(entries)} entries without citation{note}",
        evidence,
        scope,
        None,
        measurement,
    )
