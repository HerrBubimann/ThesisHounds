"""Linux process smoke tests with a synthetic engine, also runnable with stdlib unittest.

python -m unittest discover -s tests/integration -p test_hpc_native_lifecycle.py
"""

import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FAKE_ENGINE = r"""#!/usr/bin/env python3
import json, os, signal, subprocess, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer

if "--version" in sys.argv:
    print("0.3.8" if os.environ.get("TH_HPC_TEST_ENGINE") == "magnitude" else "0.34.0")
    raise SystemExit(0)
mode = os.environ.get("TH_HPC_TEST_MODE", "success")
magnitude = os.environ.get("TH_HPC_TEST_ENGINE") == "magnitude"
port = 10100 if magnitude else int(sys.argv[sys.argv.index("--port") + 1])
model = "test-model" if magnitude else sys.argv[sys.argv.index("--served-model-name") + 1]
if magnitude:
    with open(os.path.join(os.environ["HOME"], ".magnitude", "config.json")) as seed:
        config = json.load(seed)
    assert config["network"]["enabled"] is False
    assert config["autoDownloadUpdates"] is False
worker = subprocess.Popen([sys.executable, "-c",
    "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(120)"])
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        if mode in ("timeout", "cancel"):
            self.send_error(503)
            return
        self.respond({"data": [{"id": model}]})
    def do_POST(self):
        assert self.headers.get("Authorization") == "Bearer " + os.environ["VLLM_API_KEY"]
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        expected = "/inference/v1/chat/completions" if magnitude else "/v1/chat/completions"
        assert self.path == expected and payload["model"] == model
        if mode == "failure":
            self.send_error(500)
            return
        self.respond({"model": model, "choices": [{"message": {"role": "assistant",
            "content": "synthetic answer"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 2, "completion_tokens": 3}})
    def respond(self, body):
        raw = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
server = HTTPServer(("127.0.0.1", port), Handler)
with open(os.environ["TH_HPC_TEST_MARKER"], "w") as marker:
    json.dump({"parent": os.getpid(), "worker": worker.pid}, marker)
server.serve_forever()
"""


@unittest.skipUnless(sys.platform == "linux", "Linux process groups and executable scripts")
class NativeLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="th-hpc-test-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        executable = self.root / "vllm"
        executable.write_text(FAKE_ENGINE)
        executable.chmod(0o700)
        model = self.root / "model"
        model.mkdir()
        (model / "config.json").write_text("{}")
        (model / "weights.safetensors").write_text("synthetic fixture")
        prompts = self.root / "prompts.jsonl"
        prompts.write_text(json.dumps({"id": "fixture", "prompt": "synthetic"}) + "\n")
        self.output = self.root / "output"
        self.marker = self.root / "pids.json"
        self.command = [
            sys.executable,
            "-m",
            "infrastructure.scripts.hpc_native_batch",
            "--engine",
            "vllm",
            "--engine-bin",
            str(executable),
            "--model",
            "test-model",
            "--model-path",
            str(model),
            "--prompts",
            str(prompts),
            "--output",
            str(self.output),
        ]

    def start(self, mode, engine="vllm"):
        command = list(self.command)
        if engine == "magnitude":
            command[command.index("--engine") + 1] = engine
            index = command.index("--model-path")
            command[index] = "--seed-config"
            seed = self.root / "seed.json"
            seed.write_text(json.dumps({"models": {"fixture": "CLI-owned configuration"}}))
            command[index + 1] = str(seed)
        env = {
            **os.environ,
            "TH_HPC_TEST_MODE": mode,
            "TH_HPC_TEST_ENGINE": engine,
            "TH_HPC_TEST_MARKER": str(self.marker),
            "PYTHONPATH": str(ROOT),
            "SLURM_TMPDIR": str(self.root),
            "HOME": str(self.root),
        }
        process = subprocess.Popen(
            command + ["--startup-timeout", "2"],
            cwd=ROOT,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.addCleanup(self.clean_processes, process)
        return process

    def clean_processes(self, process):
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        if self.marker.exists():
            try:
                os.killpg(json.loads(self.marker.read_text())["parent"], signal.SIGKILL)
            except ProcessLookupError:
                pass

    def assert_workers_stopped(self):
        self.assertTrue(self.marker.exists(), "synthetic engine did not start")
        pids = json.loads(self.marker.read_text())
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            active = []
            for pid in pids.values():
                stat = Path(f"/proc/{pid}/stat")
                try:
                    if stat.read_text().split()[2] != "Z":
                        active.append(pid)
                except FileNotFoundError:
                    pass
            if not active:
                break
            time.sleep(0.05)
        self.assertFalse(active, f"engine workers still running: {active}")
        self.assertFalse(list(self.root.glob("th-hpc-*")), "scratch directory retained")

    def test_success_writes_results_and_stops_worker_group(self):
        process = self.start("success")
        stdout, stderr = process.communicate(timeout=30)
        self.assertEqual(process.returncode, 0, stdout + stderr)
        self.assertEqual(json.loads((self.output / "summary.json").read_text())["engine"], "vllm")
        self.assert_workers_stopped()

    def test_request_failure_preserves_results_and_stops_workers(self):
        process = self.start("failure")
        stdout, stderr = process.communicate(timeout=30)
        self.assertEqual(process.returncode, 1, stdout + stderr)
        self.assertIn("HTTPError", (self.output / "results.jsonl").read_text())
        self.assert_workers_stopped()

    def test_startup_timeout_stops_workers(self):
        process = self.start("timeout")
        stdout, stderr = process.communicate(timeout=30)
        self.assertEqual(process.returncode, 35, stdout + stderr)
        self.assertIn("nicht bereit", stderr)
        self.assert_workers_stopped()

    def test_sigterm_stops_engine_and_workers(self):
        process = self.start("cancel")
        deadline = time.monotonic() + 10
        while not self.marker.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        process.send_signal(signal.SIGTERM)
        stdout, stderr = process.communicate(timeout=30)
        self.assertEqual(process.returncode, 1, stdout + stderr)
        self.assertIn("abgebrochen", stderr)
        self.assert_workers_stopped()

    def magnitude_port(self):
        probe = socket.socket()
        try:
            probe.bind(("127.0.0.1", 10100))
        except OSError:
            probe.close()
            self.skipTest("Magnitude loopback port already in use by another service")
        return probe

    def test_magnitude_uses_job_home_and_stops_worker_group(self):
        self.magnitude_port().close()
        process = self.start("success", engine="magnitude")
        stdout, stderr = process.communicate(timeout=30)
        self.assertEqual(process.returncode, 0, stdout + stderr)
        self.assertEqual(
            json.loads((self.output / "summary.json").read_text())["engine"], "magnitude"
        )
        self.assert_workers_stopped()

    def test_magnitude_rejects_occupied_port_without_starting_a_server(self):
        with self.magnitude_port():
            process = self.start("success", engine="magnitude")
            stdout, stderr = process.communicate(timeout=30)
        self.assertEqual(process.returncode, 35, stdout + stderr)
        self.assertIn("belegt", stderr)
        self.assertFalse(self.marker.exists())
        self.assertFalse(list(self.root.glob("th-hpc-*")))
