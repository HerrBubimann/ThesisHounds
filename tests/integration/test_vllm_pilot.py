import asyncio
import json
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest
from app.core.configuration import RuntimeConfig
from app.core.runtime import AnalysisRuntime
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget, LLMGateway
from app.llm.model_registry import ModelRegistry
from app.llm.providers.vllm import VLLMProvider
from app.main import create_app
from fastapi.testclient import TestClient

from infrastructure.scripts import validate_docker
from tests.fixtures.vllm import discovery, response, setup_vllm


def test_parallel_requests_keep_context_and_budgets_separate(tmp_path):
    settings, model, _ = setup_vllm(tmp_path)
    active = peak = 0
    ids, salts = set(), set()

    async def handler(request):
        nonlocal active, peak
        if request.url.path != "/v1/chat/completions":
            return httpx.Response(200, json=discovery(model, request.url.path))
        body = json.loads(request.content)
        ids.add(request.headers["x-request-id"])
        salts.add(body["cache_salt"])
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return httpx.Response(200, json=response(model, body["messages"][0]["content"]))

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = VLLMProvider(settings, client, ModelRegistry([model]))
            runtime = AnalysisRuntime(settings, provider)
            budgets = [CallBudget(1, 20000) for _ in range(4)]
            results = await asyncio.gather(
                *[
                    runtime.gateway.complete(
                        model.id,
                        "specialist",
                        "PUBLIC",
                        [{"role": "user", "content": f"SYNTHETIC_SCOPE_{i}"}],
                        budgets[i],
                    )
                    for i in range(4)
                ]
            )
            assert [r[0].text for r in results] == [f"SYNTHETIC_SCOPE_{i}" for i in range(4)]
            assert peak == 2 and len(salts) == 4 and len(ids) == 4
            assert all(b.calls == 1 and b.observed_tokens == 15 for b in budgets)
            runtime.assessments.records["synthetic-embargo"] = SimpleNamespace(ai_released=False)
            metrics = await runtime.resources()
            assert metrics["metrics_status"] == "HUMAN_FIRST_EMBARGO"
            assert metrics["active_requests"] is None and metrics["active_runs"] is None
            runtime.assessments.records.clear()
            await runtime.close()

    asyncio.run(scenario())


def test_bounded_queue_deadline_and_cancellation_release_slots(tmp_path):
    settings, _, _ = setup_vllm(tmp_path)
    config = RuntimeConfig(settings.config_dir)
    gateway = LLMGateway(config.models, {}, config.policy, max_queued=1, queue_timeout=0.01)

    async def scenario():
        async with gateway.admission():

            async def wait():
                async with gateway.admission():
                    raise AssertionError("NO_FREE_SLOT")

            pending = asyncio.create_task(wait())
            await asyncio.sleep(0)
            with pytest.raises(LLMError, match="QUEUE_FULL"):
                async with gateway.admission():
                    pass
            with pytest.raises(LLMError, match="QUEUE_TIMEOUT"):
                await pending
            cancelled = asyncio.create_task(wait())
            await asyncio.sleep(0)
            cancelled.cancel()
            with pytest.raises(asyncio.CancelledError):
                await cancelled
            assert gateway.outstanding == 1
        assert gateway.outstanding == 0
        async with gateway.admission():
            assert gateway.outstanding == 1

    asyncio.run(scenario())


def test_vllm_pilot_api_cannot_bypass_human_first_or_enable_free_text(tmp_path):
    settings, model, _ = setup_vllm(tmp_path)

    def handler(request):
        return httpx.Response(200, json=discovery(model, request.url.path))

    async def provider_client():
        return httpx.AsyncClient(
            base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
        )

    client = asyncio.run(provider_client())
    provider = VLLMProvider(settings, client, ModelRegistry([model]))
    with (
        patch("app.main.create_provider", return_value=provider),
        TestClient(create_app(settings)) as api,
    ):
        status = api.get("/api/v1/models/status").json()
        assert status["engine_comparison"]["active_engine"] == "VLLM"
        assert status["models"][0]["engine_version_observed"] == model.engine_version
        assert api.get("/api/v1/security/status").json()["inference"] == "LOCAL_VLLM_PILOT"
        assert api.get("/api/v1/status").json()["ollama"] == "not_configured"
        assert api.post("/api/v1/chat", json={"prompt": "PRIVATE_FREE_TEXT"}).status_code == 403
        assert api.post("/api/v1/runs", json={}).status_code == 403
    asyncio.run(client.aclose())


def test_optional_compose_security_checks_have_no_gpu_runtime_requirement():
    config = validate_docker.render(["compose.vllm.yaml"])
    assert not validate_docker.check_variant("vllm", config)
    config["services"]["vllm"]["privileged"] = True
    assert validate_docker.check_variant("vllm", config)
