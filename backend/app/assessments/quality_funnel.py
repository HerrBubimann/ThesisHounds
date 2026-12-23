"""End-to-end 3-Gate Quality Funnel orchestrator and interception metrics (A4-34).

Chains Gate 1 (Hard Gate) -> Gate 2 (Skeptiker-Gate) -> Standard Rule -> Gate 3 (Synthese-Gate)
strictly inside the existing AssessmentWorkflow + LLMGateway boundaries.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from app.assessments.contracts import (
    Answer,
    FindingState,
    QuestionResult,
    UnifiedFinding,
    migrate_unified_finding_v1_to_v2,
    normalize_certainty_v2,
)
from app.assessments.finding_interfaces import (
    MAX_QUOTE_CHARS,
    MAX_SUPPORTING_QUOTES,
    ClaimTracingEntry,
    CockpitFilterPackage,
    S3RawFinding,
)
from app.assessments.gate1 import evaluate_gate1
from app.assessments.gate2 import run_gate2
from app.assessments.gate3 import Gate3Config, run_gate3
from app.assessments.schemas import AssessmentFinding
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway
from app.security.classification import Classification
from app.services.document_store import Document
from app.validation.nli import NLIBackend

MINIMUM_CASES_PER_CATEGORY_RECOMMENDED = 25


def parse_s1_locator(locator_id: str, pages: Mapping[int, str]) -> tuple[int, int, int, str] | None:
    """Parse schicht-1 ``s1:{page}:{start}:{end}`` locators into verified page/quote tuples."""
    parts = locator_id.split(":")
    if len(parts) != 4 or parts[0] != "s1":
        return None
    if not all(p.isdigit() for p in parts[1:]):
        return None
    page, start, end = int(parts[1]), int(parts[2]), int(parts[3])
    text = pages.get(page)
    if text is None or start < 0 or end <= start or end > len(text):
        return None
    return page, start, end, text[start:end]


def _fit(text: str, limit: int) -> str:
    """Bounded transport copy; the complete text stays in the stored layer-1 result."""
    mark = " … [gekürzt, vollständig im Schicht-1-Ergebnis]"
    return text if len(text) <= limit else text[: limit - len(mark)] + mark


def s1_findings_to_s3(
    findings: Iterable[UnifiedFinding | Mapping],
    results: Iterable[QuestionResult | Mapping],
    document: Document,
    *,
    measurements: Mapping[str, float] | None = None,
    style_hint_ids: frozenset[str] = frozenset(),
    ko_trigger_ids: frozenset[str] = frozenset(),
    catalog_version: str = "0.3.1-entwurf",
    s1_gate_model: str = "",
) -> list[S3RawFinding]:
    """Adapt schicht-1 ``S1Run`` (UnifiedFinding + QuestionResult + s1 locators) to S3RawFinding.

    Supports both Pydantic models and raw JSON dicts (e.g. ``s1_finding_with_gate.json``).
    """
    res_by_qid: dict[str, QuestionResult] = {}
    for item in results:
        validated = (
            item if isinstance(item, QuestionResult) else QuestionResult.model_validate(item)
        )
        res_by_qid[validated.question_id] = validated

    meas = measurements or {}
    out: list[S3RawFinding] = []
    for raw_item in findings:
        if isinstance(raw_item, UnifiedFinding):
            f = raw_item
        elif raw_item.get("schema_version", "unified-finding.v1") == "unified-finding.v1":
            # Stored schicht-1 v1 payloads are upgraded losslessly (relevance/certainty split).
            f = migrate_unified_finding_v1_to_v2(dict(raw_item))
        else:
            f = UnifiedFinding.model_validate(raw_item)
        prov = f.provenance[0] if f.provenance else {}
        advisory = bool(prov.get("advisory_only", False))
        qid = f.question_id or str(prov.get("question_id", ""))
        qr = res_by_qid.get(qid) if not advisory else None

        method_raw = str(prov.get("method", "")).upper()
        s1_method: Literal["REGEL", "KI", "KI+REGEL"] | None = (
            "REGEL"
            if method_raw == "REGEL" or f.module == "s1.regel"
            else "KI+REGEL"
            if method_raw == "KI+REGEL" or f.module == "s1.ki_regel"
            else "KI"
            if method_raw == "KI" or f.module == "s1.ki"
            else None
        )

        primary_page: int | None = None
        primary_quote = ""
        supporting: list[dict] = []
        counters: list[dict] = []
        locators = list(f.evidence_ids) or (list(qr.evidence_ids) if qr is not None else [])
        # W1: P2's Gate 2b appends the located counter-evidence as the LAST locator of a
        # REJECTED core "nein" (s1_gate.run_gate2). It is counter-evidence, never the evidence
        # of the "nein" itself.
        challenged_by_2b = prov.get("gate") == "2b" and prov.get("gate_status") == "REJECTED"
        own_locators = locators[:-1] if challenged_by_2b and locators else locators
        for loc in own_locators:
            parsed = parse_s1_locator(loc, document.pages)
            if parsed is None:
                continue
            p, _, _, q = parsed
            # A page-wide measurement span is transported as its literal beginning; the full
            # locator stays in the layer-1 result. One oversized span must never drop layer 1.
            q = q[:MAX_QUOTE_CHARS]
            if primary_page is None:
                primary_page, primary_quote = p, q
            else:
                supporting.append({"page": p, "quote": q})
        if challenged_by_2b and locators:
            parsed = parse_s1_locator(locators[-1], document.pages)
            if parsed is not None:
                counters.append({"page": parsed[0], "quote": parsed[3][:MAX_QUOTE_CHARS]})

        answer = qr.answer if qr is not None else None
        if challenged_by_2b and not advisory:
            # P2 routes only NOT_FULFILLED core answers to 2b and stores UNCLEAR after a counter
            # was found. The original "nein" stays visible; Gate 2 adopts the challenge.
            answer = Answer.NOT_FULFILLED
        if answer is None and not advisory:
            if f.kind == "STRENGTH":
                answer = Answer.FULFILLED
            elif f.kind == "CRITICISM":
                answer = Answer.NOT_FULFILLED
            elif f.verification_status == "NOT_VERIFIABLE":
                answer = Answer.NOT_VERIFIABLE
            elif f.applicability == "NOT_APPLICABLE":
                answer = Answer.NOT_APPLICABLE
            elif f.kind == "QUESTION":
                answer = Answer.UNCLEAR

        is_style = (
            f.style_only or f.module == "s1.palleduhn_stil" or (bool(qid) and qid in style_hint_ids)
        )
        is_preset = f.preset_only or f.module == "s1.preset" or advisory
        is_core = f.is_core_question
        is_exc = (
            False
            if is_core is True
            else True
            if (is_core is False and qid and "-M" not in qid)
            else ("-E" in qid if qid else None)
        )
        claim_type: Literal["TEXT", "ABSENCE", "MEASUREMENT"] = (
            "MEASUREMENT"
            if s1_method == "REGEL" and (qid in meas or not primary_quote)
            else "ABSENCE"
            if answer == Answer.NOT_FULFILLED and not primary_quote
            else "TEXT"
        )
        extraction_quality: Literal["SUFFICIENT", "INCOMPLETE", "UNREADABLE"] = (
            qr.extraction_quality
            if qr is not None
            else ("SUFFICIENT" if document.complete else "INCOMPLETE")
        )
        out.append(
            S3RawFinding(
                finding_id=f.finding_id,
                case_id=document.analysis_id,
                layer="S1",
                module=f.module,
                criterion_ids=list(f.criterion_ids),
                kind=f.kind,
                description=_fit(f.description, 1200),
                rationale=_fit(f.rationale, 1600),
                potential_impact=_fit(f.potential_impact, 600),
                page=primary_page,
                quote=primary_quote,
                supporting_quotes=supporting[:MAX_SUPPORTING_QUOTES],
                counter_quotes=counters,
                claim_type=claim_type,
                question_id="" if advisory else qid,
                is_core_question=is_core,
                is_excellence_question=is_exc,
                is_ko_trigger=qid in ko_trigger_ids,
                s1_answer=answer,
                s1_method=s1_method,
                s1_gate_route=(
                    None
                    if advisory or "gate" not in prov
                    else prov["gate"]
                    if prov["gate"] in {"2a", "2b"}
                    else "NONE"
                ),
                not_verifiable_reason=qr.not_verifiable_reason if qr is not None else "",
                search_scope=list(qr.search_scope) if qr is not None else [],
                absence_reason=_fit(qr.absence_reason if qr is not None else "", 1600)
                or (
                    "Schicht-1-„nein“ ohne eigene Fundstelle; Gate 2b hat einen Gegenbeleg "
                    "lokalisiert."
                    if challenged_by_2b and not primary_quote
                    else ""
                ),
                extraction_quality=extraction_quality,
                preset_only=is_preset,
                style_only=is_style,
                model_id=str(f.versions.model),
                manufacturer=str(
                    prov.get("manufacturer", "deterministic" if s1_method == "REGEL" else "unknown")
                ),
                model_digest=str(f.versions.model),
                prompt_version=str(f.versions.prompt),
                catalog_version=f.versions.catalog or catalog_version,
                rule_version=qr.rule_version if qr is not None else f.versions.rules,
                measurement=meas.get(qid),
                colloquium_hint=_fit(f.colloquium_question, 400),
                extra_provenance={
                    "schicht1_gate_hint": prov.get("gate"),
                    # P2's Gate-2 verdict for routed answers (PASSED/REJECTED/PENDING), A4-35.
                    **(
                        {
                            "schicht1_gate_status": prov["gate_status"],
                            "schicht1_gate_model": s1_gate_model,
                            # V2: P2's 2a rejection stores PARTIAL for a partly carrying quote
                            # and UNCLEAR for a misread one (s1_gate.run_gate2).
                            **(
                                {
                                    "schicht1_gate_verdict": "PARTIAL"
                                    if qr is not None and qr.answer == Answer.PARTIAL
                                    else "MISINTERPRETED"
                                }
                                if prov.get("gate") == "2a" and prov["gate_status"] == "REJECTED"
                                else {}
                            ),
                        }
                        if prov.get("gate") in {"2a", "2b"} and prov.get("gate_status")
                        else {}
                    ),
                    "schicht1_advisory_only": advisory,
                    "schicht1_evidence_ids": locators,
                },
            )
        )
    return out


def assessment_findings_to_s3(
    findings: list[AssessmentFinding],
    document: Document,
    *,
    catalog_version: str = "0.2.0-entwurf",
) -> list[S3RawFinding]:
    """Adapt existing AISecondReviewer findings into S3RawFinding inputs for the 3-gate funnel."""
    out: list[S3RawFinding] = []
    for primary in findings:
        for f in [primary, *primary.supplemental]:
            kind: Literal["STRENGTH", "CRITICISM", "QUESTION", "OBSERVATION"] = (
                "STRENGTH"
                if f.kind == "STRENGTH"
                else "QUESTION"
                if f.kind in {"OPEN_QUESTION", "UNVERIFIABLE"}
                else "CRITICISM"
                if f.kind in {"WEAKNESS", "METHOD_CONCERN", "SOURCE_ISSUE", "FORMAL_ISSUE"}
                else "OBSERVATION"
            )
            # ADR-014: legacy criterion reviewer findings always carry transport label S1
            # (with legacy_origin preserved) so they never leak into adoptable_s2_findings().
            layer: Literal["S1", "S2"] = "S1"
            out.append(
                S3RawFinding(
                    finding_id=f.finding_id,
                    case_id=document.analysis_id,
                    layer=layer,
                    module=f.agent_id,
                    criterion_ids=[f.criterion_id],
                    kind=kind,
                    description=f.description,
                    rationale=f.rationale,
                    page=f.page,
                    quote=f.quote,
                    supporting_quotes=[
                        {"page": p.page, "quote": p.quote} for p in f.supporting_passages
                    ],
                    claim_type="ABSENCE" if f.claim_type == "ABSENCE" else "TEXT",
                    search_scope=[f"page:{p}" for p in f.required_context]
                    if f.required_context
                    else [],
                    absence_reason=(
                        "Abwesenheitsbehauptung erfordert Gegenprüfung."
                        if f.claim_type == "ABSENCE"
                        else ""
                    ),
                    extraction_quality="SUFFICIENT" if document.complete else "INCOMPLETE",
                    model_id=f.model_id,
                    manufacturer=f.manufacturer,
                    model_digest=f.model_digest or "legacy:unknown",
                    prompt_version=str(f.provenance.get("prompt_version", "criterion-review.v4")),
                    catalog_version=catalog_version,
                    colloquium_hint=(f.open_questions or [""])[0],
                    extra_provenance={
                        # Transport label only: the criterion reviewer is neither the layer-1
                        # question catalog nor a layer-2 agent (app.agents.s2).
                        "source": "LEGACY_CRITERION_REVIEWER",
                        "legacy_origin": f.origin,
                        "legacy_verification_status": f.verification_status,
                    },
                )
            )
    return out


ADOPTABLE_S2_STATES = frozenset(
    {"GATE1_PASSED", "GATE2_VERIFIED", "GATE2_CHALLENGED", "GATE2_UNAVAILABLE", "SYNTHESIZED"}
)


# Funnel states that exclude a finding from human adoption, ledger and report (A4-11, A4-17).
BLOCKED_FUNNEL_STATES = frozenset({"GATE1_REJECTED", "GATE2_STOPPED"})


def funnel_states(package: dict | None) -> dict[str, str]:
    """Final Gate 1-3 state per finding ID, including merged duplicates and rejected entries.

    Used to keep legacy criterion-reviewer findings that the quality filter rejected or stopped
    out of decisions, the prose draft and the report. A merged duplicate inherits the state of
    its representative unless it was itself rejected.
    """
    states: dict[str, str] = {}
    protocol = (package or {}).get("audit_protocol") or {}
    for event in protocol.get("verification_events", []):
        if event.get("to_state"):
            states[event["finding_id"]] = event["to_state"]
    for card in (package or {}).get("block_cards", []):
        for entry in card.get("entries", []):
            finding = entry.get("finding") or {}
            state = finding.get("finding_state")
            if not finding.get("finding_id") or not state:
                continue
            states[finding["finding_id"]] = state
            for relation in finding.get("related_findings", []):
                if relation.get("type") == "DUPLICATES":
                    dup = relation.get("finding_id")
                    if dup and states.get(dup) not in BLOCKED_FUNNEL_STATES:
                        states[dup] = state
    for rejected in protocol.get("rejected_entries", []):
        states[rejected["source_finding_id"]] = (
            "GATE2_STOPPED" if rejected.get("rejected_at_gate") == "G2A" else "GATE1_REJECTED"
        )
    return states


def adoptable_s2_findings(package: dict) -> dict[str, dict]:
    """Layer-2 findings a reviewer may adopt: on a Block Card, assessable and not stopped.

    Returns ``finding_id -> {"finding": ..., "block_id": ..., "evidence_certainty": ...}``.
    Challenged/uncertain findings stay adoptable but carry their certainty into the ledger.
    """
    out: dict[str, dict] = {}
    for card in (package or {}).get("block_cards", []):
        for entry in card.get("entries", []):
            finding = entry.get("finding") or {}
            is_legacy = any(
                isinstance(p, dict) and p.get("source") == "LEGACY_CRITERION_REVIEWER"
                for p in (finding.get("provenance") or [])
            )
            if (
                finding.get("layer") == "S2"
                and not is_legacy
                and entry.get("display_group") != "NOT_ASSESSABLE"
                and finding.get("finding_state") in ADOPTABLE_S2_STATES
            ):
                out[finding["finding_id"]] = {
                    "finding": finding,
                    "block_id": card["block_id"],
                    "evidence_certainty": entry.get("evidence_certainty"),
                }
    return out


def suggest_profile_criterion(dhbw_criterion: str, profile_criteria) -> str | None:
    """Display-only suggestion of the profile criterion for a layer-2 finding.

    Not a normative mapping: it only orders the reviewer's choices; nothing is preselected and
    the reviewer decides the assignment. A profile may name the DHBW criteria each of its
    criteria covers; that wins. Otherwise the category decides, and only form (4.x) is "formal":
    outline and argumentation (1.3, 2.3) are content.
    """
    declared = next(
        (c.id for c in profile_criteria if dhbw_criterion in getattr(c, "dhbw_criteria", [])),
        None,
    )
    if declared:
        return declared
    if dhbw_criterion == "2.2":
        category = "methodology"
    elif dhbw_criterion.startswith("3."):
        category = "content"
    elif dhbw_criterion.startswith("4."):
        category = "formal"
    else:
        category = "content"
    return next((c.id for c in profile_criteria if c.category == category), None)


async def run_quality_funnel(
    raw_findings: list[S3RawFinding],
    document: Document,
    *,
    work_type: Literal["PA1", "PA2", "BA"],
    gateway: LLMGateway | None = None,
    runtime_config: RuntimeConfig | None = None,
    budget: CallBudget | None = None,
    graph=None,
    page_map: dict[int, str] | None = None,
    valid_citation_ids: set[str] | None = None,
    local_cache=None,
    known_criteria: set[str] | None = None,
    claim_tracing_entries: Sequence[ClaimTracingEntry] = (),
    nli_backend: NLIBackend | None = None,
    gate3_config: Gate3Config | None = None,
    classification: Classification | None = None,
    catalog_version: str = "0.2.0-entwurf",
    method_version: str = "draft.v1",
    reference_version: str = "empty.v1",
    available: dict | None = None,
    gate2_max_seconds: float | None = None,
) -> CockpitFilterPackage:
    """Execute Gate 1 -> Gate 2 -> Standard Rule -> Gate 3 in one deterministic pipeline."""
    g1 = evaluate_gate1(
        raw_findings,
        document,
        graph=graph,
        page_map=page_map,
        valid_citation_ids=valid_citation_ids,
        local_reference_ids=local_cache.verified_ids(raw_findings) if local_cache else set(),
        known_criteria=known_criteria,
        catalog_version=catalog_version,
        method_version=method_version,
        reference_version=reference_version,
    )
    g1_counts = {
        "passed": sum(f.finding_state == FindingState.GATE1_PASSED for f in g1.findings),
        "rejected": len(g1.rejected_entries),
        "unclear": sum(f.finding_state == FindingState.GATE1_UNCLEAR for f in g1.findings),
        "not_verifiable": sum(
            f.finding_state == FindingState.GATE1_NOT_VERIFIABLE for f in g1.findings
        ),
    }
    if runtime_config is None:
        from app.config import Settings

        # Pydantic Settings accepts _env_file at runtime outside its generated field signature.
        settings_options: dict = {"_env_file": None}
        runtime_config = RuntimeConfig(Settings(**settings_options).config_dir)
    if budget is None:
        budget = CallBudget(runtime_config.limits.max_model_calls, runtime_config.limits.max_tokens)

    g2 = await run_gate2(
        g1,
        document,
        gateway,
        runtime_config,
        budget,
        page_map=page_map,
        nli_backend=nli_backend,
        available=available,
        max_seconds=gate2_max_seconds,
    )
    return await run_gate3(
        g2,
        document,
        work_type=work_type,
        classification=classification or document.classification,
        claim_tracing_entries=claim_tracing_entries,
        page_map=page_map,
        gate3_config=gate3_config,
        gateway=gateway,
        runtime_config=runtime_config,
        budget=budget,
        total_raw_findings=len(raw_findings),
        gate1_counts=g1_counts,
    )


# ------------------------------------------------------------------ A4-34 Interception Metrics


@dataclass(frozen=True)
class FunnelCaseExpectation:
    finding_id: str
    category: Literal[
        "HALLUCINATION",
        "MISINTERPRETATION",
        "OMITTED_CONTEXT",
        "TRUE_HIT",
        "STRENGTH_TRUE",
        "S1_NO_WITH_COUNTER",
        "S1_NO_WITHOUT_COUNTER",
    ]


def wilson_interval(
    successes: int, total: int, *, z: float = 1.96
) -> tuple[float | None, float | None]:
    """95 % Wilson score confidence interval for binomial interception rates (A4-34)."""
    if total <= 0:
        return None, None
    p = successes / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)
    return round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)


def compute_funnel_metrics(
    expectations: list[FunnelCaseExpectation],
    package: CockpitFilterPackage,
    *,
    mocked: bool = True,
) -> dict:
    """Measure per-gate interception rates with honest sample-size bounds (A4-34)."""
    rejected_by_id = {r.source_finding_id: r for r in package.audit_protocol.rejected_entries}
    active_by_id = {
        e.finding.finding_id: e.finding for card in package.block_cards for e in card.entries
    }
    s1_by_qid = {s.question_id: s for s in package.s1_gate_report.answers}

    def bucket(cat: str) -> list[FunnelCaseExpectation]:
        return [e for e in expectations if e.category == cat]

    g1_cases = bucket("HALLUCINATION")
    g1_caught = sum(
        1
        for e in g1_cases
        if e.finding_id in rejected_by_id and rejected_by_id[e.finding_id].rejected_at_gate == "G1"
    )

    g2a_cases = bucket("MISINTERPRETATION")
    g2a_caught = sum(
        1
        for e in g2a_cases
        if e.finding_id in rejected_by_id and rejected_by_id[e.finding_id].rejected_at_gate == "G2A"
    )

    g2b_cases = bucket("OMITTED_CONTEXT") + bucket("S1_NO_WITH_COUNTER")
    g2b_caught = 0
    for e in g2b_cases:
        f = active_by_id.get(e.finding_id)
        if f is not None and normalize_certainty_v2(f.evidence_certainty) == "CHALLENGED":
            g2b_caught += 1
            continue
        if f is not None and f.question_id and f.question_id in s1_by_qid:
            if s1_by_qid[f.question_id].counter_evidence_found:
                g2b_caught += 1

    true_cases = bucket("TRUE_HIT") + bucket("STRENGTH_TRUE") + bucket("S1_NO_WITHOUT_COUNTER")
    true_retained = sum(
        1
        for e in true_cases
        if e.finding_id in active_by_id
        and normalize_certainty_v2(active_by_id[e.finding_id].evidence_certainty)
        == "VERIFIED_INTERPRETED"
    )
    false_stops = sum(1 for e in true_cases if e.finding_id in rejected_by_id)

    def metric_block(hits: int, total: int) -> dict:
        lo, hi = wilson_interval(hits, total)
        return {
            "hits": hits,
            "total": total,
            "rate": round(hits / total, 4) if total else None,
            "wilson_95_ci": [lo, hi],
            "statistically_sufficient": total >= MINIMUM_CASES_PER_CATEGORY_RECOMMENDED,
        }

    return {
        "schema_version": "funnel-metrics.v1",
        "mocked": mocked,
        "minimum_cases_per_category_recommended": MINIMUM_CASES_PER_CATEGORY_RECOMMENDED,
        "gate1_interception": metric_block(g1_caught, len(g1_cases)),
        "gate2a_interception": metric_block(g2a_caught, len(g2a_cases)),
        "gate2b_interception": metric_block(g2b_caught, len(g2b_cases)),
        "true_hit_retention": metric_block(true_retained, len(true_cases)),
        "false_stop_rate": metric_block(false_stops, len(true_cases)),
        "note": (
            "Mock-Synthetiktest belegt Pipeline-Routing und Abfanglogik, nicht reale Modellgüte. "
            "Für belastbare Realmodell-Messungen mind. 25 Fälle je Kategorie (>=100 gesamt)."
        ),
    }
