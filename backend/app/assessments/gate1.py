"""Gate 1 · Hard Gate (100 % Python, 0 LLM calls).

Responsibilities:
- Deterministic quote/page verification (A4-06, A4-07).
- Deterministic Decimal calculation checks (A4-08) and offline citation-ID checks.
- S1 absence ("nein" without quote) verification via search_scope & extraction_quality (A4-10).
- Versioned deterministic relevance assignment via ``relevance_rules.py`` (A4-09).
- Routing: HIGH, STRENGTH, and S1 core-question NOT_FULFILLED -> Gate 2; MEDIUM/LOW -> Gate 3.
- Non-finding audit protocol entries for rejected findings (A4-11).
- Bounded quote re-verification helper for Gate 3 & Prose Drafter (A4-24).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from app.assessments.contracts import (
    Answer,
    EvidenceRef,
    FindingState,
    GateRoute,
    UnifiedFinding,
    VerificationEvent,
    VersionManifest,
    to_legacy_relevance,
    transition_finding,
)
from app.assessments.finding_interfaces import (
    RejectedAuditEntry,
    S1GateStatus,
    S3RawFinding,
)
from app.assessments.provenance import content_digest
from app.assessments.relevance_rules import (
    RELEVANCE_RULES_VERSION,
    assign_relevance,
    infer_block_id,
)
from app.schemas.domain import now
from app.services.document_intelligence import structure_document
from app.services.document_store import Document
from app.validation.evidence_validator import NormalizationCache, check_evidence_tolerant
from app.validation.numeric_checks import verify_calculation_claim

GATE1_VERSION = "gate1-hard.v1"

# Map catalog search scopes to heading keywords for deterministic scope checks (A4-10).
SCOPE_HEADING_HINTS: dict[str, tuple[str, ...]] = {
    "deckblatt": ("deckblatt", "titel", "bachelor", "projektarbeit"),
    "verzeichnisse": ("inhaltsverzeichnis", "abbildungsverzeichnis", "tabellenverzeichnis"),
    "einleitung": (
        "einleitung",
        "introduction",
        "problemstellung",
        "zielsetzung",
        "forschungsfrage",
    ),
    "grundlagen": ("grundlagen", "theorie", "forschungsstand", "begriff"),
    "hauptteil": ("methodik", "methode", "analyse", "ergebnis", "durchführung", "evaluation"),
    "fazit": ("fazit", "zusammenfassung", "conclusion", "diskussion", "ausblick"),
    "literaturverzeichnis": ("literaturverzeichnis", "literatur", "references", "quellen"),
    "anhang": ("anhang", "appendix"),
    "gesamt": (),
}


@dataclass
class Gate1BatchResult:
    findings: list[UnifiedFinding] = field(default_factory=list)
    rejected_entries: list[RejectedAuditEntry] = field(default_factory=list)
    s1_statuses: list[S1GateStatus] = field(default_factory=list)
    events: list[VerificationEvent] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)
    raw_by_id: dict[str, S3RawFinding] = field(default_factory=dict)


@dataclass
class QuoteRecheckResult:
    verified: list[EvidenceRef] = field(default_factory=list)
    verified_by_index: dict[int, EvidenceRef] = field(default_factory=dict)
    failed: list[dict] = field(default_factory=list)
    events: list[VerificationEvent] = field(default_factory=list)
    rejected_entries: list[RejectedAuditEntry] = field(default_factory=list)
    loop_count: int = 1


def _extract_bibliography_tokens(document: Document) -> set[str]:
    """Collect citation keys/DOIs/author-year cues from the located bibliography only.

    A citation ID counts as existing only if it is listed in the thesis' own reference list.
    A mere mention in running text (or an LLM statement) never proves that a source exists;
    without a located bibliography the set stays empty and every cited ID fails closed.
    """
    from app.research.citations import extract_citations

    tokens: set[str] = set()
    entries = extract_citations(document)["entries"]
    full_text = "\n".join(
        " ".join(
            filter(
                None,
                [
                    entry.raw,
                    entry.doi or "",
                    f"[{entry.id}]" if entry.id else "",
                    f"{entry.author} ({entry.year})" if entry.author and entry.year else "",
                ],
            )
        )
        for entry in entries
    )
    for doi in re.findall(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", full_text):
        tokens.add(doi.rstrip(".,;)").casefold())
    for bracket in re.findall(r"\[([A-Za-z0-9_-]{1,30})\]", full_text):
        tokens.add(bracket.casefold())
    for author_year in re.findall(
        r"\b([A-ZÄÖÜ][a-zäöüß]{2,30})\s*\(?(19\d{2}|20\d{2})\)?", full_text
    ):
        tokens.add(f"{author_year[0].casefold()}:{author_year[1]}")
        tokens.add(f"{author_year[0].casefold()} {author_year[1]}")
    return tokens


def _validate_search_scope(
    search_scope: list[str], document: Document, structure
) -> tuple[bool, str]:
    """Verify that every listed S1 search scope refers to pages/sections present in document."""
    if not search_scope:
        return False, "Kein geprüfter Suchbereich für Abwesenheitsfeststellung angegeben."
    if not document.pages:
        return False, "Dokument enthält keine extrahierten Seiten."
    section_titles = [str(s.get("title", "")).casefold() for s in structure.sections]
    all_text_lower = "\n".join(document.pages.values()).casefold()
    valid_pages = set(document.pages)
    for item in search_scope:
        token = item.strip()
        if not token:
            return False, "Leerer Eintrag im Suchbereich."
        low = token.casefold()
        if low in {"gesamt", "all", "full_document"}:
            continue
        if low.startswith("page:") or low.startswith("seite:"):
            num_str = low.split(":", 1)[1].strip()
            if not num_str.isdigit() or int(num_str) not in valid_pages:
                return False, f"Seite '{token}' liegt außerhalb des Dokuments."
            continue
        if low.isdigit():
            if int(low) not in valid_pages:
                return False, f"Seite '{token}' liegt außerhalb des Dokuments."
            continue
        # Match known catalog scopes or actual headings / text occurrences.
        hints = SCOPE_HEADING_HINTS.get(low)
        if hints is not None:
            if not hints:
                continue
            if any(h in title for title in section_titles for h in hints) or any(
                h in all_text_lower for h in hints
            ):
                continue
            # Also allow scope verification when the full document was completely extracted.
            if document.complete:
                continue
            return False, f"Suchbereich '{token}' im unvollständigen Dokument nicht lokalisiert."
        # Generic section/chapter string (e.g. 'reviewed-introduction', 'Kapitel 2').
        if any(low in title for title in section_titles) or low in all_text_lower:
            continue
        if re.match(r"^(?:kapitel|chapter|abschnitt|section|reviewed-)", low) and document.complete:
            continue
        return False, f"Suchbereich '{token}' existiert nicht im Dokument."
    return True, "Suchbereich deterministisch gegen Dokumentstruktur geprüft."


def _determine_route(
    raw: S3RawFinding,
    relevance: str,
    *,
    has_verified_quote: bool,
    is_core: bool = False,
) -> GateRoute:
    """Route critical findings to Gate 2; MEDIUM/LOW go directly to Gate 3."""
    if raw.preset_only or raw.style_only:
        return "DIRECT_GATE_3"
    if raw.layer == "S1" and raw.s1_gate_route is not None:
        # A4-35: for catalog layer-1 answers P2's executor decides the route (gate_route):
        # 2b for a core "nein", 2a for every model "ja", nothing for rule measurements.
        if raw.s1_gate_route == "2a":
            # Without a verified quote Gate 2 marks it unavailable; a "ja" never passes unread.
            return "GATE_2A"
        if raw.s1_gate_route == "2b":
            return "GATE_2AB" if has_verified_quote else "GATE_2B"
        return "DIRECT_GATE_3"
    # A4-10/A4-16: every S1 core-question "nein" (also from deterministic REGEL measurements)
    # must pass the Gate-2b counter-evidence search before the standard rule may count it.
    if raw.layer == "S1" and is_core and raw.s1_answer == Answer.NOT_FULFILLED:
        return "GATE_2AB" if has_verified_quote and raw.s1_method != "REGEL" else "GATE_2B"
    if raw.layer == "S1" and raw.s1_method == "REGEL":
        # Pure deterministic Python measurements do not need an LLM semantic check.
        return "DIRECT_GATE_3"
    if relevance == "STRENGTH":
        return "GATE_2AB"
    if relevance == "HIGH":
        return "GATE_2AB" if has_verified_quote else "GATE_2B"
    return "DIRECT_GATE_3"


def _verify_extra_quote(
    extra: dict,
    document: Document,
    *,
    graph,
    page_map: dict[int, str] | None,
    masked_pages: dict[int, str],
    normalization_cache: NormalizationCache | None = None,
) -> tuple[EvidenceRef | None, str, str]:
    """Gate-1 check of one supporting or counter quote: ``(ref, "", "")`` or a failure."""
    quote = extra.get("quote", "")
    if not quote or not isinstance(extra.get("page"), int):
        return None, "INVALID_EVIDENCE_LOCATION", "Ungültiger Zusatzbeleg."
    chk = check_evidence_tolerant(
        document,
        extra.get("page"),
        quote,
        printed_page=extra.get("printed_page"),
        page_map=page_map,
        masked_pages=masked_pages,
        normalization_cache=normalization_cache,
    )
    if chk.status != "QUOTE_MATCHED":
        return (
            None,
            chk.reason_code or "HALLUCINATED_QUOTE",
            f"Zusatzbeleg fehlgeschlagen: {chk.detail}",
        )
    span_id = (
        graph.anchor(chk.pdf_page, quote)
        if graph is not None and chk.match_mode == "EXACT"
        else None
    ) or f"p{chk.pdf_page}:{chk.start}-{chk.end}"
    return (
        EvidenceRef(
            span_id=span_id,
            pdf_page=chk.pdf_page,
            printed_page=chk.printed_page,
            start=chk.start,
            end=chk.end,
            quote=quote,
            match_mode=chk.match_mode,  # type: ignore[arg-type]
            reliable_extraction=True,
        ),
        "",
        "",
    )


def _make_rejection(
    raw: S3RawFinding,
    *,
    gate: str,
    reason_code: str,
    reason_detail: str,
    rule_version: str,
) -> RejectedAuditEntry:
    digest = content_digest([raw.finding_id, gate, reason_code, reason_detail])[:16]
    return RejectedAuditEntry(
        audit_entry_id=f"audit:{digest}",
        source_finding_id=raw.finding_id,
        layer=raw.layer,
        module=raw.module,
        criterion_ids=list(raw.criterion_ids),
        question_id=raw.question_id,
        rejected_at_gate=gate,  # type: ignore[arg-type]
        reason_code=reason_code,  # type: ignore[arg-type]
        reason_detail=reason_detail,
        claimed_page=raw.page,
        rule_version=rule_version,
        timestamp=now().isoformat(),
    )


def evaluate_gate1(
    raw_findings: list[S3RawFinding],
    document: Document,
    *,
    graph=None,
    page_map: dict[int, str] | None = None,
    valid_citation_ids: set[str] | None = None,
    local_reference_ids: set[str] | None = None,
    known_criteria: set[str] | None = None,
    catalog_version: str = "0.2.0-entwurf",
    method_version: str = "draft.v1",
    reference_version: str = "empty.v1",
) -> Gate1BatchResult:
    """Run Gate 1 deterministically over all S1 and S2 raw findings (0 LLM calls)."""
    result = Gate1BatchResult()
    structure = structure_document(document)
    doc_hash = document.source_sha256 or document.digest or content_digest(document.pages)
    graph_id = graph.id if graph is not None else f"doc:{doc_hash[:24]}"
    extractor_ver = (
        graph.extractor_version
        if graph is not None
        else (document.extraction_version or "document-structure.v1")
    )
    bib_tokens = (
        {t.casefold() for t in valid_citation_ids}
        if valid_citation_ids is not None
        else _extract_bibliography_tokens(document)
    )
    from app.services.context_management import pseudonymize_identity_headers

    masked_doc, masked_spans = pseudonymize_identity_headers(document)
    masked_pages = masked_doc.pages if masked_spans else {}
    # V6: normalize every page at most once per batch, not on every quote miss.
    norm_cache: NormalizationCache = {}
    doc_extraction_ok = bool(
        document.complete and document.pages and not document.extraction_warnings
    )
    seen_ids: set[str] = set()

    for raw in raw_findings:
        if raw.finding_id in seen_ids:
            result.notices.append(f"DUPLICATE_RAW_FINDING_ID_SKIPPED:{raw.finding_id}")
            continue
        seen_ids.add(raw.finding_id)
        result.raw_by_id[raw.finding_id] = raw

        extraction_ok = doc_extraction_ok and raw.extraction_quality == "SUFFICIENT"
        rel_decision = assign_relevance(raw, extraction_ok=extraction_ok)
        block_id = infer_block_id(raw.criterion_ids, raw.question_id, raw.block_id)
        is_core = (
            raw.is_core_question
            if raw.is_core_question is not None
            else ("-K" in raw.question_id if raw.question_id else None)
        )
        is_exc = (
            raw.is_excellence_question
            if raw.is_excellence_question is not None
            else (
                "-E" in raw.question_id
                or (
                    raw.is_core_question is False
                    and bool(raw.question_id)
                    and "-M" not in raw.question_id
                )
            )
            if raw.question_id
            else False
        )

        # Build UnifiedFinding v2 starting strictly in RAW state (A4-02).
        finding = UnifiedFinding(
            **raw.unified_fields(),
            schema_version="unified-finding.v2",
            finding_id=raw.finding_id,
            case_id=raw.case_id,
            version=1,
            criterion_ids=list(raw.criterion_ids),
            layer=raw.layer,
            module=raw.module,
            kind=raw.kind,
            description=raw.description,
            rationale=raw.rationale,
            potential_impact=raw.potential_impact,
            relevance=to_legacy_relevance(rel_decision.relevance),
            scientific_relevance=rel_decision.relevance,
            relevance_rule_id=rel_decision.rule_id,
            relevance_rule_version=rel_decision.rule_version,
            evidence_certainty="UNCERTAIN",
            certainty_reason="Gate 1 Prüfung ausstehend.",
            uncertainties=["RELEVANCE_FALLBACK_APPLIED"] if rel_decision.fallback_applied else [],
            applicability=(
                "NOT_APPLICABLE" if raw.s1_answer == Answer.NOT_APPLICABLE else "APPLICABLE"
            ),
            verification_status="PENDING",
            question_id=raw.question_id,
            is_core_question=is_core,
            preset_only=raw.preset_only,
            style_only=raw.style_only,
            block_id=block_id,
            provenance=[
                {
                    **raw.extra_provenance,
                    "layer": raw.layer,
                    "module": raw.module,
                    "model_id": raw.model_id,
                    "manufacturer": raw.manufacturer,
                    "model_digest": raw.model_digest,
                    "prompt_version": raw.prompt_version,
                    "catalog_version": raw.catalog_version or catalog_version,
                    "document_hash": doc_hash,
                    "relevance_rule_id": rel_decision.rule_id,
                    "relevance_rule_version": rel_decision.rule_version,
                }
            ],
            versions=VersionManifest(
                document=doc_hash,
                catalog=raw.catalog_version or catalog_version,
                graph=graph_id,
                extractor=extractor_ver,
                model=raw.model_digest or raw.model_id,
                prompt=raw.prompt_version or "unknown",
                rules=f"{GATE1_VERSION}+{RELEVANCE_RULES_VERSION}",
                method_profiles=method_version,
                reference_library=reference_version,
            ),
            colloquium_question=raw.colloquium_hint,
            finding_state=FindingState.RAW,
        )

        # 1. Case & criterion scope verification.
        if raw.case_id != document.analysis_id or (
            known_criteria is not None and not set(raw.criterion_ids) <= known_criteria
        ):
            reason = "Fall-ID oder Kriterium außerhalb des bestätigten Bewertungsumfangs."
            if raw.layer == "S2":
                finding.verification_status = "INVALID"
                finding.evidence_certainty = "NOT_ASSESSABLE"
                finding.certainty_reason = reason
                finding.gate_route = "REJECTED_GATE_1"
                result.events.append(
                    transition_finding(
                        finding,
                        FindingState.GATE1_REJECTED,
                        stage="G1",
                        outcome="REJECTED",
                        reason=reason,
                        verifier_version=GATE1_VERSION,
                    )
                )
                result.rejected_entries.append(
                    _make_rejection(
                        raw,
                        gate="G1",
                        reason_code="SCOPE_MISMATCH",
                        reason_detail=reason,
                        rule_version=rel_decision.rule_version,
                    )
                )
            else:
                finding.verification_status = "UNRESOLVED"
                finding.evidence_certainty = "UNCERTAIN"
                finding.certainty_reason = reason
                finding.gate_route = "UNCLEAR_GATE_1"
                result.events.append(
                    transition_finding(
                        finding,
                        FindingState.GATE1_UNCLEAR,
                        stage="G1",
                        outcome="UNCLEAR",
                        reason=reason,
                        verifier_version=GATE1_VERSION,
                    )
                )
                result.findings.append(finding)
                if raw.question_id:
                    result.s1_statuses.append(
                        S1GateStatus(
                            question_id=raw.question_id,
                            finding_id=raw.finding_id,
                            criterion_id=raw.criterion_ids[0],
                            original_answer=raw.s1_answer or Answer.UNCLEAR,
                            effective_answer=Answer.UNCLEAR,
                            gate="1",
                            status="UNCLEAR",
                            gate_passed=False,
                            is_core_question=bool(is_core),
                            is_excellence_question=bool(is_exc),
                            is_ko_trigger=raw.is_ko_trigger,
                            preset_only=raw.preset_only,
                            style_only=raw.style_only,
                            measurement=raw.measurement,
                            reason=reason,
                            rule_version=rel_decision.rule_version,
                        )
                    )
            continue

        # 2. Extraction completeness / NOT_VERIFIABLE (never treated as defect).
        if not extraction_ok or raw.s1_answer == Answer.NOT_VERIFIABLE:
            reason = (
                raw.not_verifiable_reason
                or "Extraktion unvollständig oder Seite unlesbar: nicht prüfbar ≠ nein."
            )
            finding.verification_status = "NOT_VERIFIABLE"
            finding.evidence_certainty = "NOT_ASSESSABLE"
            finding.certainty_reason = reason
            finding.gate_route = "NOT_VERIFIABLE_GATE_1"
            finding.uncertainties = list(
                dict.fromkeys([*finding.uncertainties, "EXTRACTION_INCOMPLETE_NOT_VERIFIABLE"])
            )
            result.events.append(
                transition_finding(
                    finding,
                    FindingState.GATE1_NOT_VERIFIABLE,
                    stage="G1",
                    outcome="NOT_VERIFIABLE",
                    reason=reason,
                    verifier_version=GATE1_VERSION,
                )
            )
            result.findings.append(finding)
            if raw.layer == "S1" and raw.question_id:
                result.s1_statuses.append(
                    S1GateStatus(
                        question_id=raw.question_id,
                        finding_id=raw.finding_id,
                        criterion_id=raw.criterion_ids[0],
                        original_answer=raw.s1_answer or Answer.NOT_VERIFIABLE,
                        effective_answer=Answer.NOT_VERIFIABLE,
                        gate="1",
                        status="NOT_VERIFIABLE",
                        gate_passed=False,
                        is_core_question=bool(is_core),
                        is_excellence_question=bool(is_exc),
                        is_ko_trigger=False,
                        preset_only=raw.preset_only,
                        style_only=raw.style_only,
                        measurement=raw.measurement,
                        reason=reason,
                        rule_version=rel_decision.rule_version,
                    )
                )
            continue

        # 2b. S1 UNCLEAR without a quote stays honestly UNCLEAR (not a hallucinated quote).
        if raw.layer == "S1" and raw.s1_answer == Answer.UNCLEAR and not raw.quote.strip():
            reason = (
                raw.rationale or "Schicht 1 meldete bereits UNCLEAR ohne Belegstelle; bleibt offen."
            )
            finding.verification_status = "UNRESOLVED"
            finding.evidence_certainty = "UNCERTAIN"
            finding.certainty_reason = reason
            finding.gate_route = "UNCLEAR_GATE_1"
            result.events.append(
                transition_finding(
                    finding,
                    FindingState.GATE1_UNCLEAR,
                    stage="G1",
                    outcome="UNCLEAR",
                    reason=reason,
                    verifier_version=GATE1_VERSION,
                )
            )
            result.findings.append(finding)
            if raw.question_id:
                result.s1_statuses.append(
                    S1GateStatus(
                        question_id=raw.question_id,
                        finding_id=raw.finding_id,
                        criterion_id=raw.criterion_ids[0],
                        original_answer=Answer.UNCLEAR,
                        effective_answer=Answer.UNCLEAR,
                        gate="1",
                        status="UNCLEAR",
                        gate_passed=False,
                        is_core_question=bool(is_core),
                        is_excellence_question=bool(is_exc),
                        is_ko_trigger=False,
                        preset_only=raw.preset_only,
                        style_only=raw.style_only,
                        measurement=raw.measurement,
                        reason=reason,
                        rule_version=rel_decision.rule_version,
                    )
                )
            continue

        # 3. Evidence verification by claim type (TEXT / ABSENCE / MEASUREMENT / RULE N/A).
        failure_code = ""
        failure_detail = ""
        primary_refs: list[EvidenceRef] = []
        counter_refs: list[EvidenceRef] = []
        evidence_ids: list[str] = []
        has_verified_quote = False

        if (
            raw.layer == "S1"
            and raw.s1_answer == Answer.NOT_APPLICABLE
            and not raw.quote.strip()
            and raw.s1_method == "REGEL"
        ):
            primary_refs.append(
                EvidenceRef(
                    pdf_page=raw.page,
                    printed_page=raw.printed_page,
                    match_mode="SCOPE_VERIFIED",
                    reliable_extraction=True,
                    note=f"Deterministische Regel-Ausnahme (NOT_APPLICABLE): {raw.rationale}",
                )
            )
        elif raw.claim_type == "ABSENCE" or (
            raw.layer == "S1" and raw.s1_answer == Answer.NOT_FULFILLED and not raw.quote.strip()
        ):
            # A4-10: S1 "nein" without quote requires verified search_scope + absence_reason + rule.
            scope_ok, scope_detail = _validate_search_scope(raw.search_scope, document, structure)
            if (
                not scope_ok
                or not raw.absence_reason.strip()
                or not (raw.rule_version or rel_decision.rule_version)
            ):
                failure_code = "INVALID_SEARCH_SCOPE"
                failure_detail = (
                    scope_detail
                    if not scope_ok
                    else "Abwesenheitsfeststellung erfordert geprüften Suchbereich, "
                    "Begründung und Regelversion."
                )
            else:
                primary_refs.append(
                    EvidenceRef(
                        pdf_page=raw.page,
                        printed_page=raw.printed_page,
                        quote="",
                        match_mode="SCOPE_VERIFIED",
                        reliable_extraction=True,
                        note=f"Geprüfter Suchbereich: {', '.join(raw.search_scope)}; "
                        f"{raw.absence_reason}",
                    )
                )
                finding.uncertainties = list(
                    dict.fromkeys([*finding.uncertainties, "ABSENCE_CLAIM_REQUIRES_COUNTER_CHECK"])
                )
        elif raw.claim_type == "MEASUREMENT" and raw.layer == "S1" and raw.s1_method == "REGEL":
            # Deterministic Python rule measurement; quote optional, page verified if provided.
            if raw.quote.strip():
                chk = check_evidence_tolerant(
                    document,
                    raw.page,
                    raw.quote,
                    printed_page=raw.printed_page,
                    page_map=page_map,
                    masked_pages=masked_pages,
                    normalization_cache=norm_cache,
                )
                if chk.status != "QUOTE_MATCHED":
                    failure_code = chk.reason_code or "HALLUCINATED_QUOTE"
                    failure_detail = chk.detail
                else:
                    span_id = (
                        graph.anchor(chk.pdf_page, raw.quote)
                        if graph is not None and chk.match_mode == "EXACT"
                        else f"p{chk.pdf_page}:{chk.start}-{chk.end}"
                    ) or f"p{chk.pdf_page}:{chk.start}-{chk.end}"
                    primary_refs.append(
                        EvidenceRef(
                            span_id=span_id,
                            pdf_page=chk.pdf_page,
                            printed_page=chk.printed_page,
                            start=chk.start,
                            end=chk.end,
                            quote=raw.quote,
                            match_mode=chk.match_mode,  # type: ignore[arg-type]
                            reliable_extraction=True,
                        )
                    )
                    evidence_ids.append(span_id)
                    has_verified_quote = True
            elif raw.page is not None and raw.page not in document.pages:
                failure_code = "WRONG_PAGE"
                failure_detail = "Messwert verweist auf nicht existierende Seite."
            else:
                primary_refs.append(
                    EvidenceRef(
                        pdf_page=raw.page,
                        printed_page=raw.printed_page,
                        match_mode="SCOPE_VERIFIED",
                        reliable_extraction=True,
                        note="Deterministische Python-Regelmessung.",
                    )
                )
        else:
            # Standard TEXT finding: verify primary quote + page (A4-06, A4-07).
            chk = check_evidence_tolerant(
                document,
                raw.page,
                raw.quote,
                printed_page=raw.printed_page,
                page_map=page_map,
                masked_pages=masked_pages,
                normalization_cache=norm_cache,
            )
            if chk.status != "QUOTE_MATCHED":
                failure_code = chk.reason_code or "HALLUCINATED_QUOTE"
                failure_detail = chk.detail
            else:
                block = structure.locate(chk.pdf_page, raw.quote)
                reliable = block.reliable if block is not None else True
                span_id = (
                    graph.anchor(chk.pdf_page, raw.quote)
                    if graph is not None and chk.match_mode == "EXACT"
                    else None
                ) or f"p{chk.pdf_page}:{chk.start}-{chk.end}"
                primary_refs.append(
                    EvidenceRef(
                        span_id=span_id,
                        pdf_page=chk.pdf_page,
                        printed_page=chk.printed_page,
                        start=chk.start,
                        end=chk.end,
                        quote=raw.quote,
                        match_mode=chk.match_mode,  # type: ignore[arg-type]
                        reliable_extraction=reliable,
                    )
                )
                evidence_ids.append(span_id)
                has_verified_quote = True

            # Verify every supporting quote as well.
            if not failure_code:
                for extra in raw.supporting_quotes:
                    ref, e_code, e_detail = _verify_extra_quote(
                        extra,
                        document,
                        graph=graph,
                        page_map=page_map,
                        masked_pages=masked_pages,
                        normalization_cache=norm_cache,
                    )
                    if ref is None:
                        failure_code, failure_detail = e_code, e_detail
                        break
                    primary_refs.append(ref)
                    evidence_ids.append(ref.span_id)

        # W1: counter quotes are checked for every claim type. Located counter-evidence (e.g.
        # P2's Gate-2b result for a "nein" without own quote) stays visible even when the
        # layer-1 answer itself ends UNCLEAR in Gate 1.
        if not failure_code or raw.layer == "S1":
            for extra in raw.counter_quotes:
                ref, e_code, e_detail = _verify_extra_quote(
                    extra,
                    document,
                    graph=graph,
                    page_map=page_map,
                    masked_pages=masked_pages,
                    normalization_cache=norm_cache,
                )
                if ref is None:
                    if not failure_code:
                        failure_code, failure_detail = e_code, e_detail
                    break
                counter_refs.append(ref)

        # 4. Deterministic Decimal calculation verification (A4-08).
        if not failure_code and raw.calculation is not None:
            page_scope = (
                document.pages.get(primary_refs[0].pdf_page, "")
                if primary_refs and primary_refs[0].pdf_page
                else "\n".join(document.pages.values())
            )
            if raw.module == "s2.zahlen_konsistenz":
                page_scope = "\n".join(ref.quote for ref in primary_refs)
            calc_ok, calc_detail, calc_meta = verify_calculation_claim(
                raw.calculation.operation,
                raw.calculation.operands,
                raw.calculation.claimed_value,
                expected_total=raw.calculation.expected_total,
                tolerance=raw.calculation.tolerance,
                source_text=page_scope,
                require_operands_in_text=raw.calculation.require_operands_in_text,
            )
            finding.provenance[0]["calculation_check"] = {"ok": calc_ok, **calc_meta}
            if not calc_ok:
                failure_code = "CALCULATION_MISMATCH"
                failure_detail = calc_detail

        # 5. Offline literature-ID existence verification.
        if not failure_code and raw.citation_ids:
            missing_cites = [
                c
                for c in raw.citation_ids
                if not (
                    (c in (local_reference_ids or set()))
                    if c.startswith("local:")
                    else c.casefold() in bib_tokens
                )
            ]
            if missing_cites:
                failure_code = "UNKNOWN_CITATION_ID"
                failure_detail = (
                    f"Zitierte Literatur-ID nicht im Dokument/Index belegt: "
                    f"{', '.join(missing_cites)}."
                )

        # 6. Apply Gate 1 outcome.
        if failure_code:
            if raw.layer == "S2":
                finding.verification_status = "INVALID"
                finding.evidence_certainty = "NOT_ASSESSABLE"
                finding.certainty_reason = failure_detail
                finding.gate_route = "REJECTED_GATE_1"
                result.events.append(
                    transition_finding(
                        finding,
                        FindingState.GATE1_REJECTED,
                        stage="G1",
                        outcome="REJECTED",
                        reason=f"{failure_code}: {failure_detail}",
                        verifier_version=GATE1_VERSION,
                    )
                )
                result.rejected_entries.append(
                    _make_rejection(
                        raw,
                        gate="G1",
                        reason_code=failure_code,
                        reason_detail=failure_detail,
                        rule_version=rel_decision.rule_version,
                    )
                )
            else:
                finding.verification_status = "UNRESOLVED"
                finding.evidence_certainty = "UNCERTAIN"
                # Verified counter-evidence stays visible next to the unclear answer (W1).
                finding.counter_evidence = counter_refs
                finding.counter_evidence_ids = list(dict.fromkeys(r.span_id for r in counter_refs))
                finding.certainty_reason = (
                    f"Gate 1 fehlgeschlagen ({failure_code}): {failure_detail}"
                )
                finding.gate_route = "UNCLEAR_GATE_1"
                finding.uncertainties = list(
                    dict.fromkeys([*finding.uncertainties, f"GATE1_{failure_code}"])
                )
                result.events.append(
                    transition_finding(
                        finding,
                        FindingState.GATE1_UNCLEAR,
                        stage="G1",
                        outcome="UNCLEAR",
                        reason=f"{failure_code}: {failure_detail}",
                        verifier_version=GATE1_VERSION,
                    )
                )
                result.findings.append(finding)
                if raw.question_id:
                    result.s1_statuses.append(
                        S1GateStatus(
                            question_id=raw.question_id,
                            finding_id=raw.finding_id,
                            criterion_id=raw.criterion_ids[0],
                            original_answer=raw.s1_answer or Answer.UNCLEAR,
                            effective_answer=Answer.UNCLEAR,
                            gate="1",
                            status="UNCLEAR",
                            gate_passed=False,
                            is_core_question=bool(is_core),
                            is_excellence_question=bool(is_exc),
                            is_ko_trigger=False,
                            preset_only=raw.preset_only,
                            style_only=raw.style_only,
                            measurement=raw.measurement,
                            reason=f"Gate 1: {failure_detail}",
                            rule_version=rel_decision.rule_version,
                        )
                    )
            continue

        # Gate 1 PASSED.
        finding.counter_evidence = counter_refs
        finding.counter_evidence_ids = list(dict.fromkeys(r.span_id for r in counter_refs))
        finding.primary_evidence = primary_refs
        finding.evidence_ids = list(dict.fromkeys(evidence_ids))
        route = _determine_route(
            raw,
            rel_decision.relevance,
            has_verified_quote=has_verified_quote,
            is_core=bool(is_core),
        )
        finding.gate_route = route
        is_absence_claim = raw.claim_type == "ABSENCE" or (
            raw.layer == "S1" and raw.s1_answer == Answer.NOT_FULFILLED and not has_verified_quote
        )
        # A failed search never proves absence: absence claims are never VERIFIED_HARD (A4-10).
        is_hard_deterministic = (
            raw.layer == "S1" and raw.s1_method == "REGEL" and not is_absence_claim
        )
        if is_hard_deterministic:
            finding.evidence_certainty = "VERIFIED_HARD"
            finding.verification_status = "SUPPORTED"
            finding.certainty_reason = (
                "Deterministische Python-Prüfung (Gate 1); Fundstelle, Suchbereich oder "
                "Messwert verifiziert."
            )
        elif raw.claim_type == "ABSENCE" or (
            raw.layer == "S1" and raw.s1_answer == Answer.NOT_FULFILLED and not has_verified_quote
        ):
            finding.evidence_certainty = "UNCERTAIN"
            finding.verification_status = "UNRESOLVED"
            finding.certainty_reason = (
                "Suchbereich in Gate 1 geprüft; fehlender Treffer beweist keine Abwesenheit."
            )
        else:
            # Quote match establishes location ONLY — interpretation remains UNCERTAIN until Gate 2.
            finding.evidence_certainty = "UNCERTAIN"
            finding.verification_status = "UNRESOLVED"
            finding.certainty_reason = (
                "Fundstelle deterministisch in Gate 1 lokalisiert (OBSERVED); "
                "Deutung noch nicht durch Gate 2 geprüft."
            )

        result.events.append(
            transition_finding(
                finding,
                FindingState.GATE1_PASSED,
                stage="G1",
                outcome=f"PASSED:{route}",
                reason=f"Gate 1 bestanden; Relevanz={rel_decision.relevance} "
                f"({rel_decision.rule_id}@{rel_decision.rule_version}); Route={route}.",
                verifier_version=GATE1_VERSION,
            )
        )
        result.findings.append(finding)

        if raw.layer == "S1" and raw.question_id:
            routed_to_g2 = route in {"GATE_2A", "GATE_2B", "GATE_2AB"}
            result.s1_statuses.append(
                S1GateStatus(
                    question_id=raw.question_id,
                    finding_id=raw.finding_id,
                    criterion_id=raw.criterion_ids[0],
                    original_answer=raw.s1_answer or Answer.UNCLEAR,
                    effective_answer=raw.s1_answer or Answer.UNCLEAR,
                    gate="2b" if route == "GATE_2B" else ("2a" if routed_to_g2 else "1"),
                    status="PENDING" if routed_to_g2 else "PASSED",
                    gate_passed=not routed_to_g2,
                    is_core_question=bool(is_core),
                    is_excellence_question=bool(is_exc),
                    is_ko_trigger=raw.is_ko_trigger,
                    preset_only=raw.preset_only,
                    style_only=raw.style_only,
                    measurement=raw.measurement,
                    reason=(
                        f"Gate 1 bestanden; weitergeleitet an {route}."
                        if routed_to_g2
                        else "Gate 1 deterministisch bestanden."
                    ),
                    rule_version=rel_decision.rule_version,
                )
            )

    return result


def masked_identity_pages(document: Document) -> dict[int, str]:
    """Offset-preserving masked first-page identity headers (empty when nothing is masked)."""
    from app.services.context_management import pseudonymize_identity_headers

    masked_doc, masked_spans = pseudonymize_identity_headers(document)
    return masked_doc.pages if masked_spans else {}


def recheck_quotes_gate1(
    citations: list[dict],
    document: Document,
    *,
    source_id: str,
    layer: Literal["S1", "S2"] = "S2",
    page_map: dict[int, str] | None = None,
    loop_index: int = 1,
    max_loops: int = 1,
    masked_pages: dict[int, str] | None = None,
    normalization_cache: NormalizationCache | None = None,
) -> QuoteRecheckResult:
    """Bounded Gate-1 re-verification for new quotes from Gate 3 or Prose Drafter (A4-24).

    Never regenerates in a loop: runs at most ``max_loops`` (default 1) deterministic checks.
    Callers that recheck many sentences pass ``masked_pages`` and ``normalization_cache`` so
    the masking and normalization run once per draft (V6).
    """
    if loop_index > max_loops:
        raise ValueError(f"GATE1_RECHECK_LOOP_LIMIT_EXCEEDED:{loop_index}>{max_loops}")
    if masked_pages is None:
        masked_pages = masked_identity_pages(document)
    norm_cache: NormalizationCache = {} if normalization_cache is None else normalization_cache
    out = QuoteRecheckResult(loop_count=loop_index)
    for idx, cite in enumerate(citations):
        page = cite.get("page") or cite.get("pdf_page")
        printed = cite.get("printed_page")
        quote = cite.get("quote", "")
        chk = check_evidence_tolerant(
            document,
            page,
            quote,
            printed_page=printed,
            page_map=page_map,
            masked_pages=masked_pages,
            normalization_cache=norm_cache,
        )
        if chk.status == "QUOTE_MATCHED":
            ref = EvidenceRef(
                span_id=f"p{chk.pdf_page}:{chk.start}-{chk.end}",
                pdf_page=chk.pdf_page,
                printed_page=chk.printed_page,
                start=chk.start,
                end=chk.end,
                quote=quote,
                match_mode=chk.match_mode,  # type: ignore[arg-type]
                reliable_extraction=True,
            )
            out.verified.append(ref)
            out.verified_by_index[idx] = ref
            out.events.append(
                VerificationEvent(
                    finding_id=source_id,
                    finding_version=1,
                    stage="G1_RECHECK",
                    outcome="VERIFIED",
                    verifier_version=GATE1_VERSION,
                    input_hash=content_digest([source_id, idx, ref.model_dump()]),
                    reason=f"Nachprüfung bestanden ({chk.match_mode}, Seite {chk.pdf_page}).",
                    timestamp=now().isoformat(),
                    actor="G1_RECHECK",
                )
            )
        else:
            code = chk.reason_code or "UNVERIFIED_SYNTHESIS_QUOTE"
            out.failed.append({"citation": cite, "reason_code": code, "detail": chk.detail})
            out.events.append(
                VerificationEvent(
                    finding_id=source_id,
                    finding_version=1,
                    stage="G1_RECHECK",
                    outcome="REJECTED",
                    verifier_version=GATE1_VERSION,
                    input_hash=content_digest([source_id, idx, cite, code]),
                    reason=f"Nachprüfung abgelehnt ({code}): {chk.detail}",
                    timestamp=now().isoformat(),
                    actor="G1_RECHECK",
                )
            )
            out.rejected_entries.append(
                RejectedAuditEntry(
                    audit_entry_id=f"audit:recheck:{content_digest([source_id, idx, code])[:14]}",
                    source_finding_id=source_id,
                    layer=layer,
                    module="gate1.recheck",
                    criterion_ids=[],
                    rejected_at_gate="G1_RECHECK",
                    reason_code="UNVERIFIED_SYNTHESIS_QUOTE",
                    reason_detail=chk.detail,
                    claimed_page=page if isinstance(page, int) else None,
                    rule_version=RELEVANCE_RULES_VERSION,
                    timestamp=now().isoformat(),
                )
            )
    return out
