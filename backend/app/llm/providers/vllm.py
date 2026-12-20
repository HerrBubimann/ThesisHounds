"""Pinned vLLM 0.34.0 adapter. No SDK defaults, downloads, tools or fallback chain.

With VLLM_HPC_SERVING the same adapter talks to an on-demand cluster job through the
loopback SSH tunnel; the session only starts/stops the job and supplies the snapshot
attestation that replaces the local artifact hash.
"""

import asyncio
import json
import math
import re
import time
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx

from app.config import Settings
from app.llm.artifacts import snapshot_unchanged, verify_snapshot
from app.llm.errors import LLMError
from app.llm.model_registry import VLLM_VERSION, ModelDefinition, ModelRegistry
from app.llm.providers.base import Completion
from app.models.schemas import LocalModel
from app.security.egress_policy import approved_target, inference_dispatch

MAX_RESPONSE_BYTES = 8_000_000


class VLLMProvider:
    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient,
        registry: ModelRegistry,
        *,
        measure_streaming=False,
        serving=None,
    ):
        self.settings, self.client = settings, client
        self.measure_streaming = measure_streaming
        self.models = registry.require_pilot_artifacts(
            [settings.pilot_model_id], str(settings.inference_base_url), "vllm"
        )
        self.model = self.models.get(settings.pilot_model_id)
        if settings.local_inference_provider != "vllm" or settings.inference_mode != "local_pilot":
            raise ValueError("VLLM_LOCAL_PILOT_REQUIRED")
        if settings.vllm_hpc_serving != (serving is not None):
            raise ValueError("HPC_SERVING_SESSION_MISMATCH")
        self.serving = serving
        self.root = settings.vllm_artifact_dir
        self.fingerprints = (
            None if serving else verify_snapshot(self.root, self.model.serving_artifact)
        )
        self.observed_version = None

    def _unchanged(self):
        if self.serving is not None:
            # Hashes computed by the serve job on the node must match the reviewed manifest.
            if self.serving.attested_files != dict(self.model.serving_artifact.files):
                raise LLMError(403, "VLLM_ARTIFACT_NOT_ATTESTED")
            return
        if not snapshot_unchanged(self.root, self.fingerprints):
            raise LLMError(403, "VLLM_ARTIFACT_CHANGED")

    def _require_ready(self):
        if self.serving is not None and not self.serving.ready:
            raise self.serving.unavailable()

    @asynccontextmanager
    async def hold(self):
        """Keep an on-demand cluster job up for a whole run (no-op locally)."""
        if self.serving is None:
            yield
            return
        async with self.serving.use():
            yield

    async def _request(self, path, *, payload=None, streaming=False):
        approved_target(self.client.base_url.join(path), self.settings)
        if str(self.client.base_url).rstrip("/") != str(self.settings.inference_base_url).rstrip(
            "/"
        ):
            raise LLMError(403, "INFERENCE_ENDPOINT_MISMATCH")
        if payload is not None and (
            path != "/v1/chat/completions"
            or inference_dispatch.get() != self.model.name
            or payload.get("model") != self.model.name
        ):
            raise LLMError(403, "INFERENCE_GATEWAY_REQUIRED")
        deadline = (
            self.settings.llm_chat_timeout
            if payload is not None
            else self.settings.llm_status_timeout
        )
        started, first = time.monotonic(), None
        content, pending, event = bytearray(), bytearray(), []
        pieces, terminal, done, stream_id, usage = [], False, False, None, None

        def frame(raw):
            nonlocal terminal, done, stream_id, first, usage
            if done:
                raise ValueError("AFTER_DONE")
            if raw == b"[DONE]":
                if not terminal:
                    raise ValueError("INCOMPLETE_STREAM")
                done = True
                return
            value = json.loads(raw)
            if value["model"] != self.model.name or value["object"] != "chat.completion.chunk":
                raise ValueError("WRONG_STREAM_IDENTITY")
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
            choices = value["choices"]
            if not isinstance(choices, list) or len(choices) > 1:
                raise ValueError("MULTIPLE_CHOICES")
            if not choices:
                if not terminal or value.get("usage") is None:
                    raise ValueError("INVALID_USAGE_FRAME")
                return
            if terminal:
                raise ValueError("CONTENT_AFTER_FINISH")
            choice = choices[0]
            delta = choice["delta"]
            if (
                choice["index"] != 0
                or delta.get("tool_calls")
                or delta.get("function_call")
                or delta.get("refusal")
            ):
                raise ValueError("UNSOLICITED_TOOLS_OR_REFUSAL")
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
                    raise ValueError("INCOMPLETE_OR_TOOL_OUTPUT")
                terminal = True

        try:
            authorization = "Bearer " + self.settings.vllm_auth_token.get_secret_value()
            async with (
                asyncio.timeout(deadline),
                self.client.stream(
                    "POST" if payload is not None else "GET",
                    path,
                    json=payload if payload is not None else None,
                    headers={
                        "Authorization": authorization,
                        "X-Request-Id": uuid4().hex,
                    },
                    follow_redirects=False,
                    timeout=httpx.Timeout(deadline, connect=self.settings.llm_connect_timeout),
                ) as response,
            ):
                if response.status_code in {429, 503, 507}:
                    raise LLMError(503, "VLLM_RESOURCE_OR_SERVER_UNAVAILABLE")
                response.raise_for_status()
                if response.is_redirect:
                    raise ValueError("REDIRECT_DENIED")
                async for chunk in response.aiter_bytes():
                    if len(content) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise LLMError(502, "LOCAL_PROVIDER_RESPONSE_TOO_LARGE")
                    content.extend(chunk)
                    if streaming:
                        pending.extend(chunk)
                        while b"\n" in pending:
                            line, _, pending = pending.partition(b"\n")
                            pending = bytearray(pending)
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
                    "first_content_seconds": first,
                }
            if path == "/metrics":
                return content.decode("utf-8")
            value = json.loads(content)
            if not isinstance(value, dict):
                raise ValueError("OBJECT_REQUIRED")
            return value
        except (httpx.TimeoutException, TimeoutError):
            raise LLMError(504, "VLLM_TIMEOUT") from None
        except httpx.HTTPStatusError as exc:
            code = 503 if exc.response.status_code == 404 else 502
            raise LLMError(code, "VLLM_REQUEST_FAILED") from None
        except httpx.RequestError:
            if self.serving is not None:
                self.serving.connection_lost()
            raise LLMError(503, "VLLM_UNAVAILABLE") from None
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            raise LLMError(502, "VLLM_INVALID_RESPONSE") from None

    async def discover(self):
        # Status polling never starts a cluster job; only model calls do.
        self._require_ready()
        self._unchanged()
        version = await self._request("/version")
        if version.get("version") != VLLM_VERSION:
            raise LLMError(403, "VLLM_VERSION_MISMATCH")
        self.observed_version = VLLM_VERSION
        value = await self._request("/v1/models")
        try:
            entries = value["data"]
            if not isinstance(entries, list) or len(entries) != 1:
                raise ValueError("SINGLE_APPROVED_MODEL_REQUIRED")
            entry = entries[0]
            if (
                entry["id"] != self.model.name
                or entry.get("root")
                != (self.serving.model_root if self.serving is not None else "/models")
                or type(entry.get("max_model_len")) is not int
                or entry["max_model_len"] < self.model.context_length
            ):
                raise ValueError("MODEL_IDENTITY_OR_CONTEXT_MISMATCH")
            return [
                LocalModel(
                    name=self.model.name,
                    # Remote snapshots are attested by digest only; size stays unknown (0).
                    size=sum(v[0] for v in (self.fingerprints or {}).values()),
                    digest=self.model.expected_digest,
                )
            ]
        except (ValueError, KeyError, TypeError):
            raise LLMError(502, "VLLM_MODEL_IDENTITY_MISMATCH") from None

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
            "source": "REVIEWED_CONFIGURATION_NOT_QUALITY_MEASUREMENT",
            "unload": False,
            "text_completions_adapter": False,
        }

    async def resources(self):
        self._require_ready()
        raw = await self._request("/metrics")
        result = {
            "loaded_models": [],
            "scope": "VLLM_SERVER_AGGREGATE_NOT_PER_ASSESSMENT",
            "active_requests": None,
            "waiting_requests": None,
            "kv_cache_usage_fraction": None,
        }
        names = {
            "vllm:num_requests_running": "active_requests",
            "vllm:num_requests_waiting": "waiting_requests",
            "vllm:kv_cache_usage_perc": "kv_cache_usage_fraction",
        }
        for line in raw.splitlines():
            match = re.fullmatch(r"(vllm:[a-z_]+)(?:\{[^\n]*\})?\s+([0-9.eE+\-]+)", line)
            if match and match[1] in names:
                value = float(match[2])
                key = names[match[1]]
                if not math.isfinite(value) or value < 0 or result[key] is not None:
                    raise LLMError(502, "VLLM_INVALID_METRICS")
                if key == "kv_cache_usage_fraction" and value > 1:
                    raise LLMError(502, "VLLM_INVALID_METRICS")
                result[key] = value
        return result

    async def complete(
        self, model: ModelDefinition, messages, output_schema, max_tokens, *, unload
    ):
        if self.serving is None:
            return await self._complete(model, messages, output_schema, max_tokens, unload=unload)
        async with self.serving.use():
            return await self._complete(model, messages, output_schema, max_tokens, unload=unload)

    async def _complete(
        self, model: ModelDefinition, messages, output_schema, max_tokens, *, unload
    ):
        if inference_dispatch.get() != model.name:
            raise LLMError(403, "INFERENCE_GATEWAY_REQUIRED")
        if (
            model.context_length > self.model.context_length
            or model != self.model.model_copy(update={"context_length": model.context_length})
            or model.provider != "vllm"
        ):
            raise LLMError(403, "VLLM_MODEL_NOT_BOUND")
        if unload:
            raise LLMError(422, "VLLM_REQUIRES_RESIDENT_MODEL")
        await self.discover()
        payload = {
            "model": model.name,
            "messages": messages,
            "max_tokens": max_tokens,
            "stream": self.measure_streaming,
            "n": 1,
            "temperature": 0,
            "cache_salt": uuid4().hex,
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
        data = await self._request(
            "/v1/chat/completions", payload=payload, streaming=self.measure_streaming
        )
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
            usage = data.get("usage")
            tokens = {}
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
            return Completion(
                text=message["content"],
                model=model.name,
                **tokens,
                first_content_seconds=data.get("first_content_seconds"),
            )
        except (ValueError, KeyError, TypeError, AttributeError):
            raise LLMError(502, "VLLM_INVALID_COMPLETION") from None
