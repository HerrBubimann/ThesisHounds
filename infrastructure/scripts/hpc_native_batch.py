"""Start a provisioned native engine for one PUBLIC/synthetic SLURM batch, then stop it.

No Docker/Podman, engine installation, model download or persistent service. vLLM
uses a separate environment so its CUDA dependencies cannot replace the backend lock.
Magnitude uses a disposable home containing a reviewed, cluster-specific model config.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
from contextlib import contextmanager
from pathlib import Path

from infrastructure.scripts import hpc_batch_inference as batch

VERSIONS = {"vllm": "0.34.0", "magnitude": "0.3.8"}
SETUP_FAILED = 35


def cluster_path(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ValueError("Clusterpfade müssen absolut sein oder mit ~/ beginnen")
    return path


def engine_environment(scratch: Path, executable: Path, api_key: str) -> dict[str, str]:
    env = dict(os.environ)
    # Only job-created credentials and caches; preserve SLURM's CUDA_VISIBLE_DEVICES.
    for key in list(env):
        if (
            "TOKEN" in key
            or "API_KEY" in key
            or key.startswith("AWS_")
            or key.upper() in {"HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"}
        ):
            env.pop(key)
    env.update(
        {
            "HOME": str(scratch),
            "PATH": str(executable.parent) + os.pathsep + env.get("PATH", ""),
            "HF_HOME": str(scratch / "huggingface"),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "DO_NOT_TRACK": "1",
            "VLLM_NO_USAGE_STATS": "1",
            "OTEL_SDK_DISABLED": "true",
            "VLLM_CACHE_ROOT": str(scratch / "vllm"),
            "TRITON_CACHE_DIR": str(scratch / "triton"),
            "XDG_CACHE_HOME": str(scratch / "cache"),
            "MAGNITUDE_DESKTOP_STATE_DIR": str(scratch / "magnitude-state"),
            "MAGNITUDE_NETWORK_KEY": api_key,
            "VLLM_API_KEY": api_key,
        }
    )
    return env


def prepare_magnitude(seed: Path, scratch: Path) -> None:
    config = json.loads(seed.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or config.get("providers"):
        raise ValueError("Magnitude-Seed muss ein Objekt ohne externe Provider sein")
    if not config.get("models"):
        raise ValueError("Magnitude-Seed benötigt eine mit dem CLI provisionierte Modellbindung")
    # Model registration remains the CLI's responsibility. Never invent its schema.
    config["autoDownloadUpdates"] = False
    config["network"] = {"enabled": False, "bind": "127.0.0.1", "requireApiKey": True}
    target = scratch / ".magnitude"
    target.mkdir(mode=0o700)
    (target / "config.json").write_text(json.dumps(config), encoding="utf-8")


def server_command(args: argparse.Namespace, executable: Path, port: int) -> list[str]:
    if args.engine == "magnitude":
        if not args.seed_config or args.model_path:
            raise ValueError("Magnitude benötigt --seed-config und kein --model-path")
        return [str(executable), "serve"]
    if not args.model_path or args.seed_config:
        raise ValueError("vLLM benötigt --model-path und kein --seed-config")
    model = cluster_path(args.model_path)
    if (
        not model.is_dir()
        or not (model / "config.json").is_file()
        or not any(model.glob("*.safetensors"))
    ):
        raise ValueError("vLLM benötigt einen vollständigen lokalen Safetensors-Modellsnapshot")
    # Same bounded single-GPU settings as config/vllm/serve.yaml, with loopback only.
    return [
        str(executable),
        "serve",
        str(model),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--served-model-name",
        args.model,
        *VLLM_PROFILE_FLAGS,
    ]


# Bounded single-GPU profile shared by batch jobs and the on-demand serve job.
VLLM_PROFILE_FLAGS = (
    "--load-format",
    "safetensors",
    "--dtype",
    "half",
    "--generation-config",
    "vllm",
    "--max-model-len",
    "8192",
    "--max-num-seqs",
    "2",
    "--max-num-batched-tokens",
    "8192",
    "--gpu-memory-utilization",
    "0.65",
    "--tensor-parallel-size",
    "1",
    "--pipeline-parallel-size",
    "1",
    "--no-enable-prefix-caching",
    "--enforce-eager",
    "--no-enable-log-requests",
    "--no-enable-log-outputs",
    "--disable-uvicorn-access-log",
    "--disable-log-stats",
)


@contextmanager
def server_port(engine: str):
    # Magnitude 0.3.8 uses fixed port 10100. Serialize our jobs on the same node;
    # never reuse an existing service, including one belonging to another user.
    lock = None
    try:
        if engine == "magnitude":
            import fcntl

            # User-owned directory (not a predictable file in shared /tmp).
            # Include hostname because home directories are shared across nodes.
            lock_dir = Path.home() / ".cache" / "thesishounds" / "hpc-locks"
            lock_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            lock_path = lock_dir / f"magnitude-{socket.gethostname()}.lock"
            lock = lock_path.open("a")
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ValueError("Auf diesem Knoten läuft bereits ein Magnitude-Batch") from exc
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 10100 if engine == "magnitude" else 0))
            except OSError as exc:
                raise ValueError(
                    "Inferenzport ist bereits belegt; fremder Dienst wird nicht benutzt"
                ) from exc
            port = probe.getsockname()[1]
        yield port
    finally:
        if lock:
            lock.close()


def stop_server(process: subprocess.Popen) -> None:
    """Terminate the entire process group, including engine GPU workers."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        pass
    finally:
        # A launcher may exit before its children; clean those up as well.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=15)


def wait_ready(process, base_url: str, engine: str, model: str, api_key: str, timeout: int):
    deadline = time.monotonic() + timeout
    path = "/inference/v1/models" if engine == "magnitude" else "/v1/models"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ValueError(f"{engine} ist beim Start beendet worden; Engine-Log prüfen")
        try:
            models = batch.post_json(
                base_url, path, None, min(5, max(0.1, deadline - time.monotonic())), api_key=api_key
            )
        except (urllib.error.URLError, OSError, ValueError):
            time.sleep(min(1, max(0, deadline - time.monotonic())))
            continue
        if process.poll() is not None:
            raise ValueError("Engine wurde vor der Bereitschaft beendet")
        ids = [entry["id"] for entry in models.get("data", [])]
        if ids.count(model) != 1:
            raise ValueError(f"Modell-ID '{model}' fehlt oder ist nicht eindeutig")
        return
    raise ValueError(f"{engine} ist nach {timeout}s nicht bereit; Engine-Log prüfen")


def run(args: argparse.Namespace) -> int:
    if sys.platform != "linux":
        raise ValueError("Native HPC-Batches benötigen einen Linux-Rechenknoten")
    if not 1 <= args.repeats <= 20 or not 1 <= args.startup_timeout <= 3600:
        raise ValueError("Ungültige Wiederholungszahl oder Startfrist")
    executable = cluster_path(args.engine_bin)
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise ValueError(f"Engine nicht ausführbar: {executable}")
    args.output.mkdir(parents=True, exist_ok=True)
    api_key = secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory(prefix="th-hpc-", dir=os.environ.get("SLURM_TMPDIR")) as tmp:
        scratch = Path(tmp)
        env = engine_environment(scratch, executable, api_key)
        version = subprocess.run(
            [str(executable), "--version"],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        if version.stdout.strip().splitlines()[-1:] != [VERSIONS[args.engine]]:
            raise ValueError(f"{args.engine} benötigt Version {VERSIONS[args.engine]}")
        if args.engine == "magnitude" and args.seed_config:
            prepare_magnitude(cluster_path(args.seed_config), scratch)
        with server_port(args.engine) as port:
            command = server_command(args, executable, port)
            base_url = f"http://127.0.0.1:{port}"
            with (args.output / f"{args.engine}.log").open("w", encoding="utf-8") as log:
                process = subprocess.Popen(
                    command, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True
                )
                try:
                    wait_ready(
                        process, base_url, args.engine, args.model, api_key, args.startup_timeout
                    )
                    metadata = {
                        "engine": args.engine,
                        "version": VERSIONS[args.engine],
                        "model": args.model,
                        "endpoint": base_url,
                        "artifact_attestation": "OPERATOR_PROVISIONED_NOT_REMOTE_ATTESTED",
                    }
                    (args.output / "engine.json").write_text(
                        json.dumps(metadata, indent=2), encoding="utf-8"
                    )
                    batch_args = [
                        "--engine",
                        args.engine,
                        "--host",
                        base_url,
                        "--models",
                        args.model,
                        "--repeats",
                        str(args.repeats),
                        "--output",
                        str(args.output),
                    ]
                    if args.prompts:
                        batch_args += ["--prompts", args.prompts]
                    previous_key = os.environ.get("TH_HPC_API_KEY")
                    os.environ["TH_HPC_API_KEY"] = api_key
                    try:
                        return batch.main(batch_args)
                    finally:
                        if previous_key is None:
                            os.environ.pop("TH_HPC_API_KEY", None)
                        else:
                            os.environ["TH_HPC_API_KEY"] = previous_key
                finally:
                    stop_server(process)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--engine", choices=sorted(VERSIONS), required=True)
    parser.add_argument("--engine-bin", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--model-path")
    parser.add_argument("--seed-config")
    parser.add_argument("--prompts")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--startup-timeout", type=int, default=600)
    parser.add_argument(
        "--output", type=Path, default=Path(os.environ.get("TH_OUTPUT_DIR", "output"))
    )
    args = parser.parse_args(argv)
    # Private logs and generated state, including the copied seed configuration.
    previous_umask = os.umask(0o077)

    def terminate(_signal, _frame):
        raise KeyboardInterrupt

    previous = {sig: signal.signal(sig, terminate) for sig in (signal.SIGTERM, signal.SIGINT)}
    try:
        return run(args)
    except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        print(f"[thesishounds] FEHLER: {exc}", file=sys.stderr)
        return SETUP_FAILED
    except KeyboardInterrupt:
        print("[thesishounds] Native Inferenz abgebrochen; Engine beendet.", file=sys.stderr)
        return 1
    finally:
        os.umask(previous_umask)
        for sig, handler in previous.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    sys.exit(main())
