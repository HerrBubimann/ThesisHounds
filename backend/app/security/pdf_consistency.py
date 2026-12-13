"""Text-layer consistency and Unicode anomaly checks for extracted PDF text.

Pure functions. The original PDF is never modified. OCR text must come from a separately
approved local engine; none is bundled, so without OCR input the comparison reports
`OCR_NOT_AVAILABLE` instead of an all-clear. Findings are indicators with alternative
explanations, never proof of deception.
"""

from __future__ import annotations

import re
import unicodedata

_WORD = re.compile(r"\w+", re.UNICODE)
_BIDI = {"\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069"}


def _script(char: str) -> str | None:
    if not char.isalpha():
        return None
    name = unicodedata.name(char, "")
    for script in ("LATIN", "CYRILLIC", "GREEK"):
        if name.startswith(script):
            return script
    return "OTHER"


def unicode_anomalies(text: str) -> list[dict]:
    """Mixed-script words, bidi controls and tag characters, each with an offset."""
    found = []
    for match in _WORD.finditer(text):
        scripts = {s for s in map(_script, match.group()) if s and s != "OTHER"}
        if len(scripts) > 1:
            found.append(
                {
                    "kind": "MIXED_SCRIPT_WORD",
                    "start": match.start(),
                    "end": match.end(),
                    "alternative": "Fremdsprache, Eigenname oder Kodierungsfehler möglich.",
                }
            )
    for index, char in enumerate(text):
        if char in _BIDI:
            found.append(
                {
                    "kind": "BIDI_CONTROL",
                    "start": index,
                    "end": index + 1,
                    "alternative": "Legitime Mischung rechts-nach-links-Schrift möglich.",
                }
            )
        elif 0xE0000 <= ord(char) <= 0xE007F:
            found.append(
                {
                    "kind": "UNICODE_TAG_CHARACTER",
                    "start": index,
                    "end": index + 1,
                    "alternative": "Kaum legitime Verwendung in Fließtext.",
                }
            )
    return found


def compare_text_layers(
    embedded: dict[int, str],
    ocr: dict[int, str] | None,
    *,
    min_words: int = 8,
    max_missing_ratio: float = 0.4,
) -> dict:
    """Flag pages whose embedded text is largely absent from the OCR of the rendered page."""
    if not ocr:
        return {
            "status": "OCR_NOT_AVAILABLE",
            "pages": [],
            "note": "Kein lokaler OCR-Lauf; Sichtbarkeit des Textes ungeprüft.",
        }
    pages = []
    for number, text in sorted(embedded.items()):
        words = [w.casefold() for w in _WORD.findall(text)]
        if number not in ocr:
            pages.append({"page": number, "status": "OCR_MISSING_FOR_PAGE"})
            continue
        if len(words) < min_words:
            continue
        seen = {w.casefold() for w in _WORD.findall(ocr[number])}
        missing = [w for w in words if w not in seen]
        ratio = len(missing) / len(words)
        if ratio > max_missing_ratio:
            pages.append(
                {
                    "page": number,
                    "status": "EMBEDDED_TEXT_NOT_VISIBLE_IN_RENDER",
                    "missing_ratio": round(ratio, 3),
                    "alternatives": [
                        "OCR-Fehler bei Formeln, Tabellen oder Schriftarten",
                        "Text in Bildern oder ungewöhnlichen Schriften",
                        "Versteckter Text (nur ein Indikator, kein Nachweis)",
                    ],
                }
            )
    return {"status": "COMPARED", "pages": pages, "note": "INDICATOR_ONLY"}
