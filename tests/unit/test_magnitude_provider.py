import asyncio
import json
from copy import deepcopy

import httpx
import pytest
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget
from app.llm.model_registry import ModelRegistry
from app.llm.providers.magnitude import CHAT_PATH, MagnitudeProvider
from pydantic import BaseModel, ConfigDict

from tests.fixtures.magnitude import gateway, inventory, response, setup_magnitude, sse


class Output(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str


@pytest.mark.parametrize("streaming", [False, True])
def test_gateway_completion_uses_local_model_schema_usage_and_cache_controls(tmp_path, streaming):
    settings, model, _ = setup_magnitude(tmp_path)
    calls = []

    def handler(request):
        calls.append(request)
        if request.url.path == "/inference/v1/models":
            return httpx.Response(200, json=inventory(model))
        assert request.url.path == CHAT_PATH
        body = json.loads(request.content)
        assert (
            body["model"] == model.name and body["cache_prompt"] is False and body["store"] is False
        )
        assert body["cache_salt"] and body["response_format"]["json_schema"]["strict"]
        assert "tools" not in body
        if streaming:
            return httpx.Response(
                200, content=sse(model), headers={"content-type": "text/event-stream"}
            )
        return httpx.Response(200, json=response(model))

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.inference_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = MagnitudeProvider(
                settings, client, ModelRegistry([model]), measure_streaming=streaming
            )
            budget = CallBudget(1, 20000)
            bound = gateway(settings, provider)
            result, parsed = await bound.complete(
                model.id, "specialist", "PUBLIC", [], budget, output_type=Output
            )
            assert parsed.value == "synthetic" and result.model == model.name
            assert result.input_tokens == 10 and result.output_tokens == 5
            assert (
                result.prompt_duration_seconds == 0.02
                and result.generation_duration_seconds == 0.03
            )
            assert result.total_duration_seconds >= 0 and result.first_content_seconds >= 0
            assert (
                budget.calls == 1 and budget.observed_tokens == 15 and not bound.is_mocked(model.id)
            )
            assert provider.observed_version is None
            assert all(
                r.headers["authorization"] == "Bearer synthetic-protocol-test-key" for r in calls
            )

    asyncio.run(scenario())


class FragmentedStream(httpx.AsyncByteStream):
    def __init__(self, data):
        self.data, self.closed = data, False

    async def __aiter__(self):
        for start in range(0, len(self.data), 7):
            yield self.data[start : start + 7]

    async def aclose(self):
        self.closed = True


@pytest.mark.parametrize(
    "mutation",
    [
        "fragmented",
        "no_done",
        "mixed_id",
        "wrong_model",
        "tool",
        "truncated",
        "duplicate_usage",
        "bad_type",
        "oversized",
    ],
)
def test_stream_is_bounded_validated_and_closed(tmp_path, monkeypatch, mutation):
    settings, model, _ = setup_magnitude(tmp_path)
    data = sse(model, '{"value":"synthetic \\u00e4"}')
    if mutation == "no_done":
        data = data.replace(b"data: [DONE]\r\n\r\n", b"")
    elif mutation == "mixed_id":
        data = data.replace(b'"chatcmpl-synthetic"', b'"different"', 1)
    elif mutation == "wrong_model":
        data = data.replace(model.name.encode(), b"other-model", 1)
    elif mutation == "tool":
        data = data.replace(b'"role": "assistant"', b'"tool_calls": [{"name":"forbidden"}]')
    elif mutation == "truncated":
        data = data.replace(b'"stop"', b'"length"')
    elif mutation == "duplicate_usage":
        frames = data.split(b"\r\n\r\n")
        data = b"\r\n\r\n".join([*frames[:3], frames[2], *frames[3:]])
    elif mutation == "oversized":
        monkeypatch.setattr("app.llm.providers.magnitude.MAX_RESPONSE_BYTES", 200)
    stream = FragmentedStream(data)

    def handler(request):
        if request.url.path != CHAT_PATH:
            return httpx.Response(200, json=inventory(model))
        return httpx.Response(
            200,
            stream=stream,
            headers={
                "content-type": "application/json"
                if mutation == "bad_type"
                else "text/event-stream"
            },
        )

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.inference_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = MagnitudeProvider(
                settings, client, ModelRegistry([model]), measure_streaming=True
            )
            call = gateway(settings, provider).complete(
                model.id, "specialist", "PUBLIC", [], CallBudget(1, 20000), output_type=Output
            )
            if mutation == "fragmented":
                _, parsed = await call
                assert parsed.value == "synthetic \u00e4"
            else:
                with pytest.raises(LLMError) as exc:
                    await call
                assert exc.value.status_code == 502
            assert stream.closed

    asyncio.run(scenario())


@pytest.mark.parametrize("failure", ["timeout", "connection", "cancel"])
def test_failed_requests_close_stream_and_release_gateway_capacity(tmp_path, failure):
    settings, model, _ = setup_magnitude(tmp_path)
    started, unblock = None, None

    class WaitingStream(httpx.AsyncByteStream):
        closed = False

        async def __aiter__(self):
            started.set()
            if failure == "timeout":
                raise httpx.ReadTimeout("SYNTHETIC_PRIVATE_ERROR")
            if failure == "connection":
                raise httpx.ReadError("SYNTHETIC_PRIVATE_ERROR")
            await unblock.wait()
            yield b""

        async def aclose(self):
            self.closed = True

    stream = WaitingStream()

    def handler(request):
        return (
            httpx.Response(200, stream=stream)
            if request.url.path == CHAT_PATH
            else httpx.Response(200, json=inventory(model))
        )

    async def scenario():
        nonlocal started, unblock
        started, unblock = asyncio.Event(), asyncio.Event()
        async with httpx.AsyncClient(
            base_url=str(settings.inference_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            bound = gateway(settings, MagnitudeProvider(settings, client, ModelRegistry([model])))
            budget = CallBudget(1, 20000)
            task = asyncio.create_task(bound.complete(model.id, "specialist", "PUBLIC", [], budget))
            await started.wait()
            if failure == "cancel":
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                with pytest.raises(LLMError) as exc:
                    await task
                assert exc.value.status_code == (504 if failure == "timeout" else 503)
                assert "SYNTHETIC_PRIVATE_ERROR" not in exc.value.detail
            assert stream.closed and bound.outstanding == 0 and bound.slots._value == 1
            assert budget.calls == 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "mutation",
    [
        "model",
        "choices",
        "truncated",
        "tool",
        "refusal",
        "empty",
        "usage",
        "cache",
        "timing",
        "schema",
    ],
)
def test_invalid_completion_cannot_become_a_successful_finding(tmp_path, mutation):
    settings, model, _ = setup_magnitude(tmp_path)
    value = response(model)
    if mutation == "model":
        value["model"] = "another-model"
    elif mutation == "choices":
        value["choices"].append(deepcopy(value["choices"][0]))
    elif mutation == "truncated":
        value["choices"][0]["finish_reason"] = "length"
    elif mutation == "tool":
        value["choices"][0]["message"]["tool_calls"] = [{"name": "forbidden"}]
    elif mutation == "refusal":
        value["choices"][0]["message"]["refusal"] = "SYNTHETIC_PRIVATE_ERROR"
    elif mutation == "empty":
        value["choices"][0]["message"]["content"] = ""
    elif mutation == "usage":
        value["usage"]["prompt_tokens"] = True
    elif mutation == "cache":
        value["usage"]["prompt_tokens_details"]["cached_tokens"] = 1
    elif mutation == "timing":
        value["timings"]["prompt_ms"] = -1
    else:
        value["choices"][0]["message"]["content"] = '{"unexpected":"SYNTHETIC_PRIVATE_ERROR"}'

    def handler(request):
        return httpx.Response(
            200, json=value if request.url.path == CHAT_PATH else inventory(model)
        )

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.inference_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = MagnitudeProvider(settings, client, ModelRegistry([model]))
            with pytest.raises(LLMError) as exc:
                await gateway(settings, provider).complete(
                    model.id, "specialist", "PUBLIC", [], CallBudget(1, 20000), output_type=Output
                )
            assert (
                exc.value.status_code == 502 and "SYNTHETIC_PRIVATE_ERROR" not in exc.value.detail
            )

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "status,expected",
    [
        (401, 503),
        (403, 503),
        (404, 503),
        (429, 503),
        (500, 502),
        (503, 503),
        (507, 503),
        (307, 502),
    ],
)
def test_http_errors_are_sanitized_and_never_follow_redirects(tmp_path, status, expected):
    settings, model, _ = setup_magnitude(tmp_path)

    def handler(request):
        return httpx.Response(
            status, text="SYNTHETIC_PRIVATE_ERROR", headers={"location": "https://external.invalid"}
        )

    async def scenario():
        async with httpx.AsyncClient(
            base_url=str(settings.inference_base_url), transport=httpx.MockTransport(handler)
        ) as client:
            provider = MagnitudeProvider(settings, client, ModelRegistry([model]))
            with pytest.raises(LLMError) as exc:
                await provider.discover()
            assert (
                exc.value.status_code == expected
                and "SYNTHETIC_PRIVATE_ERROR" not in exc.value.detail
            )
            assert not await provider.health()

    asyncio.run(scenario())
