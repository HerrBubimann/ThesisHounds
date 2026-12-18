"""The native dev launcher stays on loopback, forces mock inference and stops what it started."""

import socket
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from infrastructure.scripts import run_dev


class FakeProcess:
    def __init__(self, exits_after=None):
        self.pid = 4242
        self.calls = 0
        self.exits_after = exits_after
        self.waited = False

    def poll(self):
        self.calls += 1
        return 0 if self.exits_after is not None and self.calls > self.exits_after else None

    def wait(self, timeout=None):
        self.waited = True
        return 0

    def kill(self):
        raise AssertionError("not expected")


def test_environment_forces_mock_development_and_the_pinned_backend():
    env = run_dev.dev_environment(
        {"INFERENCE_MODE": "local_pilot", "PYTHONPATH": "extra", "KEEP": "1"}
    )
    assert env["INFERENCE_MODE"] == "mock" and env["SECURITY_MODE"] == "DEVELOPMENT"
    assert env["BACKEND_URL"] == "http://127.0.0.1:8000" and env["KEEP"] == "1"
    assert env["PYTHONPATH"].startswith(str(run_dev.ROOT)) and env["PYTHONPATH"].endswith("extra")


def test_commands_bind_loopback_only():
    backend = run_dev.backend_command("py")
    assert backend[backend.index("--host") + 1] == "127.0.0.1"
    assert backend[backend.index("--port") + 1] == "8000" and "--reload" not in backend
    assert run_dev.backend_command("py", reload=True)[-1] == "--reload"
    frontend = run_dev.frontend_command("py", 8600)
    assert "--server.address=127.0.0.1" in frontend and "--server.port=8600" in frontend
    assert not any("0.0.0.0" in part for part in [*backend, *frontend])  # nosec B104


def test_port_probe_and_http_readiness_against_a_local_server():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200 if self.path == "/health" else 503)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert run_dev.port_in_use(port)
        assert run_dev.responds(port, "/health")
        assert not run_dev.responds(port, "/broken")
    finally:
        server.shutdown()
        server.server_close()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        free = probe.getsockname()[1]
    assert not run_dev.port_in_use(free) and not run_dev.responds(free, "/health")


def test_readiness_fails_fast_when_the_process_exits_or_time_runs_out(monkeypatch):
    assert not run_dev.wait_until_ready(FakeProcess(exits_after=0), 1, "/", 5)
    monkeypatch.setattr(run_dev, "responds", lambda port, path: False)
    ticks = iter([0, 0, 2, 4, 6])
    assert not run_dev.wait_until_ready(
        FakeProcess(), 1, "/", 5, clock=lambda: next(ticks), pause=lambda _: None
    )
    monkeypatch.setattr(run_dev, "responds", lambda port, path: True)
    assert run_dev.wait_until_ready(FakeProcess(), 1, "/", 5)


def launcher(monkeypatch, *, ready=True, exits_after=None):
    started, stopped = [], []

    def start(command, env, cwd):
        process = FakeProcess(exits_after)
        started.append((command, env, cwd))
        return process

    monkeypatch.setattr(run_dev, "port_in_use", lambda port: False)
    monkeypatch.setattr(run_dev, "start", start)
    monkeypatch.setattr(run_dev, "stop", lambda process: stopped.append(process))
    monkeypatch.setattr(run_dev, "wait_until_ready", lambda *args: ready)
    return started, stopped


def test_launcher_runs_both_services_and_stops_them_on_interrupt(monkeypatch):
    started, stopped = launcher(monkeypatch)

    def interrupt(_):
        raise KeyboardInterrupt

    assert run_dev.main([], python="py", environ={}, pause=interrupt) == 0
    assert [cwd for _, _, cwd in started] == [run_dev.ROOT, run_dev.ROOT / "frontend"]
    assert all(env["INFERENCE_MODE"] == "mock" for _, env, _ in started)
    assert len([p for p in stopped if p is not None]) == 2


def test_launcher_stops_everything_when_a_service_fails(monkeypatch):
    started, stopped = launcher(monkeypatch, ready=False)
    assert run_dev.main([], python="py", environ={}) == 1
    assert len(started) == 1 and stopped[0] is None and stopped[1] is not None
    started, stopped = launcher(monkeypatch, exits_after=1)
    assert run_dev.main([], python="py", environ={}, pause=lambda _: None) == 1
    assert len(started) == 2 and all(p is not None for p in stopped)


def test_launcher_refuses_occupied_ports_without_starting(monkeypatch, capsys):
    monkeypatch.setattr(run_dev, "port_in_use", lambda port: port == 8000)
    monkeypatch.setattr(run_dev, "start", lambda *args: pytest.fail("must not start"))
    assert run_dev.main([]) == 2
    assert "8000" in capsys.readouterr().err


def test_stop_ends_the_process_tree_on_each_platform(monkeypatch):
    calls = []
    monkeypatch.setattr(run_dev.subprocess, "run", lambda command, **kwargs: calls.append(command))
    monkeypatch.setattr(run_dev, "os", SimpleNamespace(name="nt"))
    process = FakeProcess()
    run_dev.stop(process)
    assert calls == [["taskkill", "/T", "/F", "/PID", "4242"]] and process.waited
    signals = []
    monkeypatch.setattr(
        run_dev, "os", SimpleNamespace(name="posix", killpg=lambda pid, sig: signals.append(pid))
    )
    run_dev.stop(FakeProcess())
    assert signals == [4242]
    run_dev.stop(None)
    run_dev.stop(FakeProcess(exits_after=0))
    assert len(calls) == 1 and len(signals) == 1


def test_stop_kills_a_process_that_ignores_termination(monkeypatch):
    killed = []

    class Stubborn(FakeProcess):
        def wait(self, timeout=None):
            if not killed:
                raise subprocess.TimeoutExpired("x", timeout)
            return 0

        def kill(self):
            killed.append(True)

    monkeypatch.setattr(run_dev.subprocess, "run", lambda command, **kwargs: None)
    monkeypatch.setattr(run_dev, "os", SimpleNamespace(name="nt"))
    run_dev.stop(Stubborn())
    assert killed == [True]


# --------------------------------------------------------------------- HPC mode

SERVING = (
    "# synthetic external pilot settings\n"
    "CONFIG_DIR=C:/ApprovedPilot/config\n"
    "PILOT_MODEL_ID=qwen\n"
    "PILOT_PROFILE_ID=pa1-example\n"
    "PILOT_DOCUMENT_DIR=C:/ApprovedPilot/documents\n"
    "HPC_IDLE_MINUTES=15\n"
)


def check_result(state=None, code=0, stderr=""):
    state = state or {
        "login": "OK",
        "engine": "OK",
        "model": "OK",
        "partition": "up idle",
        "trusted_nodes": ["epyc01"],
    }
    return SimpleNamespace(returncode=code, stdout=run_dev.json.dumps(state) + "\n", stderr=stderr)


def hpc_launcher(monkeypatch, tmp_path, *, check=None):
    started, stopped = launcher(monkeypatch)
    path = tmp_path / "serving.env"
    path.write_text(SERVING, encoding="utf-8")
    calls = []

    def run(command, **kwargs):
        calls.append((command, kwargs))
        return check or check_result()

    environ = {"THESISHOUNDS_SERVING_ENV": str(path), "VLLM_AUTH_TOKEN": "stale-env-token"}
    return started, stopped, calls, run, environ


def test_serving_file_must_be_outside_repo_complete_and_allowlisted(tmp_path):
    with pytest.raises(ValueError, match="Repository"):
        run_dev.load_serving(run_dev.ROOT / "serving.env")
    with pytest.raises(ValueError, match="docs/setup_und_betrieb.md"):
        run_dev.load_serving(tmp_path / "missing.env")
    path = tmp_path / "serving.env"
    path.write_text(SERVING + "INFERENCE_MODE=mock\n", encoding="utf-8")
    with pytest.raises(ValueError, match="INFERENCE_MODE"):
        run_dev.load_serving(path)
    path.write_text("CONFIG_DIR=x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="PILOT_MODEL_ID"):
        run_dev.load_serving(path)
    path.write_text(SERVING, encoding="utf-8")
    assert run_dev.load_serving(path)["HPC_IDLE_MINUTES"] == "15"


def test_hpc_mode_checks_the_cluster_and_gives_the_key_only_to_the_backend(monkeypatch, tmp_path):
    started, _, calls, run, environ = hpc_launcher(monkeypatch, tmp_path)

    def interrupt(_):
        raise KeyboardInterrupt

    assert (
        run_dev.main(["--inference", "hpc"], python="py", environ=environ, pause=interrupt, run=run)
        == 0
    )
    (_, backend, _), (_, frontend, _) = started
    assert backend["INFERENCE_MODE"] == "local_pilot" and backend["VLLM_HPC_SERVING"] == "true"
    assert backend["VLLM_BASE_URL"] == "http://127.0.0.1:8001"
    assert backend["VLLM_AUTH_TOKEN"] != "stale-env-token" and len(backend["VLLM_AUTH_TOKEN"]) >= 32
    assert backend["PILOT_PROFILE_ID"] == "pa1-example" and backend["HPC_IDLE_MINUTES"] == "15"
    assert "VLLM_AUTH_TOKEN" not in frontend or frontend["VLLM_AUTH_TOKEN"] == "stale-env-token"
    assert frontend["INFERENCE_MODE"] == "mock"  # the UI process never talks to a model
    actions = [command[2] for command, _ in calls]
    assert actions == ["serve-check", "serve-stop"]
    assert all(kwargs["env"]["TH_HPC_NO_NOTIFY"] == "1" for _, kwargs in calls)


@pytest.mark.parametrize(
    "check,fragment",
    [
        (check_result(code=2, stderr="[FEHLER] slurmfront ist nicht erreichbar"), "erreichbar"),
        (check_result({"engine": "MISSING", "model": "OK", "trusted_nodes": ["epyc01"]}), "vLLM"),
        (check_result({"engine": "OK", "model": "MISSING", "trusted_nodes": ["epyc01"]}), "Modell"),
        (check_result({"engine": "OK", "model": "OK", "trusted_nodes": []}), "trust --node"),
    ],
)
def test_hpc_mode_refuses_to_start_when_the_cluster_is_not_ready(
    monkeypatch, tmp_path, capsys, check, fragment
):
    started, _, calls, run, environ = hpc_launcher(monkeypatch, tmp_path, check=check)
    assert run_dev.main(["--inference", "hpc"], python="py", environ=environ, run=run) == 2
    assert not started and [c[0][2] for c in calls] == ["serve-check"]
    assert fragment in capsys.readouterr().err


def test_hpc_mode_needs_the_tunnel_port_and_its_configuration(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(run_dev, "port_in_use", lambda port: port == 8001)
    monkeypatch.setattr(run_dev, "start", lambda *args: pytest.fail("must not start"))
    assert run_dev.main(["--inference", "hpc"]) == 2
    assert "8001" in capsys.readouterr().err
    monkeypatch.setattr(run_dev, "port_in_use", lambda port: False)
    environ = {"THESISHOUNDS_SERVING_ENV": str(tmp_path / "absent.env")}
    assert run_dev.main(["--inference", "hpc"], environ=environ) == 2
    assert "nicht konfiguriert" in capsys.readouterr().err


@pytest.mark.parametrize(
    "outcome",
    [
        run_dev.subprocess.TimeoutExpired(["serve-stop"], 60),  # VPN dropped at exit
        FileNotFoundError("python"),
        SimpleNamespace(returncode=2, stdout="", stderr="[FEHLER] SSH"),
    ],
)
def test_failed_cluster_release_on_exit_is_reported_not_raised(
    monkeypatch, tmp_path, capsys, outcome
):
    started, stopped, _, _, environ = hpc_launcher(monkeypatch, tmp_path)
    actions = []

    def run(command, **_kwargs):
        actions.append(command[2])
        if command[2] == "serve-check":
            return check_result()
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    def interrupt(_):
        raise KeyboardInterrupt

    assert (
        run_dev.main(["--inference", "hpc"], python="py", environ=environ, pause=interrupt, run=run)
        == 0
    )
    assert actions == ["serve-check", "serve-stop"] and len(stopped) == 2
    error = capsys.readouterr().err
    assert "endet nach der Leerlaufzeit selbst" in error and "serve-stop" in error
