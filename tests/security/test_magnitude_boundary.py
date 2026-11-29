"""An assessed engine must not silently become an authorized inference target."""

import asyncio
from unittest.mock import AsyncMock

import httpx
import pytest
from app.config import Settings
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget, LLMGateway
from app.llm.model_registry import ModelRegistry
from app.security.egress_policy import PinnedInferenceTransport
from app.security.policy_engine import PolicyConfig, PolicyEngine
from pydantic import ValidationError

from tests.fixtures import CONFIG


@pytest.mark.parametrize("level", ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED", None])
def test_magnitude_metadata_and_provider_allowlist_cannot_authorize_dispatch(level):
    model = (
        ModelRegistry.load(CONFIG / "models.yaml")
        .get("qwen")
        .model_copy(
            update={
                "provider": "magnitude",
                "engine_version": "0.3.8",
                "approved_endpoint": "http://127.0.0.1:10100/inference/v1",
            }
        )
    )
    magnitude, ollama, external = AsyncMock(), AsyncMock(), AsyncMock()
    gateway = LLMGateway(
        ModelRegistry([model]),
        {"magnitude": magnitude, "ollama": ollama, "openai": external},
        PolicyEngine(PolicyConfig(allowed_providers=["ollama", "magnitude"])),
    )
    budget = CallBudget(1, 10000)
    with pytest.raises(LLMError):
        asyncio.run(
            gateway.complete(
                model.id,
                "specialist",
                level,
                [{"role": "user", "content": "SYNTHETIC_ENGINE_BOUNDARY"}],
                budget,
            )
        )
    assert budget.calls == 0
    for sink in (magnitude, ollama, external):
        sink.complete.assert_not_called()


@pytest.mark.parametrize(
    "target",
    [
        "http://magnitude:10100/inference/v1/models",
        "http://127.0.0.1:10100/inference/v1/chat/completions",
        "http://ollama:11434/inference/v1/chat/completions",
        "http://ollama:11434/inference/v1/proxies/codex/responses",
        "https://api.openai.com/v1/chat/completions",
    ],
)
def test_unreleased_api_and_proxy_paths_stop_before_any_socket_dispatch(target):
    async def scenario():
        async with PinnedInferenceTransport(Settings(_env_file=None)) as transport:
            transport.transport.handle_async_request = AsyncMock()
            with pytest.raises(LLMError, match="NETWORK_TARGET_DENIED"):
                await transport.handle_async_request(httpx.Request("POST", target))
            transport.transport.handle_async_request.assert_not_called()

    asyncio.run(scenario())


def test_no_environment_mode_can_activate_magnitude():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, inference_mode="magnitude")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ollama_base_url="http://magnitude:10100/inference/v1")
