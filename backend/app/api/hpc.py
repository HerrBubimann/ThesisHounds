"""HPC batch job API — submit, track and retrieve SLURM inference runs.

Also exposes the on-demand serve job used by the vLLM provider in HPC mode.
"""

import asyncio
from contextlib import suppress
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from app.llm.errors import LLMError
from app.security.access_control import principal
from app.services.hpc_job_service import HPCJobService

router = APIRouter(prefix="/api/v1/hpc", tags=["HPC batch"])


def _get_hpc(request: Request) -> HPCJobService:
    return request.app.state.runtime.hpc


Dependency = Annotated[HPCJobService, Depends(_get_hpc)]


class HPCJobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    engine: Literal["ollama", "vllm", "magnitude"] = "ollama"
    models: list[str] = Field(default_factory=lambda: ["qwen3:8b"], min_length=1, max_length=10)
    gpu: Literal["none", "v100", "v100x4", "a100"] = "a100"
    time_limit: str = Field(default="01:00:00", min_length=5, max_length=20)
    cpus: int = Field(default=8, ge=1, le=64)
    mem: str = Field(default="32G", min_length=1, max_length=10)
    repeats: int = Field(default=1, ge=1, le=20)
    prompts: str | None = None


@router.get("/config")
async def config_status(service: Dependency):
    """Check whether .env.hpc is configured and SSH login is ready."""
    return {"configured": service.is_configured()}


def _serving(request: Request):
    serving = getattr(request.app.state.runtime.provider, "serving", None)
    if serving is None:
        raise LLMError(409, "HPC_SERVING_NOT_CONFIGURED")
    if "process" not in principal().permissions:
        raise LLMError(403, "MODEL_ACTOR_DENIED")
    return serving


@router.get("/serving")
async def serving_status(request: Request):
    """On-demand cluster model service (embargo-aware; no content)."""
    return request.app.state.runtime.serving_status()


@router.post("/serving/start", status_code=202)
async def serving_start(request: Request):
    """Start the cluster job ahead of an analysis; returns before the model is loaded."""
    serving = _serving(request)
    runtime = request.app.state.runtime
    task = getattr(runtime, "serving_warmup", None)
    if task is None or task.done():

        async def warm():
            async with serving.use():
                pass

        runtime.serving_warmup = asyncio.create_task(warm())
        runtime.serving_warmup.add_done_callback(
            lambda t: t.cancelled() or t.exception()  # failure is visible in the status
        )
    return runtime.serving_status()


@router.post("/serving/stop")
async def serving_stop(request: Request):
    """Release the GPU now (also withdraws a queued warm-up); the next call starts anew."""
    serving = _serving(request)
    runtime = request.app.state.runtime
    if runtime.serving_embargo():
        # Same answer whether or not an AI run is active: no hint during human-first.
        raise LLMError(409, "HPC_SERVING_CONTROL_EMBARGOED")
    warmup = getattr(runtime, "serving_warmup", None)
    warming = warmup is not None and not warmup.done()
    if serving.holders > (1 if warming else 0):
        raise LLMError(409, "HPC_SERVING_IN_USE")
    if warming:
        warmup.cancel()
        with suppress(asyncio.CancelledError, Exception):
            await warmup
    await serving.stop("Manuell beendet; GPU freigegeben.")
    return runtime.serving_status()


@router.get("/jobs")
async def list_jobs(service: Dependency):
    """List all HPC jobs (most recent first)."""
    return service.list_jobs()


@router.post("/jobs", status_code=202)
async def submit_job(payload: HPCJobRequest, service: Dependency):
    """Submit a new SLURM inference batch job."""
    if not service.is_configured():
        raise LLMError(409, "HPC_NOT_CONFIGURED")
    record = await service.submit(
        engine=payload.engine,
        models=payload.models,
        gpu=payload.gpu,
        time_limit=payload.time_limit,
        cpus=payload.cpus,
        mem=payload.mem,
        repeats=payload.repeats,
        prompts=payload.prompts,
    )
    return record.as_dict()


@router.get("/jobs/{job_id}")
async def job_status(job_id: str, service: Dependency):
    """Get current status and log tail for a job."""
    try:
        return service.get(job_id).as_dict()
    except KeyError:
        raise LLMError(404, "HPC_JOB_NOT_FOUND") from None


@router.get("/jobs/{job_id}/results")
async def job_results(job_id: str, service: Dependency):
    """Retrieve parsed results.jsonl and summary.json for a completed job."""
    try:
        return service.results(job_id)
    except KeyError:
        raise LLMError(404, "HPC_JOB_NOT_FOUND") from None


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: str, service: Dependency):
    """Terminate a running job and mark it CANCELLED."""
    try:
        record = await service.cancel(job_id)
        return record.as_dict()
    except KeyError:
        raise LLMError(404, "HPC_JOB_NOT_FOUND") from None


@router.delete("/jobs/{job_id}", status_code=204)
async def delete_job(job_id: str, service: Dependency) -> None:
    """Remove a completed, failed or cancelled job record."""
    try:
        service.delete(job_id)
    except KeyError:
        raise LLMError(404, "HPC_JOB_NOT_FOUND") from None
    except ValueError as exc:
        raise LLMError(409, str(exc)) from None
