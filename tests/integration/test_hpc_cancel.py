"""CANCELLED means the cluster job is gone. Fake helper process and fake SLURM, no network."""

import argparse
import asyncio
import json
import os
import shlex
import shutil
import subprocess
import sys

import pytest
from app.services import hpc_job_service
from app.services.hpc_job_service import HPCJobService

from infrastructure.scripts import hpc_run

RUN = "20261222-101010"

# Speaks the output contract of hpc_run.py. Prints are not flushed, as in the real helper.
HELPER = """
import json, pathlib, sys, time
state = json.loads(pathlib.Path(__file__).with_name("mode.json").read_text())
calls = pathlib.Path(__file__).with_name("calls.txt")
if sys.argv[1] == "cancel":
    with calls.open("a") as log:
        log.write(" ".join(sys.argv[2:]) + "\\n")
    time.sleep(state.get("cancel_delay", 0))
    print(state["cancel"])
    sys.exit(state.get("cancel_exit", 0))
if state["stage"] == "connecting":
    print("Verbinde")
    time.sleep(60)
print("Lauf 20261222-101010: synthetic")
if state["stage"] == "uploading":
    time.sleep(60)
print("Reiche Job ein ...")
if state["stage"] == "rejected":
    print("Kein Clusterjob gestartet.")
    sys.exit(2)
if state["stage"] == "lost":
    sys.exit(2)
print("Job 4711 abgeschickt.")
print("  Job 4711: RUNNING (nach 0 min)")
if state["stage"] == "running":
    time.sleep(60)
if state["stage"] == "ended":
    print("Job 4711 beendet: FAILED")
sys.exit(state["exit"])
"""


def scenario(tmp_path, monkeypatch, wait_for, steps, **mode):
    (tmp_path / "helper.py").write_text(HELPER, encoding="utf-8")
    (tmp_path / "mode.json").write_text(
        json.dumps({"stage": "running", "exit": 0, "cancel": "", **mode}), encoding="utf-8"
    )
    monkeypatch.setattr(hpc_job_service, "HPC_SCRIPT", tmp_path / "helper.py")

    async def run():
        service = HPCJobService()
        record = await service.submit("ollama", ["m"], "none", "01:00:00", 1, "1G", 1)
        for _ in range(1000):
            if wait_for(record):
                break
            await asyncio.sleep(0.02)
        assert wait_for(record), record.as_dict()
        try:
            return await steps(service, record)
        finally:
            await service.close()

    return asyncio.run(run())


def calls(tmp_path):
    path = tmp_path / "calls.txt"
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def running(record):
    return record.status == "RUNNING"


def set_mode(tmp_path, **changes):
    path = tmp_path / "mode.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), **changes}), encoding="utf-8")


def test_confirmed_end_is_cancelled_and_repeating_does_nothing(tmp_path, monkeypatch):
    async def steps(service, record):
        assert record.slurm_job_id == "4711" and record.remote_may_be_running
        await service.cancel(record.job_id)
        assert (record.status, record.remote_may_be_running) == ("CANCELLED", False)
        assert (await service.cancel(record.job_id)).status == "CANCELLED"
        service.delete(record.job_id)
        assert not service.records

    scenario(tmp_path, monkeypatch, running, steps, cancel="TH_CANCEL ENDED 4711 CANCELLED")
    assert calls(tmp_path) == [f"{RUN} --job-id 4711"]


@pytest.mark.parametrize(
    "answer",
    [
        {"cancel": "TH_CANCEL UNCONFIRMED ACTIVE", "cancel_exit": 3},
        {"cancel": "[FEHLER] host nicht erreichbar", "cancel_exit": 2},
        {"cancel": "TH_CANCEL ENDED 4711 CANCELLED", "cancel_exit": 3},
        {"cancel": "scheduler says TH_CANCEL ENDED 4711 CANCELLED"},
        {"cancel": "TH_CANCEL ENDED 4711 CANCELLED", "cancel_delay": 30},
    ],
    ids=["still-active", "unreachable", "failed-exit", "quoted", "timeout"],
)
def test_missing_confirmation_is_never_called_cancelled(tmp_path, monkeypatch, answer):
    if answer.get("cancel_delay"):
        monkeypatch.setattr(hpc_job_service, "_CANCEL_SECONDS", 0.5)

    async def steps(service, record):
        view = (await service.cancel(record.job_id)).as_dict()
        assert view["status"] == "CANCEL_UNCONFIRMED" and view["remote_may_be_running"]
        assert "möglicherweise weiter" in view["error"] and view["finished_at"] is None
        with pytest.raises(ValueError):
            service.delete(record.job_id)
        # The attempt can be repeated and then succeeds.
        set_mode(tmp_path, cancel="TH_CANCEL ENDED 4711 CANCELLED", cancel_exit=0, cancel_delay=0)
        monkeypatch.setattr(hpc_job_service, "_CANCEL_SECONDS", 60)
        assert (await service.cancel(record.job_id)).status == "CANCELLED"
        assert record.error is None

    scenario(tmp_path, monkeypatch, running, steps, **answer)


def test_simultaneous_cancels_share_one_attempt(tmp_path, monkeypatch):
    async def steps(service, record):
        done = await asyncio.gather(*(service.cancel(record.job_id) for _ in range(4)))
        assert {r.status for r in done} == {"CANCELLED"}

    scenario(tmp_path, monkeypatch, running, steps, cancel="TH_CANCEL ENDED 4711 CANCELLED")
    assert len(calls(tmp_path)) == 1


def test_cancel_before_anything_was_uploaded_needs_no_cluster(tmp_path, monkeypatch):
    async def steps(service, record):
        assert record.run_id is None
        assert (await service.cancel(record.job_id)).status == "CANCELLED"

    scenario(
        tmp_path, monkeypatch, lambda r: r.log_lines == ["Verbinde"], steps, stage="connecting"
    )
    assert calls(tmp_path) == []


def test_cancel_during_upload_still_asks_the_cluster(tmp_path, monkeypatch):
    async def steps(service, record):
        assert record.slurm_job_id is None
        assert (await service.cancel(record.job_id)).status == "CANCELLED"

    scenario(
        tmp_path,
        monkeypatch,
        lambda r: r.status == "UPLOADING",
        steps,
        stage="uploading",
        cancel="TH_CANCEL ENDED - NOT_SUBMITTED",
    )
    assert calls(tmp_path) == [RUN]


@pytest.mark.parametrize(
    ("stage", "code", "status", "open_"),
    [
        ("done", 0, "COMPLETED", False),
        ("ended", 1, "FAILED", False),
        ("rejected", 2, "FAILED", False),
        # Exit 1 is also what a crashed or killed helper returns: no proof about the job.
        ("done", 1, "FAILED", True),
        ("done", 2, "FAILED", True),
        # The connection broke during sbatch: the job id never arrived.
        ("lost", 2, "FAILED", True),
    ],
)
def test_only_evidence_closes_the_remote_side(tmp_path, monkeypatch, stage, code, status, open_):
    async def steps(service, record):
        assert (record.status, record.remote_may_be_running) == (status, open_)
        assert (await service.cancel(record.job_id)).status == status
        assert record.remote_may_be_running is False
        service.delete(record.job_id)

    scenario(
        tmp_path,
        monkeypatch,
        lambda r: r.finished_at is not None,
        steps,
        stage=stage,
        exit=code,
        cancel="TH_CANCEL ENDED 4711 CANCELLED",
    )
    assert len(calls(tmp_path)) == int(open_)


def test_unexpected_error_during_cancel_stays_unconfirmed(tmp_path, monkeypatch):
    async def steps(service, record):
        async def broken(_record):
            raise RuntimeError("synthetic")

        with monkeypatch.context() as patch:
            patch.setattr(service, "_remote_cancel", broken)
            with pytest.raises(RuntimeError):
                await service.cancel(record.job_id)
        assert record.status == "CANCEL_UNCONFIRMED" and record.remote_may_be_running
        assert (await service.cancel(record.job_id)).status == "CANCELLED"

    scenario(tmp_path, monkeypatch, running, steps, cancel="TH_CANCEL ENDED 4711 CANCELLED")


def test_shutdown_only_stops_the_observation(tmp_path, monkeypatch):
    async def steps(service, record):
        await service.close()
        assert record.status == "CANCEL_UNCONFIRMED" and record.remote_may_be_running

    scenario(tmp_path, monkeypatch, running, steps)
    assert calls(tmp_path) == []


# ----------------------------------------------------------------------------- command line


def test_command_reports_only_a_proven_end(monkeypatch, capsys):
    monkeypatch.setattr(hpc_run, "notify", lambda *a, **k: None)
    monkeypatch.setattr(hpc_run, "connect", lambda interactive: hpc_run.Config(user="student1"))
    answers = {
        "TH_CANCEL ENDED 4711 CANCELLED": 0,
        "TH_CANCEL ENDED - NOT_SUBMITTED": 0,
        "TH_CANCEL ACTIVE 4711": 3,
        "": 3,
        "motd TH_CANCEL ENDED 4711 CANCELLED": 3,
    }
    for text, code in answers.items():
        monkeypatch.setattr(
            hpc_run,
            "run_remote_script",
            lambda *a, _t=text, **k: subprocess.CompletedProcess([], 0, _t.encode(), b""),
        )
        assert hpc_run.main(["cancel", RUN, "--job-id", "4711"]) == code
        assert ("TH_CANCEL ENDED" in capsys.readouterr().out) is (code == 0)
    assert hpc_run.main(["cancel", "../x"]) == hpc_run.EXIT_SETUP_FAILED
    assert hpc_run.main(["cancel", RUN, "--job-id", "1;id"]) == hpc_run.EXIT_SETUP_FAILED

    def timeout(*_a, **_k):
        raise subprocess.TimeoutExpired("ssh", 1)

    monkeypatch.setattr(hpc_run, "run_remote_script", timeout)
    assert hpc_run.main(["cancel", RUN]) == hpc_run.EXIT_CANCEL_UNCONFIRMED


@pytest.mark.parametrize("stage", ["submit", "wait"])
@pytest.mark.parametrize("ended", [True, False])
def test_keyboard_interrupt_checks_the_cluster(monkeypatch, capsys, stage, ended):
    def interrupt(*_a, **_k):
        raise KeyboardInterrupt

    asked = []

    def cancel(_cfg, run_id, job_id=""):
        asked.append(job_id)
        return hpc_run.CancelResult(ended, "4711", "CANCELLED" if ended else "ACTIVE")

    for name in ("notify", "upload", "prepare_environment"):
        monkeypatch.setattr(hpc_run, name, lambda *a, **k: None)
    monkeypatch.setattr(hpc_run, "collect_files", lambda: [])
    monkeypatch.setattr(hpc_run, "connect", lambda interactive: hpc_run.Config(user="student1"))
    monkeypatch.setattr(hpc_run, "submit", interrupt if stage == "submit" else lambda *a: "4711")
    monkeypatch.setattr(hpc_run, "finish", interrupt)
    monkeypatch.setattr(hpc_run, "cancel_remote", cancel)
    code = hpc_run.main(["run"])
    assert asked == ["" if stage == "submit" else "4711"]
    assert code == (hpc_run.EXIT_SETUP_FAILED if ended else hpc_run.EXIT_CANCEL_UNCONFIRMED)
    assert ("möglicherweise weiter" in capsys.readouterr().err) is not ended


@pytest.mark.parametrize(
    ("code", "out", "message", "no_job"),
    [
        (255, b"", "Verbindung beim Einreichen", False),
        (0, b"", "Verbindung beim Einreichen", False),
        (1, b"", "abgelehnt", True),
    ],
)
def test_submit_separates_refusal_from_lost_connection(
    monkeypatch, capsys, code, out, message, no_job
):
    monkeypatch.setattr(
        hpc_run,
        "run_remote_script",
        lambda *a, **k: subprocess.CompletedProcess([], code, out, b""),
    )
    with pytest.raises(hpc_run.HpcError, match=message):
        hpc_run.submit(hpc_run.Config(user="student1"), "runs/r")
    assert ("Kein Clusterjob gestartet." in capsys.readouterr().out) is no_job


# ----------------------------------------------------------------------------- remote scripts

# TH_TEST_SHELL may hold a full command, e.g. "wsl -d docker-desktop -e sh" on Windows, where
# bash.exe in System32 is only the WSL launcher.
SHELL = shlex.split(os.environ.get("TH_TEST_SHELL", "")) or (
    [found] if sys.platform != "win32" and (found := shutil.which("bash")) else []
)
needs_shell = pytest.mark.skipif(not SHELL, reason="POSIX shell")

FAKES = r"""
set -e
HOME=$(mktemp -d); export HOME; mkdir -p "$HOME/bin" "$HOME/runs/r"
fake() { printf '#!/bin/sh\n%s\n' "$2" > "$HOME/bin/$1"; chmod +x "$HOME/bin/$1"; }
echo "99 RUNNING" > "$HOME/queue"
fake squeue 'case "$*" in *" -n "*) exit 0;; *"%i %T"*) cat "$HOME/queue";;
  *) cut -d" " -f1 "$HOME/queue";; esac'
fake scancel 'echo "99 RUNNING" > "$HOME/queue"'
fake sacct 'echo "CANCELLED by 1000"'
fake sbatch 'echo "4711;cluster"; echo "4711 RUNNING" >> "$HOME/queue"'
fake sleep 'exit 0'
PATH="$HOME/bin:$PATH"; export PATH
cd "$HOME/runs/r"; set +e
"""


def remote(script, *args, setup=""):
    line = "set -- " + " ".join(shlex.quote(a) for a in args)
    after = '\n) ; rc=$?; echo "FILES " $(ls "$HOME/runs/r"); echo "RC $rc"\n'
    text = f"{FAKES}\n{setup}\n{line}\n(\n{script}{after}"
    result = subprocess.run(
        [*SHELL, "-s"], input=text.encode(), capture_output=True, timeout=60, check=False
    )
    lines = result.stdout.decode().splitlines()
    files = next(line for line in lines if line.startswith("FILES")).split()[1:]
    rc = int(next(line for line in lines if line.startswith("RC ")).split()[1])
    return [x for x in lines if x and not x.startswith(("FILES", "RC "))], files, rc


SUBMITTED = 'echo 4711 > jobid; touch submitting; echo "4711 RUNNING" >> "$HOME/queue"'


@needs_shell
@pytest.mark.parametrize(
    ("setup", "job", "expected", "rc"),
    [
        (SUBMITTED, "", ["TH_CANCEL ENDED 4711 CANCELLED"], 0),
        (SUBMITTED + "; fake scancel 'exit 0'", "", ["TH_CANCEL ACTIVE 4711"], 0),
        (SUBMITTED + "; fake squeue 'exit 1'", "", ["TH_CANCEL ACTIVE 4711"], 0),
        (SUBMITTED, "99", [], 1),  # A job of another run is never touched.
        ("", "", ["TH_CANCEL ENDED - NOT_SUBMITTED"], 0),
        ("fake squeue 'exit 1'", "", [], 1),
        ("touch submitting", "", ["TH_CANCEL SUBMITTING"], 0),  # sbatch is still under way.
    ],
)
def test_cancel_script(setup, job, expected, rc):
    lines, files, code = remote(
        hpc_run.REMOTE_CANCEL_SCRIPT, "runs/r", job, "thesishounds-r", setup=setup
    )
    assert (lines, code) == (expected, rc)
    assert "cancelled" in files
    if expected == ["TH_CANCEL SUBMITTING"]:
        assert hpc_run.parse_cancel(expected[0]).ended is False


@needs_shell
@pytest.mark.parametrize(
    ("setup", "lines", "files", "rc"),
    [
        ("", ["4711;cluster"], ["jobid", "submitting"], 0),
        ("touch cancelled", [], ["cancelled"], 1),
        ("fake sbatch 'exit 3'", [], [], 3),
    ],
)
def test_submit_script(setup, lines, files, rc):
    assert remote(hpc_run.REMOTE_SUBMIT_SCRIPT, "runs/r", setup=setup) == (lines, files, rc)


@needs_shell
@pytest.mark.parametrize(
    ("setup", "lines", "rc"),
    [
        (SUBMITTED, ["QUEUE RUNNING"], 0),
        ("echo 0 > exitcode; fake sacct 'echo COMPLETED'", ["DONE 0 COMPLETED"], 0),
        # Without a queue answer nothing is known, even if sacct still says RUNNING.
        ("fake squeue 'exit 1'; fake sacct 'echo RUNNING'", [], 1),
    ],
)
def test_poll_script(setup, lines, rc):
    result = remote(hpc_run.REMOTE_POLL_SCRIPT, "runs/r", "4711", setup=setup)
    assert (result[0], result[2]) == (lines, rc)


def test_failed_run_with_a_possible_cluster_job_cannot_be_deleted(tmp_path, monkeypatch):
    async def steps(service, record):
        assert record.remote_may_be_running
        with pytest.raises(ValueError):
            service.delete(record.job_id)
        assert record.job_id in service.records

    scenario(tmp_path, monkeypatch, lambda r: r.status == "FAILED", steps, stage="done", exit=1)


@pytest.mark.parametrize(
    "arguments",
    [
        [RUN, "--job-id", "٤٧١١"],
        [RUN, "--job-id", "-1"],
        [RUN, "--job-id", "4711;id"],
        ["../" + RUN],
        ["٢٠٢٦١٢٢٢-101010"],
    ],
)
def test_cancel_refuses_unsafe_ids_before_any_connection(monkeypatch, arguments):
    monkeypatch.setattr(hpc_run, "connect", lambda **_k: pytest.fail("connected"))
    args = hpc_run.build_parser().parse_args(["cancel", *arguments])
    with pytest.raises(hpc_run.HpcError):
        hpc_run.command_cancel(args)


def test_cancel_never_expands_abbreviated_options(capsys):
    with pytest.raises(SystemExit):
        hpc_run.build_parser().parse_args(["cancel", RUN, "--job", "4711"])
    assert "--job" in capsys.readouterr().err


@pytest.mark.parametrize("action", ["cancel", "fetch"])
@pytest.mark.parametrize(
    "run_id",
    [
        "٢٠٢٦١٢٢٢-101010",
        "20261222-10101٠",
        "-0261222-101010",
        "+0261222-101010",
        " " + RUN,
        RUN + " ",
        RUN + "\n",
        "--keep-remote",
        "20261222",
        "2" * 5000,
        "2" * 5000 + "-101010",
        RUN + "0",
        "",
    ],
)
def test_run_id_is_only_the_fixed_ascii_format(monkeypatch, action, run_id):
    monkeypatch.setattr(hpc_run, "connect", lambda **_k: pytest.fail("connected"))
    args = argparse.Namespace(run_id=run_id, job_id=None, keep_remote=False)
    with pytest.raises(hpc_run.HpcError):
        getattr(hpc_run, f"command_{action}")(args)


@pytest.mark.parametrize("action", ["cancel", "fetch"])
@pytest.mark.parametrize("value", ["-1", "--keep-remote", "-0261222-101010"])
def test_option_like_run_ids_never_start_an_action(monkeypatch, action, value):
    monkeypatch.setattr(hpc_run, "connect", lambda **_k: pytest.fail("connected"))
    try:
        code = hpc_run.main([action, value])
    except SystemExit as exc:
        code = exc.code
    assert code == hpc_run.EXIT_SETUP_FAILED


@pytest.mark.parametrize("action", ["cancel", "fetch"])
def test_valid_ascii_run_id_reaches_the_cluster_step(monkeypatch, action):
    class Reached(Exception):
        pass

    def connect(**_k):
        raise Reached

    monkeypatch.setattr(hpc_run, "connect", connect)
    args = hpc_run.build_parser().parse_args([action, RUN])
    with pytest.raises(Reached):
        getattr(hpc_run, f"command_{action}")(args)


def test_long_numeric_job_id_is_passed_on_unchanged(monkeypatch):
    """SLURM job ids have no length rule today; the cluster decides."""
    seen = []
    monkeypatch.setattr(hpc_run, "connect", lambda **_k: None)
    monkeypatch.setattr(
        hpc_run,
        "cancel_remote",
        lambda _cfg, run_id, job_id: seen.append((run_id, job_id)) or hpc_run.CancelResult(False),
    )
    args = hpc_run.build_parser().parse_args(["cancel", RUN, "--job-id", "9" * 200])
    with pytest.raises(hpc_run.HpcError):
        hpc_run.command_cancel(args)
    assert seen == [(RUN, "9" * 200)]
