import asyncio
import json

import httpx
import pytest
from app.assessments.ai_review import AISecondReviewer
from app.assessments.schemas import AIObservation
from app.core.configuration import RuntimeConfig
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget, LLMGateway
from app.llm.model_registry import ModelRegistry
from app.llm.providers.vllm import VLLMProvider
from app.schemas.domain import AgentSpec, FindingDraft
from pydantic import BaseModel, ConfigDict

from tests.fixtures.vllm import discovery, response, setup_vllm, sse


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str


@pytest.mark.parametrize("mode", ["deadline", "cancel"])
def test_active_stream_deadline_and_cancel_close_response_and_release_slot(tmp_path, mode):
    settings, model, _ = setup_vllm(tmp_path)
    settings = settings.model_copy(update={"llm_chat_timeout": 0.05})

    async def scenario():
        started, closed = asyncio.Event(), asyncio.Event()

        class BlockedStream(httpx.AsyncByteStream):
            async def __aiter__(self):
                started.set()
                await asyncio.Event().wait()
                yield b"never"

            async def aclose(self):
                closed.set()

        def handler(request):
            if request.url.path != "/v1/chat/completions":
                return httpx.Response(200, json=discovery(model, request.url.path))
            return httpx.Response(200, stream=BlockedStream())

        async with httpx.AsyncClient(
            base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = VLLMProvider(
                settings, client, ModelRegistry([model]), measure_streaming=True
            )
            bound, budget = gateway(settings, provider), CallBudget(1, 20000)
            pending = asyncio.create_task(
                bound.complete(model.id, "specialist", "PUBLIC", [], budget)
            )
            await started.wait()
            if mode == "cancel":
                pending.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await pending
            else:
                with pytest.raises(LLMError) as error:
                    await pending
                assert error.value.status_code == 504
            assert closed.is_set() and bound.outstanding == 0
            assert budget.calls == 1 and budget.unknown_token_calls == 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "sample",
    [
        AgentSpec(
            agent_id="synthetic",
            name="Synthetic",
            description="Synthetic",
            task="Synthetic",
            category="methodology",
            model_id="qwen",
            supervisor_id="methodology",
        ),
        FindingDraft(
            category="methodology", statement="Synthetic", kind="STRENGTH", rationale="Synthetic"
        ),
        AIObservation(
            judgment="MIXED", kind="OPEN_QUESTION", description="Synthetic", rationale="Synthetic"
        ),
    ],
)
def test_actual_findings_and_agent_spec_schemas_use_the_provider_contract(tmp_path, sample):
    settings, model, _ = setup_vllm(tmp_path)

    def handler(request):
        if request.url.path != "/v1/chat/completions":
            return httpx.Response(200, json=discovery(model, request.url.path))
        schema = json.loads(request.content)["response_format"]["json_schema"]["schema"]
        assert schema == type(sample).model_json_schema()
        return httpx.Response(200, json=response(model, sample.model_dump_json()))

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = VLLMProvider(settings, client, ModelRegistry([model]))
            _, parsed = await gateway(settings, provider).complete(
                model.id,
                "specialist",
                "PUBLIC",
                [],
                CallBudget(1, 20000),
                output_type=type(sample),
                max_tokens=512,
            )
            assert parsed == sample

    asyncio.run(scenario())


@pytest.mark.parametrize("max_calls", [1, 2])
def test_invalid_schema_retry_charges_shared_budget_and_stays_on_same_provider(tmp_path, max_calls):
    settings, model, _ = setup_vllm(tmp_path)
    chats = 0

    def handler(request):
        nonlocal chats
        if request.url.path != "/v1/chat/completions":
            return httpx.Response(200, json=discovery(model, request.url.path))
        chats += 1
        return httpx.Response(
            200, json=response(model, "{}" if chats == 1 else '{"value":"synthetic"}')
        )

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = VLLMProvider(settings, client, ModelRegistry([model]))
            bound = gateway(settings, provider)
            reviewer = AISecondReviewer(bound, RuntimeConfig(settings.config_dir))
            budget = CallBudget(max_calls, 20000)
            if max_calls == 1:
                with pytest.raises(LLMError) as error:
                    await reviewer._complete_with_retries(
                        model.id, "specialist", "PUBLIC", [], budget, output_type=Output
                    )
                assert error.value.status_code == 429
            else:
                _, output = await reviewer._complete_with_retries(
                    model.id, "specialist", "PUBLIC", [], budget, output_type=Output
                )
                assert output.value == "synthetic"
            assert budget.calls == chats == max_calls

    asyncio.run(scenario())


def gateway(settings, provider):
    config = RuntimeConfig(settings.config_dir)
    config.bind_local_pilot(settings)
    return LLMGateway(
        config.models, {"vllm": provider}, config.policy, sequential_loading=False, max_parallel=2
    )


@pytest.mark.parametrize("streaming", [False, True])
def test_vllm_contract_schema_usage_streaming_and_direct_call_denial(tmp_path, streaming):
    settings, model, _ = setup_vllm(tmp_path)
    seen = []

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self):
            raw = sse(model)
            for offset in range(0, len(raw), 7):
                await asyncio.sleep(0)
                yield raw[offset : offset + 7]

    def handler(request):
        seen.append(request)
        assert request.headers["authorization"].startswith("Bearer synthetic-")
        if request.url.path != "/v1/chat/completions":
            return httpx.Response(200, json=discovery(model, request.url.path))
        body = json.loads(request.content)
        assert body["model"] == model.name and body["n"] == 1
        assert body["response_format"]["json_schema"]["schema"] == Output.model_json_schema()
        assert body["cache_salt"] and body["temperature"] == 0
        assert body["stream"] == streaming
        return (
            httpx.Response(200, stream=Stream())
            if streaming
            else httpx.Response(200, json=response(model))
        )

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = VLLMProvider(
                settings, client, ModelRegistry([model]), measure_streaming=streaming
            )
            with pytest.raises(LLMError, match="GATEWAY"):
                await provider.complete(model, [], None, 10, unload=False)
            assert not seen
            result, output = await gateway(settings, provider).complete(
                model.id,
                "specialist",
                "PUBLIC",
                [{"role": "user", "content": "SYNTHETIC"}],
                CallBudget(1, 20000),
                output_type=Output,
            )
            assert (
                output.value == "synthetic"
                and result.input_tokens == 10
                and result.output_tokens == 5
            )
            assert (result.first_content_seconds is not None) == streaming
            assert result.generation_duration_seconds is None
            assert (await provider.discover())[0].digest == model.expected_digest
            assert provider.observed_version == model.engine_version

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "kind,status",
    [
        ("timeout", 504),
        ("offline", 503),
        ("oom", 503),
        ("http", 502),
        ("redirect", 502),
        ("wrong_model", 502),
        ("length", 502),
        ("tools", 502),
        ("bad_json", 502),
        ("schema", 502),
        ("bool_usage", 502),
        ("mixed_sse", 502),
        ("unfinished_sse", 502),
        ("after_done", 502),
        ("wrong_version", 403),
        ("wrong_root", 502),
        ("wrong_context", 502),
        ("duplicate_models", 502),
    ],
)
def test_failures_are_sanitized_and_never_fall_back(tmp_path, kind, status, caplog):
    settings, model, _ = setup_vllm(tmp_path)

    def handler(request):
        if request.url.path != "/v1/chat/completions":
            data = discovery(model, request.url.path)
            if kind == "wrong_version" and request.url.path == "/version":
                data["version"] = "unapproved"
            if request.url.path == "/v1/models":
                if kind == "wrong_root":
                    data["data"][0]["root"] = "https://external.invalid/model"
                if kind == "wrong_context":
                    data["data"][0]["max_model_len"] = 1
                if kind == "duplicate_models":
                    data["data"].append(data["data"][0])
            return httpx.Response(200, json=data)
        if kind == "timeout":
            raise httpx.ReadTimeout("PRIVATE_UPSTREAM")
        if kind == "offline":
            raise httpx.ConnectError("PRIVATE_UPSTREAM")
        if kind == "oom":
            return httpx.Response(503, text="PRIVATE_UPSTREAM")
        if kind == "http":
            return httpx.Response(500, text="PRIVATE_UPSTREAM")
        if kind == "redirect":
            return httpx.Response(307, headers={"location": "https://external.invalid"})
        if kind == "bad_json":
            return httpx.Response(200, content=b"PRIVATE_UPSTREAM")
        if kind.endswith("sse") or kind == "after_done":
            raw = sse(model)
            if kind == "mixed_sse":
                raw = raw.replace(b'"chatcmpl-synthetic"', b'"foreign"', 1)
            elif kind == "unfinished_sse":
                raw = raw.split(b"data: [DONE]")[0]
            else:
                raw += b"data: {}\n\n"
            return httpx.Response(200, content=raw)
        data = response(model)
        if kind == "wrong_model":
            data["model"] = "foreign"
        if kind == "length":
            data["choices"][0]["finish_reason"] = "length"
        if kind == "tools":
            data["choices"][0]["message"]["tool_calls"] = [{"id": "shell"}]
        if kind == "schema":
            data["choices"][0]["message"]["content"] = '{"wrong": "PRIVATE_UPSTREAM"}'
        if kind == "bool_usage":
            data["usage"]["prompt_tokens"] = True
        return httpx.Response(200, json=data)

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = VLLMProvider(
                settings,
                client,
                ModelRegistry([model]),
                measure_streaming=kind.endswith("sse") or kind == "after_done",
            )
            with pytest.raises(LLMError) as error:
                await gateway(settings, provider).complete(
                    model.id, "specialist", "PUBLIC", [], CallBudget(1, 20000), output_type=Output
                )
            assert error.value.status_code == status
            assert "PRIVATE_UPSTREAM" not in error.value.detail

    asyncio.run(scenario())
    assert "PRIVATE_UPSTREAM" not in caplog.text


def test_metrics_allowlist_health_and_mutated_artifacts(tmp_path):
    settings, model, _ = setup_vllm(tmp_path)
    requests = []

    def handler(request):
        requests.append(request.url.path)
        if request.url.path == "/health":
            return httpx.Response(200)
        return httpx.Response(
            200,
            text='vllm:num_requests_running{model_name="synthetic"} 2\n'
            "vllm:num_requests_waiting 1\nvllm:kv_cache_usage_perc 0.5\n"
            'secret_metric{document="PRIVATE_METRIC"} 99\n',
        )

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.vllm_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = VLLMProvider(settings, client, ModelRegistry([model]))
            assert await provider.health()
            metrics = await provider.resources()
            assert metrics["active_requests"] == 2 and metrics["waiting_requests"] == 1
            assert "PRIVATE_METRIC" not in json.dumps(metrics)
            (settings.vllm_artifact_dir / "model.safetensors").write_bytes(b"CHANGED")
            with pytest.raises(LLMError, match="ARTIFACT_CHANGED"):
                await provider.discover()
            assert requests == ["/health", "/metrics"]

    asyncio.run(scenario())
