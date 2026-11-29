"""Optional PUBLIC Magnitude pilot; reviewed GGUF, explicit endpoints, no fallback."""

import asyncio
import json
import math
import time
from uuid import uuid4

import httpx

from app.config import Settings
from app.llm.artifacts import snapshot_unchanged, verify_snapshot
from app.llm.errors import LLMError
from app.llm.model_registry import ModelDefinition, ModelRegistry
from app.llm.providers.base import Completion
from app.models.schemas import LocalModel
from app.security.egress_policy import approved_target, inference_dispatch

MAX_RESPONSE_BYTES = 8_000_000
CHAT_PATH = "/inference/v1/chat/completions"


class MagnitudeProvider:
    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient,
        registry: ModelRegistry,
        *,
        measure_streaming=False,
    ):
        if (
            settings.local_inference_provider != "magnitude"
            or settings.inference_mode != "local_pilot"
        ):
            raise ValueError("MAGNITUDE_LOCAL_PILOT_REQUIRED")
        self.settings, self.client = settings, client
        self.measure_streaming = measure_streaming
        self.model = registry.require_pilot_artifacts(
            [settings.pilot_model_id], str(settings.inference_base_url), "magnitude"
        ).get(settings.pilot_model_id)
        self.root = settings.magnitude_artifact_dir
        self.fingerprints = verify_snapshot(self.root, self.model.magnitude_artifact)
        with (self.root / self.model.magnitude_artifact.filename).open("rb") as stream:
            if stream.read(4) != b"GGUF":
                raise ValueError("MAGNITUDE_GGUF_HEADER_REQUIRED")
        # The inference API has no reviewed engine-version or artifact-attestation endpoint.
        self.observed_version = None

    def _unchanged(self):
        if not snapshot_unchanged(self.root, self.fingerprints):
            raise LLMError(403, "MAGNITUDE_ARTIFACT_CHANGED")

    async def _request(self, path, *, payload=None, streaming=False):
        approved_target(self.client.base_url.join(path), self.settings)
        if str(self.client.base_url).rstrip("/") != str(self.settings.inference_base_url).rstrip(
            "/"
        ):
            raise LLMError(403, "INFERENCE_ENDPOINT_MISMATCH")
        if payload is not None and (
            path != CHAT_PATH
            or inference_dispatch.get() != self.model.name
            or payload.get("model") != self.model.name
        ):
            raise LLMError(403, "INFERENCE_GATEWAY_REQUIRED")
        deadline = (
            self.settings.llm_chat_timeout
            if payload is not None
            else self.settings.llm_status_timeout
        )
        content, pending, event = bytearray(), bytearray(), []
        pieces, terminal, done, stream_id, usage, timings = [], False, False, None, None, None
        started, first = time.monotonic(), None

        def frame(raw):
            nonlocal terminal, done, stream_id, usage, timings, first
            if done:
                raise ValueError("CONTENT_AFTER_DONE")
            if raw == b"[DONE]":
                if not terminal:
                    raise ValueError("STREAM_NOT_FINISHED")
                done = True
                return
            value = json.loads(raw)
            if value["model"] != self.model.name or value["object"] != "chat.completion.chunk":
                raise ValueError("STREAM_IDENTITY_MISMATCH")
            if not isinstance(value["id"], str) or not value["id"]:
                raise ValueError("MISSING_STREAM_ID")
            if stream_id is None:
                stream_id = value["id"]
            if stream_id != value["id"]:
                raise ValueError("MIXED_STREAMS")
            if value.get("usage") is not None:
                if usage is not None:
                    raise ValueError("DUPLICATE_USAGE")
                usage = value["usage"]
            if value.get("timings") is not None:
                if timings is not None:
                    raise ValueError("DUPLICATE_TIMINGS")
                timings = value["timings"]
            choices = value["choices"]
            if not isinstance(choices, list) or len(choices) > 1:
                raise ValueError("MULTIPLE_CHOICES")
            if not choices:
                if not terminal or value.get("usage") is None:
                    raise ValueError("INVALID_USAGE_FRAME")
                return
            choice = choices[0]
            delta = choice["delta"]
            if (
                terminal
                or type(choice["index"]) is not int
                or choice["index"] != 0
                or delta.get("role") not in {None, "assistant"}
            ):
                raise ValueError("INVALID_STREAM_STATE")
            if delta.get("tool_calls") or delta.get("function_call") or delta.get("refusal"):
                raise ValueError("UNREQUESTED_TOOLS_OR_REFUSAL")
            text = delta.get("content")
            if text is not None and not isinstance(text, str):
                raise ValueError("INVALID_CONTENT")
            if text:
                if first is None:
                    first = time.monotonic() - started
                pieces.append(text)
            reason = choice.get("finish_reason")
            if reason is not None:
                if reason != "stop":
                    raise ValueError("INCOMPLETE_COMPLETION")
                terminal = True

        try:
            async with (
                asyncio.timeout(deadline),
                self.client.stream(
                    "POST" if payload is not None else "GET",
                    path,
                    json=payload if payload is not None else None,
                    headers={
                        "Authorization": "Bearer "
                        + self.settings.magnitude_auth_token.get_secret_value(),
                        "X-Request-Id": uuid4().hex,
                    },
                    timeout=httpx.Timeout(deadline, connect=self.settings.llm_connect_timeout),
                    follow_redirects=False,
                ) as response,
            ):
                response.raise_for_status()
                if response.is_redirect:
                    raise ValueError("REDIRECT_DENIED")
                if (
                    streaming
                    and response.headers.get("content-type", "").split(";")[0]
                    != "text/event-stream"
                ):
                    raise ValueError("SSE_REQUIRED")
                async for chunk in response.aiter_bytes():
                    if len(content) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise LLMError(502, "MAGNITUDE_RESPONSE_TOO_LARGE")
                    content.extend(chunk)
                    if streaming:
                        pending.extend(chunk)
                        while b"\n" in pending:
                            line, _, rest = pending.partition(b"\n")
                            pending = bytearray(rest)
                            line = line.rstrip(b"\r")
                            if not line:
                                if event:
                                    frame(b"\n".join(event))
                                    event.clear()
                            elif line.startswith(b"data:"):
                                event.append(line[5:].lstrip(b" "))
                            elif not line.startswith(b":"):
                                raise ValueError("UNSUPPORTED_SSE_FIELD")
            if path == "/health":
                return None
            if streaming:
                if pending.strip() or event or not done or not "".join(pieces).strip():
                    raise ValueError("INCOMPLETE_STREAM")
                return {
                    "model": self.model.name,
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": "".join(pieces)},
                        }
                    ],
                    "usage": usage,
                    "timings": timings,
                    "first_content_seconds": first,
                }
            value = json.loads(content)
            if not isinstance(value, dict):
                raise ValueError("OBJECT_REQUIRED")
            return value
        except (TimeoutError, httpx.TimeoutException):
            raise LLMError(504, "MAGNITUDE_TIMEOUT") from None
        except httpx.HTTPStatusError as exc:
            code = 503 if exc.response.status_code in {401, 403, 404, 429, 503, 507} else 502
            raise LLMError(code, "MAGNITUDE_REQUEST_FAILED") from None
        except httpx.RequestError:
            raise LLMError(503, "MAGNITUDE_UNAVAILABLE") from None
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            raise LLMError(502, "MAGNITUDE_INVALID_RESPONSE") from None

    async def discover(self):
        self._unchanged()
        value = await self._request("/inference/v1/models")
        try:
            entries = value["data"]
            if not isinstance(entries, list) or len(entries) > 1000:
                raise ValueError("BOUNDED_MODEL_LIST_REQUIRED")
            matches = [entry for entry in entries if entry["id"] == self.model.name]
            if not matches:
                raise LLMError(503, "MAGNITUDE_APPROVED_MODEL_NOT_AVAILABLE")
            if len(matches) != 1:
                raise ValueError("AMBIGUOUS_MODEL_ID")
            return [
                LocalModel(
                    name=self.model.name,
                    digest=self.model.expected_digest,
                    size=sum(v[0] for v in self.fingerprints.values()),
                )
            ]
        except (ValueError, KeyError, TypeError):
            raise LLMError(502, "MAGNITUDE_INVALID_MODEL_LIST") from None

    async def health(self):
        try:
            await self._request("/health")
            return True
        except LLMError:
            return False

    async def capabilities(self, name):
        if name != self.model.name:
            raise LLMError(422, "MODEL_NOT_REGISTERED")
        return {
            "chat": True,
            "structured_output": True,
            "streaming": True,
            "unload": False,
            "source": "REVIEWED_CONFIGURATION_NOT_QUALITY_MEASUREMENT",
            "artifact_attestation": "LOCAL_GGUF_ONLY_NOT_REMOTE_ATTESTATION",
        }

    async def resources(self):
        return {
            "loaded_models": [],
            "scope": "MAGNITUDE_RESOURCE_API_NOT_IMPLEMENTED",
            "active_requests": None,
            "waiting_requests": None,
            "model_vram_bytes": None,
        }

    async def complete(
        self, model: ModelDefinition, messages, output_schema, max_tokens, *, unload
    ):
        if inference_dispatch.get() != model.name:
            raise LLMError(403, "INFERENCE_GATEWAY_REQUIRED")
        if model.context_length > self.model.context_length or model != self.model.model_copy(
            update={"context_length": model.context_length}
        ):
            raise LLMError(403, "MAGNITUDE_MODEL_NOT_BOUND")
        if unload:
            raise LLMError(422, "MAGNITUDE_REQUIRES_RESIDENT_MODEL")
        await self.discover()
        payload = {
            "model": model.name,
            "messages": messages,
            "max_tokens": max_tokens,
            "n": 1,
            "temperature": 0,
            "stream": self.measure_streaming,
            "cache_prompt": False,
            "cache_salt": uuid4().hex,
            "store": False,
        }
        if self.measure_streaming:
            payload["stream_options"] = {"include_usage": True}
        if output_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "thesishounds_output",
                    "schema": output_schema,
                    "strict": True,
                },
            }
        self._unchanged()
        started = time.monotonic()
        data = await self._request(CHAT_PATH, payload=payload, streaming=self.measure_streaming)
        self._unchanged()
        try:
            if data["model"] != model.name or len(data["choices"]) != 1:
                raise ValueError("WRONG_MODEL_OR_CHOICES")
            choice = data["choices"][0]
            message = choice["message"]
            if (
                choice["finish_reason"] != "stop"
                or message.get("role") != "assistant"
                or message.get("tool_calls")
                or message.get("function_call")
                or message.get("refusal")
                or not isinstance(message["content"], str)
                or not message["content"].strip()
            ):
                raise ValueError("INVALID_COMPLETION")
            tokens = {}
            usage = data.get("usage")
            if usage is not None:
                for source, target in (
                    ("prompt_tokens", "input_tokens"),
                    ("completion_tokens", "output_tokens"),
                ):
                    if type(usage[source]) is not int or usage[source] < 0:
                        raise ValueError("INVALID_USAGE")
                    tokens[target] = usage[source]
                if "total_tokens" in usage and (
                    type(usage["total_tokens"]) is not int
                    or usage["total_tokens"] != sum(tokens.values())
                ):
                    raise ValueError("INVALID_USAGE")
                cached = usage.get("prompt_tokens_details", {}).get("cached_tokens", 0)
                if type(cached) is not int or cached != 0:
                    raise ValueError("UNEXPECTED_PREFIX_CACHE_USAGE")
            timing_values = {}
            for source, target in (
                ("prompt_ms", "prompt_duration_seconds"),
                ("predicted_ms", "generation_duration_seconds"),
                ("time_to_first_token_ms", "first_content_seconds"),
            ):
                value = (data.get("timings") or {}).get(source)
                if value is not None:
                    if type(value) not in {int, float} or not math.isfinite(value) or value < 0:
                        raise ValueError("INVALID_TIMINGS")
                    timing_values[target] = value / 1000
            if data.get("first_content_seconds") is not None:
                timing_values["first_content_seconds"] = data["first_content_seconds"]
            return Completion(
                text=message["content"],
                model=model.name,
                **tokens,
                **timing_values,
                total_duration_seconds=time.monotonic() - started,
            )
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            raise LLMError(502, "MAGNITUDE_INVALID_COMPLETION") from None
