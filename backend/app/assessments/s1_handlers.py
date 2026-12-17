"""Deterministic (REGEL) handlers of layer 1 and the registry question_id -> handler.

Every registered handler carries its own ``rule_version``. A question without a handler answers
honestly with NOT_VERIFIABLE and a fixed reason (``NO_HANDLER``, ``LAYOUT_DATA_UNAVAILABLE`` or
``OPEN_PARAMETER``). Handlers produce FULFILLED, PARTIAL, UNCLEAR or NOT_VERIFIABLE only. A negative
answer needs an approved rule and threshold; failed searches or measured deviations stay UNCLEAR
(TODO(OF-14): enable NOT_FULFILLED for approved rules). Locators name located spans;
a quote match establishes location only. TODO(P1): map them to evidence-graph span ids.
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace

from app.assessments.contracts import Answer
from app.assessments.s1_checks import text_part_ranges
from app.assessments.s1_doc_handlers import (
    handle_appendix_references,
    handle_bibliography_format,
    handle_chapter_share,
    handle_citation_consistency,
    handle_cover,
    handle_entries_are_cited,
    handle_extent_maximum,
    handle_extent_minimum,
    handle_figure_table_lists,
    handle_list_entries,
    handle_mentions_have_entries,
    handle_scientific_share,
    handle_section_length,
    handle_textteil_defined,
)
from app.assessments.s1_handler_types import (
    HandlerContext,
    LanguageStats,
    Outcome,
    TermFilter,
    absent,
    locator,
    unverifiable,
)
from app.assessments.s1_inputs import NotVerifiableReason, S1Inputs
from app.knowledge.formal import HEADINGS
from app.services.language_tool import QUOTED

__all__ = [
    "HANDLER_VERSION",
    "LAYOUT_ONLY",
    "NEEDS_PARAMETER",
    "REGISTRY",
    "RULE_HANDLERS",
    "HandlerContext",
    "HandlerSpec",
    "LanguageStats",
    "Outcome",
    "TermFilter",
    "locator",
    "measure_language",
    "run_rule",
    "unverifiable",
]

HANDLER_VERSION = "s1-handlers.v1"


# ----------------------------------------------------------------------------- language (4.3)


async def measure_language(
    inputs: S1Inputs, tool, *, classification: str, term_filter: TermFilter | None = None
) -> LanguageStats:
    """Errors per page via the local LanguageTool. An LLM may only drop flagged technical terms.

    The filter sees only quotes that LanguageTool flagged and may only return a subset of them,
    so it can never invent or add findings. It can only lower the error rate; the number of
    filtered findings is reported.
    """
    if not inputs.extraction_complete:
        return LanguageStats(status="EXTRACTION_UNRELIABLE")
    ranges = text_part_ranges(inputs.pages, inputs.extraction_complete)
    if not ranges:
        return LanguageStats(status="CONTEXT_INCOMPLETE")
    # Prefix padding retains original page offsets in returned evidence locators.
    pages = {p: " " * start + inputs.pages[p][start:end] for p, (start, end) in ranges.items()}
    raw = await tool.check_pages(pages, classification=classification)
    if raw["status"] != "COMPLETED_PAGE_CHECK":
        return LanguageStats(status=raw["status"])
    counts: dict[str, int] = raw["quote_counts"]
    errors_raw = sum(raw["pages"].values())
    terms: set[str] = set()
    if term_filter and counts:
        terms = set(await term_filter(sorted(counts))) & set(counts)
    filtered = sum(counts[q] for q in terms)
    spans = tuple(locator(p, *ranges[p]) for p in sorted(raw["pages"])[:50])
    return LanguageStats(
        status=raw["status"],
        errors=errors_raw - filtered,
        errors_raw=errors_raw,
        filtered=filtered,
        pages_checked=raw["pages_checked"],
        pages_total=raw["pages_total"],
        complete=raw["complete"],
        evidence_ids=spans,
    )


def _language(factor: float):
    def handler(ctx: HandlerContext) -> Outcome:
        stats = ctx.language
        if stats is not None and stats.status in {"EXTRACTION_UNRELIABLE", "CONTEXT_INCOMPLETE"}:
            return unverifiable(
                NotVerifiableReason(stats.status), "Text part is not reliably delimited"
            )
        if stats is None or stats.status in {"DISABLED", "UNAVAILABLE_REQUIRES_HUMAN"}:
            return unverifiable(
                NotVerifiableReason.SERVICE_DISABLED,
                "Local LanguageTool is disabled or unavailable",
            )
        limit = ctx.params.get("fehler_je_seite_grenze")
        if limit is None:
            return unverifiable(NotVerifiableReason.OPEN_PARAMETER, "Error threshold is open")
        if stats.rate is None:
            return unverifiable(NotVerifiableReason.EXTRACTION_UNRELIABLE, "No text page found")
        text = (
            f"{stats.errors} findings on {stats.pages_checked} of {stats.pages_total} text pages "
            f"({stats.rate:.2f} per page, {stats.filtered} technical terms filtered)"
        )
        if stats.complete and stats.rate < limit * factor:
            return Outcome(
                Answer.FULFILLED,
                text,
                evidence_ids=stats.evidence_ids,
                search_scope=("gesamt",),
                measurement=stats.rate,
            )
        # Sample only, or at/above the draft threshold: a negative needs an approved threshold.
        # TODO(OF-14): thresholds are proposals until calibrated.
        suffix = "; sample only" if not stats.complete else "; draft threshold reached"
        return Outcome(
            Answer.UNCLEAR,
            text + suffix,
            evidence_ids=stats.evidence_ids,
            search_scope=("gesamt",),
            measurement=stats.rate,
        )

    return handler


def handle_perspective(ctx: HandlerContext) -> Outcome:
    """Count ich/wir/man outside quotations; changes of perspective need human review."""
    pages = {p: t for p, t in ctx.inputs.pages.items() if len(t.strip()) >= 500}
    if not pages or not ctx.inputs.extraction_complete:
        return unverifiable(NotVerifiableReason.EXTRACTION_UNRELIABLE, "No reliable text pages")
    counts = dict.fromkeys(("ich", "wir", "man"), 0)
    evidence = []
    for page, text in sorted(pages.items()):
        quoted = [m.span() for m in QUOTED.finditer(text)]
        for match in re.finditer(r"\b(ich|wir|man)\b", text, re.I):
            if any(a <= match.start() and match.end() <= b for a, b in quoted):
                continue
            counts[match.group().lower()] += 1
            if len(evidence) < 20:
                evidence.append(locator(page, match.start(), match.end()))
    if not evidence:
        page = min(pages)
        evidence = [locator(page, 0, len(pages[page]))]
    mixed = sum(n > 0 for n in counts.values()) > 1
    text = ", ".join(f"{key}={value}" for key, value in counts.items())
    if mixed:
        text += "; perspective change requires human review"
    return Outcome(
        Answer.UNCLEAR if mixed else Answer.FULFILLED,
        text,
        tuple(evidence),
        ("gesamt",),
        measurement=float(sum(counts.values())),
    )


# ----------------------------------------------------------------------------- presence, structure


def _find(pages: Mapping[int, str], key: str):
    pattern = re.compile(r"(?im)^(?:#{1,3}\s*)?(?:" + HEADINGS[key] + r")\s*$")
    for page, text in sorted(pages.items()):
        if match := pattern.search(text):
            return locator(page, match.start(), match.end())
    return None


def handle_contents_and_bibliography(ctx: HandlerContext) -> Outcome:
    found = {key: _find(ctx.inputs.pages, key) for key in ("contents", "bibliography")}
    evidence = tuple(v for v in found.values() if v)
    scope = ("verzeichnisse", "gesamt")
    if len(evidence) == 2:
        return Outcome(Answer.FULFILLED, "Both headings located", evidence, scope)
    if evidence:
        return Outcome(Answer.PARTIAL, "Only one of the two headings located", evidence, scope)
    return absent(ctx, scope, "Contents and bibliography")


def handle_declaration(ctx: HandlerContext) -> Outcome:
    if found := _find(ctx.inputs.pages, "declaration"):
        # Presence of the heading only; signature and validity stay with the human (4.1-K2).
        return Outcome(Answer.FULFILLED, "Declaration heading located", (found,), ("gesamt",))
    return absent(ctx, ("gesamt",), "Declaration")


_HEADING = re.compile(r"(?m)^(\d+(?:\.\d+){0,3})\.?[ \t]+([A-ZÄÖÜ][^\n]{2,90}?)(?:[ \t.]+\d+)?$")


def handle_subsections(ctx: HandlerContext) -> Outcome:
    """1.3-K2: every divided level has at least two subsections (numbering only)."""
    numbers: dict[str, str] = {}
    for page, text in sorted(ctx.inputs.pages.items()):
        for match in _HEADING.finditer(text):
            numbers.setdefault(match.group(1), locator(page, match.start(), match.end()))
    if not numbers:
        return absent(ctx, ("verzeichnisse",), "Numbered headings")
    children: dict[str, set[str]] = {}
    for number in numbers:
        if "." in number:
            children.setdefault(number.rsplit(".", 1)[0], set()).add(number)
    single = sorted(parent for parent, kids in children.items() if len(kids) == 1)
    evidence = tuple(numbers[n] for n in sorted(numbers)[:20])
    if single:
        # A violation is a candidate only; a numbering regex is no approved negative rule.
        return Outcome(
            Answer.UNCLEAR,
            f"Candidate: single subsection under {', '.join(single)}",
            evidence,
            ("verzeichnisse",),
        )
    return Outcome(Answer.FULFILLED, "Every divided level has two or more subsections", evidence)


# ----------------------------------------------------------------------------- registry


@dataclass(frozen=True)
class HandlerSpec:
    """A registered handler. ``rule_version`` changes whenever the handler's logic changes."""

    question_id: str
    run: Callable[[HandlerContext], Outcome]
    rule_version: str


def _spec(question_id: str, run: Callable[[HandlerContext], Outcome], version: str) -> HandlerSpec:
    return HandlerSpec(question_id, run, f"s1-rule.{version}.v1")


REGISTRY: dict[str, HandlerSpec] = {
    spec.question_id: spec
    for spec in (
        _spec("1.3-K2", handle_subsections, "numbering"),
        _spec("1.3-E2", handle_chapter_share, "chapter-share"),
        _spec("1.3-E4", handle_section_length, "section-length"),
        _spec("3.1-K2", handle_scientific_share, "negative-list"),
        _spec("4.1-K1", handle_cover, "cover-fields"),
        _spec("4.1-K2", handle_declaration, "declaration-heading"),
        _spec("4.2-K1", handle_contents_and_bibliography, "headings"),
        _spec("4.2-K3", handle_figure_table_lists, "figure-table-lists"),
        _spec("4.2-E1", handle_list_entries, "list-entries"),
        _spec("4.2-E3", handle_appendix_references, "appendix"),
        _spec("4.2-E4", handle_bibliography_format, "bibliography-order"),
        _spec("4.3-K1", _language(1.0), "language-rate"),
        _spec("4.3-E1", _language(0.5), "language-rate-half"),
        _spec("4.3-E2", handle_perspective, "perspective"),
        _spec("4.4-K1", handle_textteil_defined, "text-part"),
        _spec("4.4-K2", handle_extent_minimum, "extent-min"),
        _spec("4.4-K3", handle_extent_maximum, "extent-max"),
        _spec("4.5-K1", handle_mentions_have_entries, "citation-link"),
        _spec("4.5-K2", handle_citation_consistency, "citation-style"),
        _spec("4.5-E1", handle_entries_are_cited, "entries-cited"),
    )
}
for _qid in ("4.3-K1", "4.3-E1", "4.4-K1", "4.4-K2", "4.4-K3", "1.3-E2", "1.3-E4"):
    REGISTRY[_qid] = replace(
        REGISTRY[_qid], rule_version=REGISTRY[_qid].rule_version.replace(".v1", ".v2")
    )
# Name kept for callers that only need to know whether a handler exists.
RULE_HANDLERS: dict[str, Callable[[HandlerContext], Outcome]] = {
    qid: spec.run for qid, spec in REGISTRY.items()
}

# Questions that need layout data (W6) or an open parameter.
LAYOUT_ONLY = {"4.1-K3", "4.1-E1", "4.2-K2"}
NEEDS_PARAMETER = {"4.1-E2": "formatvorgaben"}


def run_rule(question_id: str, ctx: HandlerContext) -> Outcome:
    """Run the deterministic part of a REGEL or KI+REGEL question.

    The outcome carries the rule version of the registered handler. A missing handler is
    NOT_VERIFIABLE with a reason, never a guess.
    """
    spec = REGISTRY.get(question_id)
    if spec is not None:
        return replace(spec.run(ctx), rule_version=spec.rule_version)
    if question_id in LAYOUT_ONLY:
        return unverifiable(
            NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE,
            "Needs printed page numbers or layout data (W6)",
        )
    if question_id in NEEDS_PARAMETER:
        name = NEEDS_PARAMETER[question_id]
        if ctx.params.get(name) is None:
            return unverifiable(NotVerifiableReason.OPEN_PARAMETER, f"Parameter {name} is open")
        return unverifiable(
            NotVerifiableReason.LAYOUT_DATA_UNAVAILABLE, "Needs layout data to measure (W6)"
        )
    return unverifiable(NotVerifiableReason.NO_HANDLER, "No approved measurement method yet")
