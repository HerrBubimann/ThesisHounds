"""Strict SSH, configuration outside the repository and the on-demand serve job scripts."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from infrastructure.scripts import hpc_run, hpc_serve
from infrastructure.scripts.hpc_native_batch import VLLM_PROFILE_FLAGS

KEY = "synthetic_session_key_0123456789"


def config(tmp_path=None, **overrides):
    values = {"HPC_USER": "student1", **overrides}
    return hpc_run.build_config(values)


def options(**overrides):
    return hpc_serve.ServeOptions(**{"model_name": "qwen3-hpc", **overrides})


# --------------------------------------------------------------------- SSH and config


def test_ssh_never_trusts_on_first_use_and_never_asks_for_passwords():
    joined = " ".join(hpc_run.ssh_options(config()))
    assert "StrictHostKeyChecking=yes" in joined and "accept-new" not in joined
    assert "UserKnownHostsFile=" in joined and "thesishounds_known_hosts" in joined
    assert "PasswordAuthentication=no" in joined and "KbdInteractiveAuthentication=no" in joined
    interactive = " ".join(hpc_run.ssh_options(config(), batch=False))
    assert "StrictHostKeyChecking=yes" in interactive and "BatchMode" not in interactive


def test_known_hosts_path_with_spaces_stays_one_ssh_value(tmp_path):
    path = tmp_path / "dir with space" / "known_hosts"
    assert hpc_run.ssh_path(path) == f'"{path.as_posix()}"'
    # Git-for-Windows ssh rejects quoted command-line values, so plain paths stay bare.
    assert hpc_run.ssh_path(Path("C:/Users/x/.ssh/known_hosts")) == "C:/Users/x/.ssh/known_hosts"
    with pytest.raises(hpc_run.HpcError):
        hpc_run.ssh_path(Path('bad"name'))


def test_config_lives_outside_the_repository(tmp_path, monkeypatch):
    windows = hpc_run.default_config_file({"APPDATA": str(tmp_path)})
    explicit = hpc_run.default_config_file({"THESISHOUNDS_HPC_CONFIG": str(tmp_path / "x.env")})
    assert explicit == tmp_path / "x.env"
    if hpc_run.os.name == "nt":
        assert windows == tmp_path / "ThesisHounds" / "hpc.env"
    assert not hpc_run.CONFIG_FILE.resolve().is_relative_to(hpc_run.ROOT)
    with pytest.raises(hpc_run.HpcError, match="Repository"):
        hpc_run.save_user("student1", hpc_run.ROOT / "hpc.env")
    with pytest.raises(hpc_run.HpcError, match="Repository"):
        config(HPC_KNOWN_HOSTS=str(hpc_run.ROOT / "known_hosts"))
    with pytest.raises(hpc_run.HpcError, match="Repository"):
        config(HPC_SSH_KEY=str(hpc_run.ROOT / "id_ed25519"))
    with pytest.raises(hpc_run.HpcError, match="HPC_HOST"):
        config(HPC_HOST="user@host:22")


def test_legacy_repository_file_is_read_and_migrated_without_deletion(tmp_path, monkeypatch):
    legacy, target = tmp_path / ".env.hpc", tmp_path / "user" / "hpc.env"
    legacy.write_text("HPC_USER=legacy\nHPC_REMOTE_DIR=th\n", encoding="utf-8")
    monkeypatch.setattr(hpc_run, "LEGACY_CONFIG_FILE", legacy)
    monkeypatch.setattr(hpc_run, "CONFIG_FILE", target)
    assert hpc_run.load_config(environ={}) == {"HPC_USER": "legacy", "HPC_REMOTE_DIR": "th"}
    hpc_run.save_user("student1", target)
    assert hpc_run.load_config(environ={}) == {"HPC_REMOTE_DIR": "th", "HPC_USER": "student1"}
    assert legacy.exists()


@pytest.mark.parametrize(
    "stderr,fragment",
    [
        ("Host key verification failed.", "trust --fingerprint"),
        ("No ED25519 host key is known for x", "trust --node"),
        ("@@@ WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED! @@@", "geändert"),
    ],
)
def test_host_key_problems_stop_with_instructions(stderr, fragment):
    problem = hpc_run.host_key_problem(stderr, "slurmfront")
    assert problem is not None and fragment in problem.message + problem.hint
    assert hpc_run.host_key_problem("Permission denied (publickey).", "x") is None


@pytest.mark.skipif(shutil.which("ssh-keygen") is None, reason="OpenSSH ssh-keygen required")
def test_only_the_confirmed_host_key_is_pinned(tmp_path):
    keys = []
    for name in ("a", "b"):
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(tmp_path / name)],
            check=True,
            capture_output=True,
        )
        public = (tmp_path / f"{name}.pub").read_text(encoding="utf-8").split()
        keys.append(f"epyc01 {public[0]} {public[1]}")
    fingerprint = next(iter(hpc_run.fingerprints(keys[0])))
    other = next(iter(hpc_run.fingerprints(keys[1])))
    known = tmp_path / "ssh" / "known_hosts"
    with pytest.raises(hpc_run.HpcError, match="passt nicht"):
        hpc_run.pin_host_key(known, "epyc01", keys[1], fingerprint)
    assert not known.exists()
    with pytest.raises(hpc_run.HpcError, match="passt nicht"):
        hpc_run.pin_host_key(known, "volta01", keys[0], fingerprint)
    with pytest.raises(hpc_run.HpcError, match="Ungültiger"):
        hpc_run.pin_host_key(known, "epyc01", keys[0], "SHA256:short")
    assert hpc_run.pin_host_key(known, "epyc01", keys[0], fingerprint) == keys[0]
    hpc_run.pin_host_key(known, "epyc01", keys[0], fingerprint)  # idempotent
    assert known.read_text(encoding="utf-8") == keys[0] + "\n"
    with pytest.raises(hpc_run.HpcError, match="anderer Schlüssel"):
        hpc_run.pin_host_key(known, "epyc01", keys[1], other)


# --------------------------------------------------------------------- serve job


@pytest.mark.parametrize(
    "update",
    [
        {"engine_bin": "~/../etc/vllm"},
        {"engine_bin": "relative/vllm"},
        {"model_path": "~/models/x;rm -rf ~"},
        {"model_path": "~/models/a b"},
        {"model_name": "bad name"},
        {"time_limit": "11:00:00"},
        {"time_limit": "1-00:00"},
        {"idle_minutes": 1},
        {"startup_timeout": 5},
        {"min_free_mib": 0},
        {"mem": "lots"},
    ],
)
def test_serve_options_reject_unsafe_or_out_of_policy_values(update):
    with pytest.raises(hpc_run.HpcError):
        options(**update).validate()


def test_submit_script_keeps_the_key_in_stdin_and_uses_the_shared_profile():
    script = hpc_serve.submit_script(config(), options(), KEY)
    assert "\r" not in script and script.count(KEY) == 1
    assert f"<<'TH_SERVE_KEY_EOF'\n{KEY}\nTH_SERVE_KEY_EOF" in script
    sbatch = script[script.index("sbatch --parsable") :]
    assert KEY not in sbatch and "--job-name th-serve" in sbatch
    assert "--partition=amdcpu --gres=gpu:nvidia_a100_80gb_pcie:1" in sbatch
    assert "--time 02:00:00" in sbatch and "TH_IDLE_SECONDS=600" in sbatch
    assert "TH_VLLM_VERSION=0.34.0" in sbatch
    assert "umask 077" in script and 'squeue -h -u "$USER" -n th-serve' in script
    job = script[script.index("<<'TH_SERVE_JOB_EOF'") : script.index("TH_SERVE_KEY_EOF")]
    assert " ".join(hpc_serve.serve_flags()) in job and "@VLLM_FLAGS@" not in job
    assert '--uds "$sock"' in job and "--host" not in job and "--port" not in job
    assert 'curl -fsS -m 5 --unix-socket "$sock" -H "@$run/auth-header"' in job
    assert 'VLLM_API_KEY="$key"' in job and "env -i" in job
    for bad in ("short", "with space 0123456789", "x" * 201, "quote'0123456789abcdef"):
        with pytest.raises(hpc_run.HpcError):
            hpc_serve.submit_script(config(), options(), bad)


def test_remote_scripts_are_bounded_to_the_users_serve_job():
    cfg = config()
    status = hpc_serve.status_script(cfg)
    assert "-n th-serve -o" in status and "head -c 4096" in status
    stop = hpc_serve.stop_script(cfg)
    assert 'scancel -u "$USER" -n th-serve' in stop
    assert 'squeue -h -u "$USER" -n th-serve' in stop and "submit.*" in stop
    assert "Serve-Job ist nach scancel weiterhin in SLURM aktiv." in stop
    lease = hpc_serve.lease_script(cfg, "4242")
    assert "-j 4242" in lease and 'lease-4242"' in lease
    with pytest.raises(hpc_run.HpcError):
        hpc_serve.lease_script(cfg, "1; scancel -u all")


def state(**overrides):
    value = {
        "job_id": "4242",
        "node": "epyc01",
        "phase": "READY",
        "reason": "",
        "socket": "/tmp/th-serve-1053-4242/vllm.sock",
        "model_root": "/home/s/thesishounds/models/qwen3-8b",
        "updated": 1,
    }
    return json.dumps({**value, **overrides})


def test_status_output_is_validated_and_bound_to_the_queued_job():
    files = {"config.json": "a" * 64, "model.safetensors": "b" * 64}
    output = "\n".join(
        [
            "SQUEUE 4242|RUNNING|epyc01|None|1:59:00",
            "STATE " + state(),
            "ATTEST " + json.dumps({"root": "/home/s/x", "files": files}),
            "LAST " + state(phase="STOPPED", reason="IDLE_TIMEOUT"),
        ]
    )
    parsed = hpc_serve.parse_status(output)
    assert parsed["job"] == {
        "job_id": "4242",
        "slurm_state": "RUNNING",
        "node": "epyc01",
        "pending_reason": "",
        "time_left": "1:59:00",
    }
    assert parsed["state"]["phase"] == "READY" and parsed["attestation"]["files"] == files
    assert parsed["last"]["reason_text"].startswith("Nach Leerlauf")
    hostile = [
        state(socket="/home/other/socket"),
        state(phase="PWNED"),
        state(reason="free text; rm"),
        state(node="epyc01;evil"),
        state(job_id="9999"),
        "{not json",
    ]
    for value in hostile:
        assert (
            hpc_serve.parse_status(f"SQUEUE 4242|RUNNING|epyc01|None|1:00\nSTATE {value}")["state"]
            is None
        )
    bad_attest = json.dumps({"root": "/x", "files": {"config.json": "NOTHEX"}})
    assert hpc_serve.parse_status("ATTEST " + bad_attest)["attestation"] is None
    assert hpc_serve.parse_status("SQUEUE \n")["job"] is None


def test_tunnel_config_is_strict_loopback_only_and_jumps_via_login(tmp_path):
    cfg = config()
    path = tmp_path / "dir with space" / "ssh_config"
    text = hpc_serve.tunnel_config(
        cfg, "epyc01", "/tmp/th-serve-1053-4242/vllm.sock", "C:/Windows/ssh.exe", path
    )
    node = text[text.index("Host th-node") :]
    assert "LocalForward 127.0.0.1:8001 /tmp/th-serve-1053-4242/vllm.sock" in node
    assert f'ProxyCommand "C:/Windows/ssh.exe" -F "{path.as_posix()}" -W %h:%p th-login' in node
    for line in (
        "StrictHostKeyChecking yes",
        "BatchMode yes",
        "ExitOnForwardFailure yes",
        "ForwardAgent no",
        "PasswordAuthentication no",
    ):
        assert line in node
    assert text.count("StrictHostKeyChecking yes") == 2 and "accept-new" not in text
    assert hpc_serve.tunnel_command(path, "ssh") == ["ssh", "-F", str(path), "-N", "th-node"]
    for node_name, sock in (("epyc01", "/home/x.sock"), ("epyc01 -oProxyCommand=x", "/tmp/a")):
        with pytest.raises(hpc_run.HpcError):
            hpc_serve.tunnel_config(cfg, node_name, sock, "ssh", path)


def test_job_never_compiles_kernels_at_runtime():
    # Measured on epyc01: FlashInfer's sampler JIT fails against the node's toolkit.
    assert "VLLM_USE_FLASHINFER_SAMPLER=0" in hpc_serve.job_script()


def test_every_job_reason_code_has_a_german_explanation():
    script = hpc_serve.JOB_SCRIPT.read_text(encoding="utf-8")
    codes = set(__import__("re").findall(r"fail ([A-Z_]+)", script))
    codes |= {"IDLE_TIMEOUT", "TIME_LIMIT_OR_CANCELLED", "ENDED"}
    assert codes <= set(hpc_serve.REASONS)


def test_cli_registers_serve_commands_and_strict_check_failures(monkeypatch, capsys):
    parser = hpc_run.build_parser()
    for command in ("serve-check", "serve-status", "serve-stop"):
        assert parser.parse_args([command, "--json"]).json
    assert parser.parse_args(["serve-tunnel", "--node", "epyc01", "--socket", "/tmp/x"])
    assert parser.parse_args(["trust", "--fingerprint", "SHA256:" + "a" * 43]).node is None
    monkeypatch.setattr(hpc_run, "notify", lambda *a, **k: None)
    monkeypatch.setattr(
        hpc_serve, "connect", lambda: (_ for _ in ()).throw(hpc_run.HpcError("VPN fehlt", "VPN"))
    )
    assert hpc_run.main(["serve-status", "--json"]) == hpc_run.EXIT_SETUP_FAILED
    assert "[FEHLER] VPN fehlt" in capsys.readouterr().err


def test_backend_tool_calls_do_not_raise_desktop_notifications(monkeypatch):
    started = []
    monkeypatch.setenv("TH_HPC_NO_NOTIFY", "1")
    monkeypatch.setattr(hpc_run.subprocess, "Popen", lambda *a, **k: started.append(a))
    hpc_run.notify("t", "m", error=True)
    assert started == []


def test_serve_job_uses_native_context_but_batch_profile_keeps_8192():
    flags = hpc_serve.serve_flags()
    assert flags[flags.index("--max-model-len") + 1] == "32768"
    assert VLLM_PROFILE_FLAGS[VLLM_PROFILE_FLAGS.index("--max-model-len") + 1] == "8192"
    # Only the window changes; every other pinned engine flag stays identical.
    window = VLLM_PROFILE_FLAGS.index("--max-model-len") + 1
    assert flags[:window] == VLLM_PROFILE_FLAGS[:window]
    assert flags[window + 1 :] == VLLM_PROFILE_FLAGS[window + 1 :]
