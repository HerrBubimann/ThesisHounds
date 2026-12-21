"""Track 1 of layer 2: argumentation (Claim-Tracing, Sachliche Analyse, Roter Faden).

The model proposes; Python verifies every quote, enforces the status priority of Claim-Tracing,
caps the factual analysis at five verified weaknesses and keeps a thread break only with at least
two verified passages. A failed search never becomes a defect: it stays ``nicht_pruefbar``/open.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from app.agents.s2.common import S2_AGENT_SPECS, S2Context, json_bytes
from app.assessments.finding_interfaces import (
    ClaimTracingEntry,
    ClaimTracingStatus,
    S3RawFinding,
)
from app.schemas.domain import StrictModel
from app.services.context_management import LocalContextIndex
from app.services.document_intelligence import TextBlock

CLAIM_TRACING = "s2.claim_tracing"
SACHLICHE_ANALYSE = "s2.sachliche_analyse"
ROTER_FADEN = "s2.roter_faden"

# Concept v1.3: strict conflict priority (nicht_pruefbar only if nothing else holds).
STATUS_PRIORITY: tuple[ClaimTracingStatus, ...] = (
    "widersprochen",
    "neu_im_fazit",
    "ungedeckt",
    "ueberdehnt",
    "nur_uebernommen",
    "teilweise_gedeckt",
    "gedeckt",
    "nicht_pruefbar",
)
CLAIM_TYPES = Literal[
    "Antwort", "Ergebnis", "Bewertung", "Kausal", "Empfehlung", "Verallgemeinerung", "Beitrag"
]
MAX_CLAIMS_BY_WORK_TYPE: dict[str, int] = {"PA1": 10, "PA2": 10, "BA": 15}
MAX_CLAIMS = 15
MAX_WEAKNESSES = 5
_CLAIM_TYPE_PRIORITY: dict[str, int] = {
    "Antwort": 0,
    "Verallgemeinerung": 1,
    "Kausal": 2,
    "Ergebnis": 3,
    "Beitrag": 4,
    "Empfehlung": 5,
    "Bewertung": 6,
}
_STRENGTH_PRIORITY: dict[str, int] = {"stark": 0, "mittel": 1, "vorsichtig": 2}
_TERM = re.compile(r"[A-Za-zÄÖÜäöüß]{5,}")
_STOP = frozenset(
    {
        "werden",
        "wurde",
        "wurden",
        "dieser",
        "diese",
        "dieses",
        "einer",
        "einem",
        "einen",
        "durch",
        "sowie",
        "zwischen",
        "arbeit",
        "ergebnisse",
        "zeigen",
        "zeigt",
        "konnte",
        "können",
        "sollte",
        "daher",
        "somit",
        "insgesamt",
    }
)


# ----------------------------------------------------------------------------- schemas


class ClaimDraft(StrictModel):
    statement: str = Field(min_length=1, max_length=400)
    claim_type: CLAIM_TYPES
    expression_strength: Literal["stark", "mittel", "vorsichtig"] = "mittel"
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=600)


class ClaimExtraction(StrictModel):
    conclusion_claims: list[ClaimDraft] = Field(default_factory=list, max_length=MAX_CLAIMS)


class TraceLink(StrictModel):
    candidate_id: str = Field(min_length=1, max_length=12)
    base_type: Literal["Daten", "Literatur", "Praxis", "Herleitung"]
    level: int = Field(default=1, ge=1, le=3)
    relation: Literal["stuetzt", "teilweise", "widerspricht", "schraenkt_ein"]


class ClaimTrace(StrictModel):
    claim_id: str = Field(min_length=1, max_length=12)
    statuses: list[ClaimTracingStatus] = Field(default_factory=list, max_length=8)
    links: list[TraceLink] = Field(default_factory=list, max_length=6)
    note: str = Field(default="", max_length=400)


class QuestionCoverage(StrictModel):
    question_index: int = Field(ge=0, le=29)
    answered_by: list[str] = Field(default_factory=list, max_length=MAX_CLAIMS)


class ClaimTraceBatch(StrictModel):
    traces: list[ClaimTrace] = Field(default_factory=list, max_length=MAX_CLAIMS)
    research_question_coverage: list[QuestionCoverage] = Field(default_factory=list, max_length=30)


class Weakness(StrictModel):
    category: Literal["STILLE_ANNAHME", "GEDANKENSPRUNG", "ARGUMENTATIVE_LUECKE"]
    criterion_id: Literal["1.1", "1.2", "2.3"] = "2.3"
    priority: int = Field(ge=1, le=5)
    description: str = Field(min_length=1, max_length=500)
    rationale: str = Field(min_length=1, max_length=600)
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=600)


class WeaknessList(StrictModel):
    weaknesses: list[Weakness] = Field(default_factory=list, max_length=8)


class ThreadPassage(StrictModel):
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=400)


class ChapterRole(StrictModel):
    chapter: str = Field(min_length=1, max_length=120)
    role: Literal["traegt", "nebenpfad", "bruch"]
    note: str = Field(default="", max_length=400)
    passages: list[ThreadPassage] = Field(default_factory=list, max_length=3)


class Announcement(StrictModel):
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=400)
    redeemed: Literal["ja", "nein", "unklar"] = "unklar"
    note: str = Field(default="", max_length=300)


class TermDrift(StrictModel):
    term: str = Field(min_length=1, max_length=80)
    passages: list[ThreadPassage] = Field(default_factory=list, max_length=4)
    note: str = Field(default="", max_length=400)


class ThreadMap(StrictModel):
    thread_map: list[ChapterRole] = Field(default_factory=list, max_length=20)
    announcements: list[Announcement] = Field(default_factory=list, max_length=8)
    term_drift: list[TermDrift] = Field(default_factory=list, max_length=5)


SYSTEM_CLAIMS = (
    "You extract atomic claims from the conclusion and recommendations of an academic thesis. "
    "Return at most ten claims. For each give the claim type (Antwort, Ergebnis, Bewertung, "
    "Kausal, Empfehlung, Verallgemeinerung, Beitrag), the expression strength (stark, mittel, "
    "vorsichtig) and the verbatim quote with its page."
)


def _system_claims_prompt(claim_cap: int) -> str:
    return (
        "You extract atomic claims from the conclusion and recommendations of an academic thesis. "
        f"Return at most {claim_cap} claims. For each give the claim type (Antwort, Ergebnis, "
        "Bewertung, Kausal, Empfehlung, Verallgemeinerung, Beitrag), the expression strength "
        "(stark, mittel, vorsichtig) and the verbatim quote with its page."
    )


SYSTEM_TRACE = (
    "You trace conclusion claims backwards through at most three levels to their basis "
    "(Daten, Literatur, Praxis, Herleitung). Use only the numbered candidate passages; link a "
    "candidate by its id and say whether it supports, partly supports, contradicts or limits "
    "the claim. Candidates marked as limitation come from the limitations chapter. Give every "
    "status that applies: widersprochen, neu_im_fazit, ungedeckt, ueberdehnt, nur_uebernommen, "
    "teilweise_gedeckt, gedeckt or nicht_pruefbar. Also say which research questions (by index) "
    "are answered by which claims."
)
SYSTEM_ANALYSIS = (
    "You are a factual reviewer of an academic thesis. Using the research core, the claim map "
    "and the supplied passages, name silent assumptions, leaps of thought and argumentative "
    "gaps across criteria 1.1, 1.2 and 2.3. Do not repeat defects already listed in claim_map. "
    "Return at most five, ordered by structural impact on the research question (1 = central "
    "thesis logic, 5 = local detail — this is ordering only, never scientific relevance or a "
    "grade), each with a verbatim quote. Formulate open questions, not verdicts."
)
SYSTEM_THREAD = (
    "You check the thread of an academic thesis forward from the research question through "
    "every chapter to the conclusion. Classify each chapter using this strict rubric: "
    "'traegt' = advances or directly answers the research question; "
    "'nebenpfad' = topical digression without explicit link to the research question (needs >=1 "
    "quote); 'bruch' = logical contradiction, lost research question or unredeemed shift (needs "
    ">=2 verified quotes). List chapter announcements (e.g. 'in Kapitel 4 wird gezeigt') and "
    "whether the supplied text redeems them (ja, nein, unklar), and semantic term drift across "
    "chapters (compare chapter transitions, leave the S1 2.1-K3 sample check independent)."
)


# ----------------------------------------------------------------------------- helpers


def _terms(text: str) -> set[str]:
    return {t.casefold() for t in _TERM.findall(text) if t.casefold() not in _STOP}


def _best_window(text: str, terms: set[str], width: int) -> str:
    """Verbatim window of ``text`` with the most query terms (sentence-aligned if possible)."""
    if len(text) <= width:
        return text
    sentences = [m for m in re.finditer(r"[^.!?\n]+[.!?]?", text)]
    best, score = text[:width], -1
    for m in sentences:
        start = m.start()
        window = text[start : start + width]
        hits = len(terms & _terms(window))
        if hits > score:
            best, score = window, hits
    return best.strip() or text[:width]


def _deduplicate_claims(
    verified_drafts: list[tuple[ClaimDraft, int]],
) -> list[tuple[ClaimDraft, int]]:
    """Remove exact/near-duplicate atomic conclusion claims deterministically (A3-10)."""
    deduped: list[tuple[ClaimDraft, int]] = []
    seen = set()
    for draft, page in verified_drafts:
        key = (
            page,
            " ".join(draft.statement.casefold().split()),
            " ".join(draft.quote.casefold().split()),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append((draft, page))
    return deduped


def _candidates(
    ctx: S2Context,
    claim: str,
    *,
    exclude_pages_chapters,
    width: int,
    index: LocalContextIndex | None = None,
) -> list[dict]:
    """Offline whole-thesis candidate retrieval: LocalContextIndex + keyword + limitations."""
    terms = _terms(claim)
    limitation_ids = {b.id for b in ctx.section_blocks("grenzen")}
    exclude_pages = {p for p, _ in exclude_pages_chapters}
    scored: list[tuple[int, int, TextBlock]] = []
    limits: list[tuple[int, int, TextBlock]] = []
    fts_boost: dict[int, int] = {}
    if index is not None and terms:
        query = " ".join(sorted(terms)[:10])
        hits = index.search_fulltext(
            query,
            analysis_id=index.analysis_id,
            document_id=index.document_id,
            limit=6,
        )
        for rank, row in enumerate(hits):
            chunk = row[0]
            if chunk.page not in exclude_pages:
                fts_boost[chunk.page] = max(fts_boost.get(chunk.page, 0), 6 - rank)
    # A restated research question is the claim's premise, not evidence for it (circular).
    question_spans: dict[int, list[str]] = {}
    for span in ctx.research_questions():
        question_spans.setdefault(span.page, []).append(" ".join(span.quote.split()))
    for block in ctx.structure.blocks:
        if block.kind == "BIBLIOGRAPHY" or (block.page, block.chapter) in exclude_pages_chapters:
            continue
        scored_text = " ".join(block.text.split())
        for quote in question_spans.get(block.page, []):
            scored_text = scored_text.replace(quote, " ")
        hits = len(terms & _terms(scored_text))
        if not hits and terms & _terms(block.text):
            continue  # all overlap sits inside the research question itself
        boost = fts_boost.get(block.page, 0)
        if not hits and not boost:
            continue
        item = (hits * 2 + boost, -block.page, block)
        (limits if block.id in limitation_ids else scored).append(item)
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    limits.sort(key=lambda x: (x[0], x[1]), reverse=True)
    picked: list[tuple[TextBlock, bool]] = []
    seen_block_ids: set[str] = set()
    for _, _, b in scored[:3]:
        if b.id not in seen_block_ids:
            seen_block_ids.add(b.id)
            picked.append((b, False))
    for _, _, b in limits[:1]:
        if b.id not in seen_block_ids:
            seen_block_ids.add(b.id)
            picked.append((b, True))
    if not limits and limitation_ids:
        # Always include a limitations-chapter passage for counter-checking when one exists.
        for b in ctx.section_blocks("grenzen")[:1]:
            if (b.page, b.chapter) not in exclude_pages_chapters and b.id not in seen_block_ids:
                seen_block_ids.add(b.id)
                picked.append((b, True))
    return [
        {
            "page": b.page,
            "text": _best_window(b.text, terms, width),
            "chapter": b.chapter or "",
            "limitation": is_limit,
        }
        for b, is_limit in picked
    ]


def resolve_status(statuses, links, candidates) -> ClaimTracingStatus:
    """Apply evidence guards, then the strict conflict priority of concept v1.3."""
    levels = {link.level for link in links}
    if levels and levels != set(range(1, max(levels) + 1)):
        return "nicht_pruefbar"
    relations = {link.relation for link in links}
    if "widerspricht" in relations:
        return "widersprochen"
    supporting = [link for link in links if link.relation != "widerspricht"]
    allowed: set[str] = set()
    for status in statuses:
        if status == "gedeckt" and all(
            isinstance(candidates.get(link.candidate_id), dict)
            and candidates[link.candidate_id].get("limitation")
            for link in supporting
        ):
            continue
        if status == "gedeckt" and (
            "stuetzt" not in relations or "schraenkt_ein" in relations or "teilweise" in relations
        ):
            continue
        if status in {"teilweise_gedeckt", "nur_uebernommen"} and not relations.intersection(
            {"stuetzt", "teilweise"}
        ):
            continue
        if status == "widersprochen" and "widerspricht" not in relations:
            continue  # a contradiction needs a located counter passage
        if status in {"gedeckt", "teilweise_gedeckt", "ueberdehnt"} and not supporting:
            continue  # coverage needs a linked passage; a failed search stays open
        if status == "nur_uebernommen" and not (
            supporting and all(link.base_type == "Literatur" for link in supporting)
        ):
            continue
        if status in {"neu_im_fazit", "ungedeckt"} and not candidates:
            continue  # nothing was searched: no absence statement
        allowed.add(status)
    return next((s for s in STATUS_PRIORITY if s in allowed), "nicht_pruefbar")


def _status_reason(
    status: ClaimTracingStatus,
    *,
    document_complete: bool,
    conclusion_complete: bool,
    trace_returned: bool,
    links,
) -> str:
    """V10: why a claim stays ``nicht_pruefbar`` (extraction loss vs. unsettled search)."""
    if status != "nicht_pruefbar":
        return ""
    if not document_complete:
        return "EXTRACTION_INCOMPLETE"
    if not conclusion_complete:
        return "CONCLUSION_TRUNCATED"
    if not trace_returned:
        return "NO_TRACE_RETURNED"
    levels = {link.level for link in links}
    if levels and levels != set(range(1, max(levels) + 1)):
        return "TRACE_LEVEL_GAP"
    return "SEARCH_UNCONFIRMED"


# ----------------------------------------------------------------------------- Claim-Tracing


async def claim_tracing(ctx: S2Context) -> tuple[list[S3RawFinding], list[ClaimTracingEntry], dict]:
    """Returns findings, the claim map for Gate 3 (CT-03) and the run report fields."""
    findings: list[S3RawFinding] = []
    entries: list[ClaimTracingEntry] = []
    claim_cap = MAX_CLAIMS_BY_WORK_TYPE.get(ctx.work_type, 10)
    claims_prompt = _system_claims_prompt(claim_cap)
    budget = ctx.text_budget(claims_prompt, {"pages": {}}, ClaimExtraction, 1024)
    conclusion = ctx.excerpt(("fazit",), budget)
    if not conclusion.located:
        return (
            findings,
            entries,
            {"status": "NOT_RUN", "reason": "CONCLUSION_NOT_LOCATED", "coverage": {}},
        )
    extracted = await ctx.ask(
        CLAIM_TRACING,
        claims_prompt,
        {"pages": conclusion.pages},
        ClaimExtraction,
        max_tokens=1024,
    )
    verified_drafts: list[tuple[ClaimDraft, int]] = []
    fazit_keys = {(b.page, b.chapter) for b in ctx.section_blocks("fazit")}
    fazit_pages = {page for page, _ in fazit_keys}
    for draft in extracted.conclusion_claims:
        check = ctx.verify(CLAIM_TRACING, draft.page, draft.quote)
        if check is None:
            continue
        if (
            check.pdf_page is None
            or check.pdf_page not in fazit_pages
            or not any(
                b.page == check.pdf_page and b.start <= check.start and check.end <= b.end
                for b in ctx.section_blocks("fazit")
            )
        ):
            # Verified, but outside the conclusion: not a conclusion claim.
            ctx.discarded[CLAIM_TRACING] = ctx.discarded.get(CLAIM_TRACING, 0) + 1
            continue
        verified_drafts.append((draft, check.pdf_page))
    # Deterministic prioritization and deduplication capped by work_type (CT-01, A3-08, A3-10).
    prioritized = sorted(
        _deduplicate_claims(verified_drafts),
        key=lambda item: (
            _CLAIM_TYPE_PRIORITY.get(item[0].claim_type, 9),
            _STRENGTH_PRIORITY.get(item[0].expression_strength, 9),
            item[1],
        ),
    )[:claim_cap]
    claims = [(f"c{i + 1}", draft, p) for i, (draft, p) in enumerate(prioritized)]

    traces: dict[str, ClaimTrace] = {}
    candidate_map: dict[str, dict[str, dict]] = {}
    coverage_rows: list[QuestionCoverage] = []
    questions = ctx.research_questions()
    question_view = [
        {"index": i, "page": q.page, "quote": q.quote} for i, q in enumerate(questions)
    ]
    batch: list[dict] = []

    def payload(rows):
        return {"claims": rows, "research_questions": question_view}

    checked_batches: list[set[int]] = []
    skipped_batches: list[str] = []

    async def flush(rows):
        if not rows:
            return
        if (
            ctx.calls.get(CLAIM_TRACING, 0) >= S2_AGENT_SPECS[CLAIM_TRACING].max_calls_hint
            or json_bytes(rows) > trace_limit
        ):
            skipped_batches.extend(row["claim_id"] for row in rows)
            return
        result = await ctx.ask(CLAIM_TRACING, SYSTEM_TRACE, payload(rows), ClaimTraceBatch)
        batch_ids = {row["claim_id"] for row in rows}
        for trace in result.traces:
            if trace.claim_id not in batch_ids or trace.claim_id in traces:
                raise ValueError("INVALID_CLAIM_ID")
            traces[trace.claim_id] = trace
        checked = set()
        for row in result.research_question_coverage:
            if (
                row.question_index >= len(questions)
                or row.question_index in checked
                or not set(row.answered_by) <= batch_ids
            ):
                raise ValueError("INVALID_QUESTION_COVERAGE")
            checked.add(row.question_index)
            coverage_rows.append(row)
        checked_batches.append(checked)

    width = 300
    trace_limit = ctx.text_budget(SYSTEM_TRACE, payload([]), ClaimTraceBatch, ctx.max_output_tokens)
    index = LocalContextIndex(ctx.document) if ctx.document.pages else None
    try:
        for claim_id, draft, _page in claims:
            found = _candidates(
                ctx,
                f"{draft.statement} {draft.quote}",
                exclude_pages_chapters=fazit_keys,
                width=width,
                index=index,
            )
            ids = {f"{claim_id}e{i + 1}": c for i, c in enumerate(found)}
            candidate_map[claim_id] = ids
            row = {
                "claim_id": claim_id,
                "statement": draft.statement,
                "claim_type": draft.claim_type,
                "candidates": [
                    {
                        "id": cid,
                        "page": c["page"],
                        "text": c["text"],
                        "limitation": c["limitation"],
                    }
                    for cid, c in ids.items()
                ],
            }
            if batch and json_bytes([*batch, row]) > trace_limit:
                await flush(batch)
                batch = []
            batch.append(row)
        await flush(batch)
    finally:
        if index is not None:
            index.close()

    for claim_id, draft, page in claims:
        trace = traces.get(claim_id)
        candidates = candidate_map[claim_id]
        links = [link for link in (trace.links if trace else []) if link.candidate_id in candidates]
        if trace and (
            len(links) != len(trace.links)
            or len({item.candidate_id for item in links}) != len(links)
        ):
            raise ValueError("INVALID_TRACE_LINK")
        status = resolve_status(trace.statuses if trace else [], links, candidates)
        if not ctx.document.complete or not conclusion.complete:
            status = "nicht_pruefbar"
        status_reason = _status_reason(
            status,
            document_complete=ctx.document.complete,
            conclusion_complete=conclusion.complete,
            trace_returned=trace is not None,
            links=links,
        )
        chain = [
            {
                "page": candidates[link.candidate_id]["page"],
                "quote": candidates[link.candidate_id]["text"],
                "base_type": link.base_type,
                "level": link.level,
                "relation": link.relation,
                "limitation": candidates[link.candidate_id]["limitation"],
            }
            for link in sorted(links, key=lambda item: item.level)
        ]
        finding_id = None
        if status not in {"gedeckt", "nicht_pruefbar"}:
            supports = [
                {"page": c["page"], "quote": c["quote"]}
                for c in chain
                if c["relation"] in {"stuetzt", "teilweise", "schraenkt_ein"}
            ]
            counters = [
                {"page": c["page"], "quote": c["quote"]}
                for c in chain
                if c["relation"] == "widerspricht"
            ]
            extra_criteria: list[str] = []
            if (
                any(c["base_type"] == "Daten" for c in chain)
                and status in {"ueberdehnt", "widersprochen", "teilweise_gedeckt"}
                and "2.2" in ctx.catalog_criteria
            ):
                extra_criteria.append("2.2")
            if (
                any(c["limitation"] for c in chain) or status == "ueberdehnt"
            ) and "2.6" in ctx.catalog_criteria:
                extra_criteria.append("2.6")
            finding = ctx.finding(
                CLAIM_TRACING,
                "2.3",
                "CRITICISM" if status == "widersprochen" else "QUESTION",
                f"Fazit-Aussage ({draft.claim_type}, {draft.expression_strength}): "
                f"„{draft.statement}“ – Claim-Tracing-Status: {status}.",
                (
                    trace.note
                    if trace and trace.note
                    else "Rückverfolgung über die geprüften "
                    "Kandidatenpassagen; Stützung und Reichweite prüft die Gutachter:in."
                )
                + (
                    " Die Suche umfasste nur die gerankten Kandidatenpassagen."
                    if status in {"neu_im_fazit", "ungedeckt"}
                    else ""
                ),
                page,
                draft.quote,
                supporting=supports,
                counters=counters,
                claim_tracing_status=status,
                extra={
                    "claim_id": claim_id,
                    "counter_passages": counters,
                    "search": "HYBRID_FTS5_KEYWORD_AND_LIMITATIONS",
                },
                extra_criteria=extra_criteria,
            )
            findings.append(finding)
            finding_id = finding.finding_id
        # Write verified INFERRED edges back to Shared Evidence Model (A3-07).
        for step in chain if status != "nicht_pruefbar" else []:
            rel_type: Literal["SUPPORTS", "CONTRADICTS", "LIMITS"] = (
                "CONTRADICTS"
                if step["relation"] == "widerspricht"
                else "LIMITS"
                if step["relation"] == "schraenkt_ein" or step["limitation"]
                else "SUPPORTS"
            )
            ctx.add_edge(
                CLAIM_TRACING,
                rel_type,
                step["page"],
                step["quote"],
                page,
                draft.quote,
                claim_id=claim_id,
                finding_id=finding_id or "",
                label=f"{claim_id}:{status}:{step['base_type']}",
            )
        entries.append(
            ClaimTracingEntry(
                claim_id=claim_id,
                statement=draft.statement,
                claim_type=draft.claim_type,
                expression_strength=draft.expression_strength,
                status=status,
                page=page,
                quote=draft.quote,
                evidence_chain=chain[:6],
                limitations_checked=bool(trace)
                and any(c["limitation"] for c in candidates.values()),
                finding_id=finding_id,
                status_reason=status_reason,
            )
        )

    answered = {row.question_index for row in coverage_rows if row.answered_by}
    open_questions = []
    checked = (
        set.intersection(*checked_batches)
        if checked_batches
        and ctx.document.complete
        and conclusion.complete
        and len(traces) == len(claims)
        else set()
    )
    if (
        len(verified_drafts) != len(extracted.conclusion_claims)
        or len(verified_drafts) >= claim_cap
    ):
        checked.clear()
    if checked:
        for question_index, question in enumerate(questions):
            if question_index in answered or question_index not in checked:
                continue
            check = ctx.verify(CLAIM_TRACING, question.page, question.quote)
            if check is None:
                continue
            open_questions.append(question_index)
            findings.append(
                ctx.finding(
                    CLAIM_TRACING,
                    "2.3",
                    "QUESTION",
                    "Forschungsfrage wird von keiner der extrahierten Fazit-Aussagen erkennbar "
                    "aufgegriffen.",
                    "Abgleich der Forschungsfragen mit den Fazit-Aussagen (Claim-Tracing). Eine "
                    "Beantwortung an anderer Stelle ist nicht ausgeschlossen.",
                    question.page,
                    question.quote,
                    extra={"research_question_index": question_index},
                )
            )
    artifact = {
        "claims": [e.model_dump(mode="json") for e in entries],
        "research_question_coverage": {
            "questions": len(questions),
            "answered_indices": sorted(answered),
            "open_indices": open_questions,
            "checked": bool(questions) and len(checked) == len(questions),
            "unchecked_indices": sorted(set(range(len(questions))) - checked),
        },
        "status_priority": list(STATUS_PRIORITY),
    }
    return (
        findings,
        entries,
        {
            "status": "COMPLETED"
            if len(traces) == len(claims) and not skipped_batches
            else "PARTIAL",
            "reason": "TRACE_INCOMPLETE" if len(traces) < len(claims) else "",
            "coverage": {
                **conclusion.coverage(),
                "incomplete_trace": len(traces) < len(claims),
                "omitted_claim_ids": skipped_batches,
            },
            "artifact": artifact,
        },
    )


# ----------------------------------------------------------------------------- Sachliche Analyse


async def sachliche_analyse(
    ctx: S2Context, entries: list[ClaimTracingEntry]
) -> tuple[list[S3RawFinding], dict]:
    claim_card = [
        {"claim": e.statement, "status": e.status, "page": e.page, "quote": e.quote[:200]}
        for e in entries[:MAX_CLAIMS]
    ]
    reported_claim_anchors = [
        (e.page, " ".join(e.quote.casefold().split())) for e in entries if e.finding_id is not None
    ]
    skeleton: dict = {
        "research_core": ctx.research_core_view(),
        "claim_map": claim_card,
        "pages": {},
    }
    budget = ctx.text_budget(SYSTEM_ANALYSIS, skeleton, WeaknessList, ctx.max_output_tokens)
    names: tuple[str, ...] = ("methodik", "ergebnisse", "grenzen")
    if skeleton["research_core"]["source"].startswith("FALLBACK"):
        names = ("einleitung", *names)
    excerpt = ctx.excerpt(names, budget)
    if not excerpt.located:
        return [], {"status": "NOT_RUN", "reason": "ANALYSIS_SECTIONS_NOT_LOCATED"}
    result = await ctx.ask(
        SACHLICHE_ANALYSE, SYSTEM_ANALYSIS, {**skeleton, "pages": excerpt.pages}, WeaknessList
    )
    findings: list[S3RawFinding] = []
    skipped_duplicates = 0
    for weakness in sorted(result.weaknesses, key=lambda w: w.priority):
        if len(findings) >= MAX_WEAKNESSES:
            break
        if any(
            f.page == weakness.page
            and f.quote == weakness.quote
            and f.description.endswith(weakness.description)
            for f in findings
        ):
            skipped_duplicates += 1
            continue
        if ctx.verify(SACHLICHE_ANALYSE, weakness.page, weakness.quote) is None:
            continue
        norm_w = " ".join(weakness.quote.casefold().split())
        if any(
            cp == weakness.page and (norm_w in cq or cq in norm_w)
            for cp, cq in reported_claim_anchors
        ):
            skipped_duplicates += 1
            continue
        cid = (
            weakness.criterion_id
            if weakness.criterion_id in S2_AGENT_SPECS[SACHLICHE_ANALYSE].criterion_ids
            else "2.3"
        )
        findings.append(
            ctx.finding(
                SACHLICHE_ANALYSE,
                cid,
                "CRITICISM",
                f"{weakness.category.replace('_', ' ').title()}: {weakness.description}",
                weakness.rationale,
                weakness.page,
                weakness.quote,
                extra={"priority": weakness.priority, "category": weakness.category},
            )
        )
    return findings, {
        "status": "COMPLETED",
        "coverage": excerpt.coverage(),
        "artifact": {
            "cap": MAX_WEAKNESSES,
            "deduplicated_against_claim_tracing": skipped_duplicates,
            "research_core_source": skeleton["research_core"]["source"],
            "weaknesses": [
                {
                    "finding_id": f.finding_id,
                    "criterion_id": f.criterion_ids[0],
                    "page": f.page,
                    "priority": f.extra_provenance["priority"],
                }
                for f in findings
            ],
        },
    }


# ----------------------------------------------------------------------------- Roter Faden


async def roter_faden(ctx: S2Context) -> tuple[list[S3RawFinding], dict]:
    skeleton: dict = {"research_core": ctx.research_core_view(), "chapters": []}
    budget = ctx.text_budget(SYSTEM_THREAD, skeleton, ThreadMap, ctx.max_output_tokens)
    intro = None
    if skeleton["research_core"]["source"].startswith("FALLBACK"):
        intro = ctx.excerpt(("einleitung",), budget // 3)
        budget -= sum(len(t.encode("utf-8")) for t in intro.pages.values())
    chapters = ctx.chapter_digest(budget)
    if len(chapters) < 2:
        return [], {"status": "NOT_RUN", "reason": "CHAPTER_STRUCTURE_NOT_LOCATED"}
    payload = {**skeleton, "chapters": chapters}
    if intro is not None and intro.located:
        payload["introduction_pages"] = intro.pages
    result = await ctx.ask(ROTER_FADEN, SYSTEM_THREAD, payload, ThreadMap)

    def _norm_chapter(label: str) -> str:
        stripped = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", label.strip())
        return " ".join(stripped.casefold().split())

    titles = {c["title"] for c in chapters}
    titles_by_norm = {_norm_chapter(c["title"]): c["title"] for c in chapters}
    findings: list[S3RawFinding] = []
    fadenkarte = []

    def verified(passages):
        out = []
        spans: list[tuple[int, int, int]] = []
        for p in passages:
            match = ctx.verify(ROTER_FADEN, p.page, p.quote)
            if not match or match.pdf_page is None or match.start is None or match.end is None:
                continue
            left, right = match.start, match.end
            if any(
                page == match.pdf_page and start < right and left < end
                for page, start, end in spans
            ):
                continue
            spans.append((match.pdf_page, match.start, match.end))
            out.append({"page": match.pdf_page, "quote": p.quote})
        return out

    for row in result.thread_map:
        canonical_chapter = (
            row.chapter if row.chapter in titles else titles_by_norm.get(_norm_chapter(row.chapter))
        )
        if canonical_chapter is None:
            continue
        passages = verified(row.passages)
        kept = row.role
        if row.role == "bruch" and len(passages) < 2:
            kept = "unbelegt_verworfen"  # a break needs at least two verified passages
        elif not passages:
            kept = "unbelegt_verworfen"
        fadenkarte.append(
            {
                "chapter": canonical_chapter,
                "role": kept,
                "verified_passages": len(passages),
                "note": row.note,
                "passages": passages,
            }
        )
        if kept == "bruch":
            ctx.add_edge(
                ROTER_FADEN,
                "CONTRADICTS",
                passages[0]["page"],
                passages[0]["quote"],
                passages[1]["page"],
                passages[1]["quote"],
                label=f"thread_break:{canonical_chapter}",
            )
            findings.append(
                ctx.finding(
                    ROTER_FADEN,
                    "2.3",
                    "CRITICISM",
                    f"Bruch im roten Faden in Kapitel „{canonical_chapter}“.",
                    row.note or "Kapitel trägt die Forschungsfrage nach den Belegstellen nicht.",
                    passages[0]["page"],
                    passages[0]["quote"],
                    supporting=passages[1:],
                    extra={"chapter": canonical_chapter, "role": "bruch"},
                )
            )
        elif kept == "nebenpfad":
            findings.append(
                ctx.finding(
                    ROTER_FADEN,
                    "1.3",
                    "QUESTION",
                    f"Kapitel „{canonical_chapter}“ wirkt als Nebenpfad zur Forschungsfrage.",
                    row.note or "Bezug zur Forschungsfrage nicht ausdrücklich hergestellt.",
                    passages[0]["page"],
                    passages[0]["quote"],
                    supporting=passages[1:],
                    extra={"chapter": canonical_chapter, "role": "nebenpfad"},
                )
            )
    announcements = []
    for item in result.announcements:
        if ctx.verify(ROTER_FADEN, item.page, item.quote) is None:
            continue
        announcements.append(item.model_dump())
        if item.redeemed == "nein":
            findings.append(
                ctx.finding(
                    ROTER_FADEN,
                    "1.3",
                    "QUESTION",
                    "Kapitelankündigung ohne im übermittelten Text erkennbare Einlösung.",
                    (item.note or "Ankündigung ohne erkennbare Einlösung.")
                    + " Geprüft wurde nur die Kapitelübersicht (Anfang und Ende je Kapitel).",
                    item.page,
                    item.quote,
                    extra={"announcement": True, "search": "CHAPTER_DIGEST_ONLY"},
                )
            )
    drifts = []
    for drift in result.term_drift:
        passages = verified(drift.passages)
        drifts.append(
            {"term": drift.term, "passages": passages, "verified_passages": len(passages)}
        )
        if len(passages) >= 2:
            ctx.add_edge(
                ROTER_FADEN,
                "CONTRADICTS",
                passages[0]["page"],
                passages[0]["quote"],
                passages[1]["page"],
                passages[1]["quote"],
                label=f"term_drift:{drift.term}",
            )
            findings.append(
                ctx.finding(
                    ROTER_FADEN,
                    "2.1",
                    "QUESTION",
                    f"Mögliche Begriffsdrift: „{drift.term}“ wird uneinheitlich verwendet.",
                    drift.note or "Unterschiedliche Verwendung an den Belegstellen.",
                    passages[0]["page"],
                    passages[0]["quote"],
                    supporting=passages[1:],
                    extra={"term": drift.term},
                )
            )
    return findings, {
        "status": "COMPLETED",
        "coverage": {
            "chapters_sent": len(chapters),
            "chapters_total": len(ctx.chapter_blocks()),
            "truncated": len(chapters) < len(ctx.chapter_blocks()),
            "mode": "CHAPTER_DIGEST",
        },
        "artifact": {
            "fadenkarte": fadenkarte,
            "announcements": announcements,
            "term_drift": drifts,
        },
    }
