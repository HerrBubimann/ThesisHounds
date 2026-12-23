"""Shared chapter reading of layer 2: read every text part once, merge afterwards.

``sachliche_analyse`` and ``roter_faden`` used to see short excerpts only. Now each text part is
read in full by one bounded model call that returns notes with verbatim quotes. Python verifies
every quote; the agents merge the notes in one further call each. The notes live on the
``S2Context``: the second agent continues where time or budget stopped the first one, and no part
is read twice. Unread parts are reported as missing coverage, never as "nothing found".
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from app.agents.s2.common import S2_AGENT_SPECS, S2Context, TextPart, payload_bytes
from app.llm.errors import LLMError
from app.schemas.domain import CompactSchemaModel

READING_MAX_TOKENS = 1280
ANCHOR_BYTES = 1200
# Later agents of the same run keep these calls: both merges, Pflichtliteratur, Stärken, Zahlen,
# Methodik-Planner, Methoden-Advocatus and Gegenpositionen.
RESERVED_CALLS = 8
MAX_CONSECUTIVE_FAILURES = 3
Category = Literal["STILLE_ANNAHME", "GEDANKENSPRUNG", "ARGUMENTATIVE_LUECKE"]


class ReadingNote(CompactSchemaModel):
    """One flat note type: four nested types cost about a third of the text window."""

    kind: Literal["beitrag", "offener_punkt", "ankuendigung", "begriff"]
    label: str = Field(default="", max_length=120)
    text: str = Field(default="", max_length=300)
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=400)
    link: Literal["direkt", "mittelbar", "nicht_erkennbar", ""] = ""
    category: Category = "ARGUMENTATIVE_LUECKE"
    criterion_id: Literal["1.1", "1.2", "2.3"] = "2.3"
    priority: int = Field(default=3, ge=1, le=5)


class ReadingNotes(CompactSchemaModel):
    chapter_notes: list[ReadingNote] = Field(default_factory=list, max_length=12)


SYSTEM_READING = (
    "You read one part of an academic thesis completely; other parts are read separately. "
    "Return notes, each with one short verbatim sentence as quote. kind beitrag (at most 4): "
    "label = chapter, text = what it contributes to the research question, link = direkt, "
    "mittelbar or nicht_erkennbar. offener_punkt (at most 3, none if there are none): silent "
    "assumption, leap of thought or argumentative gap with category, criterion_id and priority "
    "(1 central logic, 5 local detail). ankuendigung (at most 3): promise about a later "
    "chapter. begriff (at most 4): label = central term, text = its meaning here. Never claim "
    "that something is missing in the whole thesis."
)


@dataclass
class Reading:
    """Verified notes of all parts read so far plus honest coverage."""

    parts: tuple[TextPart, ...]
    notes: list[dict]
    points: list[dict]
    announcements: list[dict]
    terms: list[dict]
    unread: list[str]

    @property
    def complete(self) -> bool:
        return not self.unread

    def coverage(self) -> dict:
        missing = set(self.unread)
        return {
            "mode": "CHAPTER_READING",
            "parts_total": len(self.parts),
            "parts_read": len(self.parts) - len(self.unread),
            "unread_parts": [
                {"pages": sorted(p.pages), "chapters": list(p.chapters)}
                for p in self.parts
                if p.id in missing
            ],
            "sent_chars": sum(p.chars for p in self.parts if p.id not in missing),
            "total_chars": sum(p.chars for p in self.parts),
            "complete": self.complete,
            "truncated": not self.complete,
        }


def research_anchor(ctx: S2Context) -> dict:
    """The research question travels with every part; without a core a short introduction does."""
    view = ctx.research_core_view()
    anchor: dict = {"source": view["source"]}
    for key in ("hauptfragen", "teilfragen", "ziel", "problem"):
        for row in view.get(key, []):
            trial = {**anchor, key: [*anchor.get(key, []), row]}
            if payload_bytes(trial) <= ANCHOR_BYTES:
                anchor = trial
    if len(anchor) == 1:
        anchor["introduction"] = ctx.excerpt(("einleitung",), ANCHOR_BYTES - 200).pages
    return anchor


def _sorted_notes(ctx: S2Context, module: str, part: TextPart, rows) -> dict[str, list[dict]]:
    """Notes by kind; a note without a verified quote is dropped and counted."""
    out: dict[str, list[dict]] = {"notes": [], "points": [], "announcements": [], "terms": []}
    for row in rows:
        check = ctx.verify(module, row.page, row.quote)
        if check is None:
            continue
        place = {"page": check.pdf_page, "quote": row.quote}
        if row.kind == "beitrag" and row.text:
            chapter = row.label or (part.chapters[0] if part.chapters else "")
            out["notes"].append(
                {**place, "chapter": chapter, "link": row.link, "contribution": row.text}
            )
        elif row.kind == "offener_punkt" and row.text:
            out["points"].append(
                {
                    **place,
                    "category": row.category,
                    "criterion_id": row.criterion_id,
                    "priority": row.priority,
                    "description": row.text,
                }
            )
        elif row.kind == "ankuendigung":
            out["announcements"].append(place)
        elif row.kind == "begriff" and row.label:
            out["terms"].append({**place, "term": row.label, "meaning": row.text})
    return out


def plan_reading(ctx: S2Context) -> tuple[TextPart, ...]:
    """All text parts of the thesis; each costs one call."""
    if ctx.reading_parts is None:
        skeleton = {"research_core": research_anchor(ctx), "chapters": [], "pages": {}}
        room = ctx.text_budget(SYSTEM_READING, skeleton, ReadingNotes, READING_MAX_TOKENS)
        ctx.reading_parts = ctx.text_parts(ctx.reading_blocks(), room)
    return ctx.reading_parts


async def read_chapters(ctx: S2Context, module: str) -> Reading:
    """Read all parts that nobody read yet, within call limit, shared budget and time.

    One failed part is skipped and reported. If nothing at all could be read, the last error is
    raised so the agent reports the real reason.
    """
    anchor = research_anchor(ctx)
    parts = plan_reading(ctx)
    error: Exception | None = None
    failures = 0
    for part in parts:
        if part.id in ctx.reading_notes:
            continue
        # The last call of the module belongs to the merge.
        if ctx.calls.get(module, 0) >= S2_AGENT_SPECS[module].max_calls_hint - 1:
            error = error or LLMError(429, "S2_MODULE_LIMIT")
            break
        if not ctx.has_room(calls=RESERVED_CALLS):
            error = error or LLMError(429, "S2_READING_BUDGET")
            break
        if not ctx.has_time(calls=2):
            error = error or TimeoutError()
            break
        try:
            result = await ctx.ask(
                module,
                SYSTEM_READING,
                {
                    "research_core": anchor,
                    "chapters": list(part.chapters),
                    "pages": part.pages,
                },
                ReadingNotes,
                max_tokens=READING_MAX_TOKENS,
            )
        except (LLMError, ValueError) as exc:
            error = exc
            failures += 1
            blocked = isinstance(exc, LLMError) and exc.status_code in {403, 429}
            if blocked or failures >= MAX_CONSECUTIVE_FAILURES:
                break
            continue
        failures = 0
        ctx.reading_notes[part.id] = _sorted_notes(ctx, module, part, result.chapter_notes)
    if parts and not ctx.reading_notes and error is not None:
        raise error
    collected: dict[str, list[dict]] = {
        "notes": [],
        "points": [],
        "announcements": [],
        "terms": [],
    }
    for part in parts:
        for key, rows in ctx.reading_notes.get(part.id, {}).items():
            collected[key] += rows
    return Reading(
        parts=parts,
        unread=[p.id for p in parts if p.id not in ctx.reading_notes],
        **collected,
    )


def fit(rows: list[dict], byte_budget: int) -> list[dict]:
    """Longest prefix of ``rows`` that fits; callers order by importance first."""
    kept, used = [], 0
    for row in rows:
        used += payload_bytes(row) + 4
        if used > byte_budget:
            break
        kept.append(row)
    return kept
