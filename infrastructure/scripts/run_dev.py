"""Start backend and Streamlit frontend natively in mock mode and stop both together.

Development only: synthetic or authorized public test material, loopback addresses, no
Docker network isolation. The frontend's pinned transport only accepts the backend on
port 8000, so that port is fixed. Subprocesses use fixed argument lists without a shell;
only the numeric PID of a process started here is passed to taskkill.
"""

import argparse
import http.client
import os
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
        "--server.fileWatcherType=poll",
        "--server.maxUploadSize=30",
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
    return parser.parse_args(argv)


def main(argv=None, *, python=sys.executable, environ=None, pause=time.sleep):
    args = parse(argv)
    busy = [port for port in (BACKEND_PORT, args.frontend_port) if port_in_use(port)]
    if busy:
        say(
            "Port belegt: "
            + ", ".join(map(str, busy))
            + ". Laufende Instanz zuerst beenden; es wird nichts gestartet.",
            file=sys.stderr,
        )
        return 2
    env = dev_environment(os.environ if environ is None else environ)
    backend = frontend = None
    try:
        say("Starte Backend (Mock-Inferenz) auf http://127.0.0.1:8000 ...")
        backend = start(backend_command(python, reload=args.reload), env, ROOT)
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


if __name__ == "__main__":
    sys.exit(main())
