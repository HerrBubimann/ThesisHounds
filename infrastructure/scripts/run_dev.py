"""Start backend and Streamlit frontend natively and stop both together.

Default: mock inference. ``--inference hpc``: all model calls go to an on-demand vLLM job
on the DHBW HPC cluster through a pinned SSH tunnel (127.0.0.1:8001); the UI stays local.
The HPC mode reads its pilot settings from a file outside the repository, checks login,
host keys, engine and model on the cluster before starting, and cancels the cluster job
when it ends. There is no fallback to the mock or a local model.

Development only: synthetic or authorized public test material, loopback addresses, no
Docker network isolation. The frontend's pinned transport only accepts the backend on
port 8000, so that port is fixed. Subprocesses use fixed argument lists without a shell;
only the numeric PID of a process started here is passed to taskkill.
"""

import argparse
import http.client
import json
import os
import secrets
import signal
import socket
import subprocess  # nosec B404
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOST = "127.0.0.1"
BACKEND_PORT = 8000
TUNNEL_PORT = 8001
HPC_SCRIPT = ROOT / "infrastructure" / "scripts" / "hpc_run.py"
# Only these keys are taken from the external serving file; everything else is fixed.
SERVING_KEYS = frozenset(
    {
        "CONFIG_DIR",
        "PILOT_MODEL_ID",
        "PILOT_PROFILE_ID",
        "PILOT_DOCUMENT_DIR",
        "DOCUMENT_STORE_DIR",
        "MAX_CONCURRENT_MODEL_REQUESTS",
        "LLM_CHAT_TIMEOUT",
        "HPC_ENGINE_BIN",
        "HPC_MODEL_PATH",
        "HPC_TIME_LIMIT",
        "HPC_IDLE_MINUTES",
        "HPC_QUEUE_TIMEOUT_SECONDS",
        "HPC_STARTUP_TIMEOUT_SECONDS",
    }
)


def say(*parts, **options):
    print(*parts, **options, flush=True)  # Visible immediately, also when piped.


def dev_environment(base):
    env = dict(base)
    env.update(
        {
            "SECURITY_MODE": "DEVELOPMENT",
            "INFERENCE_MODE": "mock",
            "OLLAMA_BASE_URL": "http://localhost:11434",
            "BACKEND_URL": f"http://{HOST}:{BACKEND_PORT}",
            "PYTHONPATH": os.pathsep.join(filter(None, [str(ROOT), base.get("PYTHONPATH")])),
            "PYTHONUTF8": "1",
        }
    )
    return env


def serving_file(environ):
    """External HPC pilot settings next to hpc.env (never inside the repository)."""
    if environ.get("THESISHOUNDS_SERVING_ENV"):
        return Path(environ["THESISHOUNDS_SERVING_ENV"]).expanduser()
    if os.name == "nt" and environ.get("APPDATA"):
        return Path(environ["APPDATA"]) / "ThesisHounds" / "serving.env"
    base = environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "thesishounds" / "serving.env"


def load_serving(path):
    if path.resolve().is_relative_to(ROOT):
        raise ValueError(f"{path} liegt im Repository; Einstellungen gehören nach außen.")
    if not path.is_file():
        raise ValueError(
            f"{path} fehlt. Vorlage in docs/setup_und_betrieb.md "
            "(App-Modelldienst auf Abruf) übernehmen."
        )
    values = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if key not in SERVING_KEYS:
            raise ValueError(f"{key} ist in {path.name} nicht erlaubt.")
        values[key] = value.strip('"').strip("'")
    missing = {"CONFIG_DIR", "PILOT_MODEL_ID", "PILOT_PROFILE_ID", "PILOT_DOCUMENT_DIR"} - set(
        values
    )
    if missing:
        raise ValueError(f"In {path.name} fehlen: {', '.join(sorted(missing))}.")
    return values


def hpc_environment(env, serving, token):
    """Backend-only settings: real inference on the cluster job, no mock, no fallback."""
    backend = {key: value for key, value in env.items() if not key.startswith("VLLM_")}
    backend.update(serving)
    backend.update(
        {
            "INFERENCE_MODE": "local_pilot",
            "LOCAL_INFERENCE_PROVIDER": "vllm",
            "VLLM_HPC_SERVING": "true",
            "VLLM_BASE_URL": f"http://{HOST}:{TUNNEL_PORT}",
            "VLLM_AUTH_TOKEN": token,
            "PILOT_ARCHITECTURE": "A",
            "TH_HPC_NO_NOTIFY": "1",
        }
    )
    return backend


def hpc_command(python, action, serving=None):
    command = [python, str(HPC_SCRIPT), action, "--json"]
    if action == "serve-check" and serving:
        for key, flag in (("HPC_ENGINE_BIN", "--engine-bin"), ("HPC_MODEL_PATH", "--model-path")):
            if serving.get(key):
                command += [flag, serving[key]]
    return command


def preflight(python, serving, env, *, run=subprocess.run):
    """VPN, login, pinned host keys, engine and model on the cluster; nothing is started."""
    result = run(  # nosec B603
        hpc_command(python, "serve-check", serving),
        env=env,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        return False, (result.stderr or result.stdout).strip()
    try:
        state = json.loads(result.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        return False, "Unerwartete Antwort der Clusterprüfung."
    problems = []
    if state.get("engine") != "OK":
        problems.append("vLLM ist auf dem Cluster nicht installiert.")
    if state.get("model") != "OK":
        problems.append("Das Modell liegt nicht auf dem Cluster.")
    if "epyc01" not in state.get("trusted_nodes", []):
        problems.append(
            "Hostschlüssel von epyc01 fehlt: hpc_run.py trust --node epyc01 --fingerprint ..."
        )
    return not problems, "\n".join(problems) or "Cluster bereit."


def backend_command(python, *, reload=False):
    command = [
        python,
        "-m",
        "uvicorn",
        "app.main:app",
        "--app-dir",
        "backend",
        "--host",
        HOST,
        "--port",
        str(BACKEND_PORT),
        "--no-access-log",
    ]
    return [*command, "--reload"] if reload else command


def frontend_command(python, port):
    return [
        python,
        "-m",
        "streamlit",
        "run",
        "app.py",
        f"--server.address={HOST}",
        f"--server.port={port}",
        "--server.headless=true",
    ]


def port_in_use(port, host=HOST):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.5)
        return probe.connect_ex((host, port)) == 0


def responds(port, path, host=HOST):
    connection = http.client.HTTPConnection(host, port, timeout=2)
    try:
        connection.request("GET", path)
        return connection.getresponse().status < 500
    except OSError:
        return False
    finally:
        connection.close()


def wait_until_ready(process, port, path, timeout, *, clock=time.monotonic, pause=time.sleep):
    deadline = clock() + timeout
    while clock() < deadline:
        if process.poll() is not None:
            return False
        if responds(port, path):
            return True
        pause(0.5)
    return False


def start(command, env, cwd):
    options = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if os.name == "nt"
        else {"start_new_session": True}
    )
    return subprocess.Popen(command, env=env, cwd=cwd, **options)  # nosec B603


def stop(process):
    """Stop the whole process tree; uvicorn --reload and Streamlit spawn children."""
    if process is None or process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(  # nosec B603 B607
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
        )
    else:
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def parse(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--frontend-port", type=int, default=8501)
    parser.add_argument("--reload", action="store_true", help="Backend bei Codeänderung neu laden")
    parser.add_argument("--open", action="store_true", help="Oberfläche im Browser öffnen")
    parser.add_argument("--timeout", type=float, default=90, help="Sekunden bis zur Bereitschaft")
    parser.add_argument(
        "--inference",
        choices=["mock", "hpc"],
        default="mock",
        help="mock (Standard) oder hpc: Modellaufrufe auf dem HPC-Cluster per SSH-Tunnel",
    )
    return parser.parse_args(argv)


def main(argv=None, *, python=sys.executable, environ=None, pause=time.sleep, run=subprocess.run):
    args = parse(argv)
    hpc = args.inference == "hpc"
    ports = (BACKEND_PORT, args.frontend_port, *((TUNNEL_PORT,) if hpc else ()))
    busy = [port for port in ports if port_in_use(port)]
    if busy:
        say(
            "Port belegt: "
            + ", ".join(map(str, busy))
            + ". Laufende Instanz zuerst beenden; es wird nichts gestartet.",
            file=sys.stderr,
        )
        return 2
    env = dev_environment(os.environ if environ is None else environ)
    backend_env = env
    if hpc:
        try:
            serving = load_serving(serving_file(env))
        except (OSError, ValueError) as exc:
            say(f"HPC-Modus nicht konfiguriert: {exc}", file=sys.stderr)
            return 2
        say("Prüfe VPN, SSH-Login, Hostschlüssel, vLLM und Modell auf dem Cluster ...")
        tool_env = {**env, "TH_HPC_NO_NOTIFY": "1"}
        ok, message = preflight(python, serving, tool_env, run=run)
        if not ok:
            say(f"Cluster nicht startbereit:\n{message}", file=sys.stderr)
            return 2
        # Per-session key: only this backend and the job know it; nothing is stored.
        backend_env = hpc_environment(env, serving, secrets.token_urlsafe(32))
    backend = frontend = None
    try:
        mode = "HPC-Cluster auf Abruf" if hpc else "Mock-Inferenz"
        say(f"Starte Backend ({mode}) auf http://127.0.0.1:8000 ...")
        backend = start(backend_command(python, reload=args.reload), backend_env, ROOT)
        if not wait_until_ready(backend, BACKEND_PORT, "/health", args.timeout):
            say("Backend wurde nicht bereit. Ausgabe oben prüfen.", file=sys.stderr)
            return 1
        say(f"Starte Frontend auf http://127.0.0.1:{args.frontend_port} ...")
        frontend = start(frontend_command(python, args.frontend_port), env, ROOT / "frontend")
        if not wait_until_ready(frontend, args.frontend_port, "/_stcore/health", args.timeout):
            say("Frontend wurde nicht bereit. Ausgabe oben prüfen.", file=sys.stderr)
            return 1
        url = f"http://localhost:{args.frontend_port}"
        say(f"\nThesisHounds läuft: {url}  ·  API-Doku: http://localhost:8000/docs")
        say("Nur synthetische oder autorisierte öffentliche Testdaten. Beenden mit Strg+C.")
        if hpc:
            say(
                "Der Cluster-Job startet bei der ersten KI-Analyse und endet nach Leerlauf "
                "oder beim Beenden."
            )
        if args.open:
            webbrowser.open(url)
        while backend.poll() is None and frontend.poll() is None:
            pause(1)
        say("Ein Prozess wurde beendet; der andere wird ebenfalls gestoppt.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        say("\nBeende Frontend und Backend ...")
        return 0
    finally:
        stop(frontend)
        stop(backend)
        if hpc and backend is not None:
            # A hard process stop skips the backend's own cleanup; release the GPU here.
            say("Beende den Cluster-Job (falls aktiv) ...")
            release_cluster_job(python, env, run=run)


def release_cluster_job(python, env, *, run=subprocess.run):
    """Best effort on exit; the job also ends itself after its idle period."""
    hint = (
        "Clusterjob ließ sich nicht beenden; er endet nach der Leerlaufzeit selbst. "
        "Sofort freigeben: hpc_run.py serve-stop"
    )
    try:
        result = run(  # nosec B603
            hpc_command(python, "serve-stop"),
            env={**env, "TH_HPC_NO_NOTIFY": "1"},
            cwd=ROOT,
            capture_output=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        say(hint, file=sys.stderr)
        return False
    if result.returncode != 0:
        say(hint, file=sys.stderr)
        return False
    return True


if __name__ == "__main__":
    sys.exit(main())
