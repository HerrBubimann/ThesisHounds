"""Run a batch job on the DHBW Mosbach HPC cluster (SLURM) and fetch its results.

One command does everything (see docs/setup_und_betrieb.md#dhbw-hpc-cluster-batch-workflow):

1. checks that the login host is reachable (Lehre-VPN),
2. sets up SSH key login on first use (asks for the HPC password exactly once),
3. uploads the working tree (tracked and non-ignored files only, never .env files),
4. prepares a Python 3.12 environment in the NFS home from backend/requirements.lock,
5. submits the job with sbatch, waits for it and downloads logs and results
   to reports/hpc/<run-id>/.

Every failure ends with a German error message, a hint what to do, a non-zero exit
code and a desktop notification, so a failed run is never silent.

The cluster forbids long-running server processes; this tool only runs batch jobs
that terminate on their own.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILE = ROOT / ".env.hpc"
LOCK_FILE = ROOT / "backend" / "requirements.lock"
LOCAL_RESULTS = ROOT / "reports" / "hpc"
DEFAULT_HOST = "slurmfront.ai.lehre.mosbach.dhbw.de"
DEFAULT_REMOTE_DIR = "thesishounds"
DEFAULT_KEY = Path.home() / ".ssh" / "thesishounds_hpc_ed25519"
DEFAULT_COMMAND = (
    'python infrastructure/scripts/inspect_inference_hardware.py > "$TH_OUTPUT_DIR/hardware.json"'
)
POLL_SECONDS = 20
MAX_UPLOAD_BYTES = 300 * 1024 * 1024
MAX_CONNECTION_RETRIES = 6
CANCEL_TIMEOUT_SECONDS = 60

# Partition/GRES names as documented in the HPC wiki (home page, "GPU-Jobs").
GPU_PRESETS: dict[str, list[str]] = {
    "none": [],
    "v100": ["--gres=gpu:tesla:1"],
    "v100x4": ["--gres=gpu:tesla:4"],
    "a100": ["--partition=amdcpu", "--gres=gpu:nvidia_a100_80gb_pcie:1"],
}

EXIT_OK = 0
EXIT_JOB_FAILED = 1
EXIT_SETUP_FAILED = 2
EXIT_CANCEL_UNCONFIRMED = 3

_RUN_ID = re.compile(r"^[0-9]{8}-[0-9]{6}$")
_REMOTE_DIR = re.compile(r"^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$")
_USER = re.compile(r"^[A-Za-z0-9._-]+$")
_SLURM_TIME = re.compile(r"^([0-9]+-)?[0-9]{1,2}(:[0-9]{2}){1,2}$")
_MEMORY = re.compile(r"^[0-9]+[KMGT]?$")
_OLLAMA_MODEL = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9._-]+)?(:[A-Za-z0-9._-]+)?$")
_NATIVE_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,255}")
INFER_SCRIPT = "infrastructure/scripts/hpc_ollama_batch.sh"
NATIVE_INFER_SCRIPT = "infrastructure/scripts/hpc_native_batch.py"
DEFAULT_INFER_MODELS = ["qwen3:8b"]


class HpcError(Exception):
    """A failure the user must see, with a concrete hint what to do next."""

    def __init__(self, message: str, hint: str = "", exit_code: int = EXIT_SETUP_FAILED):
        super().__init__(message)
        self.message = message
        self.hint = hint
        self.exit_code = exit_code


@dataclass(frozen=True)
class Config:
    user: str
    host: str = DEFAULT_HOST
    remote_dir: str = DEFAULT_REMOTE_DIR
    key: Path = DEFAULT_KEY

    def target(self) -> str:
        return f"{self.user}@{self.host}"


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


def parse_env_file(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_config(path: Path = CONFIG_FILE, environ: dict[str, str] | None = None) -> dict[str, str]:
    """Values from .env.hpc, overridden by HPC_* environment variables."""
    environ = os.environ if environ is None else environ
    values = parse_env_file(path.read_text(encoding="utf-8")) if path.exists() else {}
    for key in ("HPC_USER", "HPC_HOST", "HPC_REMOTE_DIR", "HPC_SSH_KEY"):
        if environ.get(key):
            values[key] = environ[key]
    return values


def build_config(values: dict[str, str]) -> Config:
    user = values.get("HPC_USER", "")
    if not _USER.match(user):
        raise HpcError(
            "Kein gültiger HPC-Benutzername konfiguriert.",
            "Einmal interaktiv `hpc_run.py setup` ausführen oder HPC_USER in .env.hpc setzen.",
        )
    remote_dir = values.get("HPC_REMOTE_DIR") or DEFAULT_REMOTE_DIR
    if not _REMOTE_DIR.match(remote_dir) or ".." in remote_dir.split("/"):
        raise HpcError(
            f"HPC_REMOTE_DIR '{remote_dir}' ist ungültig.",
            "Einen einfachen Pfad relativ zum Home-Verzeichnis angeben, z. B. 'thesishounds'.",
        )
    key = Path(values["HPC_SSH_KEY"]).expanduser() if values.get("HPC_SSH_KEY") else DEFAULT_KEY
    return Config(
        user=user, host=values.get("HPC_HOST") or DEFAULT_HOST, remote_dir=remote_dir, key=key
    )


def save_user(user: str, path: Path = CONFIG_FILE) -> None:
    lines = (
        path.read_text(encoding="utf-8").splitlines()
        if path.exists()
        else ["# Local HPC settings for infrastructure/scripts/hpc_run.py (never committed)."]
    )
    lines = [line for line in lines if not line.strip().startswith("HPC_USER=")]
    lines.append(f"HPC_USER={user}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Job definition
# ---------------------------------------------------------------------------


def validate_job_options(gpu: str, time_limit: str, cpus: int, mem: str) -> None:
    if gpu not in GPU_PRESETS:
        raise HpcError(f"Unbekannte GPU-Auswahl '{gpu}'.", f"Erlaubt: {', '.join(GPU_PRESETS)}")
    if not _SLURM_TIME.fullmatch(time_limit):
        raise HpcError(
            f"Zeitlimit '{time_limit}' ist ungültig.", "Format HH:MM:SS oder T-HH:MM:SS."
        )
    if cpus < 1:
        raise HpcError("--cpus muss mindestens 1 sein.")
    if not _MEMORY.fullmatch(mem):
        raise HpcError(f"Speicherangabe '{mem}' ist ungültig.", "Beispiele: 16G, 32000M.")


def build_infer_command(
    models: list[str],
    repeats: int,
    prompts: str | None,
    uploaded: list[str],
    *,
    engine: str = "ollama",
    engine_bin: str | None = None,
    model_path: str | None = None,
    seed_config: str | None = None,
    startup_timeout: int = 600,
) -> str:
    """Validate locally before connecting; remote paths refer to provisioned cluster files."""
    if engine not in {"ollama", "vllm", "magnitude"}:
        raise HpcError(f"Unbekannte Inferenz-Engine '{engine}'.")
    if not models or len(models) > 10 or len(set(models)) != len(models):
        raise HpcError("1 bis 10 verschiedene Modelle angeben.", "Beispiel: --models qwen3:8b")
    for model in models:
        pattern = _OLLAMA_MODEL if engine == "ollama" else _NATIVE_MODEL
        if not pattern.fullmatch(model):
            raise HpcError(f"'{model}' ist kein gültiger Modellname.", "z. B. qwen3:8b")
    if not 1 <= repeats <= 20:
        raise HpcError("--repeats muss zwischen 1 und 20 liegen.")
    if not 1 <= startup_timeout <= 3600:
        raise HpcError("--startup-timeout muss zwischen 1 und 3600 Sekunden liegen.")
    if engine == "ollama":
        if engine_bin or model_path or seed_config:
            raise HpcError(
                "--engine-bin, --model-path und --seed-config gelten nur für native Engines."
            )
        if startup_timeout != 600:
            raise HpcError("--startup-timeout gilt nur für vLLM und Magnitude.")
        parts = ["bash", INFER_SCRIPT, ",".join(models), str(repeats)]
    else:
        if len(models) != 1 or not engine_bin:
            raise HpcError("vLLM/Magnitude benötigen genau ein Modell und --engine-bin.")
        if engine == "vllm" and (not model_path or seed_config):
            raise HpcError("vLLM benötigt --model-path und unterstützt kein --seed-config.")
        if engine == "magnitude" and (not seed_config or model_path):
            raise HpcError("Magnitude benötigt --seed-config und unterstützt kein --model-path.")
        for remote_path in (engine_bin, model_path, seed_config):
            if remote_path is not None and (
                not remote_path.startswith(("/", "~/"))
                or any(c in remote_path for c in ("\n", "\r", "\0"))
            ):
                raise HpcError("Clusterpfade müssen absolut sein oder mit ~/ beginnen.")
        parts = [
            "python",
            NATIVE_INFER_SCRIPT,
            "--engine",
            engine,
            "--engine-bin",
            engine_bin,
            "--model",
            models[0],
            "--repeats",
            str(repeats),
            "--startup-timeout",
            str(startup_timeout),
        ]
        if model_path:
            parts += ["--model-path", model_path]
        if seed_config:
            parts += ["--seed-config", seed_config]
    if prompts:
        relative = Path(prompts).as_posix().removeprefix("./")
        if relative not in uploaded:
            raise HpcError(
                f"Prompt-Datei '{prompts}' wird nicht hochgeladen.",
                "Sie muss im Projektordner liegen und darf nicht von .gitignore erfasst sein. "
                "Nur synthetische oder öffentliche Texte verwenden.",
            )
        parts += [relative] if engine == "ollama" else ["--prompts", relative]
    return " ".join(shlex.quote(p) for p in parts)


def build_sbatch_script(
    run_id: str, cfg: Config, command: str, gpu: str, time_limit: str, cpus: int, mem: str
) -> str:
    directives = [
        f"--job-name=thesishounds-{run_id}",
        "--output=slurm.out",
        "--error=slurm.err",
        f"--time={time_limit}",
        f"--cpus-per-task={cpus}",
        f"--mem={mem}",
        *GPU_PRESETS[gpu],
    ]
    header = "\n".join(f"#SBATCH {d}" for d in directives)
    venv = f'"$HOME/{cfg.remote_dir}/venv"'
    return f"""#!/bin/bash
{header}
set -uo pipefail
cd "$SLURM_SUBMIT_DIR/code" || exit 90
source {venv}/bin/activate || exit 91
export TH_OUTPUT_DIR="$SLURM_SUBMIT_DIR/output"
export TH_REMOTE_DIR={shlex.quote(cfg.remote_dir)}
export PYTHONPATH="$SLURM_SUBMIT_DIR/code/backend:$SLURM_SUBMIT_DIR/code"
mkdir -p "$TH_OUTPUT_DIR"
echo "[thesishounds] start $(date -Is) on $(hostname), job $SLURM_JOB_ID"
command -v nvidia-smi >/dev/null && nvidia-smi -L
bash -c {shlex.quote(command)}
rc=$?
echo "[thesishounds] end $(date -Is), exit code $rc"
echo "$rc" > "$SLURM_SUBMIT_DIR/exitcode"
exit "$rc"
"""


def is_secret_path(relative: str) -> bool:
    name = relative.replace("\\", "/").rsplit("/", 1)[-1]
    if name == ".env.example":
        return False
    return name == ".env" or name.startswith(".env.") or relative.startswith(".git/")


def collect_files(root: Path = ROOT) -> list[str]:
    """Tracked and untracked-but-not-ignored files; .gitignore keeps PDFs, data and secrets out."""
    try:
        listed = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=root,
            check=True,
            capture_output=True,
        ).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError) as exc:
        raise HpcError("Dateiliste konnte nicht über git ermittelt werden.", str(exc)) from exc
    files = sorted(
        {p for p in listed.split("\0") if p and not is_secret_path(p) and (root / p).is_file()}
    )
    if not files:
        raise HpcError("Keine Dateien zum Hochladen gefunden.")
    return files


def build_archive(destination: Path, files: list[str], job_script: str, root: Path = ROOT) -> int:
    total = 0
    with tarfile.open(destination, "w:gz") as archive:
        for relative in files:
            source = root / relative
            total += source.stat().st_size
            if total > MAX_UPLOAD_BYTES:
                raise HpcError(
                    "Upload wäre größer als 300 MB.",
                    "Große Dateien in .gitignore aufnehmen oder aus dem Projektordner entfernen.",
                )
            archive.add(source, arcname=f"code/{relative}", recursive=False)
        data = job_script.encode("utf-8")
        info = tarfile.TarInfo("job.sh")
        info.size = len(data)
        info.mode = 0o755
        archive.addfile(info, io.BytesIO(data))
    return total


# ---------------------------------------------------------------------------
# SSH plumbing (bytes only: Windows text pipes would turn \n into \r\n)
# ---------------------------------------------------------------------------


def ssh_options(cfg: Config, batch: bool = True) -> list[str]:
    options = [
        "-o", "ConnectTimeout=15",
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", "ServerAliveInterval=30",
        "-o", "IdentitiesOnly=yes",
        "-i", str(cfg.key),
    ]  # fmt: skip
    if batch:
        options += ["-o", "BatchMode=yes"]
    return options


def run_ssh(
    cfg: Config,
    remote_command: str,
    stdin: str | None = None,
    batch: bool = True,
    timeout: int = 3600,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["ssh", *ssh_options(cfg, batch), cfg.target(), remote_command],
        input=stdin.encode("utf-8") if stdin is not None else None,
        capture_output=batch,
        timeout=timeout,
        check=False,
    )


def run_remote_script(
    cfg: Config, script: str, *args: str, timeout: int = 3600
) -> subprocess.CompletedProcess[bytes]:
    quoted = " ".join(shlex.quote(a) for a in args)
    return run_ssh(cfg, f"bash -s -- {quoted}", stdin=script, timeout=timeout)


def decode(data: bytes | None) -> str:
    return (data or b"").decode("utf-8", errors="replace")


def ensure_tools() -> None:
    for tool in ("ssh", "scp", "ssh-keygen", "git"):
        if shutil.which(tool) is None:
            raise HpcError(
                f"Programm '{tool}' nicht gefunden.",
                "Windows: Einstellungen > Apps > Optionale Features > 'OpenSSH-Client' "
                "installieren; git muss im PATH liegen.",
            )


def check_reachable(host: str, port: int = 22, timeout: float = 8.0) -> None:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return
    except OSError as exc:
        raise HpcError(
            f"{host} ist nicht erreichbar ({exc.__class__.__name__}).",
            "Mit dem Lehre-VPN der DHBW Mosbach verbinden und erneut starten.",
        ) from exc


def ensure_user(values: dict[str, str], interactive: bool) -> dict[str, str]:
    if values.get("HPC_USER"):
        return values
    if not interactive:
        raise HpcError(
            "Kein HPC-Benutzername konfiguriert.",
            "Einmal in einem Terminal `hpc_run.py setup` ausführen.",
        )
    user = input("HPC-Benutzername (wie beim SSH-Login auf slurmfront): ").strip()
    if not _USER.match(user):
        raise HpcError(f"'{user}' ist kein gültiger Benutzername.")
    save_user(user)
    print(f"Benutzername in {CONFIG_FILE.name} gespeichert.")
    return {**values, "HPC_USER": user}


def ensure_key(cfg: Config) -> None:
    if cfg.key.exists():
        return
    cfg.key.parent.mkdir(parents=True, exist_ok=True)
    print(f"Erzeuge SSH-Key {cfg.key} ...")
    result = subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "thesishounds-hpc", "-f",
         str(cfg.key)],
        capture_output=True,
        check=False,
    )  # fmt: skip
    if result.returncode != 0:
        raise HpcError("SSH-Key konnte nicht erzeugt werden.", decode(result.stderr).strip())


def ensure_login(cfg: Config, interactive: bool) -> None:
    probe = run_ssh(cfg, "true")
    if probe.returncode == 0:
        return
    stderr = decode(probe.stderr)
    if "Permission denied" not in stderr:
        raise HpcError("SSH-Verbindung fehlgeschlagen.", stderr.strip() or "Unbekannter Fehler.")
    if not interactive:
        raise HpcError(
            "SSH-Key ist auf dem Cluster noch nicht hinterlegt.",
            "Einmal in einem Terminal `hpc_run.py setup` ausführen (fragt einmal das Passwort ab).",
        )
    public_key = cfg.key.with_name(cfg.key.name + ".pub").read_text(encoding="utf-8").strip()
    print("\nEinmalige Einrichtung: Bitte das HPC-Passwort eingeben (Keycloak-Passwort).")
    print("Danach läuft der Login automatisch über den SSH-Key.\n")
    quoted = shlex.quote(public_key)
    install = (
        "umask 077 && mkdir -p ~/.ssh && touch ~/.ssh/authorized_keys && "
        f"(grep -qxF {quoted} ~/.ssh/authorized_keys || echo {quoted} >> ~/.ssh/authorized_keys)"
    )
    installed = subprocess.run(
        ["ssh", *ssh_options(cfg, batch=False), "-o", "PubkeyAuthentication=no", cfg.target(),
         install],
        check=False,
    )  # fmt: skip
    if installed.returncode != 0:
        raise HpcError(
            "Key konnte nicht hinterlegt werden (Passwort falsch?).",
            "Passwort ggf. über https://vecna.ai.lehre.mosbach.dhbw.de:8443/realms/HPC/account "
            "setzen und erneut versuchen.",
        )
    if run_ssh(cfg, "true").returncode != 0:
        raise HpcError(
            "Key ist hinterlegt, aber der Server akzeptiert keinen Key-Login.",
            "Beim Administrator (alexander.auch@mosbach.dhbw.de) nachfragen, ob "
            "SSH-Key-Login freigeschaltet werden kann.",
        )
    print("SSH-Key-Login eingerichtet.")


REMOTE_ENV_SCRIPT = r"""
set -uo pipefail
base="$HOME/$1"; lockhash="$2"; lockfile="$3"
export PATH="$HOME/.local/bin:$PATH"
command -v sbatch >/dev/null || { echo "TH_ERROR NO_SLURM"; exit 20; }
if ! command -v uv >/dev/null; then
  echo "[thesishounds] installiere uv nach ~/.local/bin ..."
  python3 -m pip install --user --quiet uv >/dev/null 2>&1 \
    || (curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1) \
    || (wget -qO- https://astral.sh/uv/install.sh | sh >/dev/null 2>&1)
  command -v uv >/dev/null || { echo "TH_ERROR NO_UV"; exit 21; }
fi
venv="$base/venv"
if [ -x "$venv/bin/python" ] && [ "$(cat "$venv/.lockhash" 2>/dev/null)" = "$lockhash" ]; then
  echo "[thesishounds] Python-Umgebung aktuell"
  exit 0
fi
echo "[thesishounds] richte Python 3.12-Umgebung ein (dauert beim ersten Mal einige Minuten) ..."
uv python install 3.12 || { echo "TH_ERROR NO_PYTHON"; exit 22; }
rm -rf "$venv"
uv venv --quiet --python 3.12 "$venv" || { echo "TH_ERROR NO_VENV"; exit 22; }
VIRTUAL_ENV="$venv" uv pip install --quiet --require-hashes -r "$lockfile" \
  || { echo "TH_ERROR PIP"; exit 23; }
echo "$lockhash" > "$venv/.lockhash"
echo "[thesishounds] Python-Umgebung bereit"
"""

REMOTE_ENV_ERRORS = {
    20: ("Auf dem Login-Host gibt es kein 'sbatch'.", "Prüfen, ob HPC_HOST auf slurmfront zeigt."),
    21: (
        "uv (Python-Installer) konnte nicht installiert werden.",
        "Hat der Cluster Internetzugang? Sonst beim Administrator nachfragen.",
    ),
    22: (
        "Python 3.12 konnte auf dem Cluster nicht eingerichtet werden.",
        "Ausgabe oben prüfen; ggf. Speicherplatz im Home-Verzeichnis (Quota) kontrollieren.",
    ),
    23: (
        "Python-Abhängigkeiten konnten nicht installiert werden.",
        "Ausgabe oben prüfen; backend/requirements.lock muss Linux-Wheels enthalten.",
    ),
}


def lock_hash(path: Path = LOCK_FILE) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def remote_run_dir(cfg: Config, run_id: str) -> str:
    return f"{cfg.remote_dir}/runs/{run_id}"


def upload(cfg: Config, archive: Path, run_dir: str) -> None:
    # The last directory must be new: run ids have a resolution of one second, and two runs in
    # one directory could submit into or cancel each other.
    parent = run_dir.rsplit("/", 1)[0]
    made = run_ssh(cfg, f"mkdir -p {shlex.quote(parent)} && mkdir {shlex.quote(run_dir)}")
    if made.returncode != 0:
        raise HpcError("Remote-Verzeichnis konnte nicht angelegt werden.", decode(made.stderr))
    copied = subprocess.run(
        ["scp", "-q", *ssh_options(cfg), str(archive), f"{cfg.target()}:{run_dir}/upload.tar.gz"],
        capture_output=True,
        check=False,
    )
    if copied.returncode != 0:
        raise HpcError("Upload fehlgeschlagen.", decode(copied.stderr).strip())
    unpacked = run_ssh(
        cfg,
        f"cd {shlex.quote(run_dir)} && tar -xzf upload.tar.gz && rm upload.tar.gz",
    )
    if unpacked.returncode != 0:
        raise HpcError("Entpacken auf dem Cluster fehlgeschlagen.", decode(unpacked.stderr))


def prepare_environment(cfg: Config, run_dir: str) -> None:
    result = run_remote_script(
        cfg,
        REMOTE_ENV_SCRIPT,
        cfg.remote_dir,
        lock_hash(),
        f"{run_dir}/code/backend/requirements.lock",
    )
    print(decode(result.stdout).rstrip())
    if result.returncode != 0:
        message, hint = REMOTE_ENV_ERRORS.get(
            result.returncode, ("Einrichtung der Umgebung fehlgeschlagen.", "")
        )
        detail = decode(result.stderr).strip()
        raise HpcError(message, f"{hint}\n{detail}".strip())


# "submitting" exists from before the check until the job id is stored or sbatch has refused.
# Cancelling writes "cancelled" first and then looks for "submitting", so one side always sees
# the other, even when the connection breaks while sbatch is running.
REMOTE_SUBMIT_SCRIPT = r"""
cd "$HOME/$1" || exit 1
touch submitting || exit 1
if [ -e cancelled ]; then rm -f submitting; echo "cancelled" >&2; exit 1; fi
sbatch --parsable job.sh > jobid; rc=$?
[ "$rc" = 0 ] || rm -f jobid submitting
cat jobid 2>/dev/null
exit "$rc"
"""


def submit(cfg: Config, run_dir: str) -> str:
    print("Reiche Job ein ...")
    result = run_remote_script(cfg, REMOTE_SUBMIT_SCRIPT, run_dir)
    job_id = decode(result.stdout).strip().split(";")[0]
    if result.returncode == 0 and job_id.isdigit():
        return job_id
    detail = decode(result.stderr).strip() or job_id
    if result.returncode in {0, 255}:  # 255: ssh itself failed, sbatch may have succeeded.
        raise HpcError(
            "Verbindung beim Einreichen verloren; der Job läuft möglicherweise.",
            f"{detail}\nPrüfen und beenden mit `hpc_run.py cancel <Lauf-ID>`.".strip(),
        )
    print("Kein Clusterjob gestartet.")
    raise HpcError("sbatch hat den Job abgelehnt.", detail + "\nPartition/GPU/Zeitlimit prüfen.")


# ---------------------------------------------------------------------------
# Waiting and fetching
# ---------------------------------------------------------------------------

REMOTE_POLL_SCRIPT = r"""
run="$1"; job="$2"
# A failed queue query is no evidence that the job ended.
queue=$(squeue -h -u "$(id -un)" -o '%i %T' 2>/dev/null) || { echo "squeue failed" >&2; exit 1; }
state=$(printf '%s\n' "$queue" | while read -r id value; do
  [ "$id" = "$job" ] && echo "$value"; done | head -1)
if [ -n "$state" ]; then echo "QUEUE $state"; exit 0; fi
rc=$(cat "$HOME/$run/exitcode" 2>/dev/null || echo NONE)
acct=$(sacct -n -P -X -j "$job" -o State 2>/dev/null | head -1 | cut -d' ' -f1)
echo "DONE $rc ${acct:-UNKNOWN}"
"""


@dataclass(frozen=True)
class PollResult:
    finished: bool
    state: str
    exit_code: int | None = None


def parse_poll(output: str) -> PollResult:
    parts = output.strip().split()
    if len(parts) >= 2 and parts[0] == "QUEUE":
        return PollResult(False, parts[1])
    if len(parts) >= 3 and parts[0] == "DONE":
        code = int(parts[1]) if parts[1].lstrip("-").isdigit() else None
        return PollResult(True, parts[2], code)
    raise ValueError(f"unexpected poll output: {output!r}")


def wait_for_job(cfg: Config, run_dir: str, job_id: str, run_id: str) -> PollResult:
    last_state = ""
    failures = 0
    missing_exit = 0
    started = time.monotonic()
    while True:
        result = run_remote_script(cfg, REMOTE_POLL_SCRIPT, run_dir, job_id)
        try:
            if result.returncode != 0:
                raise ValueError(decode(result.stderr))
            poll = parse_poll(decode(result.stdout))
        except ValueError as exc:
            failures += 1
            if failures >= MAX_CONNECTION_RETRIES:
                raise HpcError(
                    f"Verbindung zum Cluster verloren ({exc}).".strip(),
                    f"Der Job {job_id} läuft weiter. Nach dem Neuverbinden Ergebnisse holen mit:\n"
                    f"  python infrastructure/scripts/hpc_run.py fetch {run_id}",
                ) from exc
            time.sleep(POLL_SECONDS)
            continue
        failures = 0
        if poll.finished:
            # NFS may show the exitcode file a moment late; give it a few polls.
            if (
                poll.exit_code is None
                and poll.state in {"UNKNOWN", "COMPLETED"}
                and missing_exit < 3
            ):
                missing_exit += 1
                time.sleep(5)
                continue
            return poll
        if poll.state != last_state:
            minutes = int((time.monotonic() - started) // 60)
            print(f"  Job {job_id}: {poll.state} (nach {minutes} min)")
            last_state = poll.state
        time.sleep(POLL_SECONDS)


# scancel only requests the end of a job. The job counts as ended when a successful query of the
# own queue no longer lists it (COMPLETING jobs are still listed). The marker file stops a
# later submission (see REMOTE_SUBMIT_SCRIPT). A submission still under way stays unconfirmed.
REMOTE_CANCEL_SCRIPT = r"""
run="$1"; job="$2"; name="$3"; me="$(id -un)"
mkdir -p "$HOME/$run" && touch "$HOME/$run/cancelled" || exit 1
for _ in 1 2 3; do
  stored=$(cut -d';' -f1 "$HOME/$run/jobid" 2>/dev/null | head -1)
  [ -n "$job" ] || job="$stored"
  if [ -z "$job" ]; then
    job=$(squeue -h -u "$me" -n "$name" -o %i 2>/dev/null) || exit 1
    job=$(printf '%s' "$job" | head -1)
  fi
  [ -n "$job" ] && break
  sleep 2
done
if [ -z "$job" ]; then
  [ -e "$HOME/$run/submitting" ] && { echo "TH_CANCEL SUBMITTING"; exit 0; }
  echo "TH_CANCEL ENDED - NOT_SUBMITTED"; exit 0
fi
# Never end a job that belongs to another run.
[ -z "$stored" ] || [ "$stored" = "$job" ] || { echo "job id mismatch" >&2; exit 1; }
case "$job" in *[!0-9]*) exit 1;; esac
scancel "$job" 2>/dev/null
for _ in 1 2 3 4 5 6 7 8 9 10; do
  if queue=$(squeue -h -u "$me" -o %i 2>/dev/null) && ! printf '%s\n' "$queue" | grep -qx "$job"
  then
    acct=$(sacct -n -P -X -j "$job" -o State 2>/dev/null | head -1 | cut -d' ' -f1)
    echo "TH_CANCEL ENDED $job ${acct:-UNKNOWN}"; exit 0
  fi
  sleep 2
done
echo "TH_CANCEL ACTIVE $job"
"""


@dataclass(frozen=True)
class CancelResult:
    """``ended`` is only true when the cluster itself no longer lists the job."""

    ended: bool
    job_id: str = ""
    state: str = "UNKNOWN"


def parse_cancel(output: str) -> CancelResult:
    parts = output.strip().split()
    if len(parts) == 4 and parts[:2] == ["TH_CANCEL", "ENDED"]:
        return CancelResult(True, parts[2], parts[3])
    if len(parts) == 3 and parts[:2] == ["TH_CANCEL", "ACTIVE"]:
        return CancelResult(False, parts[2], "ACTIVE")
    return CancelResult(False)


def cancel_remote(cfg: Config, run_id: str, job_id: str = "") -> CancelResult:
    try:
        result = run_remote_script(
            cfg,
            REMOTE_CANCEL_SCRIPT,
            remote_run_dir(cfg, run_id),
            job_id,
            f"thesishounds-{run_id}",
            timeout=CANCEL_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return CancelResult(False, job_id)
    return parse_cancel(decode(result.stdout)) if result.returncode == 0 else CancelResult(False)


def download(cfg: Config, run_dir: str, run_id: str, cleanup: bool) -> Path:
    destination = LOCAL_RESULTS / run_id
    destination.mkdir(parents=True, exist_ok=True)
    pack = (
        f"cd {shlex.quote(run_dir)} && "
        "items=; for f in slurm.out slurm.err exitcode jobid job.sh output code/reports; do "
        '[ -e "$f" ] && items="$items $f"; done; '
        "tar -czf results.tar.gz $items"
    )
    packed = run_ssh(cfg, pack)
    if packed.returncode != 0:
        raise HpcError("Ergebnisse konnten nicht gepackt werden.", decode(packed.stderr))
    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / "results.tar.gz"
        copied = subprocess.run(
            ["scp", "-q", *ssh_options(cfg), f"{cfg.target()}:{run_dir}/results.tar.gz",
             str(local)],
            capture_output=True,
            check=False,
        )  # fmt: skip
        if copied.returncode != 0:
            raise HpcError("Download der Ergebnisse fehlgeschlagen.", decode(copied.stderr))
        with tarfile.open(local, "r:gz") as archive:
            archive.extractall(destination, filter="data")
    cleanup_cmd = f"rm -f {shlex.quote(run_dir)}/results.tar.gz"
    if cleanup:
        cleanup_cmd += f" && rm -rf {shlex.quote(run_dir)}/code"
    run_ssh(cfg, cleanup_cmd)
    return destination


def tail(path: Path, lines: int = 30) -> str:
    if not path.exists():
        return ""
    return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])


# Exit codes of infrastructure/scripts/hpc_ollama_batch.sh
INFER_FAILURES = {
    30: ("Ollama konnte nicht heruntergeladen werden.", "Internetzugang des Rechenknotens prüfen."),
    31: ("Prüfsumme des Ollama-Downloads stimmt nicht.", "Erneut starten; bleibt es, melden."),
    32: ("Ollama-Archiv konnte nicht entpackt werden.", "Speicherplatz im Home prüfen."),
    33: ("Ollama ist im Job nicht gestartet.", "output/ollama.log in den Ergebnissen prüfen."),
    34: ("Modell konnte nicht geladen werden.", "Modellname prüfen; output/ollama-pull.log."),
    35: (
        "Native Inferenz-Engine konnte nicht vorbereitet oder gestartet werden.",
        "Clusterinstallation, Version, Modellpfade und output/<engine>.log prüfen.",
    ),
}


def describe_failure(poll: PollResult) -> tuple[str, str]:
    state = poll.state.upper()
    if state.startswith("TIMEOUT"):
        return "Job hat das Zeitlimit überschritten.", "Mit --time mehr Zeit anfordern."
    if state.startswith("OUT_OF_ME"):
        return "Job hatte zu wenig Arbeitsspeicher.", "Mit --mem mehr Speicher anfordern."
    if state.startswith("CANCELLED"):
        return "Job wurde abgebrochen.", "Wurde er per scancel oder vom Admin gestoppt?"
    if poll.exit_code == 90:
        return "Code-Verzeichnis fehlt auf dem Rechenknoten.", "NFS-Home auf dem Knoten prüfen."
    if poll.exit_code == 91:
        return "Python-Umgebung fehlt auf dem Rechenknoten.", "Erneut starten (baut sie neu)."
    if poll.exit_code in INFER_FAILURES:
        return INFER_FAILURES[poll.exit_code]
    if poll.exit_code is not None:
        return f"Job-Befehl ist mit Exit-Code {poll.exit_code} fehlgeschlagen.", ""
    return f"Job endete im Zustand {poll.state} ohne Exit-Code.", "Logs unten prüfen."


def finish(cfg: Config, run_dir: str, run_id: str, job_id: str, cleanup: bool) -> int:
    print(f"Warte auf Job {job_id} ...")
    poll = wait_for_job(cfg, run_dir, job_id, run_id)
    print(f"Job {job_id} beendet: {poll.state}")
    results = download(cfg, run_dir, run_id, cleanup)
    if poll.exit_code == 0:
        print(f"\n[OK] Job {job_id} erfolgreich. Ergebnisse: {results}")
        notify("ThesisHounds HPC: fertig", f"Job {job_id} erfolgreich.", error=False)
        return EXIT_OK
    message, hint = describe_failure(poll)
    logs = tail(results / "slurm.err") or tail(results / "slurm.out")
    detail = f"{hint}\nLogs: {results}".strip()
    if logs:
        detail += f"\n--- letzte Log-Zeilen ---\n{logs}"
    raise HpcError(message, detail, exit_code=EXIT_JOB_FAILED)


# ---------------------------------------------------------------------------
# Notifications and output
# ---------------------------------------------------------------------------

_WINDOWS_TOAST = r"""
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$n = New-Object System.Windows.Forms.NotifyIcon
$n.Icon = if ($env:TH_ERROR -eq '1') { [System.Drawing.SystemIcons]::Error } `
          else { [System.Drawing.SystemIcons]::Information }
$n.Visible = $true
$kind = if ($env:TH_ERROR -eq '1') { 'Error' } else { 'Info' }
$n.ShowBalloonTip(15000, $env:TH_TITLE, $env:TH_MESSAGE, $kind)
Start-Sleep -Seconds 8
$n.Dispose()
"""


def notify(title: str, message: str, error: bool) -> None:
    """Best-effort desktop notification; never raises."""
    env = {
        **os.environ,
        "TH_TITLE": title,
        "TH_MESSAGE": message[:240],
        "TH_ERROR": str(int(error)),
    }
    try:
        if sys.platform == "win32":
            subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", _WINDOWS_TOAST],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif sys.platform == "darwin":
            subprocess.Popen(
                ["osascript", "-e",
                 "display notification (system attribute \"TH_MESSAGE\") "
                 "with title (system attribute \"TH_TITLE\")"],
                env=env,
            )  # fmt: skip
        elif shutil.which("notify-send"):
            urgency = "critical" if error else "normal"
            subprocess.Popen(["notify-send", "-u", urgency, title, message[:240]])
    except OSError:
        pass
    print("\a", end="", flush=True)


def report_error(exc: HpcError) -> int:
    print(f"\n[FEHLER] {exc.message}", file=sys.stderr)
    if exc.hint:
        for line in exc.hint.splitlines():
            print(f"  {line}", file=sys.stderr)
    notify("ThesisHounds HPC: FEHLER", exc.message, error=True)
    return exc.exit_code


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def connect(interactive: bool) -> Config:
    ensure_tools()
    values = ensure_user(load_config(), interactive)
    cfg = build_config(values)
    check_reachable(cfg.host)
    ensure_key(cfg)
    ensure_login(cfg, interactive)
    return cfg


def command_setup(_args: argparse.Namespace) -> int:
    cfg = connect(interactive=True)
    print(f"[OK] Verbindung zu {cfg.target()} steht. Ab jetzt reicht `hpc_run.py run`.")
    return EXIT_OK


def command_run(args: argparse.Namespace) -> int:
    return execute_job(args, lambda _files: " ".join(args.command or []).strip() or DEFAULT_COMMAND)


def command_infer(args: argparse.Namespace) -> int:
    models = args.models or (DEFAULT_INFER_MODELS if args.engine == "ollama" else [])
    if not models:
        raise HpcError("Für vLLM/Magnitude --models mit der exakten Modell-ID angeben.")
    if args.engine == "vllm" and args.gpu != "a100":
        raise HpcError("Das vLLM-HPC-Profil benötigt --gpu a100 (eine GPU).")
    return execute_job(
        args,
        lambda files: build_infer_command(
            models,
            args.repeats,
            args.prompts,
            files,
            engine=args.engine,
            engine_bin=args.engine_bin,
            model_path=args.model_path,
            seed_config=args.seed_config,
            startup_timeout=args.startup_timeout,
        ),
    )


def execute_job(args: argparse.Namespace, make_command) -> int:
    validate_job_options(args.gpu, args.time, args.cpus, args.mem)
    files = collect_files()
    command = make_command(files)
    cfg = connect(interactive=sys.stdin.isatty())
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = remote_run_dir(cfg, run_id)
    print(f"Lauf {run_id}: {command}")
    print(f"  GPU={args.gpu} Zeit={args.time} CPUs={args.cpus} RAM={args.mem}")
    script = build_sbatch_script(run_id, cfg, command, args.gpu, args.time, args.cpus, args.mem)
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "upload.tar.gz"
        size = build_archive(archive, files, script)
        print(f"Lade {len(files)} Dateien ({size / 1e6:.1f} MB) hoch ...")
        upload(cfg, archive, run_dir)
    prepare_environment(cfg, run_dir)
    job_id = ""
    try:
        job_id = submit(cfg, run_dir)
        print(f"Job {job_id} abgeschickt.")
        return finish(cfg, run_dir, run_id, job_id, cleanup=not args.keep_remote)
    except KeyboardInterrupt:
        result = cancel_remote(cfg, run_id, job_id)
        if result.ended:
            raise HpcError(
                f"Abgebrochen; Job {result.job_id} ist beendet ({result.state})."
            ) from None
        raise HpcError(
            f"Beobachtung abgebrochen; Job {job_id or '?'} läuft möglicherweise weiter.",
            f"Erneut abbrechen mit:\n  python infrastructure/scripts/hpc_run.py cancel {run_id}",
            EXIT_CANCEL_UNCONFIRMED,
        ) from None


def command_cancel(args: argparse.Namespace) -> int:
    if not _RUN_ID.fullmatch(args.run_id):
        raise HpcError(f"'{args.run_id}' ist keine gültige Lauf-ID (Format JJJJMMTT-HHMMSS).")
    if args.job_id and not re.fullmatch(r"[0-9]+", args.job_id):
        raise HpcError(f"'{args.job_id}' ist keine gültige SLURM-Job-ID.")
    cfg = connect(interactive=sys.stdin.isatty())
    result = cancel_remote(cfg, args.run_id, args.job_id or "")
    if result.ended:
        print(f"TH_CANCEL ENDED {result.job_id} {result.state}")
        return EXIT_OK
    print(f"TH_CANCEL UNCONFIRMED {result.state}")
    raise HpcError(
        "Das Ende des Clusterjobs ist nicht nachgewiesen.",
        "Er läuft möglicherweise weiter. Auf dem Cluster mit squeue prüfen.",
        EXIT_CANCEL_UNCONFIRMED,
    )


def command_fetch(args: argparse.Namespace) -> int:
    if not _RUN_ID.fullmatch(args.run_id):
        raise HpcError(f"'{args.run_id}' ist keine gültige Lauf-ID (Format JJJJMMTT-HHMMSS).")
    cfg = connect(interactive=sys.stdin.isatty())
    run_dir = remote_run_dir(cfg, args.run_id)
    result = run_ssh(cfg, f"cat {shlex.quote(run_dir)}/jobid")
    job_id = decode(result.stdout).strip().split(";")[0]
    if result.returncode != 0 or not job_id.isdigit():
        raise HpcError(f"Lauf {args.run_id} auf dem Cluster nicht gefunden.")
    return finish(cfg, run_dir, args.run_id, job_id, cleanup=not args.keep_remote)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Batch-Jobs auf dem DHBW-HPC-Cluster ausführen "
        "(siehe docs/setup_und_betrieb.md#dhbw-hpc-cluster-batch-workflow).",
        allow_abbrev=False,
    )
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("setup", help="Einmalig: Benutzername speichern und SSH-Key hinterlegen.")
    # allow_abbrev=False: a prefix such as --keep must never expand to --keep-remote.
    run = sub.add_parser(
        "run", help="Code hochladen, Job starten, warten, Ergebnisse holen.", allow_abbrev=False
    )
    run.add_argument("--gpu", default="none", choices=sorted(GPU_PRESETS))
    run.add_argument("--time", default="01:00:00", help="SLURM-Zeitlimit (Standard 01:00:00).")
    run.add_argument("--cpus", type=int, default=4)
    run.add_argument("--mem", default="16G")
    run.add_argument("--keep-remote", action="store_true", help="Code auf dem Cluster behalten.")
    run.add_argument("command", nargs=argparse.REMAINDER, help="Befehl im Projektordner.")
    infer = sub.add_parser(
        "infer",
        help="KI-Batch: Ollama, vLLM oder Magnitude für die Dauer des Jobs starten, "
        "Antworten und Zeiten holen.",
        allow_abbrev=False,
    )
    infer.add_argument("--engine", choices=["ollama", "vllm", "magnitude"], default="ollama")
    infer.add_argument("--models", nargs="+", help="Ollama-Tags oder exakte native Modell-ID.")
    infer.add_argument("--engine-bin", help="Absoluter Clusterpfad zur vorinstallierten Engine.")
    infer.add_argument(
        "--model-path", help="vLLM: vollständiger lokaler Modellsnapshot auf dem Cluster."
    )
    infer.add_argument(
        "--seed-config", help="Magnitude: geprüfte Cluster-config.json mit Modellbindung."
    )
    infer.add_argument(
        "--startup-timeout", type=int, default=600, help="Native Startfrist in Sekunden."
    )
    infer.add_argument("--repeats", type=int, default=1)
    infer.add_argument(
        "--prompts", help="JSONL im Projektordner (nur synthetisch/öffentlich); Standard: synthetic"
    )
    infer.add_argument("--gpu", default="a100", choices=sorted(GPU_PRESETS))
    infer.add_argument("--time", default="01:00:00")
    infer.add_argument("--cpus", type=int, default=8)
    infer.add_argument("--mem", default="32G")
    infer.add_argument("--keep-remote", action="store_true")
    fetch = sub.add_parser(
        "fetch", help="Auf einen laufenden Job warten und Ergebnisse holen.", allow_abbrev=False
    )
    fetch.add_argument("run_id")
    fetch.add_argument("--keep-remote", action="store_true")
    cancel = sub.add_parser(
        "cancel", help="Clusterjob eines Laufs beenden und das Ende prüfen.", allow_abbrev=False
    )
    cancel.add_argument("run_id")
    cancel.add_argument("--job-id", help="SLURM-Job-ID, falls bekannt.")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
        sys.stderr.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    if getattr(args, "command", None) and args.command[0] == "--":
        args.command = args.command[1:]
    handlers = {
        "setup": command_setup,
        "run": command_run,
        "infer": command_infer,
        "fetch": command_fetch,
        "cancel": command_cancel,
    }
    try:
        return handlers[args.action](args)
    except HpcError as exc:
        return report_error(exc)
    except subprocess.TimeoutExpired as exc:
        return report_error(
            HpcError("Zeitüberschreitung bei der Verbindung zum Cluster.", str(exc))
        )
    except KeyboardInterrupt:
        return report_error(HpcError("Abgebrochen."))


if __name__ == "__main__":
    sys.exit(main())
