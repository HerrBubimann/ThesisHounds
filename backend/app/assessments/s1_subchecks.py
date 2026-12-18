"""Sub-checks of layer 1: additional checks that anchor on an existing catalog question.

W2: the Palleduhn additions are sub-checks (by ``pruefaspekt``) and not new questions, so the
catalog IDs and the 4/18/126 identity stay untouched. Sub-checks are findings only. They never
become a ``QuestionResult``, never enter coverage and never count in the standard rule.

- Mandatory parts 2026 (anchor 4.1-K2): AI usage statement, German summary, English abstract.
  Summary and abstract count only in the front matter (before the first main chapter), so a final
  chapter called "Zusammenfassung" is no German summary.
- Cover compliance (anchor 4.1-K1): no matriculation number on the cover. Only a hit is a finding.
- Preset checks: the "?" options of the chosen preset (SCRUM-20). They are LOW and preset-only;
  the anchor question of each option comes from the catalog (``fragezeichen_optionen.frage_id``).
A match establishes the location of a label or character only.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from app.assessments.s1_checks import (
    areas,
    locator,
    position,
    text_part,
    text_part_ranges,
)
from app.assessments.s1_doc_handlers import MATRIKEL
from app.assessments.s1_inputs import LayoutMetrics, NotVerifiableReason
from app.assessments.s1_text_handlers import ABBREVIATION_LIST
from app.research import citation_mentions as cs

MAX_EVIDENCE = 20
TYPOGRAPHIC_QUOTES = re.compile(r"[„“”»«]")
STRAIGHT_QUOTES = re.compile(r'"')
_DE_MONTH = r"Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"
_DATE_WRITTEN = re.compile(rf"\b\d{{1,2}}\.\s*(?:{_DE_MONTH})\s+(?:19|20)\d{{2}}\b")
_DATE_NUMERIC = re.compile(r"\b\d{1,2}\.\d{1,2}\.(?:19|20)\d{2}\b")
_DATE_ISO = re.compile(r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b")
_BIB_SUBHEADING = re.compile(
    r"(?im)^(?:#{1,3}\s*)?(?:Internetquellen|Online[- ]?quellen|Monographien|Fachliteratur|"
    r"Zeitschriften(?:artikel)?|Bücher|Printquellen|Praxisquellen|Sonstige Quellen|"
    r"Primärliteratur|Sekundärliteratur|Printmedien)\s*$"
)
_STD_ABBR = re.compile(r"\b(?:z\.\s*B\.|d\.\s*h\.|u\.\s*a\.|vgl\.|bzw\.|usw\.|etc\.)")
_ACAD_TITLE = re.compile(r"(?:^|[\s,(])(?:Prof\.|Dr\.|Dipl\.-\w+|M\.\s?Sc\.|B\.\s?Sc\.)")
_DE_STOP = frozenset({"der", "die", "das", "und", "ist", "eine", "ein", "werden", "wird", "mit"})
_EN_STOP = frozenset({"the", "and", "is", "are", "this", "that", "with", "for", "from", "study"})
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")

PARTS = {
    "ki_nutzung": (
        "AI usage statement",
        r"(?im)^(?:#{1,3}\s*)?(?:Erklärung zur (?:Nutzung|Verwendung) "
        r"(?:von )?(?:KI|künstlicher Intelligenz)"
        r"[^\n]*|KI-Nutzungserklärung|Nutzung von KI[- ]Werkzeugen|Hilfsmittelverzeichnis)\s*$",
        False,
    ),
    "zusammenfassung": (
        "German summary",
        r"(?im)^(?:#{1,3}\s*)?(?:Zusammenfassung|Kurzfassung)\s*$",
        True,
    ),
    "abstract": (
        "English abstract",
        r"(?im)^(?:#{1,3}\s*)?Abstract(?:\s*\(English\))?\s*$",
        True,
    ),
}
GENDER_NOTE = re.compile(
    r"geschlechter(?:gerecht|neutral)|generische[nm]? Maskulin|alle Geschlechter|"
    r"männliche Form|gendergerecht|Gender",
    re.I,
)


@dataclass(frozen=True)
class SubCheck:
    key: str
    question_id: str
    module: str
    kind: str  # STRENGTH, CRITICISM, QUESTION or OBSERVATION
    description: str
    rationale: str
    evidence_ids: tuple[str, ...] = ()
    verification_status: str = "PENDING"
    reason: str = ""
    relevance: str = "LOW"
    preset_only: bool = False


def mandatory_parts(pages: Mapping[int, str], complete: bool) -> list[SubCheck]:
    """Presence of the 2026 mandatory parts by heading. Absence is never proven."""
    part = text_part(pages, complete)
    checks = []
    for key, (label, pattern, front_matter) in PARTS.items():
        hit = next(
            (
                locator(page, m.start(), m.end())
                for page, text in sorted(pages.items())
                for m in re.finditer(pattern, text)
                if not front_matter
                or part.begin is None
                or position(pages, page, m.start()) < part.begin
            ),
            None,
        )
        base = {"key": f"part-{key}", "question_id": "4.1-K2", "module": "s1.regel"}
        if hit:
            checks.append(
                SubCheck(
                    **base,
                    kind="OBSERVATION",
                    description=f"{label} heading located",
                    rationale="A heading match gives the location only, not the content.",
                    evidence_ids=(hit,),
                )
            )
        elif complete:
            checks.append(
                SubCheck(
                    **base,
                    kind="QUESTION",
                    description=f"{label} heading not found"
                    + (" before the first main chapter" if front_matter else ""),
                    rationale="A failed heading search does not prove absence.",
                    relevance="MEDIUM",
                )
            )
        else:
            checks.append(
                SubCheck(
                    **base,
                    kind="OBSERVATION",
                    description=f"{label} not verifiable",
                    rationale="Extraction is incomplete.",
                    verification_status="NOT_VERIFIABLE",
                    reason=NotVerifiableReason.EXTRACTION_UNRELIABLE.value,
                )
            )
    return checks


def cover_compliance(pages: Mapping[int, str]) -> list[SubCheck]:
    """The cover must not carry a matriculation number (compliance check, anchor 4.1-K1).

    Only a located label is reported; no hit produces no finding (a failed search proves nothing
    and would otherwise add a question to every case).
    """
    if not pages:
        return []
    page = min(pages)
    hits = [locator(page, m.start(), m.end()) for m in MATRIKEL.finditer(pages[page])]
    if not hits:
        return []
    return [
        SubCheck(
            key="cover-matrikel",
            question_id="4.1-K1",
            module="s1.regel",
            kind="CRITICISM",
            description="Matriculation number label on the cover",
            rationale=(
                "The cover must not show a matriculation number (SCRUM-20, data protection). "
                "A label match gives the location only."
            ),
            evidence_ids=tuple(hits[:MAX_EVIDENCE]),
            relevance="MEDIUM",
        )
    ]


def bibliography_subchecks(pages: Mapping[int, str]) -> list[SubCheck]:
    """Advisory checks anchored on 4.2-E4: academic titles (Palleduhn) and duplicate entries."""
    entries = cs.bibliography(pages)
    if not entries:
        return []
    checks: list[SubCheck] = []
    titled = [e for e in entries if _ACAD_TITLE.search(e.raw[:80])]
    if titled:
        checks.append(
            SubCheck(
                key="bib-academic-titles",
                question_id="4.2-E4",
                module="s1.regel",
                kind="CRITICISM",
                description=f"Academic titles located in {len(titled)} bibliography entry/entries",
                rationale=(
                    "Academic titles (e.g. Prof., Dr.) should not appear in bibliography author "
                    "names (Palleduhn). A regex match gives the location only."
                ),
                evidence_ids=tuple(locator(e.page, e.start, e.end) for e in titled[:MAX_EVIDENCE]),
                relevance="MEDIUM",
            )
        )
    seen: dict[str, list] = {}
    for entry in entries:
        key = cs.norm(entry.raw)
        seen.setdefault(key, []).append(entry)
    dupes = [group for group in seen.values() if len(group) > 1]
    if dupes:
        ev = tuple(locator(e.page, e.start, e.end) for group in dupes for e in group[:2])[
            :MAX_EVIDENCE
        ]
        checks.append(
            SubCheck(
                key="bib-duplicates",
                question_id="4.2-E4",
                module="s1.regel",
                kind="CRITICISM",
                description=f"{len(dupes)} duplicate bibliography entry/entries located",
                rationale="Identical normalized entries appear more than once in the bibliography.",
                evidence_ids=ev,
                relevance="MEDIUM",
            )
        )
    return checks


def abstract_subchecks(pages: Mapping[int, str], complete: bool) -> list[SubCheck]:
    """Word count and language sanity for front-matter German summary and English abstract."""
    part = text_part(pages, complete)
    checks: list[SubCheck] = []
    specs = (
        ("zusammenfassung", "German summary", PARTS["zusammenfassung"][1], "de"),
        ("abstract", "English abstract", PARTS["abstract"][1], "en"),
    )
    for key, label, pattern, expected_lang in specs:
        found = None
        for page, text in sorted(pages.items()):
            for m in re.finditer(pattern, text):
                if part.begin is None or position(pages, page, m.start()) < part.begin:
                    found = (page, m, text)
                    break
            if found:
                break
        if not found:
            continue
        page, m, text = found
        body = text[m.end() :].strip()
        # Stop at the next blank-line heading if another front-matter section follows on the page.
        nxt = re.search(
            r"(?im)\n(?:#{1,3}\s*)?(?:Abstract|Zusammenfassung|Kurzfassung|Inhaltsverzeichnis|"
            r"Abbildungsverzeichnis|Tabellenverzeichnis|Abkürzungsverzeichnis|1\s+)",
            body,
        )
        if nxt:
            body = body[: nxt.start()].strip()
        words = re.findall(r"\b[\wÀ-ž-]+\b", body)
        if len(words) < 20:
            continue
        lower = [w.casefold() for w in words]
        de_hits = sum(w in _DE_STOP for w in lower)
        en_hits = sum(w in _EN_STOP for w in lower)
        wrong_lang = (expected_lang == "de" and en_hits > de_hits + 2) or (
            expected_lang == "en" and de_hits > en_hits + 2
        )
        ev = (locator(page, m.start(), m.end()),)
        if wrong_lang:
            checks.append(
                SubCheck(
                    key=f"abstract-lang-{key}",
                    question_id="4.1-K2",
                    module="s1.regel",
                    kind="QUESTION",
                    description=f"{label} does not match expected language ({expected_lang})",
                    rationale=(
                        f"Stop-word heuristic (de={de_hits}, en={en_hits}); {len(words)} words."
                    ),
                    evidence_ids=ev,
                    relevance="MEDIUM",
                )
            )
        elif not 100 <= len(words) <= 200:
            checks.append(
                SubCheck(
                    key=f"abstract-words-{key}",
                    question_id="4.1-K2",
                    module="s1.palleduhn_stil",
                    kind="OBSERVATION",
                    description=(
                        f"{label} length: {len(words)} words (PA guideline candidate 100–200)"
                    ),
                    rationale=(
                        "Advisory length measurement on the same page; not a standard-rule input."
                    ),
                    evidence_ids=ev,
                    relevance="LOW",
                )
            )
    return checks


def style_subchecks(pages: Mapping[int, str], complete: bool) -> list[SubCheck]:
    """Advisory Palleduhn style hints (LOW, never counted by the standard rule)."""
    ranges = text_part_ranges(pages, complete)
    if not ranges:
        return []
    long_sentences: list[str] = []
    one_sentence_paras: list[str] = []
    for page, (start, end) in sorted(ranges.items()):
        text = pages[page]
        seg = text[start:end]
        for para in re.finditer(r"[^\n]+(?:\n(?!\s*\n)[^\n]+)*", seg):
            raw = para.group().strip()
            if len(raw) < 40 or re.match(
                r"^(?:\d+(?:\.\d+)*\.?\s+|Abbildung|Tabelle|Abb\.|Tab\.)", raw
            ):
                continue
            sents = [s.strip() for s in _SENTENCE_SPLIT.split(raw) if len(s.split()) >= 4]
            if len(sents) == 1 and raw.endswith((".", "!", "?")):
                one_sentence_paras.append(locator(page, start + para.start(), start + para.end()))
            for sent in sents:
                if len(sent.split()) > 40:
                    pos = text.find(sent[:40], start + para.start(), start + para.end())
                    if pos >= 0:
                        long_sentences.append(locator(page, pos, min(end, pos + len(sent))))
    checks: list[SubCheck] = []
    if len(long_sentences) >= 3:
        checks.append(
            SubCheck(
                key="style-long-sentences",
                question_id="4.3-E3",
                module="s1.palleduhn_stil",
                kind="OBSERVATION",
                description=(
                    f"{len(long_sentences)} very long sentences (> 40 words) in the text part"
                ),
                rationale="Palleduhn style hint only (LOW); never enters the standard rule.",
                evidence_ids=tuple(long_sentences[:MAX_EVIDENCE]),
                relevance="LOW",
            )
        )
    if len(one_sentence_paras) >= 3:
        checks.append(
            SubCheck(
                key="style-one-sentence-paragraphs",
                question_id="4.3-E3",
                module="s1.palleduhn_stil",
                kind="OBSERVATION",
                description=(
                    f"{len(one_sentence_paras)} isolated single-sentence paragraphs located"
                ),
                rationale="Advisory hint for paragraph structure (4.3-E3); never enters the rule.",
                evidence_ids=tuple(one_sentence_paras[:MAX_EVIDENCE]),
                relevance="LOW",
            )
        )
    return checks


def preset_checks(
    preset: str,
    preset_entry: Mapping | None,
    pages: Mapping[int, str],
    options: Mapping[str, Mapping] | None = None,
    complete: bool = True,
    *,
    work_type: str = "",
    layout: LayoutMetrics | None = None,
) -> list[SubCheck]:
    """The "?" options of the preset. Every result is a LOW, preset-only finding.

    ``options`` are the catalog ``fragezeichen_optionen`` by id (anchor question and check type).
    """
    if preset_entry is None:
        return []
    options = options or {}
    values, expected = preset_entry.get("optionen", {}), preset_entry.get("soll", {})
    checks = []
    for name, value in values.items():
        meta = options.get(name, {})
        base = {
            "key": f"preset-{name}",
            "module": "s1.preset",
            "preset_only": True,
            "question_id": meta.get("frage_id", "4.1-E1"),
        }
        if value == "AUS":
            continue
        if value == "GUTACHTER":
            checks.append(_open(base, name, "The reviewer chooses this option per case (E3)"))
        elif name == "zitierstil" and value == "STRENG" and expected.get(name):
            checks += _citation_style(base, preset, pages)
        elif name == "anfuehrungszeichen" and value == "STRENG" and expected.get(name) == "GERADE":
            checks += _quotes(base, pages)
        elif name == "anfuehrungszeichen" and value == "DURCHGAENGIG":
            checks += _mixed_quotes(base, pages)
        elif name == "datumsformat" and value in {"STRENG", "DURCHGAENGIG"}:
            checks += _date_format(base, value, pages, complete)
        elif name == "quellengruppierung" and value == "STRENG":
            checks += _source_grouping(base, pages, complete)
        elif name == "abkuerzungsverzeichnis" and value == "STRENG":
            checks += _all_abbreviations(base, pages, complete)
        elif name == "bildrahmen" and value == "STRENG":
            checks += _image_borders(base, layout)
        elif name == "forschungsfrage_pa" and value == "STRENG":
            checks += _research_question_pa(base, work_type)
        elif name == "gender_hinweis" and value == "STRENG":
            checks += _gender(base, pages, complete)
        elif value == "STRENG":
            layout_flag = meta.get("pruefung") == "layout"
            checks.append(
                SubCheck(
                    **base,
                    kind="OBSERVATION",
                    description=f"Preset option {name} not verifiable",
                    rationale="Needs layout data that the text extract does not have (W6)."
                    if layout_flag
                    else "No automated check for this option yet; the reviewer checks it.",
                    verification_status="NOT_VERIFIABLE",
                    reason=(
                        NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE
                        if layout_flag
                        else NotVerifiableReason.NO_HANDLER
                    ).value,
                )
            )
        # DURCHGAENGIG without an own check: consistency is part of the regular questions.
    return checks


def _open(base: dict, name: str, why: str) -> SubCheck:
    return SubCheck(
        **base,
        kind="OBSERVATION",
        description=f"Preset option {name} not checked",
        rationale=why,
        verification_status="NOT_VERIFIABLE",
        reason=NotVerifiableReason.RULE_NOT_APPROVED.value,
    )


def _citation_style(base: dict, preset: str, pages: Mapping[int, str]) -> list[SubCheck]:
    found = cs.mentions(pages)
    deviating = cs.preset_deviations(preset, found)
    if not found:
        return [
            _open(base, "zitierstil", "No citation found, so the preset style cannot be checked")
        ]
    if not deviating:
        return []
    styles = sorted({m.style for m in deviating})
    return [
        SubCheck(
            **base,
            kind="CRITICISM",
            description=f"Citation style differs from the preset: {styles}",
            rationale=(
                "Preset palleduhn_2026 expects the author-year form in brackets with page and no "
                "footnotes (SCRUM-20, Kap. 9.3.1). This finding is preset-only."
            ),
            evidence_ids=tuple(locator(m.page, m.start, m.end) for m in deviating[:MAX_EVIDENCE]),
        )
    ]


def _quotes(base: dict, pages: Mapping[int, str]) -> list[SubCheck]:
    hits = [
        locator(page, m.start(), m.end())
        for page, text in sorted(pages.items())
        for m in TYPOGRAPHIC_QUOTES.finditer(text)
    ]
    if not hits:
        return []
    return [
        SubCheck(
            **base,
            kind="CRITICISM",
            description=(
                "Typographic quotation marks differ from the preset (straight marks expected)"
            ),
            rationale="The preset expects straight quotation marks. This finding is preset-only.",
            evidence_ids=tuple(hits[:MAX_EVIDENCE]),
        )
    ]


def _mixed_quotes(base: dict, pages: Mapping[int, str]) -> list[SubCheck]:
    typographic = [
        locator(page, m.start(), m.end())
        for page, text in sorted(pages.items())
        for m in TYPOGRAPHIC_QUOTES.finditer(text)
    ]
    straight = [
        locator(page, m.start(), m.end())
        for page, text in sorted(pages.items())
        for m in STRAIGHT_QUOTES.finditer(text)
    ]
    if len(typographic) < 2 or len(straight) < 2:
        return []
    return [
        SubCheck(
            **base,
            kind="QUESTION",
            description="Straight and typographic quotation marks are mixed",
            rationale="The neutral preset checks only consistency. This finding is preset-only.",
            evidence_ids=tuple(typographic[:2] + straight[:2]),
        )
    ]


def _gender(base: dict, pages: Mapping[int, str], complete: bool) -> list[SubCheck]:
    area = areas(pages, complete).get("einleitung")
    if area is None or not area.located:
        return [_open(base, "gender_hinweis", "Introduction not located by its heading")]
    for page, start, end in area.ranges:
        if match := GENDER_NOTE.search(pages[page], start, end):
            return [
                SubCheck(
                    **base,
                    kind="OBSERVATION",
                    description="Note on gender-appropriate language located in the introduction",
                    rationale="A match gives the location only. This finding is preset-only.",
                    evidence_ids=(locator(page, match.start(), match.end()),),
                )
            ]
    return [
        SubCheck(
            **base,
            kind="QUESTION",
            description="No note on gender-appropriate language found in the introduction",
            rationale="A failed search does not prove absence. This finding is preset-only.",
        )
    ]


def _date_format(base: dict, mode: str, pages: Mapping[int, str], complete: bool) -> list[SubCheck]:
    ranges = text_part_ranges(pages, complete)
    written, numeric, iso = [], [], []
    for page, (s, e) in sorted(ranges.items()):
        text = pages[page]
        written += [locator(page, m.start(), m.end()) for m in _DATE_WRITTEN.finditer(text, s, e)]
        numeric += [locator(page, m.start(), m.end()) for m in _DATE_NUMERIC.finditer(text, s, e)]
        iso += [locator(page, m.start(), m.end()) for m in _DATE_ISO.finditer(text, s, e)]
    if mode == "DURCHGAENGIG":
        kinds = [hits for hits in (written, numeric, iso) if len(hits) >= 2]
        if len(kinds) < 2:
            return []
        return [
            SubCheck(
                **base,
                kind="QUESTION",
                description="Date formats are mixed in the text part",
                rationale=(
                    "The neutral preset checks consistency only. This finding is preset-only."
                ),
                evidence_ids=tuple(k[0] for k in kinds),
            )
        ]
    # STRENG (palleduhn_2026): written German dates in text, ISO dates in bibliography.
    bad_text = numeric + iso
    bib_non_iso = []
    for entry in cs.bibliography(pages):
        if _DATE_NUMERIC.search(entry.raw) or _DATE_WRITTEN.search(entry.raw):
            bib_non_iso.append(locator(entry.page, entry.start, entry.end))
    deviating = bad_text + bib_non_iso
    if not deviating:
        return []
    return [
        SubCheck(
            **base,
            kind="CRITICISM",
            description=(
                f"Date format differs from preset ({len(bad_text)} numeric/ISO in text, "
                f"{len(bib_non_iso)} non-ISO in bibliography)"
            ),
            rationale=(
                "Preset palleduhn_2026 expects 'Tag. Monat Jahr' in text and ISO 'YYYY-MM-DD' "
                "in sources (SCRUM-20, Kap. 8.2.2). This finding is preset-only."
            ),
            evidence_ids=tuple(deviating[:MAX_EVIDENCE]),
        )
    ]


def _source_grouping(base: dict, pages: Mapping[int, str], complete: bool) -> list[SubCheck]:
    bib = areas(pages, complete).get("literaturverzeichnis")
    if bib is None or not bib.located:
        return []
    hits = [
        locator(page, m.start(), m.end())
        for page, s, e in bib.ranges
        for m in _BIB_SUBHEADING.finditer(pages[page], s, e)
    ]
    if not hits:
        return []
    return [
        SubCheck(
            **base,
            kind="CRITICISM",
            description=f"Bibliography appears grouped into {len(hits)} sub-sections",
            rationale=(
                "Preset palleduhn_2026 expects an ungrouped bibliography (oral communications "
                "excepted; SCRUM-20, Kap. 7.1.3). This finding is preset-only."
            ),
            evidence_ids=tuple(hits[:MAX_EVIDENCE]),
        )
    ]


def _all_abbreviations(base: dict, pages: Mapping[int, str], complete: bool) -> list[SubCheck]:
    ranges = text_part_ranges(pages, complete)
    if not ranges:
        return []
    used: dict[str, str] = {}
    for page, (s, e) in sorted(ranges.items()):
        for m in _STD_ABBR.finditer(pages[page], s, e):
            token = " ".join(m.group().split())
            used.setdefault(token, locator(page, m.start(), m.end()))
    if not used:
        return []
    heading = next(
        (
            (page, m)
            for page, text in sorted(pages.items())
            for m in ABBREVIATION_LIST.finditer(text)
        ),
        None,
    )
    if heading is None:
        return [
            SubCheck(
                **base,
                kind="QUESTION",
                description="Standard abbreviations used, but no abbreviation list located",
                rationale=(
                    "Preset palleduhn_2026 expects all abbreviations in the list "
                    "(SCRUM-20, Kap. 8.2.3). This finding is preset-only."
                ),
                evidence_ids=tuple(list(used.values())[:MAX_EVIDENCE]),
            )
        ]
    page, m = heading
    listing = pages[page][m.end() :]
    missing = [tok for tok in sorted(used) if tok not in listing]
    if not missing:
        return []
    return [
        SubCheck(
            **base,
            kind="CRITICISM",
            description=f"Standard abbreviations missing from list: {missing[:15]}",
            rationale=(
                "Preset palleduhn_2026 expects all abbreviations (including standard Duden ones) "
                "in the list (SCRUM-20, Kap. 8.2.3). This finding is preset-only."
            ),
            evidence_ids=tuple(used[t] for t in missing[:MAX_EVIDENCE]),
        )
    ]


def _image_borders(base: dict, layout: LayoutMetrics | None) -> list[SubCheck]:
    if layout is None or layout.images_total == 0:
        return [
            SubCheck(
                **base,
                kind="OBSERVATION",
                description="Preset option bildrahmen not verifiable",
                rationale=(
                    "No PDF image geometry available to check figure frames (W6)."
                    if layout is None
                    else "No embedded PDF images detected."
                ),
                verification_status="NOT_VERIFIABLE",
                reason=NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE.value,
            )
        ]
    unframed = layout.images_total - layout.images_framed
    if unframed <= 0:
        return []
    return [
        SubCheck(
            **base,
            kind="CRITICISM",
            description=f"{unframed} of {layout.images_total} PDF images without detected border",
            rationale=(
                "Preset palleduhn_2026 expects frames around figures (SCRUM-20, Kap. 8.2.4). "
                "Vector border detection is heuristic; this finding is preset-only."
            ),
        )
    ]


def _research_question_pa(base: dict, work_type: str) -> list[SubCheck]:
    if work_type not in {"PA1", "PA2"}:
        return []
    return [
        SubCheck(
            **base,
            kind="OBSERVATION",
            description=(
                f"Preset palleduhn_2026 treats research question as optional for {work_type}"
            ),
            rationale=(
                "Catalog 1.1-V1 currently marks PA2 as Kern (OF-05); under palleduhn_2026 a "
                "research question is optional in PA1/PA2 and mandatory in BA "
                "(SCRUM-20 Kap. 6.2.3)."
            ),
        )
    ]
