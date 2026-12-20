"""Serving endpoints: status without content, visible failures, no job in mock mode."""

import asyncio
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from app.llm.model_registry import ModelRegistry
from app.llm.providers.vllm import VLLMProvider
from app.main import create_app
from app.services.hpc_serving import HPCServingSession
from fastapi.testclient import TestClient

from infrastructure.scripts import hpc_run, hpc_serve
from tests.fixtures.vllm import setup_hpc_vllm


def test_mock_mode_has_no_cluster_service(tmp_path):
    from app.config import Settings

    from tests.fixtures import CONFIG

    settings = Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path / "s")
    with TestClient(create_app(settings)) as api:
        assert api.get("/api/v1/hpc/serving").json() == {"enabled": False}
        assert api.post("/api/v1/hpc/serving/start").status_code == 409
        assert api.get("/api/v1/models/status").json()["remote_service"] == {"enabled": False}


def test_unreachable_cluster_is_shown_and_never_replaced_by_mock(tmp_path):
    settings, model, _ = setup_hpc_vllm(tmp_path)

    def tools():
        class Unreachable:
            @staticmethod
            def connect():
                raise hpc_run.HpcError(
                    "slurmfront ist nicht erreichbar (OSError).",
                    "Mit dem Lehre-VPN der DHBW Mosbach verbinden und erneut starten.",
                )

        return hpc_run, Unreachable

    session = HPCServingSession(settings, model, tools=tools, autowatch=False)

    def handler(request):
        raise AssertionError("NO_MODEL_TRAFFIC_WITHOUT_A_SERVE_JOB")

    async def provider_client():
        return httpx.AsyncClient(
            base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
        )

    client = asyncio.run(provider_client())
    provider = VLLMProvider(settings, client, ModelRegistry([model]), serving=session)
    with (
        patch("app.main.create_provider", return_value=provider),
        TestClient(create_app(settings)) as api,
    ):
        assert api.get("/api/v1/security/status").json()["inference"] == "HPC_VLLM_PILOT"
        idle = api.get("/api/v1/hpc/serving").json()
        assert idle["phase"] == "OFF" and idle["enabled"] is True
        status = api.get("/api/v1/status").json()
        assert status["provider_status"] == "unavailable" and "HPC_SERVING_IDLE" in status["detail"]
        assert api.post("/api/v1/hpc/serving/start").status_code == 202
        for _ in range(50):
            failed = api.get("/api/v1/hpc/serving").json()
            if failed["phase"] == "FAILED":
                break
            asyncio.run(asyncio.sleep(0.02))
        assert failed["phase"] == "FAILED" and "Lehre-VPN" in failed["message"]
        assert "Lehre-VPN" in api.get("/api/v1/status").json()["detail"]
        stopped = api.post("/api/v1/hpc/serving/stop").json()
        assert stopped["phase"] == "OFF"
    asyncio.run(client.aclose())


class QueuedCluster:
    """The GPU never becomes free: the job stays PENDING until it is cancelled."""

    def __init__(self):
        self.calls, self.job = [], None
        self.stop_error = None

    def tools(self):
        names = "ServeOptions submit_script status_script stop_script lease_script parse_status"
        return hpc_run, SimpleNamespace(
            **{name: getattr(hpc_serve, name) for name in names.split()},
            hpc_run=hpc_run,
            connect=lambda: hpc_run.build_config({"HPC_USER": "student1"}),
            remote=self.remote,
        )

    def remote(self, _cfg, script):
        if "sbatch --parsable" in script:
            self.calls.append("submit")
            self.job = "4242"
            return '{"result":"SUBMITTED","job_id":"4242"}\n'
        if "scancel" in script:
            self.calls.append("stop")
            if self.stop_error:
                raise self.stop_error
            self.job = None
            return '{"result":"STOPPED"}\n'
        self.calls.append("status")
        if self.job:
            return f"SQUEUE {self.job}|PENDING||Resources|2:00:00\n"
        return "SQUEUE \n"


def _queued_app(tmp_path):
    settings, model, document_id = setup_hpc_vllm(tmp_path)
    cluster = QueuedCluster()

    async def short_sleep(_seconds):
        await asyncio.sleep(0.01)

    session = HPCServingSession(
        settings, model, tools=cluster.tools, sleep=short_sleep, autowatch=False
    )

    async def provider_client():
        return httpx.AsyncClient(base_url=str(settings.vllm_base_url))

    client = asyncio.run(provider_client())
    provider = VLLMProvider(settings, client, ModelRegistry([model]), serving=session)
    return settings, cluster, session, provider, client, document_id


def _wait_for(api, phase):
    for _ in range(200):
        status = api.get("/api/v1/hpc/serving").json()
        if status["phase"] == phase:
            return status
        asyncio.run(asyncio.sleep(0.01))
    raise AssertionError(f"phase {phase} not reached: {status}")


def test_stop_withdraws_a_queued_warm_up_and_releases_the_slot(tmp_path):
    settings, cluster, session, provider, client, _ = _queued_app(tmp_path)
    with (
        patch("app.main.create_provider", return_value=provider),
        TestClient(create_app(settings)) as api,
    ):
        assert api.post("/api/v1/hpc/serving/start").status_code == 202
        queued = _wait_for(api, "QUEUED")
        assert "Resources" in queued["message"] and session.holders == 1
        stopped = api.post("/api/v1/hpc/serving/stop")
        assert stopped.status_code == 200 and stopped.json()["phase"] == "OFF"
        assert cluster.calls.count("stop") == 1 and session.holders == 0
        assert api.app.state.runtime.serving_warmup.done()
    asyncio.run(client.aclose())


def test_cancelled_assessment_no_longer_blocks_serving_stop(tmp_path):
    settings, cluster, session, provider, client, document_id = _queued_app(tmp_path)
    session.job_id = cluster.job = "4242"
    with (
        patch("app.main.create_provider", return_value=provider),
        TestClient(create_app(settings)) as api,
    ):
        runtime = api.app.state.runtime
        assessment = api.post(
            "/api/v1/assessments",
            json={
                "work_type": "PA1",
                "profile_confirmed": True,
                "profile_id": "pa1-example",
                "document_id": document_id,
            },
        )
        assert assessment.status_code == 201 and runtime.serving_embargo()
        path = f"/api/v1/assessments/{assessment.json()['id']}"
        assert api.post(path + "/cancel").json()["state"] == "CANCELLED"
        assert not runtime.serving_embargo()
        stopped = api.post("/api/v1/hpc/serving/stop")
        assert stopped.status_code == 200 and stopped.json()["phase"] == "OFF"
        assert cluster.calls.count("stop") == 1 and session.job_id is None
    asyncio.run(client.aclose())


def test_failed_cluster_stop_keeps_job_id_and_surfaces_failure(tmp_path):
    settings, cluster, session, provider, client, _ = _queued_app(tmp_path)
    session.job_id = "4242"
    cluster.job = "4242"
    cluster.stop_error = hpc_run.HpcError("SSH-Fehler", "VPN prüfen.")
    with (
        patch("app.main.create_provider", return_value=provider),
        TestClient(create_app(settings)) as api,
    ):
        response = api.post("/api/v1/hpc/serving/stop")
        assert response.status_code == 503
        assert "GPU-Freigabe nicht bestätigt" in response.json()["detail"]
        status = api.get("/api/v1/hpc/serving").json()
        assert status["phase"] == "FAILED" and status["job_id"] == "4242"
        cluster.stop_error = None
    asyncio.run(client.aclose())


def test_stop_answers_identically_during_the_human_first_embargo(tmp_path):
    settings, cluster, session, provider, client, _ = _queued_app(tmp_path)
    with (
        patch("app.main.create_provider", return_value=provider),
        TestClient(create_app(settings)) as api,
    ):
        api.app.state.runtime.serving_embargo = lambda: True
        idle = api.post("/api/v1/hpc/serving/stop")
        session.holders = 1  # an AI run is active; the answer must not change
        busy = api.post("/api/v1/hpc/serving/stop")
        session.holders = 0
        assert idle.status_code == busy.status_code == 409
        assert idle.json() == busy.json() and "EMBARGOED" in str(idle.json())
        assert api.get("/api/v1/hpc/serving").json()["phase"] == "HIDDEN"
        assert "stop" not in cluster.calls
    asyncio.run(client.aclose())


def test_serving_control_requires_the_process_permission(tmp_path):
    from app.security.access_control import Principal

    settings, cluster, _, provider, client, _ = _queued_app(tmp_path)
    reader = Principal("synthetic-reader", frozenset({"reader"}), frozenset({"read"}))
    with (
        patch("app.main.create_provider", return_value=provider),
        patch("app.main.DEMO_PRINCIPAL", reader),
        TestClient(create_app(settings)) as api,
    ):
        assert api.post("/api/v1/hpc/serving/start").status_code == 403
        assert api.post("/api/v1/hpc/serving/stop").status_code == 403
        assert api.get("/api/v1/hpc/serving").json()["phase"] == "OFF"
        assert cluster.calls == []
    asyncio.run(client.aclose())


def test_cluster_job_is_released_even_when_runtime_shutdown_fails(tmp_path):
    from app.core.runtime import AnalysisRuntime

    settings, cluster, session, provider, client, _ = _queued_app(tmp_path)
    session.job_id = "4242"  # a job is up when the backend stops
    cluster.job = "4242"

    async def broken_close(_self):
        raise RuntimeError("SYNTHETIC_SHUTDOWN_FAILURE")

    with (
        patch("app.main.create_provider", return_value=provider),
        patch.object(AnalysisRuntime, "close", broken_close),
        pytest.raises(RuntimeError, match="SYNTHETIC_SHUTDOWN_FAILURE"),
        TestClient(create_app(settings)),
    ):
        pass
    assert session._closed and cluster.calls[-1] == "stop" and session.phase == "OFF"
    asyncio.run(client.aclose())
