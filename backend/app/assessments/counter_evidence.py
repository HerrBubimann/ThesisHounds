"""Counter-evidence retrieval and the absence-of-evidence taxonomy.

Retrieval is local (BM25 full text fused with the hashed hybrid index). A missing hit never
proves that content is absent; the report states exactly which areas were examined.
"""

from __future__ import annotations

import re
from typing import Literal

from app.schemas.domain import StrictModel
from pydantic import Field

AbsenceStatus = Literal[
    "PRESENT_VERIFIED",
    "NOT_FOUND_IN_SEARCHED_SECTIONS",
    "NOT_FOUND_IN_FULL_RELIABLE_EXTRACTION",
    "NOT_VERIFIABLE_EXTRACTION_LIMITED",
    "NOT_VERIFIABLE_DATA_MISSING",
    "SCIENTIFICALLY_CONTRADICTED",
]

# Contrast, limitation and method cues in German and English; they widen the search beyond
# passages that merely echo the AI claim.
CONTRAST_CUES = (
    "jedoch allerdings dagegen hingegen aber widerspricht",
    "however although contrary whereas despite",
    "Limitation Einschränkung Limitationen limitations threats validity",
    "Methodik Vorgehen Methode Baseline Vergleichsmodell Referenz",
    "Tabelle Abbildung Anhang table figure appendix",
    "Fazit Diskussion Ergebnis conclusion discussion results",
)
_STOP = re.compile(r"\W+", re.UNICODE)


class CounterCandidate(StrictModel):
    page: int
    start: int
    end: int
    chapter: str | None
    text: str = Field(max_length=500)
    method: str
    reliable_extraction: bool
    # A candidate is a place to look at, never an established contradiction.
    status: Literal["CANDIDATE_UNVERIFIED"] = "CANDIDATE_UNVERIFIED"


class SearchScope(StrictModel):
    methods: list[str]
    queries: int
    chunks_in_index: int
    chunks_examined: int
    pages_total: int
    pages_examined: list[int]
    document_extraction_complete: bool
    unreliable_blocks: int
    embeddings: Literal["HASHED_LOCAL_HYBRID"] = "HASHED_LOCAL_HYBRID"


class CounterEvidenceReport(StrictModel):
    finding_id: str
    candidates: list[CounterCandidate]
    scope: SearchScope
    absence_status: AbsenceStatus | None = None
    note: str = "NO_HIT_DOES_NOT_PROVE_ABSENCE"


def classify_absence(
    *,
    pages_total: int,
    pages_examined: set[int],
    extraction_complete: bool,
    unreliable_blocks: int,
    present_hits: int,
    contradicted: bool = False,
    data_available: bool = True,
) -> AbsenceStatus:
    """Never maps a missing hit to a scientific error by itself."""
    if contradicted:
        return "SCIENTIFICALLY_CONTRADICTED"
    if present_hits:
        return "PRESENT_VERIFIED"
    if not data_available:
        return "NOT_VERIFIABLE_DATA_MISSING"
    if not extraction_complete or unreliable_blocks:
        return "NOT_VERIFIABLE_EXTRACTION_LIMITED"
    if len(pages_examined) < pages_total:
        return "NOT_FOUND_IN_SEARCHED_SECTIONS"
    return "NOT_FOUND_IN_FULL_RELIABLE_EXTRACTION"


def absence_may_be_asserted_as_error(status: AbsenceStatus) -> bool:
    """Only a located contradiction may be phrased as a scientific error.

    Even a full reliable extraction without hits justifies a hint for the human reviewer
    (e.g. 'not found in extracted text'), not the claim 'there is no baseline'.
    """
    return status == "SCIENTIFICALLY_CONTRADICTED"


def _keywords(text: str, limit: int = 12) -> str:
    words = [w for w in _STOP.split(text) if len(w) > 3]
    return " ".join(dict.fromkeys(words))[: limit * 12]


def find_counter_evidence(
    index, finding, document, *, per_query: int = 8, max_candidates: int = 10
) -> CounterEvidenceReport:
    """Search for passages that may contradict, qualify or complement a finding."""
    if finding.assessment_id != index.analysis_id or document.document_id != index.document_id:
        raise PermissionError("COUNTER_EVIDENCE_SCOPE_DENIED")
    topic = _keywords(f"{finding.description} {finding.quote}")
    queries = [f"{topic} {cue}" for cue in CONTRAST_CUES]
    rankings = []
    for query in queries:
        rows = index.search_fulltext(
            query, analysis_id=index.analysis_id, document_id=index.document_id, limit=per_query
        )
        if rows:
            rankings.append(rows)
    hybrid = index.search(
        topic + " " + CONTRAST_CUES[0],
        analysis_id=index.analysis_id,
        document_id=index.document_id,
        category=finding.category,
        expanded=False,
    )[:per_query]
    if hybrid:
        rankings.append(hybrid)
    fused = index.fuse_rankings(rankings, limit=max_candidates * 2) if rankings else []
    own = (
        (finding.page, finding.source_start, finding.source_end)
        if finding.source_start is not None
        else None
    )
    candidates, examined = [], set()
    for chunk, _, method in fused:
        examined.add(chunk.page)
        if own and chunk.page == own[0] and chunk.start < own[2] and chunk.end > own[1]:
            continue  # The finding's own evidence is not counter-evidence.
        if len(candidates) < max_candidates:
            candidates.append(
                CounterCandidate(
                    page=chunk.page,
                    start=chunk.start,
                    end=chunk.end,
                    chapter=chunk.chapter,
                    text=chunk.text[:500],
                    method=method,
                    reliable_extraction=chunk.reliable,
                )
            )
    unreliable = sum(not c.reliable for c in index.chunks)
    scope = SearchScope(
        methods=["SQLITE_FTS5_BM25", "HASHED_HYBRID", "RECIPROCAL_RANK_FUSION"],
        queries=len(queries) + 1,
        chunks_in_index=len(index.chunks),
        chunks_examined=len(fused),
        pages_total=len(document.pages),
        pages_examined=sorted(examined),
        document_extraction_complete=bool(document.complete),
        unreliable_blocks=unreliable,
    )
    status = None
    if finding.claim_type == "ABSENCE":
        status = classify_absence(
            pages_total=len(document.pages),
            # Ranked retrieval is not an exhaustive read of every page.
            pages_examined=set(),
            extraction_complete=bool(document.pages)
            and bool(document.complete)
            and not document.extraction_warnings,
            unreliable_blocks=unreliable,
            present_hits=0,
            contradicted=False,
        )
    return CounterEvidenceReport(
        finding_id=finding.finding_id, candidates=candidates, scope=scope, absence_status=status
    )
