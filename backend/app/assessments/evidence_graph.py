"""One exact, immutable text graph per extraction; semantic links remain candidates."""

import re
from typing import Literal

from app.assessments.provenance import content_digest
from app.llm.errors import LLMError
from app.schemas.domain import StrictModel
from app.services.document_intelligence import structure_document
from app.validation.evidence_validator import check_evidence_tolerant
from pydantic import Field, model_validator

SCHEMA = "scientific-evidence-graph.v1"


class SourceSpan(StrictModel):
    id: str
    case_id: str
    document_hash: str
    extraction_id: str
    page_index: int = Field(ge=0)
    printed_label: str | None = None
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    exact_text: str = Field(min_length=1)
    quality: Literal["TEXT_EXACT", "VISUAL_UNVERIFIED"]


class Entity(StrictModel):
    id: str
    type: Literal[
        "PROBLEM",
        "QUESTION",
        "HYPOTHESIS",
        "METHOD",
        "DATASET",
        "PROCEDURE",
        "CLAIM",
        "RESULT",
        "TABLE",
        "FIGURE",
        "FORMULA",
        "SOURCE",
        "LIMITATION",
        "DISCUSSION",
        "CONCLUSION",
        "CRITERION",
        "TEXT",
    ]
    attributes: dict
    evidence_ids: list[str] = Field(min_length=1)
    provenance: str


class Relation(StrictModel):
    agent: str = ""
    claim_id: str = ""
    finding_id: str = ""
    edge_id: str = ""
    label: str = ""
    id: str
    from_id: str
    to_id: str
    type: Literal[
        "ADDRESSES",
        "USES",
        "PRODUCES",
        "SUPPORTS",
        "CONTRADICTS",
        "CITES",
        "LIMITS",
        "MAPS_TO",
        "PRECEDES",
    ]
    status: Literal["OBSERVED", "INFERRED"]
    evidence_ids: list[str] = Field(min_length=1)
    provenance: str


class EvidenceGraph(StrictModel):
    schema_version: Literal["scientific-evidence-graph.v1"] = SCHEMA
    id: str
    case_id: str
    document_hash: str
    extraction_id: str
    extractor_version: str
    spans: list[SourceSpan]
    entities: list[Entity]
    relations: list[Relation]
    quality_report: dict
    input_hash: str

    @model_validator(mode="after")
    def validate_references(self):
        spans = {s.id: s for s in self.spans}
        entities = {e.id: e for e in self.entities}
        if len(spans) != len(self.spans) or len(entities) != len(self.entities):
            raise ValueError("Duplicate graph IDs")
        if len({r.id for r in self.relations}) != len(self.relations):
            raise ValueError("Duplicate relation IDs")
        for span in self.spans:
            if (span.case_id, span.document_hash, span.extraction_id) != (
                self.case_id,
                self.document_hash,
                self.extraction_id,
            ) or span.end - span.start != len(span.exact_text):
                raise ValueError("Cross-version or invalid span")
        for item in [*self.entities, *self.relations]:
            if not set(item.evidence_ids) <= spans.keys():
                raise ValueError("Unknown graph evidence")
        for edge in self.relations:
            if edge.from_id not in entities or edge.to_id not in entities:
                raise ValueError("Cross-graph relation")
        return self

    def require_document(self, document):
        if (document.analysis_id, content_digest(document.pages)) != (
            self.case_id,
            self.document_hash,
        ):
            raise LLMError(409, "EVIDENCE_GRAPH_VERSION_MISMATCH")
        for span in self.spans:
            if (
                document.pages.get(span.page_index + 1, "")[span.start : span.end]
                != span.exact_text
            ):
                raise LLMError(409, "EVIDENCE_GRAPH_ANCHOR_MISMATCH")

    def anchor(self, page, quote):
        """Return a block anchor only for a unique exact occurrence; no fuzzy citations."""
        matches = [
            s
            for s in self.spans
            if s.page_index + 1 == page and quote and s.exact_text.count(quote) == 1
        ]
        return matches[0].id if len(matches) == 1 else None


def build_graph(document, *, structure=None):
    structure = structure or structure_document(document)
    if structure.analysis_id != document.analysis_id:
        raise LLMError(403, "EVIDENCE_GRAPH_SCOPE_DENIED")
    document_hash = content_digest(document.pages)
    extractor = document.extraction_version or "document-structure.v1"
    extraction_id = content_digest(
        {"document": document_hash, "extractor": extractor, "parser": document.parser_version}
    )
    prefix = content_digest([document.analysis_id, extraction_id])[:24]
    spans, entities = [], []
    kinds = {"TABLE": "TABLE", "FIGURE": "FIGURE", "FORMULA": "FORMULA", "BIBLIOGRAPHY": "SOURCE"}
    headings = {
        "frage": "QUESTION",
        "ziel": "PROBLEM",
        "method": "METHOD",
        "ergebnis": "RESULT",
        "limitation": "LIMITATION",
        "diskussion": "DISCUSSION",
        "fazit": "CONCLUSION",
        "conclusion": "CONCLUSION",
    }
    for block in structure.blocks:
        if document.pages.get(block.page, "")[block.start : block.end] != block.text:
            raise LLMError(422, "EVIDENCE_GRAPH_ANCHOR_MISMATCH")
        sid = f"{prefix}:{block.id}"
        spans.append(
            SourceSpan(
                id=sid,
                case_id=document.analysis_id,
                document_hash=document_hash,
                extraction_id=extraction_id,
                page_index=block.page - 1,
                start=block.start,
                end=block.end,
                exact_text=block.text,
                quality="TEXT_EXACT" if block.reliable else "VISUAL_UNVERIFIED",
            )
        )
        # Chapter/type cues are interpretations, never proof that a method was applied.
        kind = kinds.get(
            block.kind,
            next((v for k, v in headings.items() if k in (block.chapter or "").casefold()), "TEXT"),
        )
        entities.append(
            Entity(
                id="entity:" + sid,
                type=kind,
                attributes={
                    "chapter": block.chapter,
                    "status": "INFERRED",
                    "block_kind": block.kind,
                },
                evidence_ids=[sid],
                provenance="document-structure.v1:chapter-candidate",
            )
        )
    relations = [
        Relation(
            id=f"{prefix}:sequence:{i}",
            from_id=a.id,
            to_id=b.id,
            type="PRECEDES",
            status="OBSERVED",
            evidence_ids=[a.evidence_ids[0], b.evidence_ids[0]],
            provenance="document-order.v1",
        )
        for i, (a, b) in enumerate(zip(entities, entities[1:], strict=False))
    ]
    unreadable = [p for p, text in document.pages.items() if not re.search(r"\w", text)]
    data = dict(
        case_id=document.analysis_id,
        document_hash=document_hash,
        extraction_id=extraction_id,
        extractor_version=extractor,
        spans=spans,
        entities=entities,
        relations=relations,
        quality_report={
            "complete": document.complete and not unreadable,
            "unreadable_pages": unreadable,
            "warnings": list(document.extraction_warnings),
            "visual_extraction": "NOT_VERIFIED",
        },
    )
    digest = content_digest(
        {
            k: [v.model_dump() for v in val] if isinstance(val, list) else val
            for k, val in data.items()
        }
    )
    graph = EvidenceGraph(id=digest, input_hash=digest, **data)
    graph.require_document(document)
    return graph


def enrich_graph(document, graph, findings):
    """Consume existing claim extraction once; never promote model relations to observations."""
    graph.require_document(document)
    entities = {e.id: e.model_copy(deep=True) for e in graph.entities}
    relations = {r.id: r for r in graph.relations}
    by_span = {e.evidence_ids[0]: e.id for e in graph.entities}
    for primary in findings:
        for finding in [primary, *primary.supplemental]:
            if finding.assessment_id != graph.case_id:
                raise LLMError(403, "EVIDENCE_GRAPH_FINDING_SCOPE_DENIED")
            for claim in finding.scientific_claims:
                anchor = graph.anchor(claim.passage.page, claim.passage.quote)
                if not anchor:
                    continue
                key = content_digest([anchor, claim.category, claim.statement])
                eid = "claim:" + key
                if eid not in entities:
                    entities[eid] = Entity(
                        id=eid,
                        type={
                            "HYPOTHESIS": "HYPOTHESIS",
                            "OWN_RESULT": "RESULT",
                            "CONCLUSION": "CONCLUSION",
                        }.get(claim.category, "CLAIM"),
                        attributes={
                            "statement": claim.statement,
                            "status": "INFERRED",
                            "category": claim.category,
                            "modules": [finding.agent_id],
                        },
                        evidence_ids=[anchor],
                        provenance="existing-scientific-claim.v1",
                    )
                else:
                    modules = entities[eid].attributes["modules"]
                    if finding.agent_id not in modules:
                        modules.append(finding.agent_id)
                for role, passages in (
                    ("SUPPORTS", claim.support),
                    ("CONTRADICTS", claim.counterevidence),
                ):
                    for passage in passages:
                        sid = graph.anchor(passage.page, passage.quote)
                        if sid and sid in by_span:
                            rid = content_digest([by_span[sid], eid, role])
                            relations[rid] = Relation(
                                id=rid,
                                from_id=by_span[sid],
                                to_id=eid,
                                type=role,
                                status="INFERRED",
                                evidence_ids=[anchor, sid],
                                provenance="existing-scientific-claim.v1:model-candidate",
                            )
    data = graph.model_dump(exclude={"id", "input_hash", "schema_version"})
    data.update(
        entities=[e.model_dump() for e in entities.values()],
        relations=[r.model_dump() for r in relations.values()],
    )
    digest = content_digest(data)
    return EvidenceGraph(id=digest, input_hash=digest, **data)


def _resolve_span_anchor(document, graph: EvidenceGraph, page: int, quote: str) -> str | None:
    """Resolve an exact or Gate-1-normalized quote to a unique verified graph span (A3-07)."""
    if not quote.strip() or document.pages.get(page, "").count(quote) > 1:
        return None
    exact = graph.anchor(page, quote)
    if exact is not None:
        return exact
    check = check_evidence_tolerant(document, page, quote)
    if (
        check.status != "QUOTE_MATCHED"
        or check.pdf_page is None
        or check.start is None
        or check.end is None
    ):
        return None
    target_page_idx = check.pdf_page - 1
    enclosing = [
        s
        for s in graph.spans
        if s.page_index == target_page_idx and s.start <= check.start and check.end <= s.end
    ]
    if len(enclosing) == 1:
        return enclosing[0].id
    return None


def enrich_graph_with_s2(document, graph: EvidenceGraph, s2_edges) -> EvidenceGraph:
    """Return a new immutable graph version enriched with verified INFERRED S2 edges (A3-07)."""
    graph.require_document(document)
    if not s2_edges:
        return graph
    entities = {e.id: e.model_copy(deep=True) for e in graph.entities}
    relations = {r.id: r for r in graph.relations}
    # Prefer structural block entities so claim entities from enrich_graph never clobber spans.
    by_span: dict[str, str] = {}
    for entity in graph.entities:
        if entity.id.startswith("entity:"):
            by_span[entity.evidence_ids[0]] = entity.id
    for entity in graph.entities:
        by_span.setdefault(entity.evidence_ids[0], entity.id)
    added = False
    for edge in s2_edges:
        from_anchor = _resolve_span_anchor(document, graph, edge.from_page, edge.from_quote)
        to_anchor = _resolve_span_anchor(document, graph, edge.to_page, edge.to_quote)
        if not from_anchor or not to_anchor:
            continue
        if from_anchor not in by_span or to_anchor not in by_span:
            continue
        rid = content_digest(
            [
                by_span[from_anchor],
                by_span[to_anchor],
                edge.relation_type,
                edge.module,
                edge.edge_id,
            ]
        )
        if rid in relations:
            continue
        relations[rid] = Relation(
            id=rid,
            from_id=by_span[from_anchor],
            to_id=by_span[to_anchor],
            type=edge.relation_type,
            status="INFERRED",
            evidence_ids=list(dict.fromkeys([from_anchor, to_anchor])),
            provenance=edge.provenance,
            agent=edge.module,
            claim_id=edge.claim_id,
            finding_id=edge.finding_id,
            edge_id=edge.edge_id,
            label=edge.label,
        )
        added = True
    if not added:
        return graph
    data = graph.model_dump(exclude={"id", "input_hash", "schema_version"})
    data.update(
        entities=[e.model_dump() for e in entities.values()],
        relations=[r.model_dump() for r in relations.values()],
    )
    digest = content_digest(data)
    return EvidenceGraph(id=digest, input_hash=digest, **data)
