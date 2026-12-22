"""Async subprocess wrapper around infrastructure/scripts/hpc_run.py.

Runs hpc_run.py infer as a managed asyncio subprocess so the FastAPI event
loop is never blocked. Stdout lines are parsed to track the SLURM lifecycle.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
HPC_SCRIPT = ROOT / "infrastructure" / "scripts" / "hpc_run.py"
HPC_CONFIG = ROOT / ".env.hpc"
LOCAL_RESULTS = ROOT / "reports" / "hpc"

_LAUF = re.compile(r"^Lauf (\d{8}-\d{6}):")
_JOB_SUBMITTED = re.compile(r"^Job (\d+) abgeschickt\.")
_JOB_STATE = re.compile(r"^\s+Job \d+: (\S+)")
_FEHLER = re.compile(r"^\[FEHLER\]")

_LOG_LIMIT = 200
_TERMINAL = {"COMPLETED", "FAILED", "CANCELLED"}


_SECRET_ENV = re.compile(r"(TOKEN|API_KEY|SECRET|PASSWORD|PASSWD|CREDENTIAL)", re.I)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def require_safe_argv(values: list[str]) -> None:
    """Reject caller values that argparse could read as options or that carry control chars."""
    for value in values:
        if not value or value.startswith("-") or any(ord(c) < 32 for c in value):
            raise ValueError("HPC_ARGUMENT_DENIED")


def hpc_subprocess_env(environ: dict[str, str] | None = None) -> dict[str, str]:
    """The SSH/SLURM helper never inherits inference credentials of the backend.

    ``HPC_*`` settings stay available because ``hpc_run.py`` reads them as overrides.
    """
    source = os.environ if environ is None else environ
    return {
        key: value
        for key, value in source.items()
        if key.upper().startswith("HPC_") or not _SECRET_ENV.search(key)
    }


@dataclass
class HPCJobRecord:
    job_id: str
    engine: str
    models: list[str]
    gpu: str
    time_limit: str
    cpus: int
    mem: str
    repeats: int
    prompts: str | None
    created_at: datetime = field(default_factory=_utc_now)
    finished_at: datetime | None = None
    status: str = "PENDING"
    run_id: str | None = None
    slurm_job_id: str | None = None
    results_path: str | None = None
    log_lines: list[str] = field(default_factory=list)
    error: str | None = None

    def as_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "engine": self.engine,
            "models": self.models,
            "gpu": self.gpu,
            "time_limit": self.time_limit,
            "cpus": self.cpus,
            "mem": self.mem,
            "repeats": self.repeats,
            "prompts": self.prompts,
            "created_at": self.created_at.isoformat(),
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "status": self.status,
            "run_id": self.run_id,
            "slurm_job_id": self.slurm_job_id,
            "results_path": self.results_path,
            "log_tail": self.log_lines[-30:],
            "error": self.error,
        }


class HPCJobService:
    def __init__(self) -> None:
        self.records: dict[str, HPCJobRecord] = {}
        self.tasks: dict[str, asyncio.Task] = {}
        self._processes: dict[str, asyncio.subprocess.Process] = {}

    # ------------------------------------------------------------------
    # Configuration probe
    # ------------------------------------------------------------------

    def is_configured(self) -> bool:
        if not HPC_CONFIG.exists():
            return False
        return any(
            line.strip().startswith("HPC_USER=")
            and len(line.split("=", 1)) == 2
            and line.split("=", 1)[1].strip()
            for line in HPC_CONFIG.read_text(encoding="utf-8").splitlines()
        )

    # ------------------------------------------------------------------
    # Read access
    # ------------------------------------------------------------------

    def get(self, job_id: str) -> HPCJobRecord:
        if job_id not in self.records:
            raise KeyError(job_id)
        return self.records[job_id]

    def list_jobs(self) -> list[dict]:
        return [
            r.as_dict()
            for r in sorted(self.records.values(), key=lambda r: r.created_at, reverse=True)
        ]

    def results(self, job_id: str) -> dict:
        record = self.get(job_id)
        base = {
            "status": record.status,
            "run_id": record.run_id,
            "slurm_job_id": record.slurm_job_id,
        }
        if record.status != "COMPLETED" or not record.results_path:
            return {**base, "summary": {}, "entries": []}
        output_dir = Path(record.results_path) / "output"
        summary: dict = {}
        with suppress(Exception):
            summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
        entries: list = []
        with suppress(Exception):
            for raw in (output_dir / "results.jsonl").read_text(encoding="utf-8").splitlines():
                raw = raw.strip()
                if raw:
                    with suppress(json.JSONDecodeError):
                        entries.append(json.loads(raw))
        return {**base, "summary": summary, "entries": entries}

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def submit(
        self,
        engine: str,
        models: list[str],
        gpu: str,
        time_limit: str,
        cpus: int,
        mem: str,
        repeats: int,
        prompts: str | None = None,
    ) -> HPCJobRecord:
        job_id = str(uuid4())
        record = HPCJobRecord(
            job_id=job_id,
            engine=engine,
            models=models,
            gpu=gpu,
            time_limit=time_limit,
            cpus=cpus,
            mem=mem,
            repeats=repeats,
            prompts=prompts,
        )
        self.records[job_id] = record
        self.tasks[job_id] = asyncio.create_task(self._run(job_id))
        return record

    async def cancel(self, job_id: str) -> HPCJobRecord:
        record = self.get(job_id)
        if record.status in _TERMINAL:
            return record
        proc = self._processes.get(job_id)
        if proc and proc.returncode is None:
            proc.terminate()
            with suppress(Exception):
                await asyncio.wait_for(proc.wait(), timeout=5.0)
        task = self.tasks.get(job_id)
        if task and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        record.status = "CANCELLED"
        record.finished_at = _utc_now()
        return record

    def delete(self, job_id: str) -> None:
        record = self.get(job_id)
        if record.status not in _TERMINAL:
            raise ValueError("Laufenden Job zuerst abbrechen.")
        self.records.pop(job_id, None)
        self.tasks.pop(job_id, None)
        self._processes.pop(job_id, None)

    async def close(self) -> None:
        for job_id in list(self.records):
            if self.records[job_id].status not in _TERMINAL:
                await self.cancel(job_id)

    # ------------------------------------------------------------------
    # Subprocess driver
    # ------------------------------------------------------------------

    async def _run(self, job_id: str) -> None:
        record = self.records[job_id]
        record.status = "CONNECTING"
        cmd = [
            sys.executable,
            str(HPC_SCRIPT),
            "infer",
            "--engine",
            record.engine,
            "--gpu",
            record.gpu,
            "--time",
            record.time_limit,
            "--cpus",
            str(record.cpus),
            "--mem",
            record.mem,
            "--repeats",
            str(record.repeats),
        ]
        if record.models:
            cmd += ["--models", *record.models]
        if record.prompts:
            cmd += ["--prompts", record.prompts]
        try:
            # Defense in depth behind the API schema: no caller value becomes an argv option.
            require_safe_argv(
                [*record.models, record.prompts or "x", record.time_limit, record.mem]
            )
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=str(ROOT),
                env=hpc_subprocess_env(),
            )
            self._processes[job_id] = proc
            async for raw in proc.stdout:
                text = raw.decode("utf-8", errors="replace").rstrip()
                record.log_lines.append(text)
                if len(record.log_lines) > _LOG_LIMIT:
                    record.log_lines = record.log_lines[-_LOG_LIMIT:]
                if m := _LAUF.match(text):
                    record.run_id = m.group(1)
                    record.status = "UPLOADING"
                elif m := _JOB_SUBMITTED.match(text):
                    record.slurm_job_id = m.group(1)
                    record.status = "SUBMITTED"
                elif _JOB_STATE.match(text) and record.status == "SUBMITTED":
                    record.status = "RUNNING"
                elif _FEHLER.match(text):
                    record.error = text.removeprefix("[FEHLER] ").strip()
            returncode = await proc.wait()
            record.finished_at = _utc_now()
            if returncode == 0:
                record.status = "COMPLETED"
                if record.run_id:
                    record.results_path = str(LOCAL_RESULTS / record.run_id)
            elif record.status not in _TERMINAL:
                record.status = "FAILED"
                if not record.error:
                    record.error = f"hpc_run.py beendet mit Exit-Code {returncode}."
        except asyncio.CancelledError:
            record.status = "CANCELLED"
            record.finished_at = _utc_now()
            raise
        except Exception as exc:
            record.status = "FAILED"
            record.error = str(exc)
            record.finished_at = _utc_now()
