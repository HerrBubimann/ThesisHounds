"""HPC runner: secrets never leave the machine and every failure is reported, never silent."""

import shlex
import subprocess
import tarfile

import pytest

from infrastructure.scripts import hpc_run


def config(**overrides):
    values = {"HPC_USER": "student1", **overrides}
    return hpc_run.build_config(values)


def test_env_file_parsing_ignores_comments_and_quotes():
    text = "# comment\nHPC_USER='abc'\n\nHPC_HOST = host.example\ninvalid line\n"
    assert hpc_run.parse_env_file(text) == {"HPC_USER": "abc", "HPC_HOST": "host.example"}


def test_environment_overrides_config_file(tmp_path):
    path = tmp_path / ".env.hpc"
    path.write_text("HPC_USER=fromfile\nHPC_REMOTE_DIR=a\n", encoding="utf-8")
    values = hpc_run.load_config(path, environ={"HPC_USER": "fromenv"})
    assert values == {"HPC_USER": "fromenv", "HPC_REMOTE_DIR": "a"}


def test_missing_config_file_gives_empty_values(tmp_path):
    assert hpc_run.load_config(tmp_path / "missing", environ={}) == {}


def test_save_user_replaces_existing_entry(tmp_path):
    path = tmp_path / ".env.hpc"
    hpc_run.save_user("first", path)
    hpc_run.save_user("second", path)
    values = hpc_run.parse_env_file(path.read_text(encoding="utf-8"))
    assert values["HPC_USER"] == "second"
    assert path.read_text(encoding="utf-8").count("HPC_USER=") == 1


@pytest.mark.parametrize("user", ["", "a b", "x;rm -rf ~", "$(id)"])
def test_invalid_user_is_rejected(user):
    with pytest.raises(hpc_run.HpcError):
        hpc_run.build_config({"HPC_USER": user})


@pytest.mark.parametrize("remote_dir", ["../etc", "/abs", "a/../b", "a b", "a;b"])
def test_unsafe_remote_dir_is_rejected(remote_dir):
    with pytest.raises(hpc_run.HpcError):
        config(HPC_REMOTE_DIR=remote_dir)


def test_defaults():
    cfg = config()
    assert cfg.target() == f"student1@{hpc_run.DEFAULT_HOST}"
    assert cfg.remote_dir == "thesishounds"


@pytest.mark.parametrize(
    "path,secret",
    [
        (".env", True),
        (".env.hpc", True),
        ("config/.env.local", True),
        (".env.example", False),
        (".git/config", True),
        ("backend/app/main.py", False),
    ],
)
def test_secret_paths_are_never_uploaded(path, secret):
    assert hpc_run.is_secret_path(path) is secret


def test_collect_files_respects_gitignore_and_secrets(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text("*.pdf\n", encoding="utf-8")
    for name in ("keep.py", ".env", ".env.example", "thesis.pdf"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    assert hpc_run.collect_files(tmp_path) == [".env.example", ".gitignore", "keep.py"]


def test_archive_contains_code_and_lf_job_script(tmp_path):
    (tmp_path / "a.py").write_text("print(1)", encoding="utf-8")
    archive = tmp_path / "out.tar.gz"
    size = hpc_run.build_archive(archive, ["a.py"], "#!/bin/bash\necho hi\n", root=tmp_path)
    assert size == 8
    with tarfile.open(archive) as tar:
        assert sorted(tar.getnames()) == ["code/a.py", "job.sh"]
        assert b"\r\n" not in tar.extractfile("job.sh").read()


def test_archive_size_limit(tmp_path, monkeypatch):
    (tmp_path / "big.bin").write_bytes(b"0" * 20)
    monkeypatch.setattr(hpc_run, "MAX_UPLOAD_BYTES", 10)
    with pytest.raises(hpc_run.HpcError, match="300 MB"):
        hpc_run.build_archive(tmp_path / "o.tgz", ["big.bin"], "", root=tmp_path)


def test_sbatch_script_uses_wiki_gpu_settings_and_records_exit_code():
    script = hpc_run.build_sbatch_script(
        "20261130-120000", config(), "python x.py 'a b'", "a100", "02:00:00", 8, "32G"
    )
    assert "#SBATCH --partition=amdcpu" in script
    assert "#SBATCH --gres=gpu:nvidia_a100_80gb_pcie:1" in script
    assert "#SBATCH --time=02:00:00" in script
    assert '"$HOME/thesishounds/venv"/bin/activate' in script
    assert "bash -c 'python x.py '\"'\"'a b'\"'\"''" in script
    assert 'echo "$rc" > "$SLURM_SUBMIT_DIR/exitcode"' in script


@pytest.mark.parametrize(
    "gpu,time_limit,cpus,mem",
    [("h100", "01:00:00", 1, "1G"), ("none", "1h", 1, "1G"), ("none", "01:00:00", 0, "1G"),
     ("none", "01:00:00", 1, "lots")],
)  # fmt: skip
def test_invalid_job_options_are_rejected(gpu, time_limit, cpus, mem):
    with pytest.raises(hpc_run.HpcError):
        hpc_run.validate_job_options(gpu, time_limit, cpus, mem)


def test_valid_job_options():
    hpc_run.validate_job_options("v100x4", "1-00:00:00", 4, "16G")


@pytest.mark.parametrize(
    "output,expected",
    [
        ("QUEUE RUNNING\n", hpc_run.PollResult(False, "RUNNING")),
        ("DONE 0 COMPLETED", hpc_run.PollResult(True, "COMPLETED", 0)),
        ("DONE 3 FAILED", hpc_run.PollResult(True, "FAILED", 3)),
        ("DONE NONE TIMEOUT", hpc_run.PollResult(True, "TIMEOUT", None)),
    ],
)
def test_parse_poll(output, expected):
    assert hpc_run.parse_poll(output) == expected


def test_parse_poll_rejects_garbage():
    with pytest.raises(ValueError):
        hpc_run.parse_poll("ssh: connect to host failed")


@pytest.mark.parametrize(
    "poll,fragment",
    [
        (hpc_run.PollResult(True, "TIMEOUT"), "Zeitlimit"),
        (hpc_run.PollResult(True, "OUT_OF_MEMORY"), "Arbeitsspeicher"),
        (hpc_run.PollResult(True, "CANCELLED"), "abgebrochen"),
        (hpc_run.PollResult(True, "FAILED", 91), "Python-Umgebung"),
        (hpc_run.PollResult(True, "FAILED", 2), "Exit-Code 2"),
        (hpc_run.PollResult(True, "NODE_FAIL"), "NODE_FAIL"),
    ],
)
def test_every_failure_has_a_message(poll, fragment):
    message, _hint = hpc_run.describe_failure(poll)
    assert fragment in message


def test_unreachable_host_explains_vpn(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise OSError("down")

    monkeypatch.setattr(hpc_run.socket, "create_connection", refuse)
    with pytest.raises(hpc_run.HpcError) as exc:
        hpc_run.check_reachable("host")
    assert "VPN" in exc.value.hint


def test_missing_user_without_terminal_fails_with_hint():
    with pytest.raises(hpc_run.HpcError, match="Benutzername"):
        hpc_run.ensure_user({}, interactive=False)


def test_errors_are_reported_with_notification(monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(hpc_run, "notify", lambda title, message, error: sent.append(error))
    code = hpc_run.report_error(hpc_run.HpcError("kaputt", "so reparieren", exit_code=1))
    assert code == 1
    assert sent == [True]
    err = capsys.readouterr().err
    assert "[FEHLER] kaputt" in err and "so reparieren" in err


def test_main_turns_errors_into_exit_codes(monkeypatch):
    monkeypatch.setattr(hpc_run, "notify", lambda *a, **k: None)
    assert hpc_run.main(["run", "--gpu", "none", "--time", "bad"]) == hpc_run.EXIT_SETUP_FAILED
    assert hpc_run.main(["fetch", "not-a-run"]) == hpc_run.EXIT_SETUP_FAILED


def test_ssh_is_always_non_interactive_by_default():
    options = hpc_run.ssh_options(config())
    assert "BatchMode=yes" in options and "IdentitiesOnly=yes" in options
    assert "BatchMode=yes" not in hpc_run.ssh_options(config(), batch=False)


def test_infer_command_quotes_models_and_checks_prompt_upload():
    command = hpc_run.build_infer_command(
        ["qwen3:8b", "library/mistral:7b"], 2, "./eval/p.jsonl", ["eval/p.jsonl"]
    )
    assert command == (
        "bash infrastructure/scripts/hpc_ollama_batch.sh qwen3:8b,library/mistral:7b 2 eval/p.jsonl"
    )
    with pytest.raises(hpc_run.HpcError, match="nicht hochgeladen"):
        hpc_run.build_infer_command(["qwen3:8b"], 1, "data/secret.jsonl", [])


@pytest.mark.parametrize(
    "models,repeats",
    [([], 1), (["qwen3:8b", "qwen3:8b"], 1), (["x;rm -rf ~"], 1), (["$(id)"], 1),
     (["qwen3:8b"], 0), (["qwen3:8b"], 21)],
)  # fmt: skip
def test_invalid_infer_options_are_rejected(models, repeats):
    with pytest.raises(hpc_run.HpcError):
        hpc_run.build_infer_command(models, repeats, None, [])


def test_infer_script_failures_have_messages():
    for code in range(30, 36):
        message, hint = hpc_run.describe_failure(hpc_run.PollResult(True, "FAILED", code))
        assert "Exit-Code" not in message and hint


def test_infer_script_is_uploaded_with_lf_and_loopback_only():
    script = (hpc_run.ROOT / hpc_run.INFER_SCRIPT).read_bytes()
    assert b"\r\n" not in script
    assert b'OLLAMA_HOST="127.0.0.1:' in script and b"trap " in script
    assert b"sha256sum -c" in script


def test_tail_reads_last_lines(tmp_path):
    log = tmp_path / "log"
    log.write_text("\n".join(str(i) for i in range(50)), encoding="utf-8")
    assert hpc_run.tail(log, 2) == "48\n49"
    assert hpc_run.tail(tmp_path / "missing") == ""


@pytest.mark.parametrize("engine", ["vllm", "magnitude"])
def test_native_command_preserves_cluster_paths_and_explicit_model(engine):
    options = (
        {"model_path": "/shared/reviewed models"}
        if engine == "vllm"
        else {"seed_config": "~/reviewed config.json"}
    )
    command = hpc_run.build_infer_command(
        ["Qwen/Qwen3-8B"],
        2,
        "eval/p.jsonl",
        ["eval/p.jsonl"],
        engine=engine,
        engine_bin=f"~/engines/{engine}/bin/{engine}",
        **options,
    )
    parts = shlex.split(command)
    assert parts[:2] == ["python", hpc_run.NATIVE_INFER_SCRIPT]
    assert parts[parts.index("--engine") + 1] == engine
    assert parts[parts.index("--model") + 1] == "Qwen/Qwen3-8B"
    assert parts[-2:] == ["--prompts", "eval/p.jsonl"]
    for value in options.values():
        assert value in parts


@pytest.mark.parametrize(
    "options",
    [
        {"engine": "other"},
        {"engine": "vllm"},
        {"engine": "vllm", "engine_bin": "/bin/vllm"},
        {"engine": "vllm", "engine_bin": "relative/vllm", "model_path": "/models"},
        {"engine": "vllm", "engine_bin": "/bin/vllm", "model_path": "/models\nmalicious"},
        {"engine": "magnitude", "engine_bin": "/bin/magnitude", "model_path": "/models"},
        {"engine": "ollama", "engine_bin": "/bin/ollama"},
        {"startup_timeout": 0},
    ],
)
def test_bad_engine_options_fail_before_ssh(options):
    with pytest.raises(hpc_run.HpcError):
        hpc_run.build_infer_command(["qwen3:8b"], 1, None, [], **options)


def test_native_engine_requires_one_model():
    with pytest.raises(hpc_run.HpcError, match="genau ein Modell"):
        hpc_run.build_infer_command(
            ["a", "b"], 1, None, [], engine="vllm", engine_bin="/bin/vllm", model_path="/models"
        )


def test_native_cli_does_not_inherit_ollama_model_or_accept_wrong_gpu(monkeypatch):
    monkeypatch.setattr(hpc_run, "notify", lambda *a, **k: None)
    assert hpc_run.main(["infer", "--engine", "vllm"]) == hpc_run.EXIT_SETUP_FAILED
    assert (
        hpc_run.main(["infer", "--engine", "vllm", "--models", "qwen", "--gpu", "v100"])
        == hpc_run.EXIT_SETUP_FAILED
    )


def test_default_ollama_infer_remains_compatible(monkeypatch):
    commands = []

    def execute(args, make_command):
        commands.append(make_command([]))
        return 0

    monkeypatch.setattr(hpc_run, "execute_job", execute)
    assert hpc_run.main(["infer"]) == 0
    assert commands == ["bash infrastructure/scripts/hpc_ollama_batch.sh qwen3:8b 1"]
