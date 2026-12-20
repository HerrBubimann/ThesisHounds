"""Run the real serve job script with a synthetic engine (Linux, stdlib unittest only).

python -m unittest discover -s tests/integration -p test_hpc_serve_job.py

No GPU, SLURM or model: a fake ``vllm`` serves /v1/models on the Unix socket and a fake
``nvidia-smi`` reports memory. Checks attestation, socket-only serving, the scrubbed
engine environment, key deletion, idle shutdown, SIGTERM cleanup and failure codes.
"""

import hashlib
import http.client
import json
import os
import random
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from infrastructure.scripts.hpc_native_batch import VLLM_PROFILE_FLAGS  # noqa: E402

FAKE_ENGINE = r"""#!/usr/bin/env python3
import json, os, socketserver, sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

here = Path(__file__).resolve().parent
mode = (here / "mode").read_text().strip()
if "--version" in sys.argv:
    print("0.33.0" if mode == "old" else "0.34.0")
    raise SystemExit(0)
if sys.argv[1:3] == ["serve", "--help=all"]:
    print("usage: vllm serve" + ("" if mode == "no-uds" else " --uds UDS"))
    raise SystemExit(0)
(here / "serve.json").write_text(json.dumps({"argv": sys.argv, "env": dict(os.environ)}))
if mode == "crash":
    raise SystemExit(3)
sock = sys.argv[sys.argv.index("--uds") + 1]
name = sys.argv[sys.argv.index("--served-model-name") + 1]

class Handler(BaseHTTPRequestHandler):
    def address_string(self):
        return "uds"
    def log_message(self, *args):
        pass
    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer " + os.environ["VLLM_API_KEY"]:
            self.send_error(401)
            return
        raw = json.dumps({"data": [{"id": name, "root": sys.argv[2]}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

socketserver.UnixStreamServer(sock, Handler).serve_forever()
"""

FAKE_SMI = """#!/bin/bash
cat "$(dirname "$0")/gpu"
"""

KEY = "synthetic_job_key_0123456789abcdef"


class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=5)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(self.path)


def required_tools():
    return sys.platform == "linux" and all(
        shutil.which(tool) for tool in ("bash", "curl", "setsid", "python3")
    )


@unittest.skipUnless(required_tools(), "Linux with bash, curl, setsid and python3")
class ServeJobTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="th-serve-test-"))
        self.job = str(random.randint(10**8, 10**9))
        self.serve = self.tmp / "serve"
        self.bin = self.tmp / "bin"
        self.model = self.tmp / "model"
        for directory in (self.serve, self.bin, self.model):
            directory.mkdir(mode=0o700)
        self.files = {
            "config.json": b'{"model_type":"SYNTHETIC"}',
            "tokenizer.json": b"{}",
            "model.safetensors": b"SYNTHETIC_NOT_WEIGHTS",
        }
        for name, value in self.files.items():
            (self.model / name).write_bytes(value)
        for name, text in (("vllm", FAKE_ENGINE), ("nvidia-smi", FAKE_SMI)):
            (self.bin / name).write_text(text)
            (self.bin / name).chmod(0o700)
        self.set(mode="ok", gpu="60000, 81920")
        submit = self.serve / "submit.test"
        submit.mkdir(mode=0o700)
        (submit / "key").write_text(KEY + "\n")
        script = (ROOT / "infrastructure/scripts/hpc_vllm_serve.sh").read_text()
        self.script = self.tmp / "job.sh"
        self.script.write_text(script.replace("@VLLM_FLAGS@", " ".join(VLLM_PROFILE_FLAGS)))
        self.run_dir = Path(f"/tmp/th-serve-{os.getuid()}-{self.job}")
        self.process = None

    def tearDown(self):
        if self.process and self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait()
        if self.process and self.process.stdout:
            self.process.stdout.close()
        shutil.rmtree(self.tmp, ignore_errors=True)
        shutil.rmtree(self.run_dir, ignore_errors=True)

    def set(self, *, mode=None, gpu=None):
        if mode is not None:
            (self.bin / "mode").write_text(mode)
        if gpu is not None:
            (self.bin / "gpu").write_text(gpu + "\n")

    def start(self, idle=3):
        env = {
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "HOME": str(self.tmp),
            "SLURM_JOB_ID": self.job,
            "TH_SERVE_DIR": str(self.serve),
            "TH_KEY_FILE": str(self.serve / "submit.test" / "key"),
            "TH_ENGINE_BIN": str(self.bin / "vllm"),
            "TH_MODEL_PATH": str(self.model),
            "TH_MODEL_NAME": "qwen3-hpc",
            "TH_MIN_FREE_MIB": "20000",
            "TH_IDLE_SECONDS": str(idle),
            "TH_STARTUP_TIMEOUT": "30",
            "TH_VLLM_VERSION": "0.34.0",
            "TH_WATCH_SECONDS": "1",
            "SECRET_TOKEN": "MUST_NOT_REACH_ENGINE",
            "HTTPS_PROXY": "http://proxy.invalid",
        }
        self.process = subprocess.Popen(
            ["bash", str(self.script)],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    def state(self):
        path = self.serve / f"state-{self.job}.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def wait_phase(self, *phases, timeout=30):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.state().get("phase") in phases:
                return self.state()
            time.sleep(0.2)
        self.fail(f"phase {phases} not reached: {self.state()} {self.output()}")

    def output(self):
        if self.process.poll() is None:
            return ""
        return self.process.stdout.read().decode(errors="replace")

    def finish(self, timeout=30):
        return self.process.wait(timeout=timeout)

    def test_serves_on_private_socket_attests_and_stops_after_idle(self):
        self.start(idle=3)
        state = self.wait_phase("READY")
        sock = state["socket"]
        self.assertEqual(sock, f"{self.run_dir}/vllm.sock")
        self.assertEqual(self.run_dir.stat().st_mode & 0o777, 0o700)
        self.assertFalse((self.serve / "submit.test").exists(), "key file must be deleted")
        attestation = json.loads((self.serve / f"attestation-{self.job}.json").read_text())
        expected = {name: hashlib.sha256(v).hexdigest() for name, v in self.files.items()}
        self.assertEqual(attestation, {"root": str(self.model), "files": expected})
        served = json.loads((self.bin / "serve.json").read_text())
        argv, env = served["argv"], served["env"]
        self.assertNotIn("--host", argv)
        self.assertNotIn("--port", argv)
        self.assertEqual(argv[argv.index("--uds") + 1], sock)
        self.assertIn("--no-enable-log-requests", argv)
        self.assertEqual(env["VLLM_API_KEY"], KEY)
        self.assertEqual(env["HF_HUB_OFFLINE"], "1")
        # No runtime kernel compilation on the node (FlashInfer JIT lacks a matching nvcc).
        self.assertEqual(env["VLLM_USE_FLASHINFER_SAMPLER"], "0")
        self.assertTrue(env["HOME"].startswith(str(self.run_dir)))
        for leaked in ("SECRET_TOKEN", "HTTPS_PROXY", "TH_KEY_FILE", "SLURM_JOB_ID"):
            self.assertNotIn(leaked, env)
        connection = UnixHTTP(sock)
        connection.request("GET", "/v1/models", headers={"Authorization": f"Bearer {KEY}"})
        self.assertEqual(connection.getresponse().status, 200)
        connection.close()
        # Lease renewals keep the job alive beyond the idle limit.
        lease = self.serve / f"lease-{self.job}"
        for value in range(6):
            lease.write_text(str(value))
            time.sleep(0.8)
        self.assertIsNone(self.process.poll())
        # Without renewals the job ends itself and cleans up.
        self.assertEqual(self.finish(), 0)
        self.assertEqual(self.state()["phase"], "STOPPED")
        self.assertEqual(self.state()["reason"], "IDLE_TIMEOUT")
        self.assertFalse(self.run_dir.exists())
        self.assertFalse(lease.exists())

    def test_sigterm_from_scancel_or_time_limit_stops_engine_and_cleans_up(self):
        self.start(idle=600)
        self.wait_phase("READY")
        os.killpg(self.process.pid, signal.SIGTERM)
        self.finish()
        self.assertEqual(self.state()["phase"], "STOPPED")
        self.assertEqual(self.state()["reason"], "TIME_LIMIT_OR_CANCELLED")
        self.assertFalse(self.run_dir.exists())

    def check_failure(self, reason, *, exit_code=35):
        self.start()
        self.assertEqual(self.finish(), exit_code)
        self.assertEqual(self.state()["phase"], "FAILED")
        self.assertEqual(self.state()["reason"], reason)
        self.assertFalse(self.run_dir.exists())
        self.assertFalse((self.serve / "submit.test" / "key").exists())

    def test_insufficient_gpu_memory_fails_before_loading(self):
        self.set(gpu="1000, 81920")
        self.check_failure("GPU_MEMORY_INSUFFICIENT")
        self.assertFalse((self.bin / "serve.json").exists())
        self.assertIn("GPU free 1000 MiB of 81920 MiB, needed 53248 MiB", self.output())

    def test_wrong_engine_version_is_rejected(self):
        self.set(mode="old")
        self.check_failure("ENGINE_VERSION_MISMATCH")

    def test_engine_without_unix_socket_support_is_rejected(self):
        self.set(mode="no-uds")
        self.check_failure("ENGINE_UDS_UNSUPPORTED")

    def test_engine_crash_during_startup_is_reported(self):
        self.set(mode="crash")
        self.check_failure("ENGINE_EXITED")

    def test_symlinked_model_files_fail_attestation(self):
        (self.model / "extra.json").symlink_to(self.model / "config.json")
        self.check_failure("ATTESTATION_FAILED")

    def test_missing_model_is_reported(self):
        shutil.rmtree(self.model)
        self.check_failure("MODEL_MISSING")


if __name__ == "__main__":
    unittest.main()
