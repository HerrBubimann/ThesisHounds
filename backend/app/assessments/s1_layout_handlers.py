"""Deterministic PDF layout handlers of layer 1 (4.1-K3, 4.1-E1, 4.1-E2, 4.2-K2).

These handlers operate strictly on ``S1Inputs.layout_metrics`` extracted locally by bounded
``pypdf`` (Phase 2.1, 0 LLM). When no PDF layout data is available (text-only fixtures or scans),
every handler returns ``NOT_VERIFIABLE`` with ``LAYOUT_DATA_UNAVAILABLE`` — never a guess.
"""

import re

from app.assessments.contracts import Answer
from app.assessments.s1_checks import body_headings, locator, toc_entries
from app.assessments.s1_handler_types import (
    HandlerContext,
    Outcome,
    unverifiable,
    violated,
)
from app.assessments.s1_inputs import LayoutMetrics, NotVerifiableReason

MAX_EVIDENCE = 20
_ROMAN_VAL = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
_SERIF_FAMILIES = frozenset(
    {
        "times",
        "timesnewroman",
        "nimbusroman",
        "georgia",
        "garamond",
        "palatino",
        "cambria",
        "cmr",
        "lmroman",
        "charter",
        "libertine",
        "serif",
    }
)


def _roman_to_int(value: str) -> int | None:
    text = value.strip().upper()
    if not text or not re.fullmatch(r"[IVXLC]+", text):
        return None
    total, prev = 0, 0
    for ch in reversed(text):
        cur = _ROMAN_VAL[ch]
        total += -cur if cur < prev else cur
        prev = cur
    return total if 1 <= total <= 200 else None


def _layout(ctx: HandlerContext) -> LayoutMetrics | Outcome:
    layout = ctx.inputs.layout_metrics
    if layout is None or layout.text_run_pages == 0:
        return unverifiable(
            NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
            "Needs printed page numbers or PDF layout data (W6)",
        )
    return layout


def _page_locator(ctx: HandlerContext, page: int) -> str:
    text = ctx.inputs.pages.get(page, "")
    return locator(page, 0, min(len(text), 40) or 1)


def handle_page_numbering(ctx: HandlerContext) -> Outcome:
    """4.1-K3: printed pages are numbered continuously (Roman front matter, Arabic body)."""
    layout = _layout(ctx)
    if isinstance(layout, Outcome):
        return layout
    printed = layout.printed_pages
    if len(printed) < 2:
        return unverifiable(
            NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
            "Printed page numbers were not reliably detected in headers/footers",
        )
    ordered = sorted(printed.items())
    # Split into Roman and Arabic sequences; verify each sequence increases without gaps/duplicates.
    roman_seq: list[tuple[int, int, str]] = []
    arabic_seq: list[tuple[int, int, str]] = []
    for pdf_page, raw in ordered:
        label = raw.strip()
        if label.isdigit():
            arabic_seq.append((pdf_page, int(label), label))
        elif (val := _roman_to_int(label)) is not None:
            roman_seq.append((pdf_page, val, label))
    scope = ("gesamt",)
    if not roman_seq and not arabic_seq:
        return unverifiable(
            NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
            "No Roman or Arabic printed page numbers recognised",
        )
    defects: list[str] = []
    bad_pages: list[int] = []
    for kind, seq in (("Roman", roman_seq), ("Arabic", arabic_seq)):
        seen: set[int] = set()
        for idx, (pdf_page, num, label) in enumerate(seq):
            if num in seen:
                defects.append(f"duplicate {kind} page {label} (PDF p.{pdf_page})")
                bad_pages.append(pdf_page)
            seen.add(num)
            if idx > 0:
                prev_pdf, prev_num, prev_label = seq[idx - 1]
                pdf_step = pdf_page - prev_pdf
                if num != prev_num + pdf_step:
                    defects.append(
                        f"{kind} jump from {prev_label} (PDF p.{prev_pdf}) to {label} "
                        f"(PDF p.{pdf_page})"
                    )
                    bad_pages.append(pdf_page)
    if not defects:
        ev = tuple(_page_locator(ctx, p) for p, _ in ordered[:MAX_EVIDENCE])
        return Outcome(
            Answer.FULFILLED,
            f"Continuous printed page numbering across {len(ordered)} numbered pages "
            f"(Roman={len(roman_seq)}, Arabic={len(arabic_seq)})",
            ev,
            scope,
            None,
            float(len(ordered)),
        )
    ev = tuple(_page_locator(ctx, p) for p in dict.fromkeys(bad_pages))[:MAX_EVIDENCE]
    return violated(
        ctx,
        "Non-continuous printed page numbering: " + "; ".join(defects[:10]),
        ev,
        scope,
        "Measured printed page numbers contain gaps, jumps or duplicates",
        float(len(defects)),
    )


def handle_toc_pages(ctx: HandlerContext) -> Outcome:
    """4.2-K2: TOC page numbers agree with the printed page numbers of located headings."""
    layout = _layout(ctx)
    if isinstance(layout, Outcome):
        return layout
    printed = layout.printed_pages
    if not printed:
        return unverifiable(
            NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
            "Printed page numbers were not detected; TOC page alignment cannot be checked",
        )
    entries = toc_entries(ctx.inputs.pages)
    scope = ("verzeichnisse",)
    if not entries:
        return Outcome(
            Answer.UNCLEAR,
            "No table of contents entries with page numbers located",
            search_scope=scope,
        )
    headings = {h.number: h for h in body_headings(ctx.inputs.pages)}
    checked, mismatches = [], []
    for number, _title, toc_page, pdf_page, start, end in entries:
        heading = headings.get(number)
        if heading is None:
            continue
        actual = printed.get(heading.page)
        if not actual:
            continue
        checked.append((number, locator(pdf_page, start, end)))
        if actual.strip().upper() != toc_page.strip().upper():
            mismatches.append((number, toc_page, actual, locator(pdf_page, start, end)))
    if not checked:
        return Outcome(
            Answer.UNCLEAR,
            "Could not pair TOC entries with printed heading pages",
            tuple(locator(p, s, e) for _, _, _, p, s, e in entries[:MAX_EVIDENCE]),
            scope,
        )
    share = round(1 - len(mismatches) / len(checked), 3)
    if not mismatches:
        return Outcome(
            Answer.FULFILLED,
            f"All {len(checked)} paired TOC entries match the printed heading pages",
            tuple(ev for _, ev in checked[:MAX_EVIDENCE]),
            scope,
            None,
            share,
        )
    detail = ", ".join(f"{n} (TOC {tp} vs. printed {ap})" for n, tp, ap, _ in mismatches[:10])
    return violated(
        ctx,
        f"TOC page number mismatches ({len(mismatches)} of {len(checked)}): {detail}",
        tuple(ev for _, _, _, ev in mismatches[:MAX_EVIDENCE]),
        scope,
        "Located TOC page entries disagree with measured printed heading pages",
        share,
    )


def handle_typography_uniformity(ctx: HandlerContext) -> Outcome:
    """4.1-E1: uniform body font family and font size across the prose text."""
    layout = _layout(ctx)
    if isinstance(layout, Outcome):
        return layout
    if not layout.body_font_family or layout.body_size_pt is None:
        return unverifiable(
            NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
            "Insufficient body text font metadata in PDF",
        )
    scope = ("gesamt",)
    ev = tuple(_page_locator(ctx, p) for p in sorted(ctx.inputs.pages)[:5])
    text = (
        f"dominant body font '{layout.body_font}' (family '{layout.body_font_family}', "
        f"{layout.body_font_share:.0%}), size {layout.body_size_pt:g} pt "
        f"({layout.body_size_share:.0%})"
    )
    if layout.line_spacing is not None:
        text += f", median line spacing {layout.line_spacing:.2f}x"
    min_share = min(layout.body_font_share, layout.body_size_share)
    if layout.body_font_share >= 0.85 and layout.body_size_share >= 0.85:
        return Outcome(
            Answer.FULFILLED, "Uniform body typography: " + text, ev, scope, None, min_share
        )
    return violated(
        ctx,
        "Inconsistent body typography: " + text,
        ev,
        scope,
        "Measured body font family or size share below 85% uniformity threshold",
        min_share,
    )


def handle_format_guidelines(ctx: HandlerContext) -> Outcome:
    """4.1-E2: margins, body font family/size and line spacing against ``formatvorgaben``."""
    spec = ctx.params.get("formatvorgaben")
    if not isinstance(spec, dict):
        return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "Parameter formatvorgaben is open")
    layout = _layout(ctx)
    if isinstance(layout, Outcome):
        return layout
    if not layout.body_font_family or layout.body_size_pt is None:
        return unverifiable(
            NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
            "Insufficient PDF typography/margin geometry to check formatvorgaben",
        )
    scope = ("gesamt",)
    ev = tuple(_page_locator(ctx, p) for p in sorted(ctx.inputs.pages)[:5])
    issues: list[str] = []
    checked: list[str] = []
    # Font size range (e.g. [11, 12] pt, tolerance ±0.5 pt).
    size_range = spec.get("schriftgroesse_pt")
    if isinstance(size_range, list) and len(size_range) == 2:
        lo, hi = float(size_range[0]), float(size_range[1])
        checked.append(f"size={layout.body_size_pt:g}pt")
        if not (lo - 0.5 <= layout.body_size_pt <= hi + 0.5):
            issues.append(f"body font size {layout.body_size_pt:g} pt outside [{lo:g}, {hi:g}] pt")
    # Serif font requirement.
    schrift = str(spec.get("schrift") or "").casefold()
    if "serif" in schrift or "times" in schrift:
        checked.append(f"font={layout.body_font_family}")
        if layout.body_font_family.casefold() not in _SERIF_FAMILIES:
            issues.append(
                f"body font '{layout.body_font}' (family '{layout.body_font_family}') "
                "is not a recognised serif font"
            )
    # Line spacing range (e.g. [1.4, 1.5], tolerance ±0.15 for PDF leading variation).
    ls_range = spec.get("zeilenabstand")
    if isinstance(ls_range, list) and len(ls_range) == 2 and layout.line_spacing is not None:
        lo, hi = float(ls_range[0]), float(ls_range[1])
        checked.append(f"spacing={layout.line_spacing:.2f}x")
        if not (lo - 0.15 <= layout.line_spacing <= hi + 0.2):
            issues.append(
                f"median line spacing {layout.line_spacing:.2f}x outside [{lo:g}, {hi:g}]"
            )
    # Margins (cm, tolerance ±0.35 cm; right margin is not measured without glyph widths).
    margin_cm = spec.get("seitenraender_cm")
    if margin_cm is not None:
        target = float(margin_cm)
        for side, measured in (
            ("left", layout.margin_left_cm),
            ("top", layout.margin_top_cm),
            ("bottom", layout.margin_bottom_cm),
        ):
            if measured is None:
                continue
            checked.append(f"{side}={measured:.2f}cm")
            if abs(measured - target) > 0.35:
                issues.append(f"{side} margin {measured:.2f} cm deviates from {target:g} cm")
    if not checked:
        return unverifiable(
            NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
            "No comparable layout dimension could be measured",
        )
    summary = ", ".join(checked)
    if not issues:
        return Outcome(
            Answer.FULFILLED,
            f"Measured PDF formatting matches formatvorgaben ({summary}; right margin unchecked)",
            ev,
            scope,
            None,
            1.0,
        )
    return violated(
        ctx,
        "PDF formatting deviates from formatvorgaben: " + "; ".join(issues),
        ev,
        scope,
        "Measured PDF typography/margins deviate from catalog formatvorgaben",
        round(max(0.0, 1 - len(issues) / max(len(checked), 1)), 3),
    )
