"""HPC mode keeps the existing VLLMProvider, gateway and pinned transport (synthetic data)."""

import asyncio

import httpx
import pytest
from app.config import Settings
from app.core.runtime import AnalysisRuntime
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget
from app.llm.model_registry import ModelRegistry
from app.llm.providers.vllm import VLLMProvider
from app.security.egress_policy import approved_target

from tests.fixtures.vllm import (
    HPC_MODEL_ROOT,
    ReadySession,
    hpc_discovery,
    response,
    setup_hpc_vllm,
)


def provider_for(settings, model, session, handler):
    client = httpx.AsyncClient(
        base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
    )
    return client, VLLMProvider(settings, client, ModelRegistry([model]), serving=session)


def test_hpc_settings_require_loopback_tunnel_key_and_no_local_artifact(tmp_path):
    settings, _, _ = setup_hpc_vllm(tmp_path)
    assert settings.inference_label == "HPC_VLLM_PILOT"
    base = {**settings.model_dump(), "_env_file": None}
    for update in (
        {"vllm_base_url": "http://vllm:8000"},
        {"vllm_artifact_dir": tmp_path / "synthetic-weights"},
        {"vllm_auth_token": "short"},
        {"vllm_auth_token": "synthetic key with spaces 0123456789"},
        {"local_inference_provider": "ollama"},
        {"hpc_model_path": "~/../escape;rm"},
        {"hpc_time_limit": "11:00:00"},
        {"hpc_time_limit": "10:30:00"},
        {"hpc_idle_minutes": 1},
    ):
        with pytest.raises(ValueError):
            Settings(**{**base, **update})
    # A local vLLM pilot without HPC still needs its locally hashed artifact directory.
    with pytest.raises(ValueError):
        Settings(**{**base, "vllm_hpc_serving": False})
    # The pinned transport accepts only the loopback tunnel endpoint.
    approved_target(httpx.URL("http://127.0.0.1:8001/v1/models"), settings)
    with pytest.raises(LLMError, match="NETWORK_TARGET_DENIED"):
        approved_target(httpx.URL("http://slurmfront:8001/v1/models"), settings)


def test_provider_requires_session_in_hpc_mode_and_never_hashes_local_weights(tmp_path):
    settings, model, _ = setup_hpc_vllm(tmp_path)
    client = httpx.AsyncClient(base_url=str(settings.vllm_base_url))
    with pytest.raises(ValueError, match="HPC_SERVING_SESSION_MISMATCH"):
        VLLMProvider(settings, client, ModelRegistry([model]))
    provider = VLLMProvider(settings, client, ModelRegistry([model]), serving=ReadySession(model))
    assert provider.fingerprints is None and provider.root is None
    asyncio.run(client.aclose())


def test_remote_inference_goes_through_gateway_with_attested_snapshot(tmp_path):
    settings, model, _ = setup_hpc_vllm(tmp_path)
    session = ReadySession(model)
    seen = []

    def handler(request):
        seen.append((request.url.host, request.url.port, request.url.path))
        assert request.headers["authorization"] == "Bearer " + (
            settings.vllm_auth_token.get_secret_value()
        )
        if request.url.path != "/v1/chat/completions":
            return httpx.Response(200, json=hpc_discovery(model, request.url.path))
        return httpx.Response(200, json=response(model, "SYNTHETIC_HPC_ANSWER"))

    async def scenario():
        client, provider = provider_for(settings, model, session, handler)
        runtime = AnalysisRuntime(settings, provider)
        async with runtime.gateway.hold():
            result, _ = await runtime.gateway.complete(
                model.id, "specialist", "PUBLIC", [{"role": "user", "content": "SYNTHETIC"}],
                CallBudget(1, 20000),
            )  # fmt: skip
        assert result.text == "SYNTHETIC_HPC_ANSWER"
        assert session.uses == 2  # one hold for the run, one per call
        assert {(h, p) for h, p, _ in seen} == {("127.0.0.1", 8001)}
        await runtime.close()
        await client.aclose()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "session_args,code",
    [
        ({"files": {"config.json": "0" * 64}}, "VLLM_ARTIFACT_NOT_ATTESTED"),
        ({"files": None, "root": "/home/other/model"}, "VLLM_MODEL_IDENTITY_MISMATCH"),
    ],
)
def test_wrong_attestation_or_served_root_blocks_inference(tmp_path, session_args, code):
    settings, model, _ = setup_hpc_vllm(tmp_path)
    session = ReadySession(model, **session_args)

    def handler(request):
        if request.url.path == "/v1/chat/completions":
            raise AssertionError("MODEL_CALL_MUST_NOT_HAPPEN")
        return httpx.Response(200, json=hpc_discovery(model, request.url.path))

    async def scenario():
        client, provider = provider_for(settings, model, session, handler)
        runtime = AnalysisRuntime(settings, provider)
        with pytest.raises(LLMError, match=code):
            await runtime.gateway.complete(
                model.id, "specialist", "PUBLIC", [], CallBudget(1, 20000)
            )
        await runtime.close()
        await client.aclose()

    asyncio.run(scenario())


def test_status_polling_does_not_start_the_cluster_job(tmp_path):
    settings, model, _ = setup_hpc_vllm(tmp_path)
    session = ReadySession(model, ready=False)

    def handler(request):
        raise AssertionError("NO_NETWORK_WHILE_IDLE")

    async def scenario():
        client, provider = provider_for(settings, model, session, handler)
        runtime = AnalysisRuntime(settings, provider)
        with pytest.raises(LLMError, match="HPC_SERVING_IDLE"):
            await provider.discover()
        with pytest.raises(LLMError, match="HPC_SERVING_IDLE"):
            await provider.resources()
        status = await runtime.model_status()
        assert status[0]["availability"] == "unreachable"
        assert session.uses == 0
        await runtime.close()
        await client.aclose()

    asyncio.run(scenario())


def test_connection_drop_is_reported_and_never_falls_back(tmp_path):
    settings, model, _ = setup_hpc_vllm(tmp_path)
    session = ReadySession(model)

    def handler(request):
        if request.url.path == "/v1/chat/completions":
            raise httpx.ConnectError("SYNTHETIC_TUNNEL_DOWN")
        return httpx.Response(200, json=hpc_discovery(model, request.url.path))

    async def scenario():
        client, provider = provider_for(settings, model, session, handler)
        runtime = AnalysisRuntime(settings, provider)
        with pytest.raises(LLMError) as error:
            await runtime.gateway.complete(
                model.id, "specialist", "PUBLIC", [], CallBudget(1, 20000)
            )
        assert error.value.status_code == 503 and error.value.detail == "VLLM_UNAVAILABLE"
        assert session.lost == 1
        assert list(runtime.gateway.providers) == ["vllm"]  # no other provider to fall back to
        await runtime.close()
        await client.aclose()

    asyncio.run(scenario())


def test_runtime_serving_status_respects_human_first_embargo(tmp_path):
    from types import SimpleNamespace

    from app.services.hpc_serving import HPCServingSession

    settings, model, _ = setup_hpc_vllm(tmp_path)
    session = HPCServingSession(settings, model)
    session.phase, session.job_id, session.node, session.time_left = (
        "LOADING",
        "4242",
        "epyc01",
        "1:50:00",
    )
    client = httpx.AsyncClient(base_url=str(settings.vllm_base_url))
    provider = VLLMProvider(settings, client, ModelRegistry([model]), serving=session)
    runtime = AnalysisRuntime(settings, provider)
    visible = runtime.serving_status()
    assert visible["phase"] == "LOADING" and visible["node"] == "epyc01"
    runtime.assessments.records["synthetic"] = SimpleNamespace(ai_released=False)
    hidden = runtime.serving_status()
    assert hidden == {
        "enabled": True,
        "embargo": True,
        "phase": "HIDDEN",
        "message": hidden["message"],
    }
    assert "4242" not in str(hidden) and "LOADING" not in str(hidden)
    session.phase, session.error = "FAILED", "SYNTHETIC_FAILURE [HPC_QUEUE_TIMEOUT]"
    assert "HPC_QUEUE_TIMEOUT" in runtime.serving_status()["message"]
    runtime.assessments.records.clear()

    async def close():
        await runtime.close()
        await client.aclose()

    asyncio.run(close())
    assert HPC_MODEL_ROOT.startswith("/home/")
