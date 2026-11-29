import asyncio
import json
from unittest.mock import patch

import httpx
import pytest
from app.core.runtime import AnalysisRuntime
from app.llm.gateway import CallBudget
from app.llm.model_registry import ModelRegistry
from app.llm.providers.magnitude import CHAT_PATH, MagnitudeProvider
from app.main import create_app
from fastapi.testclient import TestClient

from infrastructure.scripts import validate_docker
from tests.fixtures.magnitude import inventory, response, setup_magnitude


def test_requests_are_serialized_and_keep_prompts_budgets_and_cache_salts_separate(tmp_path):
    settings, model, _ = setup_magnitude(tmp_path)
    active = peak = 0
    salts, ids = set(), set()

    async def handler(request):
        nonlocal active, peak
        if request.url.path != CHAT_PATH:
            return httpx.Response(200, json=inventory(model))
        body = json.loads(request.content)
        salts.add(body["cache_salt"])
        ids.add(request.headers["x-request-id"])
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return httpx.Response(200, json=response(model, body["messages"][0]["content"]))

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.inference_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = MagnitudeProvider(settings, client, ModelRegistry([model]))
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
            assert peak == 1 and len(salts) == len(ids) == 4
            assert all(b.calls == 1 and b.observed_tokens == 15 for b in budgets)
            await runtime.close()

    asyncio.run(scenario())


def test_factory_and_api_report_selected_engine_without_fabricating_runtime_evidence(tmp_path):
    settings, model, _ = setup_magnitude(tmp_path)

    def handler(request):
        if request.url.path == "/health":
            return httpx.Response(200)
        assert request.url.path == "/inference/v1/models"
        return httpx.Response(200, json=inventory(model))

    with (
        patch("app.main.PinnedInferenceTransport", return_value=httpx.MockTransport(handler)),
        TestClient(create_app(settings)) as api,
    ):
        status = api.get("/api/v1/models/status").json()
        comparison = status["engine_comparison"]
        assert comparison["active_engine"] == "MAGNITUDE"
        assert comparison["magnitude"]["local_status"] == "SELECTED"
        assert comparison["magnitude"]["performance"] is None
        assert status["models"][0]["engine_version_observed"] is None
        assert api.get("/api/v1/security/status").json()["inference"] == "LOCAL_MAGNITUDE_PILOT"
        assert api.get("/api/v1/status").json()["ollama"] == "not_configured"
        assert api.post("/api/v1/chat", json={"prompt": "PRIVATE_FREE_TEXT"}).status_code == 403
        assert api.post("/api/v1/runs", json={}).status_code == 403


@pytest.mark.parametrize(
    "mutation",
    [
        None,
        "image",
        "privileged",
        "ports",
        "mount",
        "network",
        "logging",
        "key",
        "parallel",
        "scratch",
    ],
)
def test_optional_compose_requires_pinned_isolated_ephemeral_runtime(mutation):
    config = validate_docker.render(["compose.magnitude.yaml"])
    server = config["services"]["magnitude"]
    if mutation == "image":
        server["image"] = "magnitudedev/magnitude:latest"
    elif mutation == "privileged":
        server["privileged"] = True
    elif mutation == "ports":
        server["ports"] = [{"host_ip": "0.0.0.0", "target": 10100}]
    elif mutation == "mount":
        server["volumes"][0]["read_only"] = False
    elif mutation == "network":
        config["networks"]["magnitude_inference"]["internal"] = False
    elif mutation == "logging":
        server["logging"]["driver"] = "json-file"
    elif mutation == "key":
        server["environment"]["MAGNITUDE_NETWORK_KEY"] = "different"
    elif mutation == "parallel":
        config["services"]["backend"]["environment"]["MAX_CONCURRENT_MODEL_REQUESTS"] = "2"
    elif mutation == "scratch":
        server["tmpfs"] = []
    errors = validate_docker.check_variant("magnitude", config)
    assert bool(errors) == bool(mutation), errors


def test_benchmark_reports_local_gguf_and_real_adapter_without_invented_metrics(tmp_path):
    from app.evaluation.model_benchmark import CASES, benchmark

    from tests.fixtures.magnitude import gateway

    settings, model, _ = setup_magnitude(tmp_path)

    def handler(request):
        if request.url.path != CHAT_PATH:
            return httpx.Response(200, json=inventory(model))
        value = response(
            model,
            json.dumps(
                {
                    "judgment": "MIXED",
                    "kind": "OPEN_QUESTION",
                    "description": "SYNTHETIC",
                    "rationale": "SYNTHETIC",
                    "page": 1,
                    "quote": "SYNTHETIC",
                }
            ),
        )
        value.pop("usage")
        value.pop("timings")
        return httpx.Response(200, json=value)

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.inference_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = MagnitudeProvider(settings, client, ModelRegistry([model]))
            report = await benchmark(gateway(settings, provider), [model.id], 1)
            assert not report["mocked"] and report["model_calls"] == len(CASES)
            assert report["peak_gateway_dispatches_observed"] == 1
            for row in report["results"]:
                assert row["inference_engine"] == "MAGNITUDE" and row["schema_valid"]
                assert row["digest_scope"] == "LOCAL_GGUF_ONLY_NOT_REMOTE_ATTESTATION"
                assert row["artifact_sha256"] == model.magnitude_artifact.sha256
                assert row["engine_version_observed"] is None
                assert not row["token_usage_complete"]
                assert row["post_call_vram_bytes"] is None
            metrics = await provider.resources()
            assert metrics["model_vram_bytes"] is None
            assert (await provider.capabilities(model.name))["unload"] is False

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "engine,version,expected",
    [
        ("OLLAMA", "0.3.8", "MANUAL_DEFAULT"),
        ("MAGNITUDE", "unreviewed", "MANUAL_DEFAULT"),
        ("MAGNITUDE", "0.3.8", "MEASURED"),
    ],
)
def test_routing_evidence_cannot_transfer_between_engines_or_versions(
    tmp_path, engine, version, expected
):
    from app.core.configuration import RuntimeConfig
    from app.llm.model_router import ModelRouter

    settings, model, _ = setup_magnitude(tmp_path)
    config = RuntimeConfig(settings.config_dir)
    config.bind_local_pilot(settings)
    record = {
        "model_id": model.id,
        "model_digest": model.expected_digest,
        "benchmark_version": "synthetic",
        "dataset_sha256": "a" * 64,
        "prompt_sha256": "b" * 64,
        "hardware_id": "synthetic",
        "evidence_id": "synthetic",
        "reviewed_by": "synthetic",
        "measured_at": "synthetic",
        "mocked": False,
        "inference_engine": engine,
        "engine_version": version,
        "scores": {"argumentation": 0.8},
    }
    router = ModelRouter(config.models, config.policy, [record])
    assert (
        router.select(
            "argumentation", "specialist", "PUBLIC", {model.name: model.expected_digest}, model.id
        ).source
        == expected
    )
