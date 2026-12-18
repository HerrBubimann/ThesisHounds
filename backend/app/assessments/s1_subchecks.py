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

from app.assessments.s1_checks import areas, locator, position, text_part
from app.assessments.s1_doc_handlers import MATRIKEL
from app.assessments.s1_inputs import NotVerifiableReason
from app.research import citation_mentions as cs

MAX_EVIDENCE = 20
TYPOGRAPHIC_QUOTES = re.compile(r"[„“”»«]")
STRAIGHT_QUOTES = re.compile(r'"')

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


def preset_checks(
    preset: str,
    preset_entry: Mapping | None,
    pages: Mapping[int, str],
    options: Mapping[str, Mapping] | None = None,
    complete: bool = True,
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
        elif name == "gender_hinweis" and value == "STRENG":
            checks += _gender(base, pages, complete)
        elif value == "STRENG":
            layout = meta.get("pruefung") == "layout"
            checks.append(
                SubCheck(
                    **base,
                    kind="OBSERVATION",
                    description=f"Preset option {name} not verifiable",
                    rationale="Needs layout data that the text extract does not have (W6)."
                    if layout
                    else "No automated check for this option yet; the reviewer checks it.",
                    verification_status="NOT_VERIFIABLE",
                    reason=(
                        NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE
                        if layout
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
