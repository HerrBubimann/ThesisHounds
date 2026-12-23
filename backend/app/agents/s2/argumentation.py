"""Track 1 of layer 2: argumentation (Claim-Tracing, Sachliche Analyse, Roter Faden).

The model proposes; Python verifies every quote, enforces the status priority of Claim-Tracing,
caps the factual analysis at five verified weaknesses and keeps a thread break only with at least
two verified passages. A failed search never becomes a defect: it stays ``nicht_pruefbar``/open.
"Neu im Fazit" needs more than a failed search: a complete word comparison with the text before
the conclusion that finds none of the claim's topic words.

Claim-Tracing works in up to three rounds. After each round the model may ask for further
searches, and Python follows the references inside linked passages (table, figure, chapter,
citation) to the table caption or the bibliography entry. A located table or entry is a location,
never proof that the data or source supports the claim. Sachliche Analyse and Roter Faden merge
the notes of the shared chapter reading (``reading.py``), which covers the whole text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from pydantic import Field

from app.agents.s2.common import (
    S2_AGENT_SPECS,
    S2Context,
    TextPart,
    aggregate_claim_stability,
    payload_bytes,
)
from app.agents.s2.reading import (
    RESERVED_CALLS,
    fit,
    plan_reading,
    read_chapters,
    research_anchor,
)
from app.assessments.finding_interfaces import (
    ClaimTracingEntry,
    ClaimTracingStatus,
    S3RawFinding,
)
from app.llm.errors import LLMError
from app.research.citations import extract_citations
from app.schemas.domain import CompactSchemaModel, StrictModel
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
MAX_TRACE_ROUNDS = 3
MAX_TRACE_LEVEL = 3
MAX_CONCLUSION_PARTS = 5
PASSAGE_WIDTH = 300
_CLAIM_TYPE_PRIORITY: dict[str, int] = {
    "Antwort": 0,
    "Verallgemeinerung": 1,
    "Kausal": 2,
    "Ergebnis": 3,
    "Beitrag": 4,
    "Empfehlung": 5,
    "Bewertung": 6,
}
# Claims that carry the result of the thesis; an overstatement here is a core defect.
_CENTRAL_CLAIM_TYPES = frozenset({"Antwort", "Verallgemeinerung", "Kausal", "Empfehlung"})
_STRENGTH_PRIORITY: dict[str, int] = {"stark": 0, "mittel": 1, "vorsichtig": 2}
_ENDING = re.compile(r"(?:ungen|ung|enden|ende|sten|test|tes|ter|ten|te|en|er|es|em|e|n|s|t)$")
_OBJECT_REF = re.compile(
    r"\b(?P<kind>Tabellen?|Tab\.|Table|Abbildung(?:en)?|Abb\.|Figure)\s*(?P<number>\d+(?:[.-]\d+)*)",
    re.I,
)
_CHAPTER_REF = re.compile(
    r"\b(?:Kapitels?|Kap\.|Abschnitts?|Chapter|Section)\s*(?P<number>\d+(?:\.\d+)*)", re.I
)
_DOT_LEADER = re.compile(r"\.{3,}|(?:\.\s){3,}")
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


class TraceLink(CompactSchemaModel):
    candidate_id: str = Field(min_length=1, max_length=12)
    base_type: Literal["Daten", "Literatur", "Praxis", "Herleitung"]
    level: int = Field(default=1, ge=1, le=3)
    relation: Literal["stuetzt", "teilweise", "widerspricht", "schraenkt_ein"]


class FollowUp(CompactSchemaModel):
    """Search request of the model; Python runs it, the model never searches itself."""

    candidate_id: str = Field(default="", max_length=12)
    search_terms: str = Field(min_length=3, max_length=120)


class ClaimTrace(CompactSchemaModel):
    claim_id: str = Field(min_length=1, max_length=12)
    statuses: list[ClaimTracingStatus] = Field(default_factory=list, max_length=8)
    links: list[TraceLink] = Field(default_factory=list, max_length=6)
    follow_up: list[FollowUp] = Field(default_factory=list, max_length=2)
    note: str = Field(default="", max_length=400)


class QuestionCoverage(CompactSchemaModel):
    question_index: int = Field(ge=0, le=29)
    answered_by: list[str] = Field(default_factory=list, max_length=MAX_CLAIMS)


class ClaimTraceBatch(CompactSchemaModel):
    traces: list[ClaimTrace] = Field(default_factory=list, max_length=MAX_CLAIMS)
    research_question_coverage: list[QuestionCoverage] = Field(default_factory=list, max_length=30)


class Weakness(CompactSchemaModel):
    category: Literal["STILLE_ANNAHME", "GEDANKENSPRUNG", "ARGUMENTATIVE_LUECKE"]
    criterion_id: Literal["1.1", "1.2", "2.3"] = "2.3"
    priority: int = Field(ge=1, le=5)
    description: str = Field(min_length=1, max_length=500)
    rationale: str = Field(min_length=1, max_length=600)
    # Ids of the reading notes that carry the point, or a verbatim quote with its page.
    evidence_ids: list[str] = Field(default_factory=list, max_length=3)
    page: int | None = Field(default=None, ge=1)
    quote: str = Field(default="", max_length=600)


class WeaknessList(CompactSchemaModel):
    weaknesses: list[Weakness] = Field(default_factory=list, max_length=8)


class ThreadPassage(CompactSchemaModel):
    """A reading note by id, or a verbatim quote with its page."""

    id: str = Field(default="", max_length=12)
    page: int | None = Field(default=None, ge=1)
    quote: str = Field(default="", max_length=400)


class ChapterRole(CompactSchemaModel):
    chapter: str = Field(min_length=1, max_length=120)
    role: Literal["traegt", "nebenpfad", "bruch"]
    note: str = Field(default="", max_length=400)
    passages: list[ThreadPassage] = Field(default_factory=list, max_length=3)


class Announcement(ThreadPassage):
    redeemed: Literal["ja", "nein", "unklar"] = "unklar"
    note: str = Field(default="", max_length=300)


class TermDrift(CompactSchemaModel):
    term: str = Field(min_length=1, max_length=80)
    passages: list[ThreadPassage] = Field(default_factory=list, max_length=4)
    note: str = Field(default="", max_length=400)


class ThreadMap(CompactSchemaModel):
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
    "the claim. Candidates marked as limitation come from the limitations chapter. 'linked' "
    "shows what earlier rounds connected. If a claim or a linked passage only restates a result, "
    "use follow_up to request a search for the data, table, method or source behind it: other "
    "words than the claim, candidate_id = the passage to go back from (empty = the claim). "
    "Request nothing if the basis is reached. Give every status that applies: widersprochen, "
    "neu_im_fazit, ungedeckt, ueberdehnt, nur_uebernommen, teilweise_gedeckt, gedeckt or "
    "nicht_pruefbar. 'absent_terms' are words of the claim that occur nowhere before the "
    "conclusion; if they name its topic, the claim is neu_im_fazit. Also say which "
    "research questions (by index) are answered by which claims."
)
SYSTEM_ANALYSIS = (
    "You are a factual reviewer of an academic thesis. Every part was read in full; you get the "
    "notes. Merge open_points and compare chapters across the thesis: name silent assumptions, "
    "leaps of thought and argumentative gaps for criteria 1.1, 1.2 and 2.3. Drop points that "
    "another chapter settles and defects already listed in claim_map. Return at most five, "
    "ordered by structural impact on the research question (1 = central thesis logic, 5 = local "
    "detail; ordering only, never scientific relevance or a grade). Name the notes that show "
    "the point in evidence_ids. Formulate open questions, not verdicts."
)
SYSTEM_THREAD = (
    "You check the thread of an academic thesis forward from the research question through "
    "every chapter to the conclusion. Every part was read in full; you get the notes in reading "
    "order. Cite notes by id in passages. Classify each chapter using this strict rubric: "
    "'traegt' = advances or directly answers the research question; "
    "'nebenpfad' = topical digression without explicit link to the research question (needs >=1 "
    "passage); 'bruch' = logical contradiction, lost research question or unredeemed shift "
    "(needs >=2 passages from different places). For each announcement say whether the notes "
    "redeem it (ja, nein, unklar). Report semantic term drift if terms are used with different "
    "meanings (leave the S1 2.1-K3 sample check independent)."
)


# ----------------------------------------------------------------------------- helpers


def _stem(word: str) -> str:
    """Light German suffix cut so that "reduziert" also finds "reduzierte"."""
    stem = _ENDING.sub("", word)
    return stem if len(stem) >= 4 else word


def word_stems(text: str) -> set[str]:
    return {_stem(t.casefold()) for t in _TERM.findall(text) if t.casefold() not in _STOP}


def _topic_words(quote: str) -> list[str]:
    """Nouns of a German sentence: capitalized words that do not start a sentence."""
    words = []
    for match in _TERM.finditer(quote):
        before = quote[: match.start()].rstrip(' \t\n„“"»«(')
        starts_sentence = not before or before[-1] in ".!?:"
        word = match.group()
        if word[0].isupper() and not starts_sentence and word.casefold() not in _STOP:
            words.append(word)
    return list(dict.fromkeys(words))


def absent_topic_words(ctx: S2Context, quote: str, conclusion_blocks) -> tuple[list[str], bool]:
    """Topic words of a claim that occur nowhere before the conclusion, and whether all do.

    This is a complete word comparison with the extracted text, not a search with ranked hits.
    Compounds count as present if either word contains the other. Synonyms are not recognized.
    """
    words = _topic_words(quote)
    if not words or not ctx.document.complete:
        return [], False
    own = {b.id for b in conclusion_blocks}
    body = " ".join(
        b.text
        for b in ctx.structure.blocks
        if b.id not in own
        and b.kind != "BIBLIOGRAPHY"
        and not (b.chapter and "verzeichnis" in b.chapter.casefold())
    )
    body = re.sub(r"-\s*\n\s*", "", body).casefold()
    known = {_stem(t) for t in re.findall(r"[a-zäöüß]{6,}", body)}
    absent = []
    for word in words:
        stem = _stem(word.casefold())
        if stem not in body and not any(len(k) >= 6 and k in stem for k in known):
            absent.append(word)
    return absent[:8], len(absent) == len(words)


def _best_window(text: str, terms: set[str], width: int) -> str:
    """Verbatim window of ``text`` with the most query terms (sentence-aligned if possible)."""
    if len(text) <= width:
        return text
    sentences = [m for m in re.finditer(r"[^.!?\n]+[.!?]?", text)]
    best, score = text[:width], -1
    for m in sentences:
        start = m.start()
        window = text[start : start + width]
        hits = len(terms & word_stems(window))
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
    limitations: bool = True,
    top: int = 3,
) -> list[dict]:
    """Offline whole-thesis candidate retrieval: LocalContextIndex + keyword + limitations.

    ``limitations`` adds one passage of the limitations chapter for the counter check; follow-up
    searches turn it off and rank that chapter like any other.
    """
    terms = word_stems(claim)
    limitation_ids = {b.id for b in ctx.section_blocks("grenzen")}
    exclude_pages = {p for p, _ in exclude_pages_chapters}
    scored: list[tuple[int, int, TextBlock]] = []
    limits: list[tuple[int, int, TextBlock]] = []
    fts_boost: dict[int, int] = {}
    words = {w.casefold() for w in _TERM.findall(claim)} - _STOP
    if index is not None and words:
        query = " ".join(sorted(words, key=lambda w: (-len(w), w))[:12])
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
        if block.chapter and len(block.text.strip()) <= len(block.chapter) + 10:
            continue  # a bare heading is no passage
        scored_text = " ".join(block.text.split())
        for quote in question_spans.get(block.page, []):
            scored_text = scored_text.replace(quote, " ")
        hits = len(terms & word_stems(scored_text))
        if not hits and terms & word_stems(block.text):
            continue  # all overlap sits inside the research question itself
        boost = fts_boost.get(block.page, 0)
        if not hits and not boost:
            continue
        item = (hits * 2 + boost, -block.page, block)
        is_limitation = limitations and block.id in limitation_ids
        (limits if is_limitation else scored).append(item)
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    limits.sort(key=lambda x: (x[0], x[1]), reverse=True)
    picked: list[tuple[TextBlock, bool]] = []
    seen_block_ids: set[str] = set()
    for _, _, b in scored[:top]:
        if b.id not in seen_block_ids:
            seen_block_ids.add(b.id)
            picked.append((b, b.id in limitation_ids))
    for _, _, b in limits[:1]:
        if b.id not in seen_block_ids:
            seen_block_ids.add(b.id)
            picked.append((b, True))
    if limitations and not limits and limitation_ids:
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


def _nearest(matches: list[dict], page: int) -> dict | None:
    return min(matches, key=lambda m: (abs(m["page"] - page), m["page"]), default=None)


def _object_target(ctx: S2Context, kind: str, number: str, page: int) -> dict | None:
    """Caption (plus following text) of a referenced table or figure, not its list entry."""
    table = kind.casefold().startswith("tab")
    names = r"(?:Tabelle|Tab\.|Table)" if table else r"(?:Abbildung|Abb\.|Figure)"
    pattern = re.compile(rf"(?im)^[ \t]*{names}\s*{re.escape(number)}(?![.\-]?\d)[^\n]*")
    found = []
    for number_of_page, text in ctx.document.pages.items():
        for match in pattern.finditer(text):
            if _DOT_LEADER.search(match.group()):
                continue
            start = match.start() + len(match.group()) - len(match.group().lstrip())
            found.append(
                {
                    "page": number_of_page,
                    "text": text[start : start + PASSAGE_WIDTH].strip(),
                    "chapter": "",
                    "limitation": False,
                    "kind": "TABLE" if table else "FIGURE",
                }
            )
    return _nearest(found, page)


def _reference_targets(ctx: S2Context, candidate: dict, terms: set[str], exclude) -> list[dict]:
    """Follow table, figure and chapter references of a passage (deterministic, one step)."""
    targets = []
    for match in _OBJECT_REF.finditer(candidate["text"]):
        target = _object_target(ctx, match["kind"], match["number"], candidate["page"])
        if target is not None:
            targets.append(target)
    for match in _CHAPTER_REF.finditer(candidate["text"]):
        heading = re.compile(rf"\s*{re.escape(match['number'])}\.?\s+\S")
        titles = [b.chapter for b in ctx.structure.blocks if b.chapter and heading.match(b.text)]
        blocks = [
            b
            for b in ctx.reading_blocks()
            if b.chapter in titles and (b.page, b.chapter) not in exclude
        ]
        if blocks:
            best = max(blocks, key=lambda b: (len(terms & word_stems(b.text)), -b.page))
            targets.append(
                {
                    "page": best.page,
                    "text": _best_window(best.text, terms, PASSAGE_WIDTH),
                    "chapter": best.chapter or "",
                    "limitation": False,
                    "kind": "CHAPTER",
                }
            )
    return targets


def cited_entries(text: str, entries) -> list:
    """Bibliography entries named in ``text`` by number or by surname and year."""
    cited = []
    for entry in entries:
        if entry.id.isdigit():
            hit = re.search(rf"\[(?:\d+\s*[,;]\s*)*{entry.id}\s*(?:[,;][^\]]*)?\]", text)
        else:
            head = re.match(r"\s*(?:\[[^\]]+\]\s*)?([\wÀ-ž'-]{2,40})", entry.raw)
            year = re.search(r"\b(?:1[89]|20)\d{2}", entry.raw)
            hit = (
                re.search(rf"\b{re.escape(head[1])}\b[^.;\n]{{0,60}}\b{year.group()}", text, re.I)
                if head and year
                else None
            )
        if hit:
            cited.append(entry)
    return cited


def _origins(ctx: S2Context, step: dict, entries) -> list[dict]:
    """Where a linked passage ends: table, figure, data statement or bibliography entry.

    Only locations. Whether the data or the source really support the claim stays open.
    """
    found = []
    if step["kind"] in {"TABLE", "FIGURE"}:
        found.append({"kind": step["kind"], "page": step["page"], "quote": step["quote"]})
    elif step["base_type"] == "Daten" and re.search(r"\d", step["quote"]):
        found.append({"kind": "DATA_PASSAGE", "page": step["page"], "quote": step["quote"]})
    for entry in cited_entries(step["quote"], entries):
        quote = ctx.document.pages[entry.page][entry.start : entry.end].strip()[:400]
        if quote:
            found.append({"kind": "BIBLIOGRAPHY_ENTRY", "page": entry.page, "quote": quote})
    return found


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
    trace_returned: bool,
    links,
    searched: bool = True,
) -> str:
    """V10: why a claim stays ``nicht_pruefbar`` (extraction loss vs. unsettled search)."""
    if status != "nicht_pruefbar":
        return ""
    if not document_complete:
        return "EXTRACTION_INCOMPLETE"
    if not trace_returned:
        return "NO_TRACE_RETURNED"
    if not searched:
        return "SEARCH_WITHOUT_HIT"
    levels = {link.level for link in links}
    if levels and levels != set(range(1, max(levels) + 1)):
        return "TRACE_LEVEL_GAP"
    return "SEARCH_UNCONFIRMED"


# ----------------------------------------------------------------------------- Claim-Tracing


@dataclass
class _ClaimState:
    """Everything known about one claim while its trace grows round by round."""

    claim_id: str
    draft: ClaimDraft
    page: int
    candidates: dict[str, dict] = field(default_factory=dict)
    links: dict[str, TraceLink] = field(default_factory=dict)
    statuses: list[ClaimTracingStatus] = field(default_factory=list)
    note: str = ""
    rounds: int = 0
    searches: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)
    follow_up_open: bool = False
    absent: list[str] = field(default_factory=list)
    topic_absent: bool = False

    def add(self, found: dict, level: int | None) -> None:
        """Register a passage once. ``level`` is fixed by Python for followed steps.

        A known passage that was not linked is offered again when a reference leads to it.
        """
        for key, known in self.candidates.items():
            if known["page"] == found["page"] and (
                found["text"] in known["text"] or known["text"] in found["text"]
            ):
                if found.get("kind"):
                    known["kind"] = found["kind"]
                if level is not None and key not in self.links and key not in self.pending:
                    known["level"] = level
                    self.pending.append(key)
                return
        key = f"{self.claim_id}e{len(self.candidates) + 1}"
        self.candidates[key] = {"kind": "PASSAGE", **found, "level": level}
        self.pending.append(key)

    def row(self) -> dict:
        row: dict = {
            "claim_id": self.claim_id,
            "statement": self.draft.statement,
            "claim_type": self.draft.claim_type,
        }
        if self.absent:
            row["absent_terms"] = self.absent
        if self.links:
            row["linked"] = [
                {
                    "id": key,
                    "level": link.level,
                    "relation": link.relation,
                    "text": self.candidates[key]["text"][:120],
                }
                for key, link in self.links.items()
            ]
        row["candidates"] = [
            {
                "id": key,
                "page": self.candidates[key]["page"],
                "text": self.candidates[key]["text"],
                "limitation": self.candidates[key]["limitation"],
            }
            for key in self.pending
        ]
        return row

    def recheck_row(self, run: int, byte_budget: int) -> dict:
        """The same passages once more in another order, without the earlier judgement.

        The local models run with temperature 0 and a fixed seed: only another order can show
        whether a status depends on chance.
        """
        row: dict = {
            "claim_id": self.claim_id,
            "statement": self.draft.statement,
            "claim_type": self.draft.claim_type,
            "candidates": [],
        }
        if self.absent:
            row["absent_terms"] = self.absent
        ranked = sorted(
            self.candidates,
            key=lambda k: (k not in self.links, not self.candidates[k]["limitation"]),
        )
        rows = [
            {"id": k, **{f: self.candidates[k][f] for f in ("page", "text", "limitation")}}
            for k in ranked
        ]
        rows = fit(rows, byte_budget - payload_bytes(row))
        shift = run * max(1, len(rows) // 3) % max(1, len(rows))
        row["candidates"] = (
            [*rows[shift:], *rows[:shift]]
            if run % 2
            else [*rows[:shift][::-1], *rows[shift:][::-1]]
        )
        return row

    def apply(self, trace: ClaimTrace) -> None:
        for link in trace.links:
            level = self.candidates[link.candidate_id]["level"] or link.level
            self.links[link.candidate_id] = link.model_copy(update={"level": level})
        self.statuses = list(trace.statuses) or self.statuses
        self.note = trace.note or self.note
        self.rounds += 1
        self.pending = []


async def _extract_claims(
    ctx: S2Context, claim_cap: int
) -> tuple[list[ClaimDraft], dict, tuple[TextPart, ...]]:
    """Read the whole conclusion, in several calls if it is longer than one window."""
    prompt = _system_claims_prompt(claim_cap)
    budget = ctx.text_budget(prompt, {"pages": {}}, ClaimExtraction, 1024)
    parts = ctx.text_parts(ctx.section_blocks("fazit"), budget)
    drafts: list[ClaimDraft] = []
    read: list[TextPart] = []
    for part in parts[:MAX_CONCLUSION_PARTS]:
        try:
            result = await ctx.ask(
                CLAIM_TRACING, prompt, {"pages": part.pages}, ClaimExtraction, max_tokens=1024
            )
        except (LLMError, ValueError):
            if part is parts[0]:
                raise
            continue  # reported below as an unread part of the conclusion
        drafts += result.conclusion_claims
        read.append(part)
    complete = len(read) == len(parts)
    coverage = {
        "sections": ["fazit"],
        "located": True,
        "complete": complete,
        "truncated": not complete,
        "parts_total": len(parts),
        "parts_read": len(read),
        "sent_chars": sum(p.chars for p in read),
        "total_chars": sum(p.chars for p in parts),
    }
    return drafts, coverage, tuple(read)


def _follow(
    ctx: S2Context,
    state: _ClaimState,
    trace: ClaimTrace,
    *,
    exclude,
    index: LocalContextIndex | None,
) -> None:
    """Queue the passages behind the linked ones: references first, then model searches."""
    claim_terms = word_stems(f"{state.draft.statement} {state.draft.quote}")
    for link in trace.links:
        level = state.links[link.candidate_id].level + 1
        if level <= MAX_TRACE_LEVEL:
            candidate = state.candidates[link.candidate_id]
            for target in _reference_targets(ctx, candidate, claim_terms, exclude)[:2]:
                state.add(target, level)
    for request in trace.follow_up:
        parent = state.links.get(request.candidate_id)
        level = parent.level + 1 if parent else 1
        if level > MAX_TRACE_LEVEL or request.search_terms in state.searches:
            continue
        state.searches.append(request.search_terms)
        found = _candidates(
            ctx,
            request.search_terms,
            exclude_pages_chapters=exclude,
            width=PASSAGE_WIDTH,
            index=index,
            limitations=False,
            top=2,
        )
        for item in found:
            state.add(item, level)


async def _repeat_judgements(
    ctx: S2Context, states: list[_ClaimState], first: dict[str, ClaimTracingStatus]
) -> tuple[dict[str, dict], int]:
    """Judge the traced claims again (CT-04): up to three runs, two thirds must agree.

    Extra runs only use what the chapter reading and the following agents do not need. A run
    that cannot be finished counts for nobody. Returns the aggregate per claim and the runs done.
    """
    votes = {cid: [status] for cid, status in first.items()}
    links: dict[str, dict[str, list[TraceLink]]] = {cid: {} for cid in first}
    checked = [s for s in states if s.claim_id in first]
    limit = ctx.text_budget(
        SYSTEM_TRACE,
        {"round": 1, "claims": [], "research_questions": []},
        ClaimTraceBatch,
        ctx.max_output_tokens,
    )
    done = 1
    for run in range(1, ctx.stability_runs) if checked else ():
        batches: list[list[dict]] = []
        for state in checked:
            row = state.recheck_row(run, limit - 40)
            if batches and payload_bytes([*batches[-1], row]) <= limit:
                batches[-1].append(row)
            else:
                batches.append([row])
        reserve = RESERVED_CALLS + len(plan_reading(ctx)) + len(batches)
        calls_left = S2_AGENT_SPECS[CLAIM_TRACING].max_calls_hint - ctx.calls.get(CLAIM_TRACING, 0)
        if (
            len(batches) > calls_left
            or not ctx.has_room(calls=reserve)
            or not ctx.has_time(calls=len(batches) + 1)
        ):
            break
        found: dict[str, tuple[ClaimTracingStatus, list[TraceLink]]] = {}
        try:
            for batch in batches:
                result = await ctx.ask(
                    CLAIM_TRACING,
                    SYSTEM_TRACE,
                    {"round": 1, "claims": batch, "research_questions": []},
                    ClaimTraceBatch,
                )
                sent = {row["claim_id"]: {c["id"] for c in row["candidates"]} for row in batch}
                for trace in result.traces:
                    ids = [link.candidate_id for link in trace.links]
                    if (
                        trace.claim_id not in sent
                        or trace.claim_id in found
                        or len(set(ids)) != len(ids)
                        or not set(ids) <= sent[trace.claim_id]
                    ):
                        raise ValueError("INVALID_TRACE_LINK")
                    state = next(s for s in checked if s.claim_id == trace.claim_id)
                    # Levels are known from the first run; here only the judgement counts.
                    flat = [link.model_copy(update={"level": 1}) for link in trace.links]
                    found[trace.claim_id] = (
                        resolve_status(trace.statuses, flat, state.candidates),
                        [
                            link.model_copy(
                                update={
                                    "level": state.links[link.candidate_id].level
                                    if link.candidate_id in state.links
                                    else state.candidates[link.candidate_id]["level"] or 1
                                }
                            )
                            for link in trace.links
                        ],
                    )
        except (LLMError, ValueError):
            break
        done += 1
        for claim_id, (status, trace_links) in found.items():
            votes[claim_id].append(status)
            links[claim_id].setdefault(status, trace_links)
    out = {}
    for claim_id, statuses in votes.items():
        row = aggregate_claim_stability(statuses)
        row["links"] = links[claim_id].get(row["consensus_status"])
        out[claim_id] = row
    return out, done


async def claim_tracing(ctx: S2Context) -> tuple[list[S3RawFinding], list[ClaimTracingEntry], dict]:
    """Returns findings, the claim map for Gate 3 (CT-03) and the run report fields."""
    findings: list[S3RawFinding] = []
    entries: list[ClaimTracingEntry] = []
    claim_cap = MAX_CLAIMS_BY_WORK_TYPE.get(ctx.work_type, 10)
    fazit_blocks = ctx.section_blocks("fazit")
    if not fazit_blocks:
        return (
            findings,
            entries,
            {"status": "NOT_RUN", "reason": "CONCLUSION_NOT_LOCATED", "coverage": {}},
        )
    drafts, conclusion, _ = await _extract_claims(ctx, claim_cap)
    verified_drafts: list[tuple[ClaimDraft, int]] = []
    fazit_keys = {(b.page, b.chapter) for b in fazit_blocks}
    for draft in drafts:
        check = ctx.verify(CLAIM_TRACING, draft.page, draft.quote)
        if check is None:
            continue
        if check.pdf_page is None or not any(
            b.page == check.pdf_page and b.start <= check.start and check.end <= b.end
            for b in fazit_blocks
        ):
            # Verified, but outside the conclusion: not a conclusion claim.
            ctx.discarded[CLAIM_TRACING] = ctx.discarded.get(CLAIM_TRACING, 0) + 1
            continue
        verified_drafts.append((draft, check.pdf_page))
    # Deterministic prioritization and deduplication capped by work_type (CT-01, A3-08, A3-10).
    unique_drafts = _deduplicate_claims(verified_drafts)
    prioritized = sorted(
        unique_drafts,
        key=lambda item: (
            _CLAIM_TYPE_PRIORITY.get(item[0].claim_type, 9),
            _STRENGTH_PRIORITY.get(item[0].expression_strength, 9),
            item[1],
        ),
    )[:claim_cap]
    states = [_ClaimState(f"c{i + 1}", draft, p) for i, (draft, p) in enumerate(prioritized)]
    by_id = {state.claim_id: state for state in states}

    coverage_rows: list[QuestionCoverage] = []
    questions = ctx.research_questions()
    question_view = [
        {"index": i, "page": q.page, "quote": q.quote} for i, q in enumerate(questions)
    ]
    checked_batches: list[set[int]] = []
    skipped: list[str] = []
    first_error: Exception | None = None

    def payload(rows, round_no):
        return {
            "round": round_no,
            "claims": rows,
            "research_questions": question_view if round_no == 1 else [],
        }

    def validate(result: ClaimTraceBatch, batch: list[_ClaimState], round_no: int) -> None:
        """Check the whole answer before any of it is used."""
        batch_ids = {state.claim_id for state in batch}
        returned = [trace.claim_id for trace in result.traces]
        if len(set(returned)) != len(returned) or not set(returned) <= batch_ids:
            raise ValueError("INVALID_CLAIM_ID")
        for trace in result.traces:
            linked = [link.candidate_id for link in trace.links]
            if len(set(linked)) != len(linked) or not set(linked) <= set(
                by_id[trace.claim_id].candidates
            ):
                raise ValueError("INVALID_TRACE_LINK")
        if round_no == 1:
            indices = [row.question_index for row in result.research_question_coverage]
            if (
                len(set(indices)) != len(indices)
                or any(i >= len(questions) for i in indices)
                or any(
                    not set(row.answered_by) <= batch_ids
                    for row in result.research_question_coverage
                )
            ):
                raise ValueError("INVALID_QUESTION_COVERAGE")

    async def trace_batch(batch: list[_ClaimState], round_no: int) -> None:
        nonlocal first_error
        within_limits = (
            ctx.calls.get(CLAIM_TRACING, 0) < S2_AGENT_SPECS[CLAIM_TRACING].max_calls_hint
            and payload_bytes([state.row() for state in batch]) <= trace_limits[round_no]
            and ctx.has_time(calls=1)
            # Going deeper never takes the calls of the agents that follow.
            and (round_no == 1 or ctx.has_room(calls=RESERVED_CALLS))
        )
        error: Exception | None = None
        if within_limits:
            try:
                result = await ctx.ask(
                    CLAIM_TRACING,
                    SYSTEM_TRACE,
                    payload([state.row() for state in batch], round_no),
                    ClaimTraceBatch,
                )
                validate(result, batch, round_no)
            except (LLMError, ValueError) as exc:
                error = exc
                first_error = first_error or exc
        if not within_limits or error is not None:
            # The batch keeps what earlier rounds established; the gap is reported.
            for state in batch:
                state.pending = []
                if round_no == 1:
                    skipped.append(state.claim_id)
                else:
                    state.follow_up_open = True
            return
        if round_no == 1:
            coverage_rows.extend(result.research_question_coverage)
            checked_batches.append({r.question_index for r in result.research_question_coverage})
        traces = {trace.claim_id: trace for trace in result.traces}
        for state in batch:
            trace = traces.get(state.claim_id)
            if trace is None:
                state.pending = []
                state.follow_up_open = round_no > 1
                continue
            state.apply(trace)
            if round_no < MAX_TRACE_ROUNDS:
                _follow(ctx, state, trace, exclude=fazit_keys, index=index)

    trace_limits = {
        round_no: ctx.text_budget(
            SYSTEM_TRACE, payload([], round_no), ClaimTraceBatch, ctx.max_output_tokens
        )
        for round_no in range(1, MAX_TRACE_ROUNDS + 1)
    }
    index = LocalContextIndex(ctx.document) if ctx.document.pages else None
    try:
        for state in states:
            state.absent, state.topic_absent = absent_topic_words(
                ctx, state.draft.quote, fazit_blocks
            )
            for item in _candidates(
                ctx,
                f"{state.draft.statement} {state.draft.quote}",
                exclude_pages_chapters=fazit_keys,
                width=PASSAGE_WIDTH,
                index=index,
            ):
                state.add(item, None)
        for round_no in range(1, MAX_TRACE_ROUNDS + 1):
            batch: list[_ClaimState] = []
            for state in states:
                if round_no > 1 and not state.pending:
                    continue
                rows = [s.row() for s in [*batch, state]]
                if batch and payload_bytes(rows) > trace_limits[round_no]:
                    await trace_batch(batch, round_no)
                    batch = []
                batch.append(state)
            if batch:
                await trace_batch(batch, round_no)
    finally:
        if index is not None:
            index.close()
    if first_error is not None and not any(state.rounds for state in states):
        raise first_error

    settled: dict[str, ClaimTracingStatus] = {}
    judged: dict[str, ClaimTracingStatus] = {}
    for state in states:
        status = resolve_status(state.statuses, list(state.links.values()), state.candidates)
        # Only real extraction loss makes a claim unverifiable. An unread part of the conclusion
        # lowers the coverage; it says nothing about claims that were read and traced.
        if not ctx.document.complete:
            status = "nicht_pruefbar"
        elif (
            state.rounds
            and state.topic_absent
            and status in {"nicht_pruefbar", "ungedeckt", "neu_im_fazit"}
            and not any(link.relation != "schraenkt_ein" for link in state.links.values())
        ):
            # No word of the topic occurs before the conclusion and no search, including the
            # model's own words, found a passage: a complete comparison, not a missed hit.
            status = "neu_im_fazit"
            settled[state.claim_id] = status
        if state.rounds and status != "nicht_pruefbar" and state.claim_id not in settled:
            judged[state.claim_id] = status
    repeated, stability_runs = await _repeat_judgements(ctx, states, judged)

    bibliography = list(extract_citations(ctx.document)["entries"])
    for state in states:
        draft, page, claim_id = state.draft, state.page, state.claim_id
        traced = state.rounds > 0
        vote = repeated.get(claim_id)
        unstable = vote is not None and vote["stability"] == "UNSTABLE"
        if vote is not None:
            status = vote["consensus_status"]
            if status != judged[claim_id] and vote["links"] is not None:
                # The passages of a run that reached this status, not those of the outvoted one.
                state.links = {link.candidate_id: link for link in vote["links"]}
        else:
            status = settled.get(claim_id, "nicht_pruefbar")
        links = list(state.links.values())
        observed: list[ClaimTracingStatus] = vote.get("observed_statuses", []) if vote else []
        status_reason = (
            "UNSTABLE_ACROSS_RUNS"
            if unstable
            else _status_reason(
                status,
                document_complete=ctx.document.complete,
                trace_returned=traced,
                links=links,
                searched=bool(state.candidates),
            )
        )
        chain = [
            {
                "page": state.candidates[link.candidate_id]["page"],
                "quote": state.candidates[link.candidate_id]["text"],
                "base_type": link.base_type,
                "level": link.level,
                "relation": link.relation,
                "limitation": state.candidates[link.candidate_id]["limitation"],
                "kind": state.candidates[link.candidate_id]["kind"],
            }
            for link in sorted(links, key=lambda item: item.level)
        ][:12]
        origins: list[dict] = []
        for step in chain:
            for origin in _origins(ctx, step, bibliography):
                if ctx.verify(CLAIM_TRACING, origin["page"], origin["quote"]) is None:
                    continue
                if origin not in origins:
                    origins.append(origin)
                if origin["kind"] == "BIBLIOGRAPHY_ENTRY" and status != "nicht_pruefbar":
                    ctx.add_edge(
                        CLAIM_TRACING,
                        "CITES",
                        step["page"],
                        step["quote"],
                        origin["page"],
                        origin["quote"],
                        claim_id=claim_id,
                        label=f"{claim_id}:origin",
                    )
        origins = origins[:8]
        finding_id = None
        if status not in {"gedeckt", "nicht_pruefbar"} or unstable:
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
                f"„{draft.statement}“ – Claim-Tracing-Status: {status}."
                + (
                    f" Die Einschätzung schwankt zwischen den Läufen ({', '.join(observed)})."
                    if unstable
                    else ""
                ),
                (
                    state.note
                    or "Rückverfolgung über die geprüften "
                    "Kandidatenpassagen; Stützung und Reichweite prüft die Gutachter:in."
                )
                + _origin_text(chain, origins)
                + (
                    " Vor dem Fazit kommen diese Begriffe wörtlich nicht vor: "
                    f"{', '.join(state.absent)}. Synonyme erkennt der Wortvergleich nicht."
                    if status == "neu_im_fazit" and state.absent
                    else " Die Suche umfasste nur die gerankten Kandidatenpassagen."
                    if status in {"neu_im_fazit", "ungedeckt"}
                    else ""
                ),
                page,
                draft.quote,
                supporting=supports,
                counters=counters,
                claim_tracing_status=status,
                centrality="CENTRAL"
                if draft.claim_type in _CENTRAL_CLAIM_TYPES or draft.expression_strength == "stark"
                else "LOCAL",
                extra={
                    "claim_id": claim_id,
                    "absent_terms": state.absent,
                    "observed_statuses": observed,
                    "counter_passages": counters,
                    "search": "HYBRID_FTS5_KEYWORD_AND_LIMITATIONS",
                    "trace_rounds": state.rounds,
                    "follow_up_searches": state.searches,
                    "origins": origins,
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
                evidence_chain=chain,
                trace_rounds=state.rounds,
                follow_up_searches=state.searches[:8],
                origins=origins,
                origin_status=("LOCATED" if origins else "NOT_LOCATED") if traced else "",
                limitations_checked=traced
                and any(c["limitation"] for c in state.candidates.values()),
                finding_id=finding_id,
                status_reason=status_reason,
                absent_terms=state.absent,
                stability="DETERMINISTIC"
                if claim_id in settled
                else vote["stability"]
                if vote
                else "",
                observed_statuses=observed,
            )
        )

    traced_count = sum(state.rounds > 0 for state in states)
    answered = {row.question_index for row in coverage_rows if row.answered_by}
    open_questions = []
    checked = (
        set.intersection(*checked_batches)
        if checked_batches
        and ctx.document.complete
        and conclusion["complete"]
        and traced_count == len(states)
        else set()
    )
    if len(verified_drafts) != len(drafts) or len(verified_drafts) >= claim_cap:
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
        "stability": {
            "requested_runs": ctx.stability_runs,
            "completed_runs": stability_runs if judged else 0,
            "unstable_claim_ids": [e.claim_id for e in entries if e.stability == "UNSTABLE"],
        },
    }
    incomplete = traced_count < len(states)
    open_follow_ups = [state.claim_id for state in states if state.follow_up_open]
    return (
        findings,
        entries,
        {
            "status": "PARTIAL" if incomplete or open_follow_ups else "COMPLETED",
            "reason": "TRACE_INCOMPLETE"
            if incomplete
            else "FOLLOW_UP_INCOMPLETE"
            if open_follow_ups
            else "",
            "coverage": {
                **conclusion,
                "incomplete_trace": incomplete,
                "omitted_claim_ids": skipped,
                "follow_up_incomplete_ids": open_follow_ups,
                "claims_over_cap": max(0, len(unique_drafts) - len(states)),
            },
            "artifact": artifact,
        },
    )


_ORIGIN_NAMES = {
    "TABLE": "Tabelle",
    "FIGURE": "Abbildung",
    "DATA_PASSAGE": "Datenangabe",
    "BIBLIOGRAPHY_ENTRY": "Literatureintrag",
}


def _origin_text(chain: list[dict], origins: list[dict]) -> str:
    """Say where the backward search ended, as a location and never as confirmation."""
    if not chain:
        return ""
    if not origins:
        return " Die Rückverfolgung endet im Text; Daten oder Quelle wurden nicht lokalisiert."
    places = ", ".join(f"{_ORIGIN_NAMES[o['kind']]} S. {o['page']}" for o in origins[:4])
    return f" Rückverfolgt bis: {places} (Fundort, keine inhaltliche Bestätigung)."


# ----------------------------------------------------------------------------- Sachliche Analyse


def _overview(notes: list[dict], byte_budget: int) -> list[dict]:
    """Notes for a merge call in reading order.

    If not all fit, notes without a link to the research question and the first note of each
    chapter come first, so no chapter disappears before the others are shortened.
    """
    rows = [
        {
            "id": note["id"],
            "chapter": note["chapter"][:60],
            "page": note["page"],
            "link": note["link"],
            "contribution": note["contribution"][:160],
        }
        for note in notes
    ]
    seen: set[str] = set()
    ranked = []
    for position, row in enumerate(rows):
        first = row["chapter"] not in seen
        seen.add(row["chapter"])
        ranked.append(((row["link"] != "nicht_erkennbar", not first, position), row))
    kept = {
        row["id"] for row in fit([r for _, r in sorted(ranked, key=lambda x: x[0])], byte_budget)
    }
    return [row for row in rows if row["id"] in kept]


def _with_ids(prefix: str, rows: list[dict]) -> list[dict]:
    return [{"id": f"{prefix}{i + 1}", **row} for i, row in enumerate(rows)]


def _location(ctx: S2Context, module: str, known: dict[str, dict], key: str, page, quote):
    """Verified location of a note id or of a quote written by the model."""
    if key and key in known:
        return {"page": known[key]["page"], "quote": known[key]["quote"]}
    check = ctx.verify(module, page, quote)
    return {"page": check.pdf_page, "quote": quote} if check is not None else None


def _centrality(ctx: S2Context, locations: list[dict], entries: list[ClaimTracingEntry]):
    """Where a weakness sits, from verified quotes only: (centrality, reasons).

    CENTRAL: inside the conclusion, at the basis of a conclusion claim, or in a passage that
    shares at least two content words with the research question. Without a declared research
    question a missing match proves nothing, so the result is unknown.
    """
    reasons = []
    conclusion = " ".join(" ".join(b.text.split()) for b in ctx.section_blocks("fazit"))
    question = word_stems(" ".join(q.quote for q in ctx.research_questions()))
    for location in locations:
        quote = " ".join(location["quote"].split())
        if quote in conclusion:
            reasons.append("CONCLUSION")
        for entry in entries:
            for step in entry.evidence_chain:
                text = " ".join(step["quote"].split())
                if step["page"] == location["page"] and (quote in text or text in quote):
                    reasons.append("CLAIM_BASIS")
        if len(word_stems(quote) & question) >= 2:
            reasons.append("RESEARCH_QUESTION")
    if reasons:
        return "CENTRAL", list(dict.fromkeys(reasons))
    return ("LOCAL", []) if question else (None, [])


async def sachliche_analyse(
    ctx: S2Context, entries: list[ClaimTracingEntry]
) -> tuple[list[S3RawFinding], dict]:
    """Read every chapter, then merge the open points across chapters to at most five."""
    if not ctx.chapter_blocks():
        return [], {"status": "NOT_RUN", "reason": "ANALYSIS_SECTIONS_NOT_LOCATED"}
    reported_claim_anchors = [
        (e.page, " ".join(e.quote.casefold().split())) for e in entries if e.finding_id is not None
    ]
    reading = await read_chapters(ctx, SACHLICHE_ANALYSE)
    notes = _with_ids("n", reading.notes)
    points = _with_ids("p", reading.points)
    known = {row["id"]: row for row in [*notes, *points]}
    # Claims with a finding first: they must not be reported a second time.
    claim_card = fit(
        [
            {"claim": e.statement[:160], "status": e.status, "page": e.page}
            for e in sorted(entries, key=lambda e: e.finding_id is None)
        ],
        900,
    )
    skeleton: dict = {
        "research_core": research_anchor(ctx),
        "claim_map": claim_card,
        "chapters": [],
        "open_points": [],
    }
    budget = ctx.text_budget(SYSTEM_ANALYSIS, skeleton, WeaknessList, ctx.max_output_tokens)
    ordered = sorted(points, key=lambda p: p["priority"])
    sent_points = fit(
        [
            {
                "id": p["id"],
                "category": p["category"],
                "criterion_id": p["criterion_id"],
                "priority": p["priority"],
                "description": p["description"],
                "page": p["page"],
                "quote": p["quote"][:160],
            }
            for p in ordered
        ],
        budget * 2 // 3,
    )
    chapters = _overview(notes, budget - payload_bytes(sent_points))
    result = await ctx.ask(
        SACHLICHE_ANALYSE,
        SYSTEM_ANALYSIS,
        {**skeleton, "chapters": chapters, "open_points": sent_points},
        WeaknessList,
    )
    findings: list[S3RawFinding] = []
    skipped_duplicates = 0
    used_ids: set[str] = set()
    for weakness in sorted(result.weaknesses, key=lambda w: w.priority):
        if len(findings) >= MAX_WEAKNESSES:
            break
        ids = [i for i in dict.fromkeys(weakness.evidence_ids) if i in known]
        locations = [{"page": known[i]["page"], "quote": known[i]["quote"]} for i in ids]
        if not locations:
            location = _location(ctx, SACHLICHE_ANALYSE, known, "", weakness.page, weakness.quote)
            if location is None:
                continue
            locations = [location]
        primary, supporting = locations[0], [x for x in locations[1:] if x != locations[0]]
        if any(
            f.page == primary["page"]
            and f.quote == primary["quote"]
            and f.description.endswith(weakness.description)
            for f in findings
        ):
            skipped_duplicates += 1
            continue
        norm_w = " ".join(primary["quote"].casefold().split())
        if any(
            cp == primary["page"] and (norm_w in cq or cq in norm_w)
            for cp, cq in reported_claim_anchors
        ):
            skipped_duplicates += 1
            continue
        used_ids.update(ids)
        centrality, reasons = _centrality(ctx, locations, entries)
        findings.append(
            ctx.finding(
                SACHLICHE_ANALYSE,
                weakness.criterion_id,
                "CRITICISM",
                f"{weakness.category.replace('_', ' ').title()}: {weakness.description}",
                weakness.rationale,
                primary["page"],
                primary["quote"],
                supporting=supporting,
                centrality=centrality,
                extra={
                    "priority": weakness.priority,
                    "category": weakness.category,
                    "centrality": centrality or "UNKNOWN",
                    "centrality_reasons": reasons,
                },
            )
        )
    return findings, {
        "status": "COMPLETED",
        "coverage": {
            **reading.coverage(),
            "open_points_total": len(points),
            "open_points_merged": len(sent_points),
        },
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
            # Nothing noted while reading is hidden: points the merge did not take up.
            "open_points_not_adopted": [p for p in ordered if p["id"] not in used_ids],
        },
    }


# ----------------------------------------------------------------------------- Roter Faden


async def roter_faden(ctx: S2Context) -> tuple[list[S3RawFinding], dict]:
    """Follow the research question through the notes of all chapters."""
    titles = list(ctx.chapter_blocks())
    if len(titles) < 2:
        return [], {"status": "NOT_RUN", "reason": "CHAPTER_STRUCTURE_NOT_LOCATED"}
    reading = await read_chapters(ctx, ROTER_FADEN)
    notes = _with_ids("n", reading.notes)
    announced = _with_ids("a", reading.announcements)
    terms = _with_ids("t", reading.terms)
    known = {row["id"]: row for row in [*notes, *announced, *terms]}
    skeleton: dict = {
        "research_core": research_anchor(ctx),
        "chapters": [],
        "announcements": [],
        "term_uses": [],
    }
    budget = ctx.text_budget(SYSTEM_THREAD, skeleton, ThreadMap, ctx.max_output_tokens)
    # Only terms noted at two or more places can drift.
    places: dict[str, int] = {}
    for row in terms:
        places[row["term"].casefold()] = places.get(row["term"].casefold(), 0) + 1
    sent_terms = fit(
        [
            {"id": t["id"], "term": t["term"], "meaning": t["meaning"][:100], "page": t["page"]}
            for t in sorted(terms, key=lambda t: t["term"].casefold())
            if places[t["term"].casefold()] > 1
        ],
        budget // 5,
    )
    sent_announcements = fit(
        [{"id": a["id"], "page": a["page"], "quote": a["quote"][:160]} for a in announced],
        budget // 5,
    )
    chapters = _overview(
        notes, budget - payload_bytes(sent_terms) - payload_bytes(sent_announcements)
    )
    result = await ctx.ask(
        ROTER_FADEN,
        SYSTEM_THREAD,
        {
            **skeleton,
            "chapters": chapters,
            "announcements": sent_announcements,
            "term_uses": sent_terms,
        },
        ThreadMap,
    )

    def _norm_chapter(label: str) -> str:
        stripped = re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", label.strip())
        return " ".join(stripped.casefold().split())

    titles_by_norm = {_norm_chapter(title): title for title in titles}
    findings: list[S3RawFinding] = []
    fadenkarte = []

    def verified(passages):
        out = []
        spans: list[tuple[int, int, int]] = []
        for p in passages:
            location = _location(ctx, ROTER_FADEN, known, p.id, p.page, p.quote)
            match = location and ctx.verify(ROTER_FADEN, location["page"], location["quote"])
            if not match or match.pdf_page is None or match.start is None or match.end is None:
                continue
            left, right = match.start, match.end
            if any(
                page == match.pdf_page and start < right and left < end
                for page, start, end in spans
            ):
                continue
            spans.append((match.pdf_page, match.start, match.end))
            out.append({"page": match.pdf_page, "quote": location["quote"]})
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
        location = _location(ctx, ROTER_FADEN, known, item.id, item.page, item.quote)
        if location is None:
            continue
        redeemed = item.redeemed
        if redeemed == "nein" and not reading.complete:
            redeemed = "unklar"  # the announced content may be in a part that was not read
        announcements.append({**location, "redeemed": redeemed, "note": item.note})
        if redeemed == "nein":
            findings.append(
                ctx.finding(
                    ROTER_FADEN,
                    "1.3",
                    "QUESTION",
                    "Kapitelankündigung ohne in den Lesenotizen erkennbare Einlösung.",
                    (item.note or "Ankündigung ohne erkennbare Einlösung.")
                    + f" Grundlage sind die Lesenotizen aller {len(reading.parts)} Textteile.",
                    location["page"],
                    location["quote"],
                    extra={"announcement": True, "search": "CHAPTER_READING_NOTES"},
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
            **reading.coverage(),
            "chapters_total": len(titles),
            "notes_total": len(notes),
            "notes_merged": len(chapters),
        },
        "artifact": {
            "fadenkarte": fadenkarte,
            "announcements": announcements,
            "term_drift": drifts,
            "chapter_notes": notes,
        },
    }
