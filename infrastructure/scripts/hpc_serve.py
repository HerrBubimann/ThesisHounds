"""On-demand vLLM job on the HPC cluster, reached through a pinned SSH tunnel.

Variant agreed with the cluster administrator: a job starts only when ThesisHounds
needs the model, serves vLLM on a private Unix socket of the compute node, and ends
itself after an idle period (no lease renewal) or at its SLURM time limit. The local
backend keeps using its existing VLLMProvider against http://127.0.0.1:8001; this
module only manages the job and the SSH port forward, never model requests.

Commands (all non-interactive, strict host keys, one JSON line with ``--json``):
``serve-check``, ``serve-start``, ``serve-status``, ``serve-lease``, ``serve-stop``,
``serve-tunnel``. Nothing is downloaded or installed here.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from infrastructure.scripts import hpc_run
from infrastructure.scripts.hpc_native_batch import VERSIONS, VLLM_PROFILE_FLAGS

JOB_NAME = "th-serve"
JOB_SCRIPT = Path(__file__).resolve().with_name("hpc_vllm_serve.sh")
LOCAL_PORT = 8001
API_KEY_ENV = "TH_VLLM_API_KEY"
DEFAULT_ENGINE_BIN = "~/thesishounds/engines/vllm/bin/vllm"
DEFAULT_MODEL_PATH = "~/thesishounds/models/qwen3-8b"
PHASES = frozenset({"STARTING", "ATTESTING", "LOADING", "READY", "STOPPED", "FAILED"})
# Qwen3-8B's native window for the on-demand A100 job only. The shared batch/container
# profile keeps 8192; the gateway reserves one token per prompt byte, so a two-page PA
# prompt already exceeds 8192. The KV cache (about 35 GiB at 0.65) covers this easily.
HPC_MAX_MODEL_LEN = 32768

_CLUSTER_PATH = re.compile(r"^(~/|/)[A-Za-z0-9._/-]{1,250}$")
_MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,99}$")
_API_KEY = re.compile(r"^[A-Za-z0-9_-]{16,200}$")
_JOB_ID = re.compile(r"^\d{1,12}$")
_SOCKET = re.compile(r"^/tmp/th-serve-\d{1,10}-\d{1,12}/vllm\.sock$")
_CODE = re.compile(r"^[A-Z_]{0,40}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")

# German explanations for the reason codes written by hpc_vllm_serve.sh.
REASONS = {
    "KEY_MISSING": "Der Sitzungsschlüssel kam nicht beim Job an.",
    "ENGINE_MISSING": "vLLM ist auf dem Cluster nicht installiert (Engine-Pfad prüfen).",
    "MODEL_PATH_INVALID": "Der Modellpfad auf dem Cluster ist ungültig.",
    "MODEL_MISSING": "Das Modell liegt nicht im konfigurierten Clusterverzeichnis.",
    "CURL_MISSING": "Auf dem Rechenknoten fehlt curl.",
    "PYTHON_MISSING": "Auf dem Rechenknoten fehlt python3.",
    "ENGINE_VERSION_MISMATCH": "Die installierte vLLM-Version ist nicht die freigegebene.",
    "ENGINE_UDS_UNSUPPORTED": "Die vLLM-Installation unterstützt keine Unix-Sockets.",
    "GPU_NOT_VISIBLE": "Der Job sieht keine GPU.",
    "GPU_MEMORY_INSUFFICIENT": "Auf der GPU ist nicht genug Speicher frei.",
    "ATTESTATION_FAILED": "Die Prüfsummen des Modells konnten nicht berechnet werden.",
    "RUN_DIR_FAILED": "Das private Arbeitsverzeichnis auf dem Knoten fehlt.",
    "ENGINE_EXITED": "vLLM wurde unerwartet beendet (vllm-<job>.log prüfen).",
    "STARTUP_TIMEOUT": "vLLM wurde in der Startfrist nicht bereit.",
    "IDLE_TIMEOUT": "Nach Leerlauf automatisch beendet.",
    "TIME_LIMIT_OR_CANCELLED": "Zeitlimit erreicht oder Job abgebrochen.",
    "ENDED": "Beendet.",
}


@dataclass(frozen=True)
class ServeOptions:
    model_name: str
    engine_bin: str = DEFAULT_ENGINE_BIN
    model_path: str = DEFAULT_MODEL_PATH
    time_limit: str = "02:00:00"
    cpus: int = 8
    mem: str = "32G"
    min_free_mib: int = 20000
    idle_minutes: int = 10
    startup_timeout: int = 900

    def validate(self) -> None:
        for name, value in (("Engine-Pfad", self.engine_bin), ("Modellpfad", self.model_path)):
            if not _CLUSTER_PATH.match(value) or ".." in value.split("/"):
                raise hpc_run.HpcError(
                    f"{name} '{value}' ist ungültig.", "Absoluter Clusterpfad oder ~/..."
                )
        if not _MODEL_NAME.match(self.model_name):
            raise hpc_run.HpcError(f"Modellname '{self.model_name}' ist ungültig.")
        hpc_run.validate_job_options("a100", self.time_limit, self.cpus, self.mem)
        hours = _hours(self.time_limit)
        if hours > 10:
            raise hpc_run.HpcError("Zeitlimit über dem Partitionsmaximum von 10 Stunden.")
        if not 1 <= self.min_free_mib <= 81920:
            raise hpc_run.HpcError("Ungültiger GPU-Speicherbedarf.")
        if not 2 <= self.idle_minutes <= 120 or not 60 <= self.startup_timeout <= 3600:
            raise hpc_run.HpcError("Leerlaufzeit (2–120 min) oder Startfrist (60–3600 s) ungültig.")


def _hours(time_limit: str) -> float:
    """SLURM limits accepted by validate_job_options: [D-]HH:MM[:SS] or MM:SS."""
    days, _, clock = time_limit.rpartition("-")
    parts = [int(p) for p in clock.split(":")]
    if len(parts) == 3 or days:
        hours, minutes = parts[0], parts[1]
    else:
        hours, minutes = 0, parts[0]
    return int(days or 0) * 24 + hours + minutes / 60


def base_dir(cfg: hpc_run.Config) -> str:
    return f"$HOME/{cfg.remote_dir}/serve"


def job_script() -> str:
    text = JOB_SCRIPT.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    if text.count("@VLLM_FLAGS@") != 1:
        raise hpc_run.HpcError("Serve-Jobskript ist beschädigt (Platzhalter fehlt).")
    return text.replace("@VLLM_FLAGS@", shlex.join(serve_flags()))


def serve_flags() -> tuple[str, ...]:
    flags = list(VLLM_PROFILE_FLAGS)
    flags[flags.index("--max-model-len") + 1] = str(HPC_MAX_MODEL_LEN)
    return tuple(flags)


def submit_script(cfg: hpc_run.Config, opts: ServeOptions, api_key: str) -> str:
    """Remote driver for `bash -s`. The key travels only in this stdin stream."""
    opts.validate()
    if not _API_KEY.match(api_key):
        raise hpc_run.HpcError("Ungültiger Sitzungsschlüssel für den Modelldienst.")
    script = job_script()
    for marker in ("TH_SERVE_JOB_EOF", "TH_SERVE_KEY_EOF"):
        if marker in script:
            raise hpc_run.HpcError("Serve-Jobskript enthält einen reservierten Marker.")
    exports = ",".join(
        [
            "ALL",
            'TH_SERVE_DIR="$base"',
            'TH_KEY_FILE="$sub/key"',
            f"TH_ENGINE_BIN={opts.engine_bin}",
            f"TH_MODEL_PATH={opts.model_path}",
            f"TH_MODEL_NAME={opts.model_name}",
            f"TH_MIN_FREE_MIB={opts.min_free_mib}",
            f"TH_IDLE_SECONDS={opts.idle_minutes * 60}",
            f"TH_STARTUP_TIMEOUT={opts.startup_timeout}",
            f"TH_VLLM_VERSION={VERSIONS['vllm']}",
        ]
    )
    gres = " ".join(shlex.quote(flag) for flag in hpc_run.GPU_PRESETS["a100"])
    return f"""set -euo pipefail
umask 077
base="{base_dir(cfg)}"
mkdir -p "$base"
chmod 700 "$HOME/{cfg.remote_dir}" "$base"
existing="$(squeue -h -u "$USER" -n {JOB_NAME} -o %i | head -n 1)"
if [ -n "$existing" ]; then printf '{{"result":"EXISTS","job_id":"%s"}}\\n' "$existing"; exit 0; fi
# Old submissions may still hold a key; private logs older than a day are removed.
find "$base" -maxdepth 1 -name 'submit.*' -exec rm -rf {{}} +
find "$base" -maxdepth 1 -type f -mtime +0 -delete
sub="$(mktemp -d "$base/submit.XXXXXX")"
cat >"$sub/job.sh" <<'TH_SERVE_JOB_EOF'
{script}TH_SERVE_JOB_EOF
cat >"$sub/key" <<'TH_SERVE_KEY_EOF'
{api_key}
TH_SERVE_KEY_EOF
job="$(sbatch --parsable --job-name {JOB_NAME} --output "$base/job-%j.log" {gres} \\
  --cpus-per-task {opts.cpus} --mem {opts.mem} --time {opts.time_limit} \\
  --export={exports} "$sub/job.sh")"
printf '{{"result":"SUBMITTED","job_id":"%s"}}\\n' "${{job%%;*}}"
"""


def status_script(cfg: hpc_run.Config) -> str:
    return f"""set -uo pipefail
base="{base_dir(cfg)}"
line="$(squeue -h -u "$USER" -n {JOB_NAME} -o '%i|%T|%N|%r|%L' | head -n 1)"
echo "SQUEUE $line"
if [ -n "$line" ]; then
  id="${{line%%|*}}"
  [ -f "$base/state-$id.json" ] && echo "STATE $(head -c 4096 "$base/state-$id.json")"
  attest="$base/attestation-$id.json"
  [ -f "$attest" ] && echo "ATTEST $(head -c 200000 "$attest")"
fi
last="$(ls -t "$base"/state-*.json 2>/dev/null | head -n 1)"
[ -n "$last" ] && echo "LAST $(head -c 4096 "$last")"
exit 0
"""


def stop_script(cfg: hpc_run.Config) -> str:
    return f"""set -euo pipefail
base="{base_dir(cfg)}"
active="$(squeue -h -u "$USER" -n {JOB_NAME} -o %A)"
if [ -n "$active" ]; then
  scancel -u "$USER" -n {JOB_NAME}
  attempt=0
  while [ "$attempt" -lt 30 ]; do
    active="$(squeue -h -u "$USER" -n {JOB_NAME} -o %A)"
    [ -z "$active" ] && break
    sleep 1
    attempt=$((attempt + 1))
  done
  if [ -n "$active" ]; then
    echo "Serve-Job ist nach scancel weiterhin in SLURM aktiv." >&2
    exit 1
  fi
fi
find "$base" -maxdepth 1 -name 'submit.*' -exec rm -rf {{}} + 2>/dev/null
echo '{{"result":"STOPPED"}}'
"""


def lease_script(cfg: hpc_run.Config, job_id: str) -> str:
    if not _JOB_ID.match(job_id):
        raise hpc_run.HpcError(f"'{job_id}' ist keine gültige Job-ID.")
    return f"""set -euo pipefail
umask 077
base="{base_dir(cfg)}"
if ! squeue -h -u "$USER" -n {JOB_NAME} -j {job_id} -o %i | grep -qx {job_id}; then
  echo '{{"result":"GONE"}}'
  exit 0
fi
date +%s%N >"$base/lease-{job_id}"
echo '{{"result":"RENEWED"}}'
"""


def _json(text: str) -> dict | None:
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _state(value: dict | None) -> dict | None:
    if not value:
        return None
    phase, reason = value.get("phase"), value.get("reason", "")
    job_id, socket_path = str(value.get("job_id", "")), value.get("socket", "")
    if (
        phase not in PHASES
        or not isinstance(reason, str)
        or not _CODE.match(reason)
        or not _JOB_ID.match(job_id)
        or not hpc_run._NODE.match(str(value.get("node", "")))
        or not _SOCKET.match(str(socket_path))
    ):
        return None
    return {
        "job_id": job_id,
        "node": value["node"],
        "phase": phase,
        "reason": reason,
        "reason_text": REASONS.get(reason, ""),
        "socket": socket_path,
        "model_root": str(value.get("model_root", "")),
    }


def parse_status(output: str) -> dict:
    """Validate everything coming back from the cluster; unknown content is dropped."""
    result: dict = {"job": None, "state": None, "last": None, "attestation": None}
    for raw in output.splitlines():
        tag, _, rest = raw.partition(" ")
        if tag == "SQUEUE" and rest.strip():
            fields = rest.strip().split("|")
            if len(fields) == 5 and _JOB_ID.match(fields[0]):
                node = fields[2] if hpc_run._NODE.match(fields[2]) else ""
                result["job"] = {
                    "job_id": fields[0],
                    "slurm_state": fields[1] if _CODE.match(fields[1]) else "UNKNOWN",
                    "node": node,
                    "pending_reason": fields[3][:80] if fields[1] == "PENDING" else "",
                    "time_left": fields[4][:20],
                }
        elif tag == "STATE":
            result["state"] = _state(_json(rest))
        elif tag == "LAST":
            result["last"] = _state(_json(rest))
        elif tag == "ATTEST":
            value = _json(rest)
            files = value.get("files") if value else None
            if (
                isinstance(files, dict)
                and 0 < len(files) <= 1000
                and all(
                    isinstance(k, str) and isinstance(v, str) and _DIGEST.match(v)
                    for k, v in files.items()
                )
            ):
                result["attestation"] = {"root": str(value.get("root", "")), "files": files}
    job, state = result["job"], result["state"]
    if state and (not job or job["job_id"] != state["job_id"]):
        result["state"] = None
    return result


def tunnel_config(
    cfg: hpc_run.Config, node: str, socket_path: str, ssh_exe: str, config_path: Path
) -> str:
    """ssh_config for login host and compute node; the node is reached via the login host."""
    if not hpc_run._NODE.match(node) or not _SOCKET.match(socket_path):
        raise hpc_run.HpcError("Ungültiger Knoten oder Socketpfad für den Tunnel.")
    common = "\n".join(
        [
            f"  User {cfg.user}",
            f"  IdentityFile {hpc_run.ssh_path(cfg.key)}",
            "  IdentitiesOnly yes",
            f"  UserKnownHostsFile {hpc_run.ssh_path(cfg.known_hosts)}",
            "  StrictHostKeyChecking yes",
            "  BatchMode yes",
            "  PasswordAuthentication no",
            "  KbdInteractiveAuthentication no",
            "  ForwardAgent no",
            "  ForwardX11 no",
            "  ConnectTimeout 15",
            "  ServerAliveInterval 15",
            "  ServerAliveCountMax 3",
        ]
    )
    return (
        f"Host th-login\n  HostName {cfg.host}\n{common}\n\n"
        f"Host th-node\n  HostName {node}\n{common}\n"
        "  ExitOnForwardFailure yes\n"
        "  RequestTTY no\n"
        f"  LocalForward 127.0.0.1:{LOCAL_PORT} {socket_path}\n"
        f"  ProxyCommand {_shell_quoted(Path(ssh_exe))} -F "
        f"{_shell_quoted(config_path)} -W %h:%p th-login\n"
    )


def _shell_quoted(path: Path) -> str:
    # ProxyCommand runs through a shell, so its paths are always quoted.
    hpc_run.ssh_path(path)  # rejects embedded quotes
    return f'"{path.as_posix()}"'


def tunnel_command(config_path: Path, ssh_exe: str) -> list[str]:
    return [ssh_exe, "-F", str(config_path), "-N", "th-node"]


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def remote(cfg: hpc_run.Config, script: str, timeout: int = 60) -> str:
    result = subprocess.run(
        ["ssh", *hpc_run.ssh_options(cfg), cfg.target(), "bash -s"],
        input=script.encode("utf-8"),
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    stderr = hpc_run.decode(result.stderr)
    if problem := hpc_run.host_key_problem(stderr, cfg.host):
        raise problem
    if result.returncode == 255:
        raise hpc_run.HpcError(
            "SSH-Verbindung zum Cluster fehlgeschlagen.",
            "Lehre-VPN und `hpc_run.py setup` prüfen. " + stderr.strip()[-300:],
        )
    if result.returncode != 0:
        raise hpc_run.HpcError("Befehl auf dem Cluster fehlgeschlagen.", stderr.strip()[-300:])
    return hpc_run.decode(result.stdout)


def connect() -> hpc_run.Config:
    hpc_run.ensure_tools()
    cfg = hpc_run.build_config(hpc_run.ensure_user(hpc_run.load_config(), interactive=False))
    hpc_run.check_reachable(cfg.host)
    if not cfg.key.exists():
        raise hpc_run.HpcError(
            f"SSH-Key {cfg.key} fehlt.", "Einmalig `hpc_run.py setup` im Terminal ausführen."
        )
    return cfg


def _emit(args: argparse.Namespace, value: dict, text: str) -> int:
    print(json.dumps(value, sort_keys=True) if args.json else text)
    return hpc_run.EXIT_OK


def _options(args: argparse.Namespace) -> ServeOptions:
    return ServeOptions(
        model_name=args.model_name,
        engine_bin=args.engine_bin,
        model_path=args.model_path,
        time_limit=args.time,
        cpus=args.cpus,
        mem=args.mem,
        min_free_mib=args.min_free_mib,
        idle_minutes=args.idle_minutes,
        startup_timeout=args.startup_timeout,
    )


def command_check(args: argparse.Namespace) -> int:
    opts = _options(args)
    opts.validate()
    cfg = connect()
    probe = f"""set -uo pipefail
expand() {{ case "$1" in "~/"*) printf '%s' "$HOME/${{1#\\~/}}";; *) printf '%s' "$1";; esac; }}
engine="$(expand {shlex.quote(opts.engine_bin)})"; model="$(expand {shlex.quote(opts.model_path)})"
[ -x "$engine" ] && echo ENGINE_OK || echo ENGINE_MISSING
[ -f "$model/config.json" ] && echo MODEL_OK || echo MODEL_MISSING
sinfo -h -p amdcpu -o '%a %t' | head -n 1 | sed 's/^/PARTITION /'
"""
    lines = remote(cfg, probe).splitlines()
    nodes = [
        line.split()[0]
        for line in (
            cfg.known_hosts.read_text(encoding="utf-8").splitlines()
            if cfg.known_hosts.exists()
            else []
        )
        if line.strip() and not line.startswith("#")
    ]
    result = {
        "login": "OK",
        "engine": "OK" if "ENGINE_OK" in lines else "MISSING",
        "model": "OK" if "MODEL_OK" in lines else "MISSING",
        "partition": next(
            (line[10:] for line in lines if line.startswith("PARTITION ")), "UNKNOWN"
        ),
        "trusted_nodes": sorted(n for n in nodes if n != cfg.host),
    }
    problems = []
    if result["engine"] != "OK":
        problems.append(f"vLLM fehlt unter {opts.engine_bin}.")
    if result["model"] != "OK":
        problems.append(f"Modell fehlt unter {opts.model_path}.")
    if "epyc01" not in result["trusted_nodes"]:
        problems.append("Hostschlüssel von epyc01 fehlt (`hpc_run.py trust --node epyc01 ...`).")
    if problems and not args.json:
        raise hpc_run.HpcError(
            "Modelldienst auf dem Cluster ist nicht startbereit.", "\n".join(problems)
        )
    return _emit(args, result, "[OK] Login, Engine, Modell und Hostschlüssel sind vorhanden.")


def command_start(args: argparse.Namespace) -> int:
    api_key = os.environ.get(API_KEY_ENV, "")
    cfg = connect()
    value = _json(remote(cfg, submit_script(cfg, _options(args), api_key)).strip().splitlines()[-1])
    if not value or value.get("result") not in {"SUBMITTED", "EXISTS"}:
        raise hpc_run.HpcError("Serve-Job konnte nicht abgeschickt werden.")
    return _emit(args, value, f"Serve-Job {value['job_id']}: {value['result']}")


def command_status(args: argparse.Namespace) -> int:
    cfg = connect()
    value = parse_status(remote(cfg, status_script(cfg)))
    state = value["state"] or {}
    text = (
        f"Job {value['job']['job_id']} {value['job']['slurm_state']} auf "
        f"{value['job']['node'] or '-'}; Phase {state.get('phase', '-')}"
        if value["job"]
        else "Kein Serve-Job aktiv."
    )
    return _emit(args, value, text)


def command_lease(args: argparse.Namespace) -> int:
    cfg = connect()
    value = _json(remote(cfg, lease_script(cfg, args.job)).strip().splitlines()[-1]) or {}
    return _emit(args, value, value.get("result", "UNKNOWN"))


def command_stop(args: argparse.Namespace) -> int:
    cfg = connect()
    remote(cfg, stop_script(cfg))
    return _emit(args, {"result": "STOPPED"}, "Serve-Job beendet.")


def command_tunnel(args: argparse.Namespace) -> int:
    """Foreground SSH port forward; exits (non-zero) when the connection drops."""
    cfg = connect()
    ssh_exe = shutil.which("ssh")
    if ssh_exe is None:
        raise hpc_run.HpcError("Programm 'ssh' nicht gefunden.")
    with tempfile.TemporaryDirectory(prefix="th-tunnel-") as tmp:
        path = Path(tmp) / "ssh_config"
        path.write_text(tunnel_config(cfg, args.node, args.socket, ssh_exe, path), encoding="utf-8")
        print(f"Tunnel 127.0.0.1:{LOCAL_PORT} -> {args.node}:{args.socket}", flush=True)
        completed = subprocess.run(tunnel_command(path, ssh_exe), check=False)
    if completed.returncode != 0:
        raise hpc_run.HpcError(
            f"Tunnel zu {args.node} beendet (Exit-Code {completed.returncode}).",
            "VPN, Hostschlüssel des Knotens (`trust --node`) und Serve-Job prüfen.",
        )
    return hpc_run.EXIT_OK


def add_commands(sub) -> None:
    def serve_options(parser, *, start: bool) -> None:
        parser.add_argument("--model-name", required=start, default="qwen3-hpc")
        parser.add_argument("--engine-bin", default=DEFAULT_ENGINE_BIN)
        parser.add_argument("--model-path", default=DEFAULT_MODEL_PATH)
        parser.add_argument("--time", default="02:00:00", help="SLURM-Zeitlimit (max. 10 h).")
        parser.add_argument("--cpus", type=int, default=8)
        parser.add_argument("--mem", default="32G")
        parser.add_argument("--min-free-mib", type=int, default=20000)
        parser.add_argument("--idle-minutes", type=int, default=10)
        parser.add_argument("--startup-timeout", type=int, default=900)

    check = sub.add_parser("serve-check", help="Login, vLLM, Modell und Knotenschlüssel prüfen.")
    serve_options(check, start=False)
    start = sub.add_parser(
        "serve-start", help=f"vLLM-Job auf Abruf starten (Schlüssel aus ${API_KEY_ENV})."
    )
    serve_options(start, start=True)
    sub.add_parser("serve-status", help="Zustand des Serve-Jobs abfragen.")
    lease = sub.add_parser("serve-lease", help="Nutzung melden (verlängert die Leerlauffrist).")
    lease.add_argument("--job", required=True)
    sub.add_parser("serve-stop", help="Serve-Job beenden.")
    tunnel = sub.add_parser("serve-tunnel", help="SSH-Tunnel 127.0.0.1:8001 zum Job öffnen.")
    tunnel.add_argument("--node", required=True)
    tunnel.add_argument("--socket", required=True)
    for name in ("serve-check", "serve-start", "serve-status", "serve-lease", "serve-stop"):
        sub.choices[name].add_argument("--json", action="store_true")
    tunnel.set_defaults(json=False)


HANDLERS = {
    "serve-check": command_check,
    "serve-start": command_start,
    "serve-status": command_status,
    "serve-lease": command_lease,
    "serve-stop": command_stop,
    "serve-tunnel": command_tunnel,
}
