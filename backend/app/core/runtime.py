import asyncio
import logging
from contextlib import suppress

from app.agents.agent_registry import AgentRegistry
from app.config import Settings
from app.core.configuration import RuntimeConfig
from app.core.execution_engine import ExecutionEngine
from app.core.orchestrator import MasterOrchestrator
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget, LLMGateway
from app.llm.providers.base import LLMProvider
from app.monitoring.resources import loaded_vram_bytes, sample_resources
from app.schemas.domain import AgentStatus, Finding, HumanReview, RunRecord, RunRequest, now
from app.security.access_control import AccessControl
from app.security.audit_service import AuditEvent, AuditService
from app.security.classification import Classification, combine
from app.security.retention_service import purge_orphan_documents
from app.services.document_store import DocumentStore
from app.services.hpc_job_service import HPCJobService
from app.workflows.assessment_workflow import AssessmentWorkflow

logger = logging.getLogger(__name__)


class AnalysisRuntime:
    """Single-process bounded run manager. No queues or state are shared across workers."""

    def __init__(self, settings: Settings, provider: LLMProvider, *, mocked: bool = False):
        self.config = RuntimeConfig(settings.config_dir)
        if settings.inference_mode == "local_pilot":
            self.config.bind_local_pilot(settings)
        self.provider, self.mocked = provider, mocked
        self.provider_key = settings.local_inference_provider
        limits = self.config.limits
        self.gateway = LLMGateway(
            self.config.models,
            {self.provider_key: provider},
            self.config.policy,
            max_parallel=min(
                limits.max_parallel_model_calls, settings.max_concurrent_model_requests
            ),
            sequential_loading=limits.sequential_model_loading,
            capability_records=self.config.capabilities,
            max_queued=self.config.limits.max_queued_model_calls,
            queue_timeout=self.config.limits.model_queue_timeout_seconds,
        )
        self.agents = AgentRegistry(limits)
        self.engine = ExecutionEngine(self.gateway, self.agents, limits)
        self.orchestrator = MasterOrchestrator(self.config, self.gateway, self.agents, self.engine)
        self.store = DocumentStore(settings.document_store_dir)
        purge_orphan_documents(settings.document_store_dir, limits.retention_seconds)
        self.access = AccessControl()
        self.audit = AuditService(settings.document_store_dir.parent / "audit.jsonl")
        self.gateway.audit = self.audit
        self.runs: dict[str, RunRecord] = {}
        self.findings: dict[str, list[Finding]] = {}
        self.tasks: dict[str, asyncio.Task] = {}
        self.budgets: dict[str, CallBudget] = {}
        self.maintenance: asyncio.Task | None = None
        self.assessments = AssessmentWorkflow(settings, self.gateway, self.config)
        self.assessments.legacy_active = lambda: sum(not t.done() for t in self.tasks.values())
        self.hpc = HPCJobService()

    def maintain(self) -> None:
        self.maintenance = asyncio.create_task(self._maintain())

    async def _maintain(self) -> None:
        while True:
            await asyncio.sleep(min(30, self.config.limits.retention_seconds))
            try:
                self.cleanup()
            except Exception as exc:  # noqa: BLE001 - one failed pass must not end retention
                # Kept cases stay due and are retried in the next pass. No path, no content.
                logger.warning("retention_pass_incomplete error_type=%s", type(exc).__name__)

    def cleanup(self, *, make_room: bool = False) -> None:
        """Remove everything that is due; the first failure is raised after the full pass."""
        failure: Exception | None = None
        try:
            self.assessments.cleanup()
        except Exception as exc:  # noqa: BLE001 - raised below
            failure = exc
        completed = sorted(
            (r for r in self.runs.values() if r.finished_at is not None), key=lambda r: r.created_at
        )
        for run in completed:
            expired = (
                now() - run.finished_at
            ).total_seconds() >= self.config.limits.retention_seconds
            full = make_room and len(self.runs) >= self.config.limits.max_retained_runs
            if expired or full:
                try:
                    self.store.remove(run.run_id)
                except OSError as exc:
                    logger.warning(
                        "retention_erasure_failed case_id=%s error_type=%s",
                        run.run_id,
                        type(exc).__name__,
                    )
                    failure = failure or exc
                    continue
                self.runs.pop(run.run_id, None)
                self.findings.pop(run.run_id, None)
                self.tasks.pop(run.run_id, None)
                self.budgets.pop(run.run_id, None)
                self.agents.remove_run(run.run_id)
                self.access.remove(run.run_id)
        if failure is not None:
            raise failure

    def start(self, request: RunRequest) -> RunRecord:
        if self.assessments.settings.inference_mode == "local_pilot":
            raise LLMError(403, "LOCAL_PILOT_USES_ASSESSMENT_WORKFLOW_ONLY")
        defaults = RunRequest()
        if request.task != defaults.task or request.criteria != defaults.criteria:
            raise LLMError(403, "Freie Aufgaben und Kriterien sind im Entwicklungsmodus gesperrt.")
        self.cleanup(make_room=True)
        if (
            sum(not task.done() for task in self.tasks.values())
            + sum(not task.done() for task in self.assessments.tasks.values())
            >= self.config.limits.max_active_runs
        ):
            raise LLMError(429, "Maximale Anzahl aktiver Analysen erreicht.")
        if len(self.runs) >= self.config.limits.max_retained_runs:
            raise LLMError(429, "Run-Speicher ist belegt.")
        if any(not criterion.strip() or len(criterion) > 150 for criterion in request.criteria):
            raise LLMError(422, "Bewertungskriterien müssen 1–150 Zeichen enthalten.")
        run = RunRecord(
            mode=request.mode,
            document_id=request.document_id,
            criteria=request.criteria,
            mocked=self.mocked,
        )
        self.access.create(run.run_id)
        try:
            self.audit.record(AuditEvent(analysis_id=run.run_id, action="CREATE", decision="ALLOW"))
            document = self.store.create_demo(run.run_id)
        except Exception:
            self.access.remove(run.run_id)
            raise
        run.data_classification = document.classification
        run.document_digest = document.digest
        run.model_snapshot = [m.model_dump() for m in self.config.models.enabled()]
        run.execution_snapshot = self.config.limits.model_dump()
        self.runs[run.run_id], self.findings[run.run_id] = run, []
        self.tasks[run.run_id] = asyncio.create_task(self._execute(run, request, document))
        return run

    async def _execute(self, run, request, document) -> None:
        budget = CallBudget(self.config.limits.max_model_calls, self.config.limits.max_tokens)
        self.budgets[run.run_id] = budget
        run.status = "RUNNING"
        started = now()
        sampler = asyncio.create_task(self._sample(run))
        try:
            async with asyncio.timeout(self.config.limits.run_timeout_seconds):
                available = {m.name: m for m in await self.provider.discover()}
                for model in run.model_snapshot:
                    local = available.get(model["name"])
                    model["digest"] = local.digest if local else None
                await self.orchestrator.workflow(
                    run, request, document, budget, self.findings[run.run_id]
                )
            run.status = "WAITING_FOR_REVIEW" if self.findings[run.run_id] else "COMPLETED"
        except asyncio.CancelledError:
            run.status, run.stage = "CANCELLED", "cancelled"
        except TimeoutError:
            run.status, run.error = "FAILED", "Globales Ausführungszeitlimit überschritten."
        except LLMError as exc:
            run.status, run.error = "FAILED", exc.detail
        except Exception:
            # ExceptionGroups/validation errors can contain prompts; store no raw exception.
            run.status, run.error = (
                "FAILED",
                "Analyse fehlgeschlagen. Modellverfügbarkeit, Schema und Budgets prüfen.",
            )
        finally:
            sampler.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await sampler
            run.finished_at = now()
            run.runtime_seconds = (run.finished_at - started).total_seconds()
            run.model_calls, run.tokens = budget.calls, budget.observed_tokens
            run.reserved_tokens, run.unknown_token_calls = (
                budget.reserved_tokens,
                budget.unknown_token_calls,
            )
            values = self.findings[run.run_id]
            run.findings_count = len(values)
            run.validated_count = sum(f.evidence_status == "VALIDATED" for f in values)
            run.unsupported_count = sum(
                f.evidence_status == "REJECTED"
                or any(r.verdict == "UNSUPPORTED" for r in f.reviews)
                for f in values
            )
            run.conflicts_count = sum(f.conflict for f in values)
            for agent in self.agents.for_run(run.run_id):
                if agent.status in {AgentStatus.CREATED, AgentStatus.QUEUED, AgentStatus.RUNNING}:
                    self.agents.transition(agent, AgentStatus.CANCELLED)

    async def _sample(self, run: RunRecord) -> None:
        while True:
            sample = sample_resources()
            try:
                loaded = (await self.provider.resources())["loaded_models"]
                sample["model_vram_bytes"] = loaded_vram_bytes(loaded)
            except LLMError:
                sample["model_vram_bytes"] = None
            run.resource_samples.append(sample)
            run.resource_samples = run.resource_samples[-128:]
            for key in ("cpu_percent", "backend_rss_bytes", "model_vram_bytes"):
                if sample.get(key) is not None:
                    run.resource_peaks[key] = max(run.resource_peaks.get(key, 0), sample[key])
            await asyncio.sleep(2)

    def get(self, run_id: str) -> RunRecord:
        self.access.require(run_id)
        self.cleanup()
        if run_id not in self.runs:
            raise LLMError(404, "Analyse wurde nicht gefunden oder bereits bereinigt.")
        run = self.runs[run_id]
        budget = self.budgets.get(run_id)
        if budget:
            run.model_calls, run.tokens = budget.calls, budget.observed_tokens
            run.reserved_tokens, run.unknown_token_calls = (
                budget.reserved_tokens,
                budget.unknown_token_calls,
            )
        if run.status == "RUNNING":
            run.runtime_seconds = (now() - run.created_at).total_seconds()
        return run

    async def cancel(self, run_id: str) -> RunRecord:
        self.access.require(run_id, "process")
        run = self.get(run_id)
        return await self._cancel(run)

    async def _cancel(self, run: RunRecord) -> RunRecord:
        run_id = run.run_id
        task = self.tasks[run_id]
        if not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            # A task cancelled before its first instruction never enters its finally block.
            if run.status == "QUEUED":
                run.status, run.stage, run.finished_at = "CANCELLED", "cancelled", now()
        return run

    async def close(self) -> None:
        await self.hpc.close()
        await self.assessments.close()
        if self.maintenance:
            self.maintenance.cancel()
            with suppress(asyncio.CancelledError):
                await self.maintenance
        for run_id in list(self.tasks):
            if not self.tasks[run_id].done():
                with suppress(asyncio.CancelledError):
                    await self._cancel(self.runs[run_id])
        for run_id in self.runs:
            try:
                self.store.remove(run_id)
            except OSError as exc:
                # purge_orphan_documents() removes the file at a later start.
                logger.warning(
                    "shutdown_erasure_failed case_id=%s error_type=%s", run_id, type(exc).__name__
                )
        self.runs.clear()
        self.findings.clear()
        self.tasks.clear()
        self.budgets.clear()
        self.agents.records.clear()
        self.access.assignments.clear()

    def human_review(self, run_id: str, finding_id: str, review: HumanReview) -> Finding:
        self.access.require(run_id, "review")
        run = self.get(run_id)
        values = self.findings.get(run_id, [])
        finding = next(
            (f for f in values if f.finding_id == finding_id and f.run_id == run_id), None
        )
        if finding is None:
            raise LLMError(404, "Befund wurde nicht gefunden.")
        if run.status not in {"WAITING_FOR_REVIEW", "COMPLETED"}:
            raise LLMError(409, "Analyse ist noch nicht für die menschliche Prüfung bereit.")
        if review.edited_statement is not None and review.edited_statement != finding.statement:
            finding.original_statement = finding.original_statement or finding.statement
            finding.statement = review.edited_statement
            finding.superseded_reviews.extend(finding.reviews)
            finding.reviews = []
            finding.review_status = "PENDING"
            finding.evidence_status = "NOT_CHECKED"
            finding.evidence_detail = (
                "Befund wurde durch einen Menschen bearbeitet; "
                "vorherige Modellprüfung ist ungültig."
            )
        finding.human_status, finding.human_note = review.decision, review.note
        finding.data_classification = combine(
            finding.data_classification, Classification.RESTRICTED
        )
        run.data_classification = combine(run.data_classification, finding.data_classification)
        if all(f.human_status != "PENDING" for f in values):
            accepted = [f for f in values if f.human_status == "ACCEPTED"]
            # The LLM synthesis is NEVER included in a final report: it is not human-approved.
            run.final_report = "Menschlich freigegebene Befunde\n\n" + "\n\n".join(
                f"{f.category}: {f.statement}\nBeleg (Seite {f.page}): {f.quote}\n"
                f"Prüfstatus: {f.evidence_status}; Konflikt: {f.conflict}"
                for f in accepted
            )
            run.status = "COMPLETED"
        else:
            run.status, run.final_report = "WAITING_FOR_REVIEW", None
        run.validated_count = sum(f.evidence_status == "VALIDATED" for f in values)
        return finding

    async def delete(self, run_id: str) -> None:
        self.access.require(run_id, "delete")
        await self._cancel(self.get(run_id))
        self.audit.record(AuditEvent(analysis_id=run_id, action="DELETE", decision="ALLOW"))
        self.store.remove(run_id)
        self.runs.pop(run_id, None)
        self.findings.pop(run_id, None)
        self.tasks.pop(run_id, None)
        self.budgets.pop(run_id, None)
        self.agents.remove_run(run_id)
        self.access.remove(run_id)

    async def model_status(self) -> list[dict]:
        try:
            local = {m.name: m for m in await self.provider.discover()}
            state = "available"
        except LLMError:
            local, state = {}, "unreachable"
        return [
            {
                **m.model_dump(),
                "inference_engine": m.inference_engine,
                "active_inference_engine": ("MOCK" if self.mocked else self.provider_key.upper())
                if m.provider == self.provider_key
                else None,
                "engine_version_observed": getattr(self.provider, "observed_version", None)
                if m.provider == self.provider_key
                else None,
                "engine_version_source": "SERVER_REPORTED_NOT_REMOTE_ATTESTATION"
                if getattr(self.provider, "observed_version", None)
                and m.provider == self.provider_key
                else "UNMEASURED",
                "availability": "available"
                if m.provider == self.provider_key and m.name in local
                else "not_configured"
                if m.provider != self.provider_key
                else "missing"
                if state == "available"
                else state,
                "digest": local[m.name].digest
                if m.provider == self.provider_key and m.name in local
                else None,
                "digest_scope": "LOCAL_GGUF_ONLY_NOT_REMOTE_ATTESTATION"
                if m.provider == "magnitude"
                else "PROVIDER_MODEL_DIGEST",
            }
            for m in self.config.models.models.values()
        ]

    async def resources(self) -> dict:
        result = {
            **sample_resources(),
            "privacy_mode": self.config.policy.config.mode,
            "active_runs": sum(not t.done() for t in self.tasks.values()),
            "active_agents": sum(
                a.status == AgentStatus.RUNNING for a in self.agents.records.values()
            ),
            "limits": self.config.limits.model_dump(),
            "inference_engine": "MOCK" if self.mocked else self.provider_key.upper(),
            "vram_scope": "Model memory when reported; not GPU total/utilization",
        }
        if self.provider_key in {"vllm", "magnitude"} and any(
            not record.ai_released for record in self.assessments.records.values()
        ):
            result.update(
                loaded_models=[],
                active_requests=None,
                waiting_requests=None,
                kv_cache_usage_fraction=None,
                metrics_status="HUMAN_FIRST_EMBARGO",
                active_runs=None,
                active_agents=None,
            )
            return result
        try:
            result.update(await self.provider.resources())
        except LLMError:
            result.update(loaded_models=[], vram_unavailable=True)
        return result
