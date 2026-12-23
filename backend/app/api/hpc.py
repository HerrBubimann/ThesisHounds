"""HPC batch job API — submit, track and retrieve SLURM inference runs.

Development-only operator path outside ``LLMGateway`` (synthetic/public prompts only).
The backend acts with the operator's SSH identity, so every value that reaches the
``hpc_run.py`` argv is validated here: no value may start with ``-`` (argparse
option injection such as ``--engine-bin``/``--keep-remote``) and none may carry
control characters. The router is only mounted for ``DEPLOYMENT_MODE=local``.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.llm.errors import LLMError
from app.security.access_control import principal
from app.services.hpc_job_service import HPCJobService

router = APIRouter(prefix="/api/v1/hpc", tags=["HPC batch"])


def _get_hpc(request: Request) -> HPCJobService:
    # Not an effective barrier today: the demo principal always carries every right (SEC-R7).
    if "process" not in principal().permissions:
        raise LLMError(403, "HPC_ACTOR_DENIED")
    return request.app.state.runtime.hpc


Dependency = Annotated[HPCJobService, Depends(_get_hpc)]
# First character alphanumeric: argv values can never be parsed as options.
ModelName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,127}$")]
PromptPath = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.][A-Za-z0-9_./\\-]{0,255}$")]


class HPCJobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    engine: Literal["ollama", "vllm", "magnitude"] = "ollama"
    models: list[ModelName] = Field(
        default_factory=lambda: ["qwen3:8b"], min_length=1, max_length=10
    )
    gpu: Literal["none", "v100", "v100x4", "a100"] = "a100"
    time_limit: str = Field(
        default="01:00:00",
        min_length=5,
        max_length=20,
        pattern=r"^([0-9]+-)?[0-9]{1,2}(:[0-9]{2}){1,2}$",
    )
    cpus: int = Field(default=8, ge=1, le=64)
    mem: str = Field(default="32G", min_length=1, max_length=10, pattern=r"^[0-9]+[KMGT]?$")
    repeats: int = Field(default=1, ge=1, le=20)
    prompts: PromptPath | None = None


@router.get("/config")
async def config_status(service: Dependency):
    """Check whether .env.hpc is configured and SSH login is ready."""
    return {"configured": service.is_configured()}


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
    """End the cluster job.

    ``CANCELLED`` only after the cluster confirmed the end, else ``CANCEL_UNCONFIRMED`` with
    ``remote_may_be_running``.
    """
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
