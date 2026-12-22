"""Async subprocess wrapper around infrastructure/scripts/hpc_run.py.

Runs hpc_run.py infer as a managed asyncio subprocess so the FastAPI event
loop is never blocked. Stdout lines are parsed to track the SLURM lifecycle.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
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
_SUBMITTING = re.compile(r"^Reiche Job ein")
_JOB_GONE = re.compile(r"^(?:Job \d+ beendet: |Kein Clusterjob gestartet\.)")
_FEHLER = re.compile(r"^\[FEHLER\]")

_CANCEL_ENDED = re.compile(r"^TH_CANCEL ENDED (\d+|-) (\S+)")

_LOG_LIMIT = 200
_CANCEL_SECONDS = 120.0
_OWN_GROUP: dict = (
    {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    if sys.platform == "win32"
    else {"start_new_session": True}
)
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
    # True once a cluster job may exist whose end the cluster has not confirmed.
    remote_may_be_running: bool = False
    cancel_requested: bool = False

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
            "remote_may_be_running": self.remote_may_be_running,
        }


class HPCJobService:
    def __init__(self) -> None:
        self.records: dict[str, HPCJobRecord] = {}
        self.tasks: dict[str, asyncio.Task] = {}
        self._processes: dict[str, asyncio.subprocess.Process] = {}
        self._cancels: dict[str, asyncio.Task] = {}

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
        """End the cluster job. ``CANCELLED`` means the cluster confirmed that it is gone.

        Without that confirmation the status is ``CANCEL_UNCONFIRMED`` and the call can be
        repeated. Concurrent calls share one attempt.
        """
        record = self.get(job_id)
        attempt = self._cancels.get(job_id)
        if attempt is None or attempt.done():
            if record.status in _TERMINAL and not record.remote_may_be_running:
                return record
            attempt = asyncio.create_task(self._attempt_cancel(record))
            self._cancels[job_id] = attempt
        # A disconnecting client must not interrupt the attempt halfway.
        return await asyncio.shield(attempt)

    async def _attempt_cancel(self, record: HPCJobRecord) -> HPCJobRecord:
        try:
            return await self._cancel(record)
        finally:
            if record.status == "CANCELLING":  # Interrupted: the end is unproven, retry possible.
                record.status = "CANCEL_UNCONFIRMED"
                record.remote_may_be_running = record.run_id is not None

    async def _cancel(self, record: HPCJobRecord) -> HPCJobRecord:
        previous = record.status
        record.cancel_requested, record.status = True, "CANCELLING"
        await self._stop_observer(record.job_id)
        if record.status == "COMPLETED":  # Finished before the request took effect.
            return record
        ended = None
        # The helper prints the run id before it uploads or submits anything.
        if record.run_id:
            record.remote_may_be_running = True
            ended = await self._remote_cancel(record)
            record.remote_may_be_running = ended is None
        if record.remote_may_be_running:
            record.status = "CANCEL_UNCONFIRMED"
            record.error = (
                "Abbruch nicht bestätigt: Der Clusterjob läuft möglicherweise weiter. "
                "Abbruch wiederholen oder auf dem Cluster mit squeue prüfen."
            )
            return record
        record.status = "FAILED" if previous == "FAILED" else "CANCELLED"
        if ended:
            record.log_lines.append(f"Clusterjob beendet, Zustand laut SLURM: {ended}")
        if previous != "FAILED":
            record.error = None
        record.finished_at = _utc_now()
        return record

    async def _stop_observer(self, job_id: str) -> None:
        """Stop the local helper and let its remaining output (run and job id) be read."""
        proc, task = self._processes.get(job_id), self.tasks.get(job_id)
        if proc and proc.returncode is None:
            with suppress(ProcessLookupError):
                proc.terminate()
        if task and not task.done() and proc:
            await asyncio.wait({task}, timeout=5.0)
            if not task.done() and proc.returncode is None:
                with suppress(ProcessLookupError):
                    proc.kill()
        if task and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def _remote_cancel(self, record: HPCJobRecord) -> str | None:
        """Final SLURM state once the cluster no longer lists the job, else None."""
        cmd = [sys.executable, str(HPC_SCRIPT), "cancel", record.run_id]
        if record.slurm_job_id:
            cmd += ["--job-id", record.slurm_job_id]
        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=str(ROOT),
                env=hpc_subprocess_env(),
            )
            output, _ = await asyncio.wait_for(proc.communicate(), timeout=_CANCEL_SECONDS)
        except (OSError, TimeoutError):
            if proc and proc.returncode is None:
                with suppress(ProcessLookupError):
                    proc.kill()
                await proc.wait()
            return None
        lines = output.decode("utf-8", errors="replace").splitlines()
        record.log_lines = [*record.log_lines, *lines][-_LOG_LIMIT:]
        match = next((m for line in lines if (m := _CANCEL_ENDED.match(line))), None)
        if proc.returncode != 0 or match is None:
            return None
        if match.group(1) != "-":
            record.slurm_job_id = match.group(1)
        return match.group(2).upper()

    def delete(self, job_id: str) -> None:
        record = self.get(job_id)
        if record.status not in _TERMINAL or record.remote_may_be_running:
            raise ValueError("Laufenden Job zuerst abbrechen.")
        self._cancels.pop(job_id, None)
        self.records.pop(job_id, None)
        self.tasks.pop(job_id, None)
        self._processes.pop(job_id, None)

    async def close(self) -> None:
        """Stop observing. Cluster jobs keep running; ``hpc_run.py fetch`` can collect them."""
        for attempt in self._cancels.values():
            if not attempt.done():
                attempt.cancel()
                with suppress(asyncio.CancelledError):
                    await attempt
        for job_id, record in list(self.records.items()):
            if record.status not in _TERMINAL:
                record.cancel_requested = True
                await self._stop_observer(job_id)
                if record.status != "COMPLETED":
                    record.remote_may_be_running = record.run_id is not None
                    record.status = (
                        "CANCEL_UNCONFIRMED" if record.remote_may_be_running else "CANCELLED"
                    )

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
                # Unbuffered: run and job id must arrive when printed, or a cancel cannot use them.
                env={**hpc_subprocess_env(), "PYTHONUNBUFFERED": "1"},
                # Ctrl+C on the backend stops the observation, it does not end cluster jobs.
                **_OWN_GROUP,
            )
            self._processes[job_id] = proc
            async for raw in proc.stdout:
                text = raw.decode("utf-8", errors="replace").rstrip()
                record.log_lines.append(text)
                if len(record.log_lines) > _LOG_LIMIT:
                    record.log_lines = record.log_lines[-_LOG_LIMIT:]
                if m := _LAUF.match(text):
                    record.run_id = m.group(1)
                    self._observe(record, "UPLOADING")
                elif _SUBMITTING.match(text):
                    # From here on a job may exist, even if its id never arrives.
                    record.remote_may_be_running = True
                elif _JOB_GONE.match(text):
                    record.remote_may_be_running = False
                elif m := _JOB_SUBMITTED.match(text):
                    record.slurm_job_id = m.group(1)
                    self._observe(record, "SUBMITTED")
                elif _JOB_STATE.match(text) and record.status == "SUBMITTED":
                    self._observe(record, "RUNNING")
                elif _FEHLER.match(text):
                    record.error = text.removeprefix("[FEHLER] ").strip()
            returncode = await proc.wait()
            if returncode == 0:
                record.status = "COMPLETED"
                record.finished_at = _utc_now()
                record.remote_may_be_running = False
                if record.run_id:
                    record.results_path = str(LOCAL_RESULTS / record.run_id)
            elif not record.cancel_requested:
                record.status = "FAILED"
                record.finished_at = _utc_now()
                if not record.error:
                    record.error = f"hpc_run.py beendet mit Exit-Code {returncode}."
        except asyncio.CancelledError:
            # Only the observation ended here; the canceller decides about the cluster job.
            raise
        except Exception as exc:
            record.status = "FAILED"
            record.error = str(exc)
            record.finished_at = _utc_now()

    @staticmethod
    def _observe(record: HPCJobRecord, status: str) -> None:
        if not record.cancel_requested:
            record.status = status
