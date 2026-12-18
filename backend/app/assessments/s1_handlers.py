"""Deterministic (REGEL) handlers of layer 1 and the registry question_id -> handler.

Every registered handler carries its own ``rule_version``. A question without a handler answers
honestly with NOT_VERIFIABLE and a fixed reason (``NO_HANDLER``, ``LAYOUT_DATA_UNAVAILABLE`` or
``OPEN_PARAMETER``). A handler returns NOT_FULFILLED only through ``violated``: located evidence
or a complete measurement shows the defect, with search scope, reason and rule version (B1).
A failed search stays UNCLEAR. Locators name located spans; a match establishes location only.
TODO(P1): map locators to evidence-graph span ids.
"""

import re
from collections.abc import Callable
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
    violated,
)
from app.assessments.s1_inputs import NotVerifiableReason, S1Inputs
from app.assessments.s1_layout_handlers import (
    handle_format_guidelines,
    handle_page_numbering,
    handle_toc_pages,
    handle_typography_uniformity,
)
from app.assessments.s1_source_handlers import (
    handle_intro_recent_source,
    handle_journal_article,
    handle_page_references,
    handle_recent_sources,
    handle_sample_share,
    handle_scientific_share,
    handle_single_work_share,
    handle_source_count,
    handle_source_types,
)
from app.assessments.s1_text_handlers import (
    handle_abbreviations,
    handle_figure_sources,
    handle_interim_conclusions,
    handle_literal_quotes,
    handle_main_part_share,
    handle_perspective,
    handle_subsections,
    handle_title_coverage,
)
from app.knowledge.formal import HEADINGS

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

HANDLER_VERSION = "s1-handlers.v2"
DEFAULT_TERM_SHARE = 0.3
_TERM = re.compile(r"^[\w][\w.+#/-]{1,40}$")


# ----------------------------------------------------------------------------- language (4.3)


def bounded_terms(counts: dict[str, int], proposed, max_share: float) -> tuple[set[str], str]:
    """Accept the model's technical terms only within limits (H8).

    A term must be one flagged single word. If the accepted terms would remove more than
    ``max_share`` of all flagged findings, the whole proposal is dropped: the model (or a prompt
    injection in the text) cannot push the error rate towards zero.
    """
    terms = {t for t in proposed if t in counts and _TERM.match(t)}
    rejected = len(set(proposed) - terms)
    total = sum(counts.values())
    removed = sum(counts[t] for t in terms)
    if total and removed / total > max_share:
        return set(), (
            f"term filter dropped: it would remove {removed} of {total} findings "
            f"(limit {max_share:.0%})"
        )
    note = f"{rejected} proposed terms rejected (not a flagged single word)" if rejected else ""
    return terms, note


async def measure_language(
    inputs: S1Inputs,
    tool,
    *,
    classification: str,
    term_filter: TermFilter | None = None,
    max_term_share: float = DEFAULT_TERM_SHARE,
) -> LanguageStats:
    """Errors per page via the local LanguageTool. An LLM may only drop flagged technical terms.

    The filter sees only quotes that LanguageTool flagged and may only return a bounded subset of
    them (``bounded_terms``), so it can never invent findings or empty the count. The filtered
    terms are reported with the result.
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
    note = ""
    if term_filter and counts:
        terms, note = bounded_terms(counts, set(await term_filter(sorted(counts))), max_term_share)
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
        filtered_terms=tuple(sorted(terms))[:50],
        filter_note=note,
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
            f"({stats.rate:.2f} per page; {stats.errors_raw} before filtering, "
            f"{stats.filtered} removed as technical terms: {list(stats.filtered_terms)[:20]})"
        )
        if stats.filter_note:
            text += f"; {stats.filter_note}"
        scope = ("gesamt",)
        threshold = float(limit) * factor
        if not stats.complete:
            return Outcome(
                Answer.UNCLEAR,
                text + "; sample only",
                stats.evidence_ids,
                scope,
                measurement=stats.rate,
            )
        if stats.rate < threshold:
            return Outcome(
                Answer.FULFILLED,
                text,
                stats.evidence_ids,
                scope,
                measurement=stats.rate,
            )
        return violated(
            ctx,
            f"{text}; at or above {threshold:g} per page (draft threshold, OF-11/OF-14)",
            stats.evidence_ids,
            scope,
            "Complete LanguageTool count at or above the threshold",
            stats.rate,
        )

    return handler


# ----------------------------------------------------------------------------- presence, structure


def _find(pages, key: str):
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
        # Presence of the heading only; signature and validity stay with the human (4.1-M1).
        return Outcome(Answer.FULFILLED, "Declaration heading located", (found,), ("gesamt",))
    return absent(ctx, ("gesamt",), "Declaration")


# ----------------------------------------------------------------------------- registry


@dataclass(frozen=True)
class HandlerSpec:
    """A registered handler. ``rule_version`` changes whenever the handler's logic changes."""

    question_id: str
    run: Callable[[HandlerContext], Outcome]
    rule_version: str


def _spec(question_id: str, run, version: str, revision: int = 3) -> HandlerSpec:
    return HandlerSpec(question_id, run, f"s1-rule.{version}.v{revision}")


REGISTRY: dict[str, HandlerSpec] = {
    spec.question_id: spec
    for spec in (
        _spec("1.2-K1", handle_title_coverage, "title-coverage", 1),
        _spec("1.3-K2", handle_subsections, "outline"),
        _spec("1.3-E2", handle_chapter_share, "chapter-share"),
        _spec("1.3-E3", handle_main_part_share, "main-part-share", 1),
        _spec("1.3-E4", handle_section_length, "section-length", 4),
        _spec("1.4-E1", handle_intro_recent_source, "intro-recent-source", 1),
        _spec("2.3-E2", handle_interim_conclusions, "interim-conclusions", 1),
        _spec("3.1-K1", handle_source_count, "source-count", 1),
        _spec("3.1-K2", handle_scientific_share, "scientific-share", 2),
        _spec("3.1-K3", handle_sample_share, "sample-share", 1),
        _spec("3.1-V1", handle_journal_article, "journal-article", 2),
        _spec("3.1-E1", handle_recent_sources, "recent-sources", 2),
        _spec("3.1-E2", handle_source_types, "source-types", 2),
        _spec("3.3-E2", handle_single_work_share, "single-work-share", 1),
        _spec("4.1-K1", handle_cover, "cover-fields", 4),
        _spec("4.1-K2", handle_declaration, "declaration-heading"),
        _spec("4.1-K3", handle_page_numbering, "page-numbering", 1),
        _spec("4.1-E1", handle_typography_uniformity, "typography", 1),
        _spec("4.1-E2", handle_format_guidelines, "format-guidelines", 1),
        _spec("4.2-K1", handle_contents_and_bibliography, "headings"),
        _spec("4.2-K2", handle_toc_pages, "toc-pages", 1),
        _spec("4.2-K3", handle_figure_table_lists, "figure-table-lists"),
        _spec("4.2-E1", handle_list_entries, "list-entries", 4),
        _spec("4.2-E2", handle_abbreviations, "abbreviations", 2),
        _spec("4.2-E3", handle_appendix_references, "appendix"),
        _spec("4.2-E4", handle_bibliography_format, "bibliography-order"),
        _spec("4.3-K1", _language(1.0), "language-rate"),
        _spec("4.3-E1", _language(0.5), "language-rate-half"),
        _spec("4.3-E2", handle_perspective, "first-person", 2),
        _spec("4.4-K1", handle_textteil_defined, "text-part"),
        _spec("4.4-K2", handle_extent_minimum, "extent-min"),
        _spec("4.4-K3", handle_extent_maximum, "extent-max"),
        _spec("4.5-K1", handle_mentions_have_entries, "citation-link"),
        _spec("4.5-K2", handle_citation_consistency, "citation-style"),
        _spec("4.5-K3", handle_literal_quotes, "literal-quotes", 2),
        _spec("4.5-E1", handle_entries_are_cited, "entries-cited"),
        _spec("4.5-E2", handle_figure_sources, "figure-sources", 2),
        _spec("4.5-E3", handle_page_references, "page-references", 1),
    )
}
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
