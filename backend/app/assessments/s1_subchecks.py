"""Sub-checks of layer 1: additional checks that anchor on an existing catalog question.

W2: the Palleduhn additions are sub-checks (by ``pruefaspekt``) and not new questions, so the
catalog IDs and the 4/18/126 identity stay untouched. Sub-checks are findings only. They never
become a ``QuestionResult``, never enter coverage and never count in the standard rule.

- Mandatory parts 2026 (anchor 4.1-K2): AI usage statement, German summary, English abstract.
- Cover compliance (anchor 4.1-K1): no matriculation number on the cover.
- Preset checks: "?" options of the chosen preset. They are LOW and preset-only.
A match establishes the location of a label or character only.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass

from app.assessments.s1_checks import locator
from app.assessments.s1_doc_handlers import MATRIKEL
from app.assessments.s1_inputs import NotVerifiableReason
from app.research import citation_style as cs

MAX_EVIDENCE = 20
TYPOGRAPHIC_QUOTES = re.compile(r"[„“”»«]")

PARTS = {
    "ki_nutzung": (
        "AI usage statement",
        r"(?im)^(?:#{1,3}\s*)?(?:Erklärung zur (?:Nutzung|Verwendung) "
        r"(?:von )?(?:KI|künstlicher Intelligenz)"
        r"[^\n]*|KI-Nutzungserklärung|Nutzung von KI[- ]Werkzeugen|Hilfsmittelverzeichnis)\s*$",
    ),
    "zusammenfassung": (
        "German summary",
        r"(?im)^(?:#{1,3}\s*)?(?:Zusammenfassung|Kurzfassung)\s*$",
    ),
    "abstract": ("English abstract", r"(?im)^(?:#{1,3}\s*)?Abstract(?:\s*\(English\))?\s*$"),
}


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
    checks = []
    for key, (label, pattern) in PARTS.items():
        hit = next(
            (
                locator(page, m.start(), m.end())
                for page, text in sorted(pages.items())
                if (m := re.search(pattern, text))
            ),
            None,
        )
        base = {"key": f"part-{key}", "question_id": "4.1-K2", "module": "s1.regel"}
        if hit:
            checks.append(
                SubCheck(
                    **base,
                    kind="STRENGTH",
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
                    description=f"{label} heading not found",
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
    """The cover must not carry a matriculation number (compliance check, anchor 4.1-K1)."""
    if not pages:
        return [
            SubCheck(
                key="cover-matrikel",
                question_id="4.1-K1",
                module="s1.regel",
                kind="OBSERVATION",
                description="Cover not verifiable",
                rationale="No page text",
                verification_status="NOT_VERIFIABLE",
                reason=NotVerifiableReason.EXTRACTION_UNRELIABLE.value,
            )
        ]
    page = min(pages)
    hits = [locator(page, m.start(), m.end()) for m in MATRIKEL.finditer(pages[page])]
    base = {"key": "cover-matrikel", "question_id": "4.1-K1", "module": "s1.regel"}
    if hits:
        return [
            SubCheck(
                **base,
                kind="CRITICISM",
                description="Matriculation number label on the cover",
                rationale=(
                    "The cover must not show a matriculation number. "
                    "A label match gives the location only."
                ),
                evidence_ids=tuple(hits[:MAX_EVIDENCE]),
                relevance="MEDIUM",
            )
        ]
    return [
        SubCheck(
            **base,
            kind="QUESTION",
            description="No matriculation number label on the cover",
            rationale="A failed label search does not prove absence. Images are not read.",
        )
    ]


def preset_checks(
    preset: str, preset_entry: Mapping | None, pages: Mapping[int, str]
) -> list[SubCheck]:
    """The "?" options of the preset. Every result is a LOW, preset-only finding."""
    if preset_entry is None:
        return []
    options, expected = preset_entry.get("optionen", {}), preset_entry.get("soll", {})
    checks = []
    for name, value in options.items():
        base = {
            "key": f"preset-{name}",
            "module": "s1.preset",
            "preset_only": True,
            "question_id": {
                "zitierstil": "4.5-K2",
                "anfuehrungszeichen": "4.3-K2",
                "bildrahmen": "4.2-E1",
            }.get(name, "4.1-E1"),
        }
        if value == "GUTACHTER":
            checks.append(_open(base, name, "The reviewer chooses this option per case (E3)"))
        elif value == "STRENG" and name == "zitierstil" and expected.get(name):
            checks += _citation_style(base, preset, pages)
        elif value == "STRENG" and name == "anfuehrungszeichen" and expected.get(name) == "GERADE":
            checks += _quotes(base, pages)
        elif value == "STRENG":
            checks.append(
                SubCheck(
                    **base,
                    kind="OBSERVATION",
                    description=f"Preset option {name} not verifiable",
                    rationale="Needs layout data that the text extract does not have (W6).",
                    verification_status="NOT_VERIFIABLE",
                    reason=NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE.value,
                )
            )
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
                "Preset palleduhn_2026 expects Harvard without footnotes. "
                "This finding is preset-only."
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
