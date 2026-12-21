"""Layer-1 handlers for the source list (3.1), source balance (3.3-E2) and page references (4.5-E3).

KI+REGEL pattern: Python finds, counts and computes. Entries are classified by fixed rules on the
entry text; only entries the rules leave ``UNKLAR`` may be classified by the model (the executor
asks it once per run). The model never computes a share. Every share is reported as a range from
"unclear counts as not scientific" to "unclear counts as scientific", and a negative answer needs
the whole range below the threshold.
"""

import random
import re
from collections import Counter
from collections.abc import Mapping

from app.assessments.contracts import Answer
from app.assessments.provenance import content_digest
from app.assessments.s1_checks import areas, text_part_ranges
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
UNKLAR = "UNKLAR"
SCIENTIFIC = (
    "ZEITSCHRIFTENARTIKEL",
    "KONFERENZBEITRAG",
    "MONOGRAPHIE",
    "SAMMELBANDBEITRAG",
    "HOCHSCHULSCHRIFT",
)
NOT_SCIENTIFIC = ("NEGATIVLISTE", "PRAXISQUELLE", "INTERNETQUELLE")
SOURCE_TYPES = (*SCIENTIFIC, *NOT_SCIENTIFIC, UNKLAR)

# Negative-list categories from SCRUM-20 and how they show in an entry. ``None``: not detectable
# from the entry text (left to the classification or the human reviewer).
NEGATIVE_PATTERNS: dict[str, str | None] = {
    "Wikipedia": r"Wikipedia|Wikimedia",
    "Skripte": r"\bSkript\w*|Vorlesungs(?:skript|unterlage|folie)\w*|Foliensatz",
    "Schulungsunterlagen": (
        r"Schulungs(?:unterlage|material|folie)\w*|Trainings(?:unterlage|material)\w*"
        r"|Seminarunterlage\w*"
    ),
    "Trivialliteratur": None,
}
# Order matters: explicit scientific/corporate signals come before generic URL/DOI fallbacks.
_RULES = (
    ("KONFERENZBEITRAG", r"Proceedings|Conference|Konferenz|Tagungsband|Symposium|Workshop on"),
    (
        "ZEITSCHRIFTENARTIKEL",
        r"\bJournal\b|Zeitschrift|\bVol\.|\bJg\.|\bHeft\b|\bIssue\b|\d+\s*\(\d+\)\s*,\s*\d+\s*[-–]",
    ),
    ("SAMMELBANDBEITRAG", r"\bIn:\s|\(Hrsg\.\)|\(Eds?\.\)|\(ed\.\)"),
    ("HOCHSCHULSCHRIFT", r"Dissertation|Habilitation|Masterarbeit|Doctoral thesis|\bPhD\b"),
    (
        "MONOGRAPHIE",
        r"Verlag|Springer|Gabler|Vahlen|Wiley|Hanser|Pearson|Oldenbourg|Schäffer|Kohlhammer"
        r"|Elsevier|Routledge|Auflage|\bAufl\.|ISBN",
    ),
    (
        "PRAXISQUELLE",
        r"\bGmbH\b|\bAG\b|Unternehmen|\bintern\b|Geschäftsbericht|Whitepaper|Pressemitteilung"
        r"|Produktbeschreibung|Präsentation|Branchenbericht|Marktstudie",
    ),
    ("INTERNETQUELLE", r"https?://|www\.|abgerufen|Zugriff am|Online verfügbar|accessed"),
    # Bare DOI without book/thesis/proceedings markers defaults to journal article.
    ("ZEITSCHRIFTENARTIKEL", r"doi\.org|\bDOI\b"),
)


def negative_categories(words) -> list[tuple[str, str]]:
    """(category, pattern) for the negative-list categories that are detectable from text."""
    return [(w, NEGATIVE_PATTERNS[w]) for w in words or () if NEGATIVE_PATTERNS.get(w)]


def classify_entries(entries, negative_list) -> dict[str, str]:
    """Rule classification per entry id. Unmatched entries stay UNKLAR."""
    negative = negative_categories(negative_list)
    result = {}
    for entry in entries:
        if any(re.search(pattern, entry.raw, re.I) for _, pattern in negative):
            result[entry.id] = "NEGATIVLISTE"
            continue
        result[entry.id] = next(
            (name for name, pattern in _RULES if re.search(pattern, entry.raw)), UNKLAR
        )
    return result


def _types(ctx: HandlerContext, entries) -> dict[str, str]:
    known = dict(ctx.source_types or {})
    rules = classify_entries(entries, ctx.params.get("quellen_negativliste"))
    return {e.id: known.get(e.id, rules[e.id]) for e in entries}


def _bounds(types: Mapping[str, str], ids) -> tuple[int, int, int]:
    """(scientific for sure, scientific if every unclear entry were scientific, total)."""
    ids = list(ids)
    sure = sum(types[i] in SCIENTIFIC for i in ids)
    return sure, sure + sum(types[i] == UNKLAR for i in ids), len(ids)


def _entries(ctx: HandlerContext):
    entries = cs.bibliography(ctx.inputs.pages)
    if not entries:
        return None, absent(ctx, ("literaturverzeichnis",), "Bibliography entries")
    return entries, None


def _evidence(entries, ids):
    chosen = [e for e in entries if e.id in set(ids)] or entries
    return tuple(locator(e.page, e.start, e.end) for e in chosen[:MAX_EVIDENCE])


def _by_bounds(ctx, low, high, threshold, text, evidence, scope, measurement):
    if low >= threshold:
        return Outcome(Answer.FULFILLED, text, evidence, scope, None, measurement)
    if high < threshold:
        return violated(
            ctx, text, evidence, scope, "Even the upper bound is below the threshold", measurement
        )
    return Outcome(
        Answer.UNCLEAR, text + "; unclassified entries decide", evidence, scope, None, measurement
    )


def handle_source_count(ctx: HandlerContext) -> Outcome:
    """3.1-K1: number of scientific sources reaches min_anzahl_wiss_quellen for the work type."""
    limits = ctx.params.get("min_anzahl_wiss_quellen")
    minimum = limits.get(ctx.work_type) if isinstance(limits, dict) else limits
    if minimum is None:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "min_anzahl_wiss_quellen is open")
    entries, gap = _entries(ctx)
    if gap:
        return gap
    types = _types(ctx, entries)
    low, high, total = _bounds(types, types)
    text = f"{low}-{high} scientific of {total} entries; minimum {minimum}"
    sci = [i for i, t in types.items() if t in SCIENTIFIC]
    return _by_bounds(
        ctx,
        low,
        high,
        float(minimum),
        text,
        _evidence(entries, sci),
        ("literaturverzeichnis",),
        float(low),
    )


def handle_scientific_share(ctx: HandlerContext) -> Outcome:
    """3.1-K2: share of scientific sources; the negative list (SCRUM-20) caps it from above."""
    minimum = ctx.params.get("min_anteil_wiss_quellen")
    if minimum is None:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "min_anteil_wiss_quellen is open")
    entries, gap = _entries(ctx)
    if gap:
        return gap
    types = _types(ctx, entries)
    low, high, total = _bounds(types, types)
    counts = Counter(types.values())
    text = (
        f"scientific share {low / total:.0%}-{high / total:.0%} of {total} entries "
        f"(minimum {float(minimum):.0%}); types {dict(sorted(counts.items()))}"
    )
    flagged = [i for i, t in types.items() if t in NOT_SCIENTIFIC]
    return _by_bounds(
        ctx,
        low / total,
        high / total,
        float(minimum),
        text,
        _evidence(entries, flagged or list(types)),
        ("literaturverzeichnis",),
        round(low / total, 3),
    )


def handle_journal_article(ctx: HandlerContext) -> Outcome:
    """3.1-V1: at least one journal article or conference paper."""
    entries, gap = _entries(ctx)
    if gap:
        return gap
    types = _types(ctx, entries)
    hits = [i for i, t in types.items() if t in {"ZEITSCHRIFTENARTIKEL", "KONFERENZBEITRAG"}]
    scope = ("literaturverzeichnis",)
    if hits:
        text = f"{len(hits)} journal or conference entries classified"
        return Outcome(
            Answer.FULFILLED, text, _evidence(entries, hits), scope, None, float(len(hits))
        )
    if UNKLAR not in types.values():
        return violated(
            ctx,
            f"All {len(entries)} entries classified; none is a journal or conference paper",
            _evidence(entries, list(types)),
            scope,
            "Complete classification of the bibliography without such an entry",
            0.0,
        )
    return Outcome(
        Answer.UNCLEAR,
        "No journal or conference entry among the classified entries; some entries are unclear",
        _evidence(entries, list(types)),
        scope,
        None,
        0.0,
    )


_FULL_DATE_YEAR = re.compile(
    r"\b\d{1,2}\.\s?\d{1,2}\.\s?((?:19|20)\d{2})\b|\b((?:19|20)\d{2})-\d{2}-\d{2}\b"
)
_BARE_YEAR = re.compile(r"\b((?:19|20)\d{2})\b")
_DATE_LINE = re.compile(r"(?im)^.*(?:Abgabe|eingereicht|Datum|Bearbeitungszeitraum|Zeitraum).*$")
_DECL_HEADING = re.compile(
    r"(?im)^(?:#{1,3}\s*)?(?:Ehrenwörtliche (?:Eigenständigkeits)?erklärung|"
    r"Eigenständigkeitserklärung|Selbstständigkeitserklärung)\s*$"
)


def _years_from(text: str) -> list[int]:
    full = [int(a or b) for a, b in _FULL_DATE_YEAR.findall(text)]
    if full:
        return full
    return [int(y) for y in _BARE_YEAR.findall(text)]


def submission_year(pages: Mapping[int, str]) -> int | None:
    """Year of submission from cover date lines or declaration, avoiding title years."""
    if not pages:
        return None
    first = pages[min(pages)]
    date_lines = _DATE_LINE.findall(first)
    if date_lines:
        years = [y for line in date_lines for y in _years_from(line)]
        if years:
            return max(years)
    # Full dates on the cover (e.g. "01.01.2026 - 31.03.2026") beat bare years in a title.
    full_cover = [int(a or b) for a, b in _FULL_DATE_YEAR.findall(first)]
    if full_cover:
        return max(full_cover)
    # Catalog parameter rule: declaration page as fallback.
    for _, text in sorted(pages.items()):
        if _DECL_HEADING.search(text):
            decl_years = [int(a or b) for a, b in _FULL_DATE_YEAR.findall(text)]
            if decl_years:
                return max(decl_years)
    bare = [int(y) for y in _BARE_YEAR.findall(first) if 1990 <= int(y) <= 2035]
    return max(bare) if bare else None


def handle_recent_sources(ctx: HandlerContext) -> Outcome:
    """3.1-E1: share of scientific sources from the last aktualitaet_jahre before submission."""
    years_back = ctx.params.get("aktualitaet_jahre")
    minimum = ctx.params.get("min_anteil_aktuelle_wiss_quellen")
    if years_back is None or minimum is None:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "Recency parameters are open")
    entries, gap = _entries(ctx)
    if gap:
        return gap
    year = submission_year(ctx.inputs.pages)
    scope = ("literaturverzeichnis",)
    if year is None:
        return Outcome(
            Answer.UNCLEAR,
            "Submission year not found on the cover; the reviewer provides it",
            search_scope=("deckblatt", *scope),
        )
    types = _types(ctx, entries)
    sci = [e for e in entries if types[e.id] in SCIENTIFIC]
    unclear = [e for e in entries if types[e.id] == UNKLAR]
    if not sci and not unclear:
        return violated(
            ctx,
            "No scientific source in the bibliography",
            _evidence(entries, []),
            scope,
            "Complete classification without a scientific source",
            0.0,
        )
    recent = [e for e in sci if e.year is not None and e.year >= year - int(years_back)]
    undated = [e for e in sci if e.year is None]
    pool = len(sci) + len(unclear)
    low = len(recent) / pool if pool else 0.0
    # Adding scientific+recent unclear entries raises both numerator and denominator to ``pool``.
    high = (len(recent) + len(undated) + len(unclear)) / pool if pool else 0.0
    text = (
        f"{len(recent)} of {len(sci)} scientific sources from {year - int(years_back)} or later "
        f"(submission {year}); {len(undated)} without year, {len(unclear)} unclassified"
    )
    return _by_bounds(
        ctx,
        low,
        min(high, 1.0),
        float(minimum),
        text,
        _evidence(entries, [e.id for e in recent]),
        scope,
        round(len(recent) / max(len(sci), 1), 3),
    )


def handle_source_types(ctx: HandlerContext) -> Outcome:
    """3.1-E2: at least min_quellentypen different scientific source types."""
    minimum = ctx.params.get("min_quellentypen")
    if minimum is None:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "min_quellentypen is open")
    entries, gap = _entries(ctx)
    if gap:
        return gap
    types = _types(ctx, entries)
    present = sorted({t for t in types.values() if t in SCIENTIFIC})
    unclear = sum(t == UNKLAR for t in types.values())
    possible = len(present) + min(unclear, len(SCIENTIFIC) - len(present))
    text = f"scientific types {present}; {unclear} entries unclassified; minimum {minimum}"
    firsts = [next(i for i, t in types.items() if t == kind) for kind in present]
    return _by_bounds(
        ctx,
        len(present),
        possible,
        float(minimum),
        text,
        _evidence(entries, firsts),
        ("literaturverzeichnis",),
        float(len(present)),
    )


def _foundation_mentions(ctx: HandlerContext):
    area = areas(ctx.inputs.pages, ctx.inputs.extraction_complete).get("grundlagen")
    if area is None or not area.located:
        return None, Outcome(
            Answer.UNCLEAR,
            "No foundations chapter located by its title; the sample cannot be drawn",
            search_scope=("grundlagen",),
        )
    found = [
        m
        for m in cs.mentions(ctx.inputs.pages)
        if any(p == m.page and a <= m.start < b for p, a, b in area.ranges)
    ]
    return found, None


def handle_sample_share(ctx: HandlerContext) -> Outcome:
    """3.1-K3: reproducible random sample of citations in the foundations chapters."""
    size = ctx.params.get("stichprobe_zitate")
    minimum = ctx.params.get("min_anteil_wiss_in_stichprobe")
    if size is None or minimum is None:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "Sample parameters are open")
    found, gap = _foundation_mentions(ctx)
    if gap:
        return gap
    linkable = [m for m in found if m.style != cs.FOOTNOTE]
    scope = ("grundlagen", "literaturverzeichnis")
    if not linkable:
        return absent(ctx, scope, "Linkable citations in the foundations chapters")
    entries = cs.bibliography(ctx.inputs.pages)
    types = _types(ctx, entries)
    # Seeded by the document digest: the same document always yields the same sample.
    seed = int(content_digest(ctx.inputs.pages)[:16], 16)
    sample = random.Random(seed).sample(linkable, min(int(size), len(linkable)))
    linked = [next((e for e in entries if cs.matches(m, e)), None) for m in sample]
    sure = sum(e is not None and types[e.id] in SCIENTIFIC for e in linked)
    maybe = sum(e is None or types[e.id] == UNKLAR for e in linked)
    text = (
        f"sample of {len(sample)} citations: {sure} scientific, {maybe} unlinked or unclassified; "
        f"minimum share {float(minimum):.0%}"
    )
    evidence = tuple(locator(m.page, m.start, m.end) for m in sample)
    return _by_bounds(
        ctx,
        sure / len(sample),
        (sure + maybe) / len(sample),
        float(minimum),
        text,
        evidence,
        scope,
        round(sure / len(sample), 3),
    )


MIN_CITATIONS_FOR_BALANCE = 5


def handle_single_work_share(ctx: HandlerContext) -> Outcome:
    """3.3-E2: no single work has more than max_anteil_einzelwerk of the foundation citations."""
    limit = ctx.params.get("max_anteil_einzelwerk")
    if limit is None:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "max_anteil_einzelwerk is open")
    found, gap = _foundation_mentions(ctx)
    if gap:
        return gap
    scope = ("grundlagen",)
    if any(m.style == cs.FOOTNOTE for m in found):
        return Outcome(
            Answer.UNCLEAR,
            "Footnote citations in the foundations chapters cannot be attributed to works",
            search_scope=scope,
        )
    if len(found) < MIN_CITATIONS_FOR_BALANCE:
        return Outcome(
            Answer.UNCLEAR,
            f"Only {len(found)} citations located in the foundations chapters",
            tuple(locator(m.page, m.start, m.end) for m in found),
            scope,
        )
    works = Counter(
        m.number if m.style == cs.NUMERIC else f"{cs.norm(m.author)}{m.year}" for m in found
    )
    work, count = works.most_common(1)[0]
    share = round(count / len(found), 3)
    top = [
        m
        for m in found
        if (m.number if m.style == cs.NUMERIC else f"{cs.norm(m.author)}{m.year}") == work
    ]
    evidence = tuple(locator(m.page, m.start, m.end) for m in top[:MAX_EVIDENCE])
    text = (
        f"most cited work has {count} of {len(found)} foundation citations ({share:.0%}); "
        f"limit {float(limit):.0%}"
    )
    if share <= float(limit):
        return Outcome(Answer.FULFILLED, text, evidence, scope, None, share)
    return violated(ctx, text, evidence, scope, "Counted share of one work above the limit", share)


_FIGURE_OR_DEFINITION = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:%|Prozent|Mio\.?|Mrd\.?|Euro|€|USD)|definiert|Definition|versteht man"
    r"|bezeichnet als",
    re.I,
)


def handle_page_references(ctx: HandlerContext) -> Outcome:
    """4.5-E3: citations of figures and definitions carry a page reference.

    Checked are author-year and numeric citations in the same sentence as a number with a unit or
    a definition. Citations of internet sources (no page numbering) are skipped.
    """
    ranges = text_part_ranges(ctx.inputs.pages, ctx.inputs.extraction_complete)
    scope = ("gesamt",)
    if not ranges:
        return unverifiable(NotVerifiableReason.CONTEXT_INCOMPLETE, "Text part not delimited")
    entries = cs.bibliography(ctx.inputs.pages)
    types = _types(ctx, entries) if entries else {}
    checked, missing = [], []
    for mention in cs.mentions(ctx.inputs.pages):
        if mention.style == cs.FOOTNOTE or mention.page not in ranges:
            continue
        start, end = ranges[mention.page]
        if not start <= mention.start < end:
            continue
        text = ctx.inputs.pages[mention.page]
        left = max(text.rfind(". ", 0, mention.start), text.rfind("\n\n", 0, mention.start), 0)
        right = text.find(". ", mention.end)
        sentence = text[left : right if right > 0 else len(text)]
        if not _FIGURE_OR_DEFINITION.search(sentence):
            continue
        entry = next((e for e in entries if cs.matches(mention, e)), None)
        if entry is not None and types.get(entry.id) == "INTERNETQUELLE":
            continue
        checked.append(mention)
        if not mention.has_page:
            missing.append(mention)
    if not checked:
        return absent(ctx, scope, "Citations of figures or definitions")
    share = round(1 - len(missing) / len(checked), 3)
    if not missing:
        return Outcome(
            Answer.FULFILLED,
            f"All {len(checked)} citations of figures or definitions carry a page reference",
            tuple(locator(m.page, m.start, m.end) for m in checked[:MAX_EVIDENCE]),
            scope,
            None,
            share,
        )
    return violated(
        ctx,
        f"{len(missing)} of {len(checked)} citations of figures or definitions without page",
        tuple(locator(m.page, m.start, m.end) for m in missing[:MAX_EVIDENCE]),
        scope,
        "Located citations of figures or definitions without page reference",
        share,
    )


def handle_intro_recent_source(ctx: HandlerContext) -> Outcome:
    """1.4-E1: the introduction cites at least one source from within ``aktualitaet_jahre``."""
    years_back = ctx.params.get("aktualitaet_jahre")
    if years_back is None:
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "aktualitaet_jahre is open")
    area = areas(ctx.inputs.pages, ctx.inputs.extraction_complete).get("einleitung")
    scope = ("einleitung", "literaturverzeichnis")
    if area is None or not area.located:
        return Outcome(
            Answer.UNCLEAR,
            "Introduction not delimited by headings; recent citations cannot be checked",
            search_scope=scope,
        )
    year = submission_year(ctx.inputs.pages)
    if year is None:
        return Outcome(
            Answer.UNCLEAR,
            "Submission year not found on cover or declaration; the reviewer provides it",
            search_scope=("deckblatt", *scope),
        )
    intro_mentions = [
        m
        for m in cs.mentions(ctx.inputs.pages)
        if any(p == m.page and a <= m.start < b for p, a, b in area.ranges)
    ]
    if not intro_mentions:
        return Outcome(
            Answer.UNCLEAR,
            "No citation located in the introduction; absence of a recent source is not proven",
            search_scope=scope,
        )
    entries = cs.bibliography(ctx.inputs.pages)
    cutoff = year - int(years_back)
    recent_hits, old_hits, unresolved = [], [], []
    for m in intro_mentions:
        if m.style == cs.FOOTNOTE:
            unresolved.append(m)
            continue
        entry = next((e for e in entries if cs.matches(m, e)), None)
        src_year = entry.year if entry and entry.year is not None else m.year
        if src_year is None:
            unresolved.append(m)
        elif src_year >= cutoff:
            recent_hits.append((m, entry, src_year))
        else:
            old_hits.append((m, src_year))
    if recent_hits:
        ev = tuple(
            dict.fromkeys(
                [locator(m.page, m.start, m.end) for m, _, _ in recent_hits[:10]]
                + [locator(e.page, e.start, e.end) for _, e, _ in recent_hits[:10] if e]
            )
        )
        years_list = sorted({y for _, _, y in recent_hits}, reverse=True)
        return Outcome(
            Answer.FULFILLED,
            f"{len(recent_hits)} citation(s) in the introduction from {cutoff} or later "
            f"(submission {year}; years {years_list})",
            ev,
            scope,
            None,
            float(len(recent_hits)),
        )
    if not unresolved and old_hits:
        ev = tuple(locator(m.page, m.start, m.end) for m, _ in old_hits[:MAX_EVIDENCE])
        return violated(
            ctx,
            f"All {len(old_hits)} located citations in the introduction predate {cutoff} "
            f"(submission {year})",
            ev,
            scope,
            "Every citation located in the introduction is older than aktualitaet_jahre",
            0.0,
        )
    return Outcome(
        Answer.UNCLEAR,
        f"No recent citation verified in the introduction ({len(unresolved)} unresolved)",
        tuple(locator(m.page, m.start, m.end) for m in intro_mentions[:MAX_EVIDENCE]),
        scope,
        None,
        0.0,
    )


def interested_source_passages(
    pages: Mapping[int, str], source_types: Mapping[str, str], *, limit: int = 8
) -> list[dict]:
    """3.3-K1 pre-filter: in-text passages that cite corporate/interested sources (PRAXISQUELLE)."""
    entries = cs.bibliography(pages)
    interested = [e for e in entries if source_types.get(e.id) == "PRAXISQUELLE"]
    if not interested:
        return []
    passages: list[dict] = []
    for mention in cs.mentions(pages):
        entry = next((e for e in interested if cs.matches(mention, e)), None)
        if entry is None:
            continue
        text = pages.get(mention.page, "")
        left = max(text.rfind("\n\n", 0, mention.start), mention.start - 200, 0)
        right = min(len(text), mention.end + 200)
        passages.append(
            {
                "page": mention.page,
                "source": entry.raw[:160],
                "excerpt": " ".join(text[left:right].split())[:350],
            }
        )
        if len(passages) >= limit:
            break
    return passages
