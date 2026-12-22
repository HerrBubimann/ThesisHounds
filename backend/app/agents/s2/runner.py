"""Run of layer 2 (4 tracks, 9 agents + the existing Methodik-Planner motor).

Plain async function inside ``AssessmentWorkflow`` (ADR-012, no second agent framework). The
agents run in a fixed priority order (supervisor-duty agents first) on one shared, separate call
budget, so budget exhaustion is deterministic and reported as NOT_RUN. One agent failing never
fails the layer or the independent review. Layer 2 reads only the document snapshot, the optional
Phase-2.3 research core and the planner diagnosis; never human inputs or layer-1 results.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Literal

from pydantic import Field, ValidationError

from app.agents.s2.argumentation import (
    CLAIM_TRACING,
    ROTER_FADEN,
    SACHLICHE_ANALYSE,
    claim_tracing,
    roter_faden,
    sachliche_analyse,
)
from app.agents.s2.common import (
    S2_AGENT_SPECS,
    S2_LAYER_VERSION,
    AgentReport,
    AgentStatus,
    S2Context,
    S2GraphEdge,
    Track,
)
from app.agents.s2.literature import (
    AKTUALITAET,
    GEGENPOSITIONEN,
    PFLICHTLITERATUR,
    gegenpositionen,
    literatur_aktualitaet,
    pflichtliteratur,
)
from app.agents.s2.method import (
    METHODEN_ADVOCATUS,
    METHODIK_PLANNER,
    methoden_advocatus,
    planner_summary,
)
from app.agents.s2.quality import STAERKEN, ZAHLEN_KONSISTENZ, staerken, zahlen_konsistenz
from app.assessments.contracts import UnifiedFinding
from app.assessments.finding_interfaces import ClaimTracingEntry, S2Artifacts, S3RawFinding
from app.llm.errors import LLMError
from app.research.provider_registry import LocalResearchCache
from app.schemas.domain import StrictModel

# Priority order: the three supervisor-duty agents (Claim-Tracing/Sachliche Analyse,
# Pflichtliteratur, Aktualität) first, then the remaining tracks.
logger = logging.getLogger("app.agents.s2")

S2_AGENT_ORDER: tuple[tuple[str, Track], ...] = (
    (CLAIM_TRACING, 1),
    (SACHLICHE_ANALYSE, 1),
    (PFLICHTLITERATUR, 4),
    (AKTUALITAET, 4),
    (ROTER_FADEN, 1),
    (STAERKEN, 3),
    (ZAHLEN_KONSISTENZ, 3),
    (METHODEN_ADVOCATUS, 2),
    (GEGENPOSITIONEN, 4),
)


class BibliographySpan(StrictModel):
    """Text-only classification in this run, independent of actual per-agent retrieval."""

    block_id: str
    page: int
    start: int
    end: int


class S2Run(StrictModel):
    """Stored layer-2 result. Findings enter Gate 1 as ``S3RawFinding`` (interface S3)."""

    schema_version: Literal["s2-run.v1"] = "s2-run.v1"
    bibliography_spans: list[BibliographySpan] = Field(default_factory=list)
    unified_findings: list[UnifiedFinding] = Field(default_factory=list)
    model_validation: Literal["UNVALIDATED"] = "UNVALIDATED"
    mocked: bool = False
    extraction_warnings_present: bool = False
    layer_version: str = S2_LAYER_VERSION
    work_type: Literal["PA1", "PA2", "BA"] = "PA1"
    status: Literal["COMPLETED", "PARTIAL", "UNAVAILABLE"]
    reason: str = Field(default="", max_length=300)
    model_id: str
    manufacturer: str = ""
    research_core_source: str = ""
    planner: dict = Field(default_factory=dict)
    agents: list[AgentReport] = Field(default_factory=list)
    findings: list[S3RawFinding] = Field(default_factory=list)
    claim_tracing: list[ClaimTracingEntry] = Field(default_factory=list)
    graph_edges: list[S2GraphEdge] = Field(default_factory=list)
    model_calls: int = 0
    budget: dict = Field(default_factory=dict)
    automatic_grade_effect: Literal[False] = False
    notes: list[str] = Field(default_factory=list)

    def artifacts(self) -> S2Artifacts:
        data = {agent.module: agent.artifact for agent in self.agents}
        return S2Artifacts(
            claim_map=self.claim_tracing,
            question_coverage=data.get(CLAIM_TRACING, {}).get("research_question_coverage", {}),
            thread_map=data.get(ROTER_FADEN, {}),
            method_memo=data.get(METHODEN_ADVOCATUS, {}),
            literature={
                key: data.get(key, {}) for key in (PFLICHTLITERATUR, AKTUALITAET, GEGENPOSITIONEN)
            },
            agent_status={agent.module: agent.status for agent in self.agents},
        )


def unavailable_run(model_id: str, reason: str) -> S2Run:
    """Layer 2 could not start (model/role not released, flag combination). Review continues."""
    return S2Run(
        status="UNAVAILABLE",
        reason=reason[:300],
        model_id=model_id,
        notes=["Schicht 2 nicht verfügbar; keine Befunde erzeugt, Prüfung bleibt menschlich."],
    )


# ValueError messages raised by S2Context itself (agent/contract bugs, not model output).
_CONTRACT_ERRORS = (
    "UNVERIFIED_S2_EVIDENCE",
    "UNKNOWN_S2_MODULE",
    "S2_RESERVED_PROVENANCE",
    "S2 finding outside the",
)


def _failure(exc: BaseException) -> tuple[AgentStatus, str]:
    if isinstance(exc, LLMError):
        if exc.status_code == 429:
            # V4: the per-agent call cap is not the shared layer budget.
            if "S2_MODULE_LIMIT" in str(exc.detail):
                return "NOT_RUN", "MODULE_CALL_LIMIT"
            return "NOT_RUN", "BUDGET_EXHAUSTED"
        if exc.status_code == 403:
            # Privacy policy (e.g. RESTRICTED document without approved model): not a failure.
            return "NOT_RUN", "POLICY_BLOCKED_CLASSIFICATION"
        return "FAILED", f"MODEL_CALL_FAILED_{exc.status_code}"
    if isinstance(exc, TimeoutError):
        return "FAILED", "AGENT_TIMEOUT"
    if isinstance(exc, ValidationError):
        return "FAILED", "MODEL_OUTPUT_INVALID"
    if isinstance(exc, ValueError):
        # V4: an internal contract violation is not reported as a model-output problem.
        if str(exc).startswith(_CONTRACT_ERRORS):
            return "FAILED", "AGENT_CONTRACT_VIOLATION"
        return "FAILED", "MODEL_OUTPUT_INVALID"
    if isinstance(exc, OSError):
        return "FAILED", "LOCAL_RESOURCE_ERROR"
    # Unexpected programming error inside one agent; the message is never exposed.
    return "FAILED", "AGENT_INTERNAL_ERROR"


async def run_s2_layer(
    ctx: S2Context,
    *,
    plan_provider: Callable[[], Awaitable[dict | None]],
    cache: LocalResearchCache | None,
    reference_year: int,
    method_checks: Callable[[dict | None], list[dict]] | None = None,
    profile_statuses: dict[str, str] | None = None,
    recent_share_min: float | None = None,
    agent_timeout_seconds: float = 600,
    layer_timeout_seconds: float | None = None,
) -> S2Run:
    layer_end = None if layer_timeout_seconds is None else time.monotonic() + layer_timeout_seconds
    reports: dict[str, AgentReport] = {}
    findings: list[S3RawFinding] = []
    unified: list[UnifiedFinding] = []
    entries: list[ClaimTracingEntry] = []
    plan: dict | None = None

    async def call(module: str, track: Track, operation):
        started = time.monotonic()
        checkpoint = len(ctx.graph_edges)
        result = None
        error_type = "NONE"
        # Long-running agents stop reading before the limit instead of losing all results.
        seconds = agent_timeout_seconds
        if layer_end is not None:
            seconds = min(seconds, max(0.0, layer_end - started))
        ctx.deadline = started + seconds
        try:
            async with asyncio.timeout(seconds):
                result = await operation()
            produced, meta = result[0], result[-1]
            projections = [ctx.unified(f) for f in produced]
            status = meta.get("status", "COMPLETED")
            reason = meta.get("reason", "")
            if status == "COMPLETED" and (
                ctx.discarded.get(module) or meta.get("coverage", {}).get("truncated")
            ):
                status = "PARTIAL"
                reason = (
                    "UNVERIFIED_QUOTES_DISCARDED"
                    if ctx.discarded.get(module)
                    else "CONTEXT_TRUNCATED"
                )
            report = ctx.report(
                module,
                track,
                status,
                produced,
                reason=reason,
                coverage=meta.get("coverage"),
                artifact=meta.get("artifact"),
                duration_seconds=time.monotonic() - started,
            )
            # Bind multi-passage findings to their own edges before publishing them.
            for edge in ctx.graph_edges[checkpoint:]:
                if edge.finding_id or edge.claim_id or edge.relation_type == "USES":
                    continue
                sources = [
                    f
                    for f in produced
                    if f.page == edge.from_page
                    and f.quote == edge.from_quote
                    and any(
                        loc["page"] == edge.to_page and loc["quote"] == edge.to_quote
                        for loc in f.supporting_quotes + f.counter_quotes
                    )
                ]
                if len(sources) == 1:
                    edge.finding_id = sources[0].finding_id
            findings.extend(produced)
            unified.extend(projections)
        except Exception as exc:  # noqa: BLE001 - one agent bug must never cost the other eight
            # CancelledError is a BaseException and still propagates to the workflow cleanup.
            del ctx.graph_edges[checkpoint:]
            status, reason = _failure(exc)
            # V4: the exception class name helps debugging and carries no thesis content.
            error_type = type(exc).__name__
            report = ctx.report(
                module,
                track,
                status,
                [],
                reason=reason,
                duration_seconds=time.monotonic() - started,
            )
            result = None
        reports[module] = report
        # Audit metadata only. Never log the prompt, source passages or failure payload.
        logger.info(
            "s2_agent_run case_id=%s module=%s track=%d status=%s reason=%s error_type=%s "
            "calls=%d findings=%d discarded=%d duration_s=%.4f model=%s",
            ctx.document.analysis_id,
            module,
            track,
            report.status,
            report.reason or "NONE",
            error_type,
            report.model_calls,
            report.findings,
            report.discarded_quotes,
            report.duration_seconds,
            report.model_id,
        )
        return result

    for module, track in S2_AGENT_ORDER:
        if module == CLAIM_TRACING:
            result = await call(module, track, lambda: claim_tracing(ctx))
            if result is not None:
                entries = result[1]
        elif module == SACHLICHE_ANALYSE:
            await call(module, track, lambda e=entries: sachliche_analyse(ctx, e))
            reports[module].coverage["claim_map_available"] = (
                reports[CLAIM_TRACING].status == "COMPLETED"
            )
            reports[module].coverage["claim_map_status"] = reports[CLAIM_TRACING].status
        elif module == PFLICHTLITERATUR:
            await call(module, track, lambda: pflichtliteratur(ctx, cache))
        elif module == AKTUALITAET:
            await call(
                module,
                track,
                lambda: literatur_aktualitaet(
                    ctx, cache, reference_year=reference_year, recent_share_min=recent_share_min
                ),
            )
        elif module == ROTER_FADEN:
            await call(module, track, lambda: roter_faden(ctx))
        elif module == STAERKEN:
            await call(module, track, lambda: staerken(ctx))
        elif module == ZAHLEN_KONSISTENZ:
            await call(module, track, lambda: zahlen_konsistenz(ctx))
        elif module == METHODEN_ADVOCATUS:
            # The planner runs inside the existing review; wait for its diagnosis only here.
            try:
                async with asyncio.timeout(agent_timeout_seconds):
                    plan = await plan_provider()
            except Exception as exc:  # noqa: BLE001 - V4: a planner bug never costs the layer
                # CancelledError is a BaseException and still reaches the workflow cleanup.
                logger.info(
                    "s2_planner_unavailable case_id=%s error_type=%s",
                    ctx.document.analysis_id,
                    type(exc).__name__,
                )
                plan = {"status": "UNAVAILABLE_REQUIRES_HUMAN", "reason": "PLANNER_UNAVAILABLE"}
            await call(
                module,
                track,
                lambda p=plan: methoden_advocatus(
                    ctx,
                    p,
                    method_checks(p) if method_checks else [],
                    profile_statuses=profile_statuses,
                ),
            )
        elif module == GEGENPOSITIONEN:
            await call(module, track, lambda: gegenpositionen(ctx, cache))

    planner = planner_summary(plan)
    validated = str(planner.get("status", "")).startswith("VALIDATED")
    planner_spec = S2_AGENT_SPECS[METHODIK_PLANNER]
    agents = [
        AgentReport(
            module=METHODIK_PLANNER,
            track=2,
            status="COMPLETED" if validated else "NOT_RUN",
            reason="" if validated else str(planner.get("reason") or planner.get("status"))[:300],
            prompt_version=planner_spec.prompt_version,
            model_id=((plan or {}).get("routing") or {}).get("model_id", ctx.model_id)
            if validated or (plan and plan.get("model_calls"))
            else "",
            duration_seconds=max(0.0, round(float((plan or {}).get("duration_seconds") or 0.0), 4)),
            model_calls=int((plan or {}).get("model_calls") or 0),
            artifact=planner,
        ),
        *(reports[module] for module, _ in S2_AGENT_ORDER),
    ]
    failed = (
        not ctx.document.complete
        or str(planner.get("status")).endswith("REQUIRES_HUMAN")
        or any(
            r.status in {"FAILED", "PARTIAL"}
            or r.discarded_quotes
            or r.reason
            in {
                "BUDGET_EXHAUSTED",
                "MODULE_CALL_LIMIT",
                "POLICY_BLOCKED_CLASSIFICATION",
                "AGENT_TIMEOUT",
            }
            or r.coverage.get("truncated")
            or r.coverage.get("incomplete_trace")
            for r in agents
        )
    )
    return S2Run(
        work_type=ctx.work_type,
        status="PARTIAL" if failed else "COMPLETED",
        reason=(
            "EXTRACTION_INCOMPLETE"
            if not ctx.document.complete
            else "PARTIAL_AGENT_COVERAGE"
            if failed
            else ""
        ),
        model_id=ctx.model_id,
        manufacturer=ctx.model.manufacturer,
        mocked=ctx.gateway.is_mocked(ctx.model_id),
        extraction_warnings_present=bool(ctx.document.extraction_warnings),
        research_core_source=ctx.research_core_view()["source"],
        planner=planner,
        agents=agents,
        findings=findings,
        bibliography_spans=[
            BibliographySpan(block_id=b.id, page=b.page, start=b.start, end=b.end)
            for b in ctx.structure.blocks
            if b.kind == "BIBLIOGRAPHY"
        ],
        unified_findings=unified,
        claim_tracing=entries,
        graph_edges=list(ctx.graph_edges),
        model_calls=sum(r.model_calls for r in agents),
        budget={
            "max_model_calls": ctx.budget.max_calls,
            "max_tokens": ctx.budget.max_tokens,
            "used_model_calls": ctx.budget.calls,
            "reserved_tokens": ctx.budget.reserved_tokens,
        },
        notes=[
            "Schicht 2 liefert Roh-Befunde; Relevanz, Gate 1-3 und Entscheidung liegen "
            "außerhalb der Agenten.",
            *(
                [f"RESEARCH_CORE_SPANS_DISCARDED:{ctx.research_core_discarded}"]
                if ctx.research_core_discarded
                else []
            ),
        ],
    )
