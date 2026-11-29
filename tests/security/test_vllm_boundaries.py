import asyncio
import socket
from unittest.mock import AsyncMock

import httpx
import pytest
from app.config import Settings
from app.core.configuration import RuntimeConfig
from app.llm.artifacts import verify_snapshot
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget, LLMGateway
from app.llm.model_registry import ModelDefinition
from app.security.egress_policy import PinnedInferenceTransport, approved_target
from pydantic import ValidationError

from tests.fixtures.vllm import setup_vllm


@pytest.mark.parametrize("address", ["172.30.40.3", "203.0.113.9"])
def test_vllm_dns_is_checked_and_connects_to_the_exact_approved_ip(tmp_path, monkeypatch, address):
    settings, _, _ = setup_vllm(tmp_path)

    async def scenario():
        seen = []

        def handler(request):
            seen.append(request.url.host)
            return httpx.Response(200)

        async with PinnedInferenceTransport(settings) as transport:
            await transport.transport.aclose()
            transport.transport = httpx.MockTransport(handler)
            monkeypatch.setattr(
                asyncio.get_running_loop(),
                "getaddrinfo",
                AsyncMock(
                    return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 8000))]
                ),
            )
            request = httpx.Request("GET", "http://vllm:8000/health")
            if address == "172.30.40.3":
                await transport.handle_async_request(request)
                assert seen == [address]
            else:
                with pytest.raises(LLMError, match="DNS_DENIED"):
                    await transport.handle_async_request(request)
                assert not seen

    asyncio.run(scenario())


@pytest.mark.parametrize("level", ["INTERNAL", "CONFIDENTIAL", "RESTRICTED", None])
def test_vllm_never_receives_nonpublic_documents_or_falls_back(tmp_path, level):
    settings, model, _ = setup_vllm(tmp_path)
    config = RuntimeConfig(settings.config_dir)
    config.bind_local_pilot(settings)
    local, external = AsyncMock(), AsyncMock()
    gateway = LLMGateway(
        config.models, {"vllm": local, "openai": external}, config.policy, sequential_loading=False
    )
    with pytest.raises(LLMError):
        asyncio.run(gateway.complete(model.id, "specialist", level, [], CallBudget(1, 20000)))
    local.complete.assert_not_called()
    external.complete.assert_not_called()


@pytest.mark.parametrize(
    "url",
    [
        "https://api.openai.com/v1/chat/completions",
        "http://external.invalid:8000/v1/models",
        "http://vllm:8000/api/chat",
        "http://vllm:8000/reset_prefix_cache",
        "http://vllm:8000/invocations",
        "http://vllm:8000/v1/completions",
        "http://vllm:8000/v1/models?secret=canary",
        "http://127.0.0.1:8001/v1/models",
    ],
)
def test_vllm_endpoint_scope_stops_before_socket_dispatch(tmp_path, url):
    settings, _, _ = setup_vllm(tmp_path)

    async def scenario():
        async with PinnedInferenceTransport(settings) as transport:
            transport.transport.handle_async_request = AsyncMock()
            with pytest.raises(LLMError):
                await transport.handle_async_request(httpx.Request("GET", url))
            transport.transport.handle_async_request.assert_not_called()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "url",
    [
        "http://vllm.evil.invalid:8000",
        "http://user:key@vllm:8000",
        "https://vllm:8000",
        "http://vllm:8000/v1",
        "http://127.0.0.1:8000",
        "https://api.openai.com/v1",
    ],
)
def test_vllm_configuration_rejects_unapproved_endpoints(tmp_path, url):
    settings, _, _ = setup_vllm(tmp_path)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{**settings.model_dump(), "vllm_base_url": url})


def test_allowlist_metadata_and_unreviewed_manifest_do_not_grant_policy_approval(tmp_path):
    settings, model, _ = setup_vllm(tmp_path)
    config = RuntimeConfig(settings.config_dir)
    with pytest.raises(LLMError):
        config.policy.check(model, "PUBLIC", "specialist")
    invalid = model.model_dump()
    invalid["serving_artifact"]["security_reviewed"] = False
    with pytest.raises(ValidationError):
        ModelDefinition.model_validate(invalid)
    with pytest.raises(LLMError):
        approved_target(httpx.URL("http://vllm:8000/v1/models"))


@pytest.mark.parametrize("mutation", ["extra", "missing", "changed"])
def test_snapshot_requires_all_file_checksums_and_rejects_extra_code(tmp_path, mutation):
    settings, model, _ = setup_vllm(tmp_path)
    root = settings.vllm_artifact_dir
    if mutation == "extra":
        (root / "modeling.py").write_text("raise RuntimeError('NEVER_EXECUTE')", "utf-8")
    elif mutation == "missing":
        (root / "tokenizer.json").unlink()
    else:
        (root / "model.safetensors").write_bytes(b"CHANGED")
    with pytest.raises(ValueError):
        verify_snapshot(root, model.serving_artifact)
