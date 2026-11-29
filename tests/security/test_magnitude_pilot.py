"""A configured pilot still cannot authorize other data, artifacts or destinations."""

import asyncio
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from app.config import Settings
from app.core.configuration import RuntimeConfig
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget
from app.llm.model_registry import ModelRegistry
from app.llm.providers.magnitude import MagnitudeProvider
from app.security.egress_policy import PinnedInferenceTransport
from pydantic import ValidationError

from tests.fixtures.magnitude import gateway, setup_magnitude


@pytest.mark.parametrize(
    "changes",
    [
        {"inference_mode": "mock"},
        {"deployment_mode": "university"},
        {"pilot_architecture": "E"},
        {"max_concurrent_model_requests": 2},
        {"magnitude_auth_token": "short"},
        {"magnitude_auth_token": "invalid whitespace key"},
        {"magnitude_base_url": "http://magnitude:10100/inference/v1"},
        {"magnitude_base_url": "http://outside.invalid:10100"},
        {"magnitude_base_url": "http://magnitude:10100?proxy=cloud"},
    ],
)
def test_mode_and_endpoint_cannot_weaken_pilot_settings(tmp_path, changes):
    settings, _, _ = setup_magnitude(tmp_path)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{**settings.model_dump(), **changes})


@pytest.mark.parametrize("level", ["INTERNAL", "CONFIDENTIAL", "RESTRICTED", None])
def test_fully_approved_pilot_still_denies_nonpublic_before_dispatch(tmp_path, level):
    settings, _, _ = setup_magnitude(tmp_path)
    sink = AsyncMock()
    bound = gateway(settings, sink)
    budget = CallBudget(1, 20000)
    with pytest.raises(LLMError):
        asyncio.run(bound.complete(settings.pilot_model_id, "specialist", level, [], budget))
    assert budget.calls == 0
    sink.complete.assert_not_called()


@pytest.mark.parametrize(
    "target",
    [
        "http://magnitude:10100/inference/v1/proxies/codex/responses",
        "http://magnitude:10100/inference/v1/responses",
        "http://magnitude:10100/inference/v1/chat/completions?proxy=cloud",
        "http://127.0.0.1:10100/health",
        "http://ollama:11434/api/chat",
        "https://api.openai.com/v1/chat/completions",
    ],
)
def test_selected_provider_rejects_proxy_and_other_endpoints_before_dns(tmp_path, target):
    settings, _, _ = setup_magnitude(tmp_path)

    async def scenario():
        async with PinnedInferenceTransport(settings) as transport:
            transport.transport.handle_async_request = AsyncMock()
            with patch.object(
                asyncio.get_running_loop(), "getaddrinfo", new_callable=AsyncMock
            ) as dns:
                with pytest.raises(LLMError, match="NETWORK_TARGET_DENIED"):
                    await transport.handle_async_request(httpx.Request("POST", target))
                dns.assert_not_called()
            transport.transport.handle_async_request.assert_not_called()

    asyncio.run(scenario())


@pytest.mark.parametrize("ip", ["172.30.50.3", "8.8.8.8"])
def test_dns_is_pinned_and_rebinding_denied(tmp_path, ip):
    settings, _, _ = setup_magnitude(tmp_path)

    async def scenario():
        async with PinnedInferenceTransport(settings) as transport:
            sink = transport.transport.handle_async_request = AsyncMock(
                return_value=httpx.Response(200)
            )
            with patch.object(
                asyncio.get_running_loop(),
                "getaddrinfo",
                new=AsyncMock(return_value=[(0, 0, 0, "", (ip, 10100))]),
            ):
                request = httpx.Request("GET", "http://magnitude:10100/health")
                if ip == "172.30.50.3":
                    await transport.handle_async_request(request)
                    assert sink.call_args.args[0].url.host == ip
                else:
                    with pytest.raises(LLMError, match="INFERENCE_DNS_DENIED"):
                        await transport.handle_async_request(request)
                    sink.assert_not_called()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "mutation", ["checksum", "extra", "missing", "header", "unreviewed", "engine_version"]
)
def test_artifact_and_engine_must_match_independent_review_before_provider_start(
    tmp_path, mutation
):
    settings, model, _ = setup_magnitude(tmp_path)
    root = settings.magnitude_artifact_dir
    if mutation == "checksum":
        (root / "synthetic.gguf").write_bytes(b"GGUFMODIFIED")
    elif mutation == "extra":
        (root / "unreviewed.gguf").write_bytes(b"GGUFEXTRA")
    elif mutation == "missing":
        (root / "synthetic.gguf").unlink()
    elif mutation == "header":
        import hashlib

        data = b"NOT_A_GGUF"
        (root / "synthetic.gguf").write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        artifact = model.magnitude_artifact.model_copy(update={"sha256": digest})
        model = model.model_copy(update={"magnitude_artifact": artifact, "expected_digest": digest})
    elif mutation == "unreviewed":
        model = model.model_copy(
            update={
                "magnitude_artifact": model.magnitude_artifact.model_copy(
                    update={"security_reviewed": False}
                )
            }
        )
    else:
        model = model.model_copy(update={"engine_version": "unreviewed"})
    with httpx.Client():
        client = httpx.AsyncClient(base_url=str(settings.inference_base_url))
        with pytest.raises((ValueError, LLMError)):
            MagnitudeProvider(settings, client, ModelRegistry([model]))
        asyncio.run(client.aclose())


def test_artifact_mutation_and_direct_call_are_rejected_before_network(tmp_path):
    settings, model, _ = setup_magnitude(tmp_path)
    sink = AsyncMock()

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.inference_base_url), transport=httpx.MockTransport(sink)
        ) as client:
            provider = MagnitudeProvider(settings, client, ModelRegistry([model]))
            with pytest.raises(LLMError, match="GATEWAY_REQUIRED"):
                await provider.complete(model, [], None, 20, unload=False)
            (settings.magnitude_artifact_dir / "synthetic.gguf").write_bytes(b"GGUFMODIFIED")
            with pytest.raises(LLMError, match="ARTIFACT_CHANGED"):
                await gateway(settings, provider).complete(
                    model.id, "specialist", "PUBLIC", [], CallBudget(1, 20000)
                )
            sink.assert_not_called()

    asyncio.run(scenario())


@pytest.mark.parametrize("mutation", ["sequential", "parallel", "policy"])
def test_runtime_binding_cannot_enable_unload_parallel_models_or_allowlist_shortcut(
    tmp_path, mutation
):
    settings, _, _ = setup_magnitude(tmp_path)
    config = RuntimeConfig(settings.config_dir)
    if mutation == "sequential":
        config.limits = config.limits.model_copy(update={"sequential_model_loading": True})
    elif mutation == "parallel":
        config.limits = config.limits.model_copy(update={"max_parallel_model_calls": 2})
    else:
        config.policy.config.allowed_providers.remove("magnitude")
    with pytest.raises(ValueError, match="RESIDENT_SINGLE_MODEL_AND_EXPLICIT_POLICY"):
        config.bind_local_pilot(settings)


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "[::1]"])
def test_native_loopback_uses_same_endpoint_and_port_rules(tmp_path, host):
    from app.security.egress_policy import approved_target

    settings, _, _ = setup_magnitude(tmp_path)
    native = Settings(
        _env_file=None, **{**settings.model_dump(), "magnitude_base_url": f"http://{host}:10100"}
    )
    assert approved_target(httpx.URL(f"http://{host}:10100/health"), native) <= {"127.0.0.1", "::1"}
