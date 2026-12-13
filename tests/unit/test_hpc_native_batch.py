"""Native HPC engine lifecycle: provisioned files, bounded startup and worker cleanup."""

import argparse
import json
import signal
import subprocess
import urllib.error
from contextlib import contextmanager
from pathlib import Path

import pytest

from infrastructure.scripts import hpc_native_batch as native


def arguments(tmp_path, engine="vllm"):
    executable = tmp_path / engine
    executable.write_text("provisioned executable")
    model = tmp_path / "model"
    model.mkdir()
    (model / "config.json").write_text("{}")
    (model / "weights.safetensors").write_text("fixture")
    return argparse.Namespace(
        engine=engine,
        engine_bin=str(executable),
        model="qwen3-hpc",
        model_path=str(model),
        seed_config=None,
        prompts=None,
        repeats=1,
        startup_timeout=5,
        output=tmp_path / "out",
    )


def test_vllm_uses_local_snapshot_loopback_and_single_gpu(tmp_path):
    args = arguments(tmp_path)
    command = native.server_command(args, Path(args.engine_bin), 21234)
    assert command[:3] == [args.engine_bin, "serve", args.model_path]
    assert command[command.index("--host") + 1] == "127.0.0.1"
    assert command[command.index("--tensor-parallel-size") + 1] == "1"
    assert "--trust-remote-code" not in command and "--no-enable-prefix-caching" in command
    (Path(args.model_path) / "weights.safetensors").unlink()
    with pytest.raises(ValueError, match="Safetensors"):
        native.server_command(args, Path(args.engine_bin), 21234)


def test_magnitude_seed_is_isolated_and_external_providers_rejected(tmp_path):
    seed = tmp_path / "seed.json"
    config = {
        "models": {"fixture": "opaque CLI-owned configuration"},
        "network": {"enabled": True, "apiKey": "old-key"},
        "autoDownloadUpdates": True,
        "providers": {},
    }
    seed.write_text(json.dumps(config))
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    native.prepare_magnitude(seed, scratch)
    copied = json.loads((scratch / ".magnitude/config.json").read_text())
    assert copied["models"] == config["models"]
    assert copied["network"] == {"enabled": False, "bind": "127.0.0.1", "requireApiKey": True}
    assert copied["autoDownloadUpdates"] is False
    assert json.loads(seed.read_text()) == config
    config["providers"] = {"external": {"url": "https://example.invalid"}}
    seed.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="Provider"):
        native.prepare_magnitude(seed, scratch)


def test_environment_preserves_slurm_gpu_visibility_and_discards_ambient_credentials(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "GPU-assigned-by-slurm")
    monkeypatch.setenv("HF_TOKEN", "secret")
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secret")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid")
    env = native.engine_environment(tmp_path, Path("/engines/vllm/bin/vllm"), "job-key")
    assert env["CUDA_VISIBLE_DEVICES"] == "GPU-assigned-by-slurm"
    assert all(
        key not in env
        for key in ("HF_TOKEN", "OPENAI_API_KEY", "AWS_SECRET_ACCESS_KEY", "HTTPS_PROXY")
    )
    assert env["HOME"] == str(tmp_path) and env["HF_HUB_OFFLINE"] == "1"
    assert env["VLLM_API_KEY"] == "job-key" and env["MAGNITUDE_NETWORK_KEY"] == "job-key"


class FakeProcess:
    pid = 1234

    def poll(self):
        return None


@pytest.mark.parametrize(
    "engine,path", [("vllm", "/v1/models"), ("magnitude", "/inference/v1/models")]
)
def test_readiness_retries_then_requires_exact_unique_model(monkeypatch, engine, path):
    calls = []

    def post(base_url, endpoint, payload, timeout, **kwargs):
        calls.append((endpoint, kwargs))
        if len(calls) == 1:
            raise urllib.error.URLError("not started")
        return {"data": [{"id": "m"}]}

    monkeypatch.setattr(native.batch, "post_json", post)
    monkeypatch.setattr(native.time, "sleep", lambda *_: None)
    native.wait_ready(FakeProcess(), "http://127.0.0.1:21234", engine, "m", "key", 1)
    assert len(calls) == 2 and calls[-1] == (path, {"api_key": "key"})
    with pytest.raises(ValueError, match="Modell-ID"):
        native.wait_ready(FakeProcess(), "http://127.0.0.1:21234", engine, "wrong", "key", 1)


def test_readiness_reports_dead_process_and_timeout(monkeypatch):
    process = FakeProcess()
    monkeypatch.setattr(process, "poll", lambda: 1)
    with pytest.raises(ValueError, match="beendet"):
        native.wait_ready(process, "http://127.0.0.1:1", "vllm", "m", "key", 1)
    with pytest.raises(ValueError, match="nicht bereit"):
        native.wait_ready(process, "http://127.0.0.1:1", "vllm", "m", "key", 0)


def test_shutdown_kills_worker_group_even_if_parent_has_exited(monkeypatch):
    signals, waits = [], []
    process = FakeProcess()

    def wait(timeout):
        waits.append(timeout)
        if len(waits) == 1:
            raise subprocess.TimeoutExpired("vllm", timeout)

    process.wait = wait
    monkeypatch.setattr(
        native.os, "killpg", lambda pid, sig: signals.append((pid, sig)), raising=False
    )
    # SIGKILL is not defined by Python on Windows; emulate the Linux worker contract.
    monkeypatch.setattr(native.signal, "SIGKILL", 9, raising=False)
    native.stop_server(process)
    assert signals == [(1234, signal.SIGTERM), (1234, 9)]
    assert waits == [15, 15]


@pytest.mark.parametrize("failure", [None, "startup", "batch"])
def test_job_always_stops_server_and_removes_scratch(monkeypatch, tmp_path, failure):
    args = arguments(tmp_path)
    monkeypatch.setattr(native.sys, "platform", "linux")
    monkeypatch.setattr(native.os, "access", lambda *_: True)
    monkeypatch.delenv("SLURM_TMPDIR", raising=False)
    monkeypatch.setenv("TH_HPC_API_KEY", "previous-key")
    monkeypatch.setattr(
        native.subprocess, "run", lambda *a, **k: argparse.Namespace(stdout="0.34.0\n")
    )
    started, stopped, batches = [], [], []

    def launch(command, **kwargs):
        assert kwargs["start_new_session"]
        assert "--host" in command and kwargs["env"]["VLLM_API_KEY"] != "previous-key"
        started.append(kwargs["env"])
        return FakeProcess()

    def wait(*_args):
        if failure == "startup":
            raise ValueError("startup error")

    def run_batch(argv):
        batches.append(argv)
        assert native.os.environ["TH_HPC_API_KEY"] == started[0]["VLLM_API_KEY"]
        if failure == "batch":
            raise KeyboardInterrupt
        return 1  # Preserve partial batch failure exit codes.

    @contextmanager
    def port(_engine):
        yield 21234

    monkeypatch.setattr(native, "server_port", port)
    monkeypatch.setattr(native.subprocess, "Popen", launch)
    monkeypatch.setattr(native, "wait_ready", wait)
    monkeypatch.setattr(native, "stop_server", lambda process: stopped.append(process.pid))
    monkeypatch.setattr(native.batch, "main", run_batch)
    if failure:
        with pytest.raises(ValueError if failure == "startup" else KeyboardInterrupt):
            native.run(args)
    else:
        assert native.run(args) == 1
        assert batches[0][:2] == ["--engine", "vllm"]
        assert json.loads((args.output / "engine.json").read_text())["version"] == "0.34.0"
    assert stopped == [1234]
    assert not Path(started[0]["HOME"]).exists()
    assert native.os.environ["TH_HPC_API_KEY"] == "previous-key"


def test_wrong_version_never_starts_engine(monkeypatch, tmp_path):
    args = arguments(tmp_path)
    monkeypatch.setattr(native.sys, "platform", "linux")
    monkeypatch.setattr(native.os, "access", lambda *_: True)
    monkeypatch.delenv("SLURM_TMPDIR", raising=False)
    monkeypatch.setattr(
        native.subprocess, "run", lambda *a, **k: argparse.Namespace(stdout="0.1.0\n")
    )
    with pytest.raises(ValueError, match="0.34.0"):
        native.run(args)


@pytest.mark.skipif(native.sys.platform != "linux", reason="Linux node port ownership")
def test_magnitude_does_not_attach_to_an_existing_server():
    import socket

    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 10100))
        with pytest.raises(ValueError, match="belegt"), native.server_port("magnitude"):
            pytest.fail("occupied port must not be reused")
