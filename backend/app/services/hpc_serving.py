"""On-demand vLLM session on the HPC cluster for the existing VLLMProvider.

The session starts the SLURM serve job when a model call needs it, opens the pinned
SSH tunnel to 127.0.0.1:8001, renews the job lease while the model is in use and stops
the job after the configured idle period. It transports no model requests: those stay
in LLMGateway -> VLLMProvider -> PinnedInferenceTransport. A broken connection is
reported and reconnected; there is never a fallback to another model or the mock.

Data boundary: a reachable cluster does not release confidential work. The provider
keeps the PUBLIC pilot registry, profile and document gates unchanged.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import socket
import subprocess  # nosec B404 - fixed argument lists, no shell
import tempfile
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from app.config import Settings
from app.llm.errors import LLMError
from app.llm.model_registry import ModelDefinition

LEASE_SECONDS = 60
STATUS_SECONDS = 60
WATCH_SECONDS = 5
POLL_SECONDS = 5
TUNNEL_READY_SECONDS = 30
RECONNECT_DELAYS = (2, 4, 8, 16, 30)
ACTIVE_STATES = {"PENDING", "CONFIGURING", "RUNNING", "COMPLETING"}

MESSAGES = {
    "OFF": "Modelldienst ist aus und startet automatisch, sobald eine KI-Analyse ihn braucht.",
    "CONNECTING": "Verbinde mit dem HPC-Cluster …",
    "QUEUED": "Der Job wartet auf die GPU.",
    "STARTING": "Job läuft; vLLM und GPU-Speicher werden geprüft.",
    "ATTESTING": "Modellprüfsummen werden auf dem Cluster berechnet.",
    "LOADING": "Modell wird in den GPU-Speicher geladen.",
    "TUNNEL": "SSH-Tunnel zum Rechenknoten wird aufgebaut.",
    "READY": "Modelldienst ist bereit.",
    "RECONNECTING": "Verbindung unterbrochen; der Tunnel wird neu aufgebaut.",
    "STOPPING": "Modelldienst wird beendet.",
    "FAILED": "Modelldienst ist nicht verfügbar.",
}


def _tools():
    try:
        from infrastructure.scripts import hpc_run, hpc_serve
    except ImportError:
        raise LLMError(
            503,
            "HPC-Werkzeuge fehlen. Den HPC-Modus nur nativ aus dem Repository starten "
            "(run_dev.py --inference hpc). [HPC_TOOLS_UNAVAILABLE]",
        ) from None
    return hpc_run, hpc_serve


def _last_json(text: str) -> dict:
    lines = text.strip().splitlines()
    try:
        value = json.loads(lines[-1]) if lines else {}
    except json.JSONDecodeError:
        value = {}
    return value if isinstance(value, dict) else {}


class HPCServingSession:
    """One per backend process; at most one serve job and one tunnel at a time."""

    def __init__(
        self,
        settings: Settings,
        model: ModelDefinition,
        *,
        clock=time.monotonic,
        sleep=asyncio.sleep,
        tools=_tools,
        spawn=subprocess.Popen,
        port_open=None,
        autowatch: bool = True,
    ) -> None:
        if model.serving_artifact is None:
            raise ValueError("HPC_SERVING_REQUIRES_SERVING_ARTIFACT")
        self.settings, self.model = settings, model
        self.clock, self.sleep, self.tools, self.spawn = clock, sleep, tools, spawn
        self.port_open = port_open or self._port_open
        self.idle_seconds = settings.hpc_idle_minutes * 60
        self.phase, self.error = "OFF", None
        self.job_id: str | None = None
        self.node = self.socket = self.model_root = None
        self.attested_files: dict[str, str] | None = None
        self.time_left = self.pending_reason = self.ended_reason = None
        self.holders, self.last_use = 0, clock()
        self._last_lease = self._last_status = float("-inf")
        self._lock = asyncio.Lock()
        self._tunnel: subprocess.Popen | None = None
        self._tunnel_dir: tempfile.TemporaryDirectory | None = None
        self._watcher: asyncio.Task | None = None
        self._closed = False
        self.autowatch = autowatch

    # ------------------------------------------------------------------ status

    @property
    def ready(self) -> bool:
        return self.phase == "READY" and self._tunnel_alive()

    def snapshot(self, *, embargo: bool = False) -> dict:
        """Operational state for the UI; no prompts, documents or model output."""
        if embargo:
            # Human-first: hide job phases and timings that would reveal AI activity.
            failed = self.phase == "FAILED"
            return {
                "enabled": True,
                "embargo": True,
                "phase": "FAILED" if failed else "HIDDEN",
                "message": self.message()
                if failed
                else "Status während der Erstbewertung "
                "verborgen; Fehler werden weiterhin angezeigt.",
            }
        return {
            "enabled": True,
            "embargo": False,
            "phase": self.phase,
            "message": self.message(),
            "error": self.error,
            "job_id": self.job_id,
            "node": self.node,
            "time_left": self.time_left,
            "pending_reason": self.pending_reason,
            "idle_minutes": self.settings.hpc_idle_minutes,
            "model": self.model.name,
            "attested": self.attested_files is not None,
        }

    def message(self) -> str:
        text = MESSAGES[self.phase]
        if self.phase == "QUEUED" and self.pending_reason:
            text += f" SLURM-Grund: {self.pending_reason}."
        if self.phase == "READY":
            text += (
                f" Knoten {self.node}, Restlaufzeit {self.time_left or 'unbekannt'}, "
                f"Ende nach {self.settings.hpc_idle_minutes} min ohne Anfragen."
            )
        if self.phase == "OFF" and self.ended_reason:
            text += f" Zuletzt: {self.ended_reason}"
        if self.phase == "FAILED" and self.error:
            text = f"{text} {self.error}"
        return text

    def unavailable(self) -> LLMError:
        """Status-polling error without job phases (human-first embargo safe)."""
        if self.phase == "FAILED":
            return LLMError(503, self.message())
        return LLMError(
            503,
            "HPC-Modelldienst ist gerade nicht aktiv; er startet automatisch bei Bedarf. "
            "[HPC_SERVING_IDLE]",
        )

    # ------------------------------------------------------------------ usage

    @asynccontextmanager
    async def use(self):
        """Hold the service for one call or a whole run; starts it on demand."""
        self.holders += 1
        try:
            await self.ensure()
            yield
        finally:
            self.holders -= 1
            self.last_use = self.clock()

    async def ensure(self) -> None:
        if self._closed:
            raise LLMError(503, "Backend wird beendet. [HPC_SESSION_CLOSED]")
        if self.ready:
            return
        async with self._lock:
            if self.ready:
                return
            try:
                await self._bring_up()
            except asyncio.CancelledError:
                # Run timeout, cancelled warm-up or shutdown: nobody waits any more. Do not
                # leave a stale QUEUED/LOADING phase; the watcher withdraws a still queued or
                # loading job after the idle period, and the next call re-attaches to it.
                self._stop_tunnel()
                self._reset("OFF", "Start abgebrochen; ein angelaufener Job endet nach Leerlauf.")
                self._start_watcher()
                raise
            except LLMError as exc:
                self._fail(exc.detail)
                raise
            except Exception as exc:  # HpcError, OSError, TimeoutExpired, ...
                self._fail(self._describe(exc))
                raise LLMError(503, self.message()) from None
        self._start_watcher()

    def connection_lost(self) -> None:
        """Called by the provider after a transport error; the watcher reconnects."""
        if self.phase == "READY" and not self._tunnel_alive():
            self.phase = "RECONNECTING"

    async def stop(self, reason: str = "Beendet.") -> None:
        async with self._lock:
            self.phase = "STOPPING"
            self._stop_tunnel()
            job = self.job_id
            if job:
                try:
                    result = await self._call(
                        lambda m, cfg: m.remote(cfg, m.stop_script(cfg))
                    )
                    if _last_json(result).get("result") != "STOPPED":
                        raise LLMError(503, "Cluster hat das Stoppen nicht bestätigt.")
                except Exception as exc:
                    detail = exc.detail if isinstance(exc, LLMError) else self._describe(exc)
                    self.phase = "FAILED"
                    self.error = f"GPU-Freigabe nicht bestätigt: {detail} [HPC_STOP_FAILED]"
                    raise LLMError(503, self.message()) from None
                self.job_id = None
            self.error = None
            self._reset("OFF", reason)

    async def close(self) -> None:
        self._closed = True
        if self._watcher:
            self._watcher.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await self._watcher
        await self.stop("Backend beendet.")

    # ------------------------------------------------------------------ internals

    async def _call(self, action):
        hpc_run, hpc_serve = self.tools()

        def run():
            return action(hpc_serve, hpc_serve.connect())

        try:
            return await asyncio.to_thread(run)
        except hpc_run.HpcError as exc:
            hint = f" {exc.hint.splitlines()[0]}" if exc.hint else ""
            raise LLMError(503, f"{exc.message}{hint}") from None

    async def _status(self) -> dict:
        def run(m, cfg):
            return m.parse_status(m.remote(cfg, m.status_script(cfg)))

        status = await self._call(run)
        self._last_status = self.clock()
        job = status.get("job")
        if job and job["job_id"] == self.job_id:
            self.time_left = job["time_left"] or None
            self.node = job["node"] or self.node
        return status

    def _options(self):
        _, hpc_serve = self.tools()
        hardware = self.model.hardware_requirements
        return hpc_serve.ServeOptions(
            model_name=self.model.name,
            engine_bin=self.settings.hpc_engine_bin,
            model_path=self.settings.hpc_model_path,
            time_limit=self.settings.hpc_time_limit,
            min_free_mib=int(hardware.vram_gib * 1024) if hardware else 20000,
            idle_minutes=self.settings.hpc_idle_minutes,
            startup_timeout=self.settings.hpc_startup_timeout_seconds,
        )

    async def _bring_up(self) -> None:
        self.error = self.ended_reason = None
        self.phase = "CONNECTING" if self.phase != "RECONNECTING" else self.phase
        self._stop_tunnel()
        status = await self._status()
        job = status["job"]
        if job and job["job_id"] != self.job_id:
            # A job from an earlier backend session uses another key; replace it.
            await self._call(lambda m, cfg: m.remote(cfg, m.stop_script(cfg)))
            await self._wait_gone()
            job = None
        if not job or job["slurm_state"] not in ACTIVE_STATES:
            options = self._options()
            token = self.settings.vllm_auth_token.get_secret_value()
            result = await self._call(
                lambda m, cfg: _last_json(m.remote(cfg, m.submit_script(cfg, options, token)))
            )
            if result.get("result") not in {"SUBMITTED", "EXISTS"}:
                raise LLMError(503, "Serve-Job konnte nicht abgeschickt werden. [HPC_SUBMIT]")
            self.job_id = str(result["job_id"])
            self.attested_files = self.socket = self.model_root = None
        queue_deadline = self.clock() + self.settings.hpc_queue_timeout_seconds
        start_deadline = None
        while True:
            status = await self._status()
            job, state = status["job"], status["state"]
            if not job or job["job_id"] != self.job_id:
                last = status["last"]
                reason = (
                    last["reason_text"] or last["reason"]
                    if last and last["job_id"] == self.job_id
                    else "Job ist nicht mehr in der Warteschlange."
                )
                self.job_id = None
                raise LLMError(503, f"Serve-Job beendet: {reason} [HPC_JOB_ENDED]")
            if state and state["phase"] == "FAILED":
                raise LLMError(
                    503, f"{state['reason_text'] or state['reason']} [{state['reason']}]"
                )
            if job["slurm_state"] == "PENDING":
                self.phase, self.pending_reason = "QUEUED", job["pending_reason"]
                if self.clock() > queue_deadline:
                    await self._call(lambda m, cfg: m.remote(cfg, m.stop_script(cfg)))
                    self.job_id = None
                    raise LLMError(
                        503,
                        "Die GPU wurde in der Wartefrist nicht frei; Job zurückgezogen. "
                        "Später erneut versuchen. [HPC_QUEUE_TIMEOUT]",
                    )
            else:
                self.pending_reason = None
                if start_deadline is None:
                    start_deadline = self.clock() + self.settings.hpc_startup_timeout_seconds + 60
                if state and state["phase"] in {"STARTING", "ATTESTING", "LOADING"}:
                    self.phase = state["phase"]
                if state and state["phase"] == "READY":
                    break
                if self.clock() > start_deadline:
                    raise LLMError(503, "vLLM wurde nicht rechtzeitig bereit. [HPC_STARTUP]")
            await self.sleep(POLL_SECONDS)
        attestation = status["attestation"]
        if not attestation or attestation["root"] != state["model_root"]:
            raise LLMError(503, "Die Modellprüfsummen fehlen. [HPC_ATTESTATION_MISSING]")
        self.node, self.socket = state["node"], state["socket"]
        self.model_root, self.attested_files = state["model_root"], attestation["files"]
        await self._open_tunnel()
        self.phase = "READY"
        await self._renew_lease(force=True)

    async def _wait_gone(self) -> None:
        for _ in range(12):
            status = await self._status()
            if not status["job"]:
                return
            await self.sleep(POLL_SECONDS)
        raise LLMError(503, "Ein alter Serve-Job ließ sich nicht beenden. [HPC_STALE_JOB]")

    async def _open_tunnel(self) -> None:
        self.phase = "TUNNEL"
        if self.port_open():
            raise LLMError(
                503,
                "Lokaler Port 8001 ist bereits belegt (anderer Tunnel oder Dienst). "
                "Fremden Prozess beenden und erneut versuchen. [HPC_PORT_BUSY]",
            )

        def write(m, cfg):
            ssh_exe = shutil.which("ssh")
            if ssh_exe is None:
                raise m.hpc_run.HpcError("Programm 'ssh' nicht gefunden.")
            directory = tempfile.TemporaryDirectory(prefix="th-tunnel-")
            path = Path(directory.name) / "ssh_config"
            path.write_text(
                m.tunnel_config(cfg, self.node, self.socket, ssh_exe, path), encoding="utf-8"
            )
            return directory, m.tunnel_command(path, ssh_exe)

        self._tunnel_dir, command = await self._call(write)
        options = {"start_new_session": True} if os.name != "nt" else {}
        self._tunnel = self.spawn(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            **options,
        )
        deadline = self.clock() + TUNNEL_READY_SECONDS
        while self.clock() < deadline:
            if not self._tunnel_alive():
                stderr = b""
                with suppress(Exception):
                    stderr = self._tunnel.stderr.read() if self._tunnel.stderr else b""
                self._stop_tunnel()
                raise LLMError(503, self._tunnel_error(stderr.decode("utf-8", "replace")))
            if self.port_open():
                return
            await self.sleep(0.5)
        self._stop_tunnel()
        raise LLMError(503, "SSH-Tunnel wurde nicht bereit. [HPC_TUNNEL_TIMEOUT]")

    def _tunnel_error(self, stderr: str) -> str:
        if "Host key verification failed" in stderr or "host key is known" in stderr:
            return (
                f"Für Knoten {self.node} ist kein bestätigter Hostschlüssel hinterlegt: "
                f"`hpc_run.py trust --node {self.node} --fingerprint SHA256:...`. "
                "[HPC_NODE_HOST_KEY]"
            )
        if "IDENTIFICATION HAS CHANGED" in stderr:
            return f"Hostschlüssel von {self.node} hat sich geändert. [HPC_HOST_KEY_CHANGED]"
        if "forwarding" in stderr.lower():
            return "Portweiterleitung abgelehnt (Port 8001 belegt?). [HPC_FORWARD_FAILED]"
        return "SSH-Tunnel zum Rechenknoten fehlgeschlagen. [HPC_TUNNEL_FAILED]"

    def _tunnel_alive(self) -> bool:
        return self._tunnel is not None and self._tunnel.poll() is None

    def _stop_tunnel(self) -> None:
        tunnel, self._tunnel = self._tunnel, None
        if tunnel is not None and tunnel.poll() is None:
            tunnel.terminate()
            try:
                tunnel.wait(timeout=5)
            except subprocess.TimeoutExpired:
                tunnel.kill()
                with suppress(Exception):
                    tunnel.wait(timeout=5)
        if tunnel is not None and tunnel.stderr:
            with suppress(Exception):
                tunnel.stderr.close()
        directory, self._tunnel_dir = self._tunnel_dir, None
        if directory is not None:
            with suppress(Exception):
                directory.cleanup()

    @staticmethod
    def _port_open() -> bool:
        with suppress(OSError), socket.create_connection(("127.0.0.1", 8001), timeout=0.5):
            return True
        return False

    async def _renew_lease(self, *, force: bool = False) -> None:
        if not self.job_id or (not force and self.clock() - self._last_lease < LEASE_SECONDS):
            return
        job = self.job_id
        result = await self._call(
            lambda m, cfg: _last_json(m.remote(cfg, m.lease_script(cfg, job)))
        )
        self._last_lease = self.clock()
        if result.get("result") == "GONE":
            raise LLMError(503, "Serve-Job ist nicht mehr aktiv. [HPC_JOB_ENDED]")

    def _start_watcher(self) -> None:
        if self.autowatch and (self._watcher is None or self._watcher.done()):
            self._watcher = asyncio.create_task(self._watch())

    async def _watch(self) -> None:
        attempts, last_error = 0, None  # reconnect attempts since the tunnel dropped
        while self.job_id and not self._closed:
            await self.sleep(WATCH_SECONDS)
            try:
                idle = self.holders == 0 and self.clock() - self.last_use >= self.idle_seconds
                if idle:
                    await self.stop("Nach Leerlauf beendet; GPU freigegeben.")
                    return
                if self.phase in {"READY", "RECONNECTING"} and not self._tunnel_alive():
                    if attempts >= len(RECONNECT_DELAYS):
                        async with self._lock:
                            self._stop_tunnel()
                            self._fail(
                                "Verbindung zum Rechenknoten verloren; Neuaufbau "
                                "fehlgeschlagen. VPN prüfen. [HPC_CONNECTION_LOST]"
                                + (f" Zuletzt: {last_error}" if last_error else "")
                            )
                        return
                    self.phase = "RECONNECTING"
                    await self.sleep(RECONNECT_DELAYS[attempts])
                    attempts += 1
                    try:
                        if not await self._reconnect():
                            return  # job ended or failed; the status says why
                    except LLMError as exc:
                        if self.phase == "FAILED":
                            return
                        last_error = exc.detail
                        continue
                    except Exception as exc:  # retried; reported after the last attempt
                        last_error = self._describe(exc)
                        continue
                    attempts, last_error = 0, None
                    continue
                if self.holders or self.clock() - self.last_use < self.idle_seconds:
                    await self._renew_lease()
                if self.clock() - self._last_status >= STATUS_SECONDS:
                    status = await self._status()
                    if not status["job"] or status["job"]["job_id"] != self.job_id:
                        async with self._lock:
                            self._job_gone(status)
                        return
            except asyncio.CancelledError:
                raise
            except LLMError:
                # Lease/status hiccup: the next round retries; the job keeps serving.
                if self.phase == "FAILED" or not self.job_id:
                    return
            except Exception:  # transient; the next round retries
                pass

    async def _reconnect(self) -> bool:
        """Reopen the tunnel to the job that is already serving; never submits a new one.

        Transient errors (VPN, SSH) propagate and are retried by the watcher with backoff.
        Returns False when the job has ended or failed, which ends the watcher.
        """
        async with self._lock:
            if self.ready:
                return True
            if self._closed or not self.job_id:
                return False
            self._stop_tunnel()
            try:
                status = await self._status()
                job, state = status["job"], status["state"]
                if not job or job["job_id"] != self.job_id:
                    self._job_gone(status)
                    return False
                if not state or state["phase"] != "READY":
                    reason = (
                        f"{state['reason_text'] or state['reason']} [{state['reason']}]"
                        if state and state["phase"] == "FAILED"
                        else "Der Serve-Job meldet keinen Bereitschaftszustand mehr. "
                        "[HPC_JOB_NOT_READY]"
                    )
                    self._fail(reason)
                    return False
                self.node, self.socket = state["node"], state["socket"]
                await self._open_tunnel()
            except BaseException:
                self._stop_tunnel()
                if self.phase != "FAILED":
                    self.phase = "RECONNECTING"
                raise
            self.phase, self.error = "READY", None
            return True

    def _job_gone(self, status: dict) -> None:
        last = status["last"]
        reason = last["reason_text"] if last and last["job_id"] == self.job_id else None
        self._stop_tunnel()
        self.job_id = None
        self._reset("OFF", reason or "Job beendet.")

    def _reset(self, phase: str, reason: str | None) -> None:
        self.phase, self.ended_reason = phase, reason
        self.node = self.socket = self.model_root = self.attested_files = None
        self.time_left = self.pending_reason = None

    def _fail(self, detail: str) -> None:
        self._stop_tunnel()
        self.phase, self.error = "FAILED", detail

    @staticmethod
    def _describe(exc: Exception) -> str:
        if isinstance(exc, subprocess.TimeoutExpired):
            return "Zeitüberschreitung bei der SSH-Verbindung zum Cluster. [HPC_SSH_TIMEOUT]"
        if isinstance(exc, OSError):
            return "Lokaler Prozess für den HPC-Zugang konnte nicht gestartet werden. [HPC_LOCAL]"
        return f"Unerwarteter Fehler im HPC-Zugang ({type(exc).__name__}). [HPC_INTERNAL]"


__all__ = ["HPCServingSession", "MESSAGES"]
