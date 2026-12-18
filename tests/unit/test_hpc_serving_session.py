"""On-demand HPC session against a synthetic cluster: no SSH, no SLURM, no model."""

import asyncio
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.llm.errors import LLMError
from app.services.hpc_serving import HPCServingSession

from infrastructure.scripts import hpc_run, hpc_serve
from tests.fixtures.vllm import HPC_MODEL_ROOT, setup_hpc_vllm

SOCKET = "/tmp/th-serve-1053-{job}/vllm.sock"


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    async def sleep(self, seconds):
        self.now += seconds
        await asyncio.sleep(0)


class Process:
    def __init__(self, command, *, alive=True, returncode=255, stderr=b""):
        self.command, self.alive, self.code = command, alive, returncode
        self.stderr = io.BytesIO(stderr)
        self.terminated = False
        self.config = Path(command[2]).read_text(encoding="utf-8")

    def poll(self):
        return None if self.alive else self.code

    def terminate(self):
        self.alive, self.terminated = False, True

    def kill(self):
        self.alive = False

    def wait(self, timeout=None):
        return self.code


def state_line(job, phase, reason=""):
    return json.dumps(
        {
            "job_id": job,
            "node": "epyc01",
            "phase": phase,
            "reason": reason,
            "socket": SOCKET.format(job=job),
            "model_root": HPC_MODEL_ROOT,
            "updated": 1,
        }
    )


class Cluster:
    """Interprets the generated remote scripts like the login host would."""

    def __init__(self, model, timeline, *, existing=None, connect_error=None):
        self.files = dict(model.serving_artifact.files)
        self.timeline = list(timeline)
        self.job = existing
        self.calls, self.submitted = [], []
        self.connect_error = connect_error

    def module(self):
        names = (
            "ServeOptions submit_script status_script stop_script lease_script "
            "parse_status tunnel_config tunnel_command"
        ).split()
        return SimpleNamespace(
            **{name: getattr(hpc_serve, name) for name in names},
            hpc_run=hpc_run,
            connect=self.connect,
            remote=self.remote,
        )

    def tools(self):
        return hpc_run, self.module()

    def connect(self):
        if self.connect_error:
            raise self.connect_error
        return hpc_run.build_config({"HPC_USER": "student1"})

    def remote(self, _cfg, script):
        if "sbatch --parsable" in script:
            self.calls.append("submit")
            self.submitted.append(script)
            self.job = "4242"
            return '{"result":"SUBMITTED","job_id":"4242"}\n'
        if "scancel" in script:
            self.calls.append("stop")
            self.job = None
            return '{"result":"STOPPED"}\n'
        if "lease-" in script:
            self.calls.append("lease")
            return '{"result":"RENEWED"}\n' if self.job else '{"result":"GONE"}\n'
        assert "SQUEUE" in script
        self.calls.append("status")
        step = self.timeline.pop(0) if len(self.timeline) > 1 else self.timeline[0]
        lines = []
        if step.get("gone"):
            self.job = None
        if self.job:
            slurm = step.get("slurm", "RUNNING")
            reason = step.get("pending", "None")
            lines.append(f"SQUEUE {self.job}|{slurm}|{'' if slurm == 'PENDING' else 'epyc01'}"
                         f"|{reason}|1:59:00")  # fmt: skip
            if step.get("phase"):
                lines.append("STATE " + state_line(self.job, step["phase"], step.get("reason", "")))
            if step.get("phase") == "READY":
                lines.append("ATTEST " + json.dumps({"root": HPC_MODEL_ROOT, "files": self.files}))
        else:
            lines.append("SQUEUE ")
        if step.get("last"):
            lines.append("LAST " + state_line(step.get("last_job", "4242"), *step["last"]))
        return "\n".join(lines) + "\n"


def session_for(tmp_path, cluster, *, spawn=None, port_open=None, **settings_update):
    directory = tmp_path / "session"
    directory.mkdir()
    settings, model, _ = setup_hpc_vllm(directory)
    settings = settings.model_copy(update=settings_update)
    clock = Clock()
    spawned = []

    def default_spawn(command, **_options):
        process = Process(command)
        spawned.append(process)
        return process

    def default_port():
        return bool(spawned) and spawned[-1].alive

    session = HPCServingSession(
        settings,
        model,
        clock=clock,
        sleep=clock.sleep,
        tools=cluster.tools,
        spawn=spawn or default_spawn,
        port_open=port_open or default_port,
        autowatch=False,
    )
    return session, clock, spawned


STARTUP = [
    {"slurm": "PENDING", "pending": "Resources"},
    {"phase": "STARTING"},
    {"phase": "ATTESTING"},
    {"phase": "LOADING"},
    {"phase": "READY"},
]


def test_on_demand_start_waits_for_gpu_attests_and_opens_pinned_tunnel(tmp_path):
    settings, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, *STARTUP])
    session, _clock, spawned = session_for(tmp_path, cluster)
    phases = []
    original = cluster.remote

    def observe(cfg, script):
        phases.append(session.phase)
        return original(cfg, script)

    cluster.remote = observe

    async def scenario():
        assert session.snapshot()["phase"] == "OFF" and not session.ready
        async with session.use():
            assert session.ready and session.holders == 1
        assert session.holders == 0
        assert {"QUEUED", "STARTING", "ATTESTING", "LOADING"} <= set(phases)
        assert session.attested_files == model.serving_artifact.files
        assert session.model_root == HPC_MODEL_ROOT and session.node == "epyc01"
        assert cluster.calls[:2] == ["status", "submit"] and "lease" in cluster.calls
        script = cluster.submitted[0]
        token = settings.vllm_auth_token.get_secret_value()
        assert script.count(token) == 1
        assert f"<<'TH_SERVE_KEY_EOF'\n{token}\nTH_SERVE_KEY_EOF" in script
        sbatch = script[script.index("sbatch --parsable") :]
        assert token not in sbatch and "--gres=gpu:nvidia_a100_80gb_pcie:1" in sbatch
        tunnel = spawned[0]
        assert tunnel.command[-2:] == ["-N", "th-node"]
        assert "StrictHostKeyChecking yes" in tunnel.config
        assert f"LocalForward 127.0.0.1:8001 {SOCKET.format(job='4242')}" in tunnel.config
        assert "ExitOnForwardFailure yes" in tunnel.config and "ForwardAgent no" in tunnel.config
        snapshot = session.snapshot()
        assert snapshot["phase"] == "READY" and snapshot["time_left"] == "1:59:00"
        config_dir = Path(tunnel.command[2]).parent
        await session.close()
        assert tunnel.terminated and not config_dir.exists()
        assert cluster.calls[-1] == "stop" and session.phase == "OFF"

    asyncio.run(scenario())


def test_gpu_queue_timeout_withdraws_the_job_and_explains(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, {"slurm": "PENDING", "pending": "Resources"}])
    session, _, spawned = session_for(tmp_path, cluster, hpc_queue_timeout_seconds=30)

    async def scenario():
        with pytest.raises(LLMError) as error:
            await session.ensure()
        assert error.value.status_code == 503 and "HPC_QUEUE_TIMEOUT" in error.value.detail
        assert "GPU" in error.value.detail and cluster.calls[-1] == "stop"
        assert session.phase == "FAILED" and not spawned
        assert "HPC_QUEUE_TIMEOUT" in session.snapshot()["message"]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "reason,text",
    [
        ("GPU_MEMORY_INSUFFICIENT", "nicht genug Speicher"),
        ("ENGINE_VERSION_MISMATCH", "freigegebene"),
        ("MODEL_MISSING", "Modell liegt nicht"),
    ],
)
def test_job_side_failures_are_explained_in_german(tmp_path, reason, text):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, {"phase": "FAILED", "reason": reason}])
    session, _, _ = session_for(tmp_path, cluster)
    with pytest.raises(LLMError) as error:
        asyncio.run(session.ensure())
    assert text in error.value.detail and f"[{reason}]" in error.value.detail


def test_job_ending_during_startup_reports_last_state(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(
        model,
        [
            {"gone": False},
            {"phase": "LOADING"},
            {"gone": True, "last": ("FAILED", "ENGINE_EXITED")},
        ],
    )
    session, _, _ = session_for(tmp_path, cluster)
    with pytest.raises(LLMError, match="HPC_JOB_ENDED") as error:
        asyncio.run(session.ensure())
    assert "unerwartet beendet" in error.value.detail


def test_job_from_an_earlier_session_is_replaced_not_reused(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"phase": "READY"}, {"gone": True}, *STARTUP], existing="1111")
    session, _, _ = session_for(tmp_path, cluster)
    asyncio.run(session.ensure())
    assert cluster.calls[:4] == ["status", "stop", "status", "submit"]
    assert session.job_id == "4242" and session.ready


def test_unknown_node_host_key_stops_the_tunnel_with_trust_hint(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, {"phase": "READY"}])

    def spawn(command, **_options):
        return Process(command, alive=False, stderr=b"Host key verification failed.\r\n")

    session, _, _ = session_for(tmp_path, cluster, spawn=spawn, port_open=lambda: False)
    with pytest.raises(LLMError, match="HPC_NODE_HOST_KEY") as error:
        asyncio.run(session.ensure())
    assert "trust --node epyc01" in error.value.detail and not session.ready


def test_busy_local_port_is_reported_before_any_tunnel(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, {"phase": "READY"}])

    def spawn(*_args, **_kwargs):
        raise AssertionError("NO_TUNNEL_ON_BUSY_PORT")

    session, _, _ = session_for(tmp_path, cluster, spawn=spawn, port_open=lambda: True)
    with pytest.raises(LLMError, match="HPC_PORT_BUSY"):
        asyncio.run(session.ensure())


def test_unreachable_cluster_keeps_the_vpn_hint(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    error = hpc_run.HpcError(
        "slurmfront ist nicht erreichbar (OSError).",
        "Mit dem Lehre-VPN der DHBW Mosbach verbinden und erneut starten.",
    )
    session, _, _ = session_for(tmp_path, Cluster(model, [{}], connect_error=error))
    with pytest.raises(LLMError) as raised:
        asyncio.run(session.ensure())
    assert raised.value.status_code == 503 and "Lehre-VPN" in raised.value.detail
    assert session.snapshot()["phase"] == "FAILED"


def test_idle_watcher_releases_the_gpu(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, *STARTUP])
    session, clock, spawned = session_for(tmp_path, cluster)

    async def scenario():
        await session.ensure()
        session.last_use = clock.now - session.idle_seconds - 1
        await session._watch()
        assert cluster.calls[-1] == "stop" and session.phase == "OFF"
        assert spawned[0].terminated and "Leerlauf" in session.snapshot()["message"]

    asyncio.run(scenario())


def test_watcher_reconnects_a_dropped_tunnel_then_notices_the_job_end(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, *STARTUP])
    session, clock, spawned = session_for(tmp_path, cluster)

    async def scenario():
        await session.ensure()
        spawned[0].alive = False  # VPN hiccup: the ssh process exits
        session.connection_lost()
        assert session.phase == "RECONNECTING" and not session.ready
        cluster.timeline = [
            {"phase": "READY"},  # reconnect: job check
            {"phase": "READY"},  # reconnect: still serving, reuse it
            {"gone": True, "last": ("STOPPED", "TIME_LIMIT_OR_CANCELLED")},
        ]
        session.holders = 1
        await session._watch()
        assert len(spawned) == 2 and "submit" not in cluster.calls[cluster.calls.index("lease") :]
        assert session.phase == "OFF"
        assert "Zeitlimit" in session.snapshot()["message"]

    asyncio.run(scenario())


def test_status_snapshot_contains_no_secrets(tmp_path):
    settings, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, *STARTUP])
    session, _, _ = session_for(tmp_path, cluster)
    asyncio.run(session.ensure())
    text = json.dumps(session.snapshot())
    assert settings.vllm_auth_token.get_secret_value() not in text
    assert "vllm.sock" not in text and HPC_MODEL_ROOT not in text


def _vpn_drop():
    return hpc_run.HpcError(
        "slurmfront ist nicht erreichbar (OSError).",
        "Mit dem Lehre-VPN der DHBW Mosbach verbinden und erneut starten.",
    )


def _flaky_connect(cluster, outages):
    original = cluster.connect
    remaining = iter(range(outages))

    def connect():
        if next(remaining, None) is not None:
            raise _vpn_drop()
        return original()

    return connect


def test_failed_reconnects_back_off_and_reuse_the_running_job(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, *STARTUP])
    session, clock, spawned = session_for(tmp_path, cluster)
    delays = []
    original_sleep = clock.sleep

    async def sleep(seconds):
        delays.append(seconds)
        await original_sleep(seconds)

    session.sleep = sleep

    async def scenario():
        await session.ensure()
        submitted = len(cluster.submitted)
        cluster.connect = _flaky_connect(cluster, outages=2)  # VPN back on the 3rd try
        spawned[0].alive = False
        cluster.timeline = [
            {"phase": "READY"},
            {"gone": True, "last": ("STOPPED", "IDLE_TIMEOUT")},
        ]
        session.holders = 1
        await session._watch()
        # Each backoff step is used once, in order, instead of failing after one try.
        assert [d for d in delays if d not in {0.5, 5}][:3] == [2, 4, 8]
        assert len(spawned) == 2 and len(cluster.submitted) == submitted
        assert session.phase == "OFF" and "Leerlauf" in session.snapshot()["message"]

    asyncio.run(scenario())


def test_exhausted_reconnects_fail_visibly_with_the_last_cause(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, *STARTUP])
    session, _, spawned = session_for(tmp_path, cluster)

    async def scenario():
        await session.ensure()
        submitted = len(cluster.submitted)
        cluster.connect = _flaky_connect(cluster, outages=100)
        spawned[0].alive = False
        session.holders = 1
        await session._watch()
        message = session.snapshot()["message"]
        assert session.phase == "FAILED" and "HPC_CONNECTION_LOST" in message
        assert "Lehre-VPN" in message and len(cluster.submitted) == submitted
        assert session.job_id == "4242"  # job ends itself without lease renewal

    asyncio.run(scenario())


def test_reconnect_never_submits_a_new_job_when_the_old_one_ended(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, *STARTUP])
    session, _, spawned = session_for(tmp_path, cluster)

    async def scenario():
        await session.ensure()
        spawned[0].alive = False
        cluster.timeline = [{"gone": True, "last": ("STOPPED", "TIME_LIMIT_OR_CANCELLED")}]
        session.holders = 1
        await session._watch()
        assert cluster.calls.count("submit") == 1 and len(spawned) == 1
        assert session.phase == "OFF" and session.job_id is None
        assert "Zeitlimit" in session.snapshot()["message"]

    asyncio.run(scenario())


def test_cancelled_start_leaves_no_stale_phase_and_reattaches_later(tmp_path):
    _, model, _ = setup_hpc_vllm(tmp_path)
    cluster = Cluster(model, [{"gone": False}, {"slurm": "PENDING", "pending": "Resources"}])
    session, clock, _ = session_for(tmp_path, cluster)

    async def scenario():
        queued = asyncio.Event()

        async def hold_in_queue(_seconds):
            queued.set()
            await asyncio.Event().wait()  # waits for the GPU until cancelled

        session.sleep = hold_in_queue
        task = asyncio.create_task(session.ensure())
        await queued.wait()
        assert session.phase == "QUEUED"
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        session.sleep = clock.sleep
        assert session.phase == "OFF" and "abgebrochen" in session.snapshot()["message"]
        assert session.job_id == "4242" and session.holders == 0
        cluster.timeline = [{"phase": "READY"}]
        await session.ensure()  # the next call re-attaches instead of submitting again
        assert cluster.calls.count("submit") == 1 and session.ready

    asyncio.run(scenario())
