"""Deterministic quote and page verification (Gate 1 foundation, 100 % Python, 0 LLM).

A quote match establishes text location only, never scientific truth or valid interpretation.
Supports exact matching plus strictly bounded typography/hyphenation/masked-header normalization
with exact character-to-original-offset recovery (A4-06) and printed-vs-PDF page checks (A4-07).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.schemas.domain import Finding
from app.services.document_store import Document

LIGATURES: dict[str, str] = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
}
QUOTE_MAP: dict[str, str] = {
    "„": '"',
    "“": '"',
    "”": '"',
    "‟": '"',
    "«": '"',
    "»": '"',
    "‚": "'",
    "‘": "'",
    "’": "'",
    "‹": "'",
    "›": "'",
    "–": "-",
    "—": "-",
    "−": "-",
}
_HYPHEN_BREAK = re.compile(r"(?<=[A-Za-zÄÖÜäöüß])-\s*\r?\n\s*(?=[a-zäöüß])")


@dataclass(frozen=True)
class EvidenceCheck:
    status: str
    detail: str
    start: int | None = None
    end: int | None = None
    match_mode: str = "UNVERIFIED"
    pdf_page: int | None = None
    printed_page: str | None = None
    reason_code: str = ""


def normalize_with_offsets(text: str) -> tuple[str, list[int]]:
    """Normalize typography, ligatures, line-break hyphenation and whitespace with offset map.

    Returns ``(normalized_text, index_map)`` where ``index_map[i]`` is the original character
    index in ``text`` corresponding to ``normalized_text[i]``. Never applies fuzzy matching.
    """
    # Step 1: Identify end-of-line hyphenations to skip cleanly.
    skip_ranges = [m.span() for m in _HYPHEN_BREAK.finditer(text)]
    skip_idx = 0
    out_chars: list[str] = []
    out_offsets: list[int] = []
    pos = 0
    length = len(text)
    pending_space_offset: int | None = None

    while pos < length:
        while skip_idx < len(skip_ranges) and pos >= skip_ranges[skip_idx][1]:
            skip_idx += 1
        if (
            skip_idx < len(skip_ranges)
            and skip_ranges[skip_idx][0] <= pos < skip_ranges[skip_idx][1]
        ):
            pos = skip_ranges[skip_idx][1]
            continue
        ch = text[pos]
        if ch == "\u00ad":  # soft hyphen
            pos += 1
            continue
        if ch.isspace():
            if out_chars and pending_space_offset is None:
                pending_space_offset = pos
            pos += 1
            continue
        if pending_space_offset is not None:
            out_chars.append(" ")
            out_offsets.append(pending_space_offset)
            pending_space_offset = None
        expanded = LIGATURES.get(ch)
        if expanded is not None:
            for sub in expanded:
                out_chars.append(sub)
                out_offsets.append(pos)
            pos += 1
            continue
        mapped = QUOTE_MAP.get(ch, ch)
        # NFC normalization per cluster: handle combining marks without shifting offsets wildly.
        if pos + 1 < length and unicodedata.combining(text[pos + 1]):
            end_cluster = pos + 1
            while end_cluster < length and unicodedata.combining(text[end_cluster]):
                end_cluster += 1
            composed = unicodedata.normalize("NFC", text[pos:end_cluster])
            for sub in composed:
                out_chars.append(QUOTE_MAP.get(sub, sub))
                out_offsets.append(pos)
            pos = end_cluster
            continue
        out_chars.append(mapped)
        out_offsets.append(pos)
        pos += 1

    return "".join(out_chars), out_offsets


_PAGE_LABEL_LINE = re.compile(
    r"^\s*(?:[-–—]\s*)?(?:(?:Seite|S\.)\s*)?(\d{1,4}|[ivxlc]{1,7})(?:\s*[-–—])?"
    r"(?:\s*(?:von|/)\s*\d{1,4})?\s*$",
    re.I,
)
_ROMAN = re.compile(r"^[ivxlc]{1,7}$", re.I)
MIN_PAGE_LABEL_SUPPORT = 2
MIN_PAGE_LABEL_SHARE = 0.6


def derive_printed_page_map(document: Document) -> dict[int, str]:
    """Deterministically derive printed page labels from standalone header/footer numbers (A4-07).

    Only a consistent offset between PDF page and printed arabic number, supported by at least
    two pages and the clear majority of labelled pages, produces a mapping. Roman front-matter
    labels are kept as-is. Ambiguous or identical numbering returns an empty map (fail closed:
    PDF pages stay authoritative and no printed label is invented).
    """
    arabic: dict[int, int] = {}
    roman: dict[int, str] = {}
    for pdf_page, text in document.pages.items():
        lines = [line for line in text.splitlines() if line.strip()]
        for line in [*lines[:2], *lines[-2:]]:
            match = _PAGE_LABEL_LINE.match(line)
            if not match:
                continue
            label = match.group(1)
            if label.isdigit():
                arabic.setdefault(pdf_page, int(label))
            elif _ROMAN.match(label):
                roman.setdefault(pdf_page, label.lower())
            break
    if not arabic:
        return {}
    offsets: dict[int, int] = {}
    for pdf_page, number in arabic.items():
        offsets[pdf_page - number] = offsets.get(pdf_page - number, 0) + 1
    offset, support = max(offsets.items(), key=lambda item: (item[1], -abs(item[0])))
    if (
        offset == 0
        or support < MIN_PAGE_LABEL_SUPPORT
        or support < MIN_PAGE_LABEL_SHARE * len(arabic)
    ):
        return {}
    first_body = min(p for p, n in arabic.items() if p - n == offset)
    mapping = {
        pdf_page: str(pdf_page - offset)
        for pdf_page in document.pages
        if pdf_page >= first_body and pdf_page - offset >= 1
    }
    for pdf_page, label in roman.items():
        if pdf_page < first_body:
            mapping[pdf_page] = label
    return mapping


def _resolve_page(
    document: Document,
    page: int | None,
    printed_page: str | None,
    page_map: dict[int, str] | None,
) -> tuple[int | None, str | None, str, str]:
    """Resolve and cross-check internal PDF page against printed page label (A4-07)."""
    normalized_printed = printed_page.strip() if isinstance(printed_page, str) else None
    if normalized_printed == "":
        normalized_printed = None

    if page is not None and page not in document.pages:
        return None, normalized_printed, "WRONG_PAGE", "Angegebene PDF-Seite existiert nicht."

    if page_map and normalized_printed is not None:
        matching_pdfs = [
            pdf_p
            for pdf_p, label in page_map.items()
            if str(label).strip().casefold() == normalized_printed.casefold()
        ]
        if not matching_pdfs:
            return (
                None,
                normalized_printed,
                "WRONG_PAGE",
                "Gedruckte Seitenzahl nicht im Seitenverzeichnis des Dokuments gefunden.",
            )
        if page is not None:
            if page not in matching_pdfs:
                return (
                    None,
                    normalized_printed,
                    "PAGE_MAPPING_CONFLICT",
                    "PDF-Seite und gedruckte Seitenzahl widersprechen sich.",
                )
            return page, normalized_printed, "", ""
        if len(matching_pdfs) > 1:
            return (
                None,
                normalized_printed,
                "PAGE_MAPPING_CONFLICT",
                "Gedruckte Seitenzahl ist nicht eindeutig einer PDF-Seite zuordenbar.",
            )
        resolved = matching_pdfs[0]
        if resolved not in document.pages:
            return None, normalized_printed, "WRONG_PAGE", "Zugeordnete PDF-Seite fehlt."
        return resolved, normalized_printed, "", ""

    if page is not None:
        label = page_map.get(page) if page_map else normalized_printed
        return page, label, "", ""

    if normalized_printed is not None and normalized_printed.isdigit():
        candidate = int(normalized_printed)
        if candidate in document.pages:
            return candidate, normalized_printed, "", ""

    return None, normalized_printed, "WRONG_PAGE", "Keine gültige Seitenangabe vorhanden."


_QUOTE_WORD = re.compile(r"[^\W_]{2,}")
MIN_QUOTE_WORDS = 2
# A single specific compound term ("Experteninterviews") can anchor a location on its own.
MIN_SINGLE_TERM_CHARS = 12


def is_substantive_quote(quote: str, *, min_quote_chars: int = 8) -> bool:
    """A quote must be long enough to anchor a location (A4-06 anti-false-positive guard).

    Single letters or stop words such as ``"a"`` or ``"Die"`` occur on almost every page and
    would let invented findings pass Gate 1, so exact matches need the same minimum span:
    at least two words, or one specific compound term of ``MIN_SINGLE_TERM_CHARS`` letters.
    """
    cleaned = " ".join(quote.split())
    if len(cleaned.replace(" ", "")) < min_quote_chars:
        return False
    words = _QUOTE_WORD.findall(cleaned)
    if len(words) >= MIN_QUOTE_WORDS:
        return True
    return bool(words) and len(words[0]) >= MIN_SINGLE_TERM_CHARS


# Page text -> normalized text and offset map. Callers own the dict and keep it only for one
# batch or run, so normalized thesis text never outlives its case (V6).
NormalizationCache = dict[str, tuple[str, list[int]]]


def _normalized_page(page_text: str, cache: NormalizationCache | None) -> tuple[str, list[int]]:
    if cache is None:
        return normalize_with_offsets(page_text)
    hit = cache.get(page_text)
    if hit is None:
        hit = cache[page_text] = normalize_with_offsets(page_text)
    return hit


def _match_on_text(
    page_text: str,
    quote: str,
    *,
    min_quote_chars: int = 8,
    cache: NormalizationCache | None = None,
) -> tuple[str, int, int] | None:
    """Return ``(match_mode, start, end)`` if ``quote`` matches ``page_text`` strictly."""
    cleaned = quote.strip()
    if not cleaned or not is_substantive_quote(cleaned, min_quote_chars=min_quote_chars):
        return None
    if cleaned in page_text:
        start = page_text.index(cleaned)
        return "EXACT", start, start + len(cleaned)

    norm_page, offsets = _normalized_page(page_text, cache)
    norm_quote, _ = normalize_with_offsets(cleaned)
    if not norm_quote:
        return None
    # Anti-false-positive guard: require a substantive span for normalized matching unless exact.
    effective_min = min(min_quote_chars, len(norm_page))
    if len(norm_quote) < effective_min:
        return None
    idx = norm_page.find(norm_quote)
    if idx < 0:
        return None
    orig_start = offsets[idx]
    last_norm_idx = idx + len(norm_quote) - 1
    orig_end = offsets[last_norm_idx] + 1
    # Expand past any trailing combining marks on the final character.
    while orig_end < len(page_text) and unicodedata.combining(page_text[orig_end]):
        orig_end += 1
    return "NORMALIZED", orig_start, orig_end


def check_evidence(
    document: Document, page: int | None, quote: str, *, claim_type="TEXT", required_context=()
) -> EvidenceCheck:
    if claim_type == "ABSENCE":
        if not document.complete or set(required_context) != set(document.pages):
            return EvidenceCheck("CONTEXT_REQUIRED", "Vollständiger Dokumentkontext erforderlich.")
        return EvidenceCheck(
            "ABSENCE_UNPROVEN", "Kontext vollständig; semantische Abwesenheit unbewiesen."
        )
    text = document.pages.get(page or 0, "")
    if not quote.strip() or quote not in text:
        return EvidenceCheck("REJECTED", "Kein wörtlicher Beleg auf dieser Seite.")
    start = text.index(quote)
    return EvidenceCheck(
        "QUOTE_MATCHED",
        "Textspanne gefunden; fachliche Begründung ungeprüft.",
        start,
        start + len(quote),
        match_mode="EXACT",
        pdf_page=page,
    )


def check_evidence_tolerant(
    document: Document,
    page: int | None,
    quote: str,
    *,
    printed_page: str | None = None,
    page_map: dict[int, str] | None = None,
    claim_type: str = "TEXT",
    required_context: tuple[int, ...] | list[int] = (),
    masked_pages: dict[int, str] | None = None,
    min_quote_chars: int = 8,
    normalization_cache: NormalizationCache | None = None,
) -> EvidenceCheck:
    """Gate-1 quote and page verification (A4-06, A4-07).

    Tolerance covers Unicode NFC, ligatures, typographic quotes/dashes, line-break hyphenation,
    whitespace collapsing and offset-preserving masked identity headers. No fuzzy matching.
    ``masked_pages`` and ``normalization_cache`` let batch callers compute the header masking
    and page normalization once instead of on every miss (V6); results are identical.
    """
    if claim_type == "ABSENCE":
        if not document.complete or (
            required_context and set(required_context) != set(document.pages)
        ):
            return EvidenceCheck(
                "CONTEXT_REQUIRED",
                "Vollständiger Dokumentkontext für Abwesenheitsprüfung erforderlich.",
                reason_code="INVALID_SEARCH_SCOPE",
            )
        return EvidenceCheck(
            "ABSENCE_UNPROVEN",
            "Kontext vollständig; semantische Abwesenheit unbewiesen.",
            match_mode="SCOPE_VERIFIED",
        )

    resolved_page, resolved_printed, err_code, err_detail = _resolve_page(
        document, page, printed_page, page_map
    )
    if resolved_page is None:
        return EvidenceCheck(
            "REJECTED",
            err_detail,
            printed_page=resolved_printed,
            reason_code=err_code,
        )

    if not quote or not quote.strip():
        return EvidenceCheck(
            "REJECTED",
            "Zitat fehlt.",
            pdf_page=resolved_page,
            printed_page=resolved_printed,
            reason_code="HALLUCINATED_QUOTE",
        )

    if not is_substantive_quote(quote, min_quote_chars=min_quote_chars):
        return EvidenceCheck(
            "REJECTED",
            f"Zitat zu kurz für eine eindeutige Fundstelle (mindestens {min_quote_chars} "
            f"Zeichen und {MIN_QUOTE_WORDS} Wörter oder ein Fachbegriff ab "
            f"{MIN_SINGLE_TERM_CHARS} Buchstaben).",
            pdf_page=resolved_page,
            printed_page=resolved_printed,
            reason_code="QUOTE_TOO_SHORT",
        )

    page_text = document.pages.get(resolved_page, "")
    matched = _match_on_text(
        page_text, quote, min_quote_chars=min_quote_chars, cache=normalization_cache
    )
    if matched is not None:
        mode, start, end = matched
        return EvidenceCheck(
            "QUOTE_MATCHED",
            f"Textspanne gefunden ({mode}); fachliche Begründung ungeprüft.",
            start=start,
            end=end,
            match_mode=mode,
            pdf_page=resolved_page,
            printed_page=resolved_printed,
        )

    # Support quotes taken from offset-preserving masked first-page identity headers (↔ P1).
    if masked_pages is None:
        from app.services.context_management import pseudonymize_identity_headers

        masked_doc, masked_spans = pseudonymize_identity_headers(document)
        masked_pages = masked_doc.pages if masked_spans else {}
    if resolved_page in masked_pages:
        masked_match = _match_on_text(
            masked_pages[resolved_page],
            quote,
            min_quote_chars=min_quote_chars,
            cache=normalization_cache,
        )
        if masked_match is not None:
            _, start, end = masked_match
            return EvidenceCheck(
                "QUOTE_MATCHED",
                "Textspanne über längenerhaltende Maskierung lokalisiert; Deutung ungeprüft.",
                start=start,
                end=end,
                match_mode="MASKED_HEADER",
                pdf_page=resolved_page,
                printed_page=resolved_printed,
            )

    # Distinguish WRONG_PAGE (exists on another page) from HALLUCINATED_QUOTE (nowhere in doc).
    for other_page, other_text in sorted(document.pages.items()):
        if other_page == resolved_page:
            continue
        if (
            _match_on_text(
                other_text, quote, min_quote_chars=min_quote_chars, cache=normalization_cache
            )
            is not None
        ):
            return EvidenceCheck(
                "REJECTED",
                f"Zitat steht nicht auf angegebener Seite {resolved_page} "
                f"(gefunden auf anderer Seite; keine stille Korrektur).",
                pdf_page=resolved_page,
                printed_page=resolved_printed,
                reason_code="WRONG_PAGE",
            )

    return EvidenceCheck(
        "REJECTED",
        "Kein wörtlicher oder typografisch normalisierter Beleg im Dokument gefunden.",
        pdf_page=resolved_page,
        printed_page=resolved_printed,
        reason_code="HALLUCINATED_QUOTE",
    )


class EvidenceValidator:
    def validate(self, finding: Finding, document: Document) -> None:
        result = check_evidence(
            document,
            finding.page,
            finding.quote,
            claim_type=finding.claim_type,
            required_context=finding.required_context,
        )
        finding.evidence_status = {
            "QUOTE_MATCHED": "VALIDATED",
            "ABSENCE_UNPROVEN": "NOT_CHECKED",
        }.get(result.status, result.status)
        finding.evidence_detail = result.detail
