"""Synthetic protocol fixtures. These bytes are not executable model weights."""

import hashlib
import json

import yaml
from app.config import Settings
from app.llm.model_registry import VLLM_VERSION, ModelDefinition, ModelRegistry, ServingArtifact

from tests.fixtures.pilot import pilot_setup


def setup_vllm(tmp_path):
    directory, catalog, document_id = pilot_setup(tmp_path)
    root = tmp_path / "synthetic-weights"
    root.mkdir()
    contents = {
        "config.json": b'{"model_type":"SYNTHETIC_NOT_LOADABLE"}',
        "tokenizer.json": b'{"SYNTHETIC_NOT_A_TOKENIZER":true}',
        "model.safetensors": b"SYNTHETIC_NOT_REAL_WEIGHTS",
    }
    for name, value in contents.items():
        (root / name).write_bytes(value)
    artifact = ServingArtifact(
        repository="synthetic/protocol-fixture",
        revision="a" * 40,
        tokenizer_revision="a" * 40,
        chat_template_version="SYNTHETIC_TEMPLATE_V1",
        license="SYNTHETIC_FIXTURE_NOT_REAL_MODEL_LICENSE",
        files={name: hashlib.sha256(value).hexdigest() for name, value in contents.items()},
        reviewed_by="SYNTHETIC_TEST_NOT_REAL_APPROVAL",
        reviewed_at="2026-11-29",
        license_reviewed=True,
        provenance_reviewed=True,
        security_reviewed=True,
    )
    original = ModelRegistry.load(directory / "models.yaml").get("qwen")
    model = ModelDefinition.model_validate(
        {
            **original.model_dump(),
            "provider": "vllm",
            "name": "synthetic-vllm",
            "model_family": "SYNTHETIC",
            "hardware_requirements": {"vram_gib": 2, "ram_gib": 4},
            "version": artifact.revision,
            "engine_version": VLLM_VERSION,
            "serving_artifact": artifact.model_dump(),
            "streaming_support": True,
            "expected_digest": artifact.digest,
            "approved_endpoint": "http://vllm:8000",
        }
    )
    (directory / "models.yaml").write_text(
        yaml.safe_dump({"models": [model.model_dump()]}), "utf-8"
    )
    agents = yaml.safe_load((directory / "agents.yaml").read_text("utf-8"))
    for name in ("orchestrator_model", "synthesis_model", "single_model"):
        agents[name] = model.id
    for supervisor in agents["supervisors"]:
        supervisor["model_id"] = model.id
    (directory / "agents.yaml").write_text(yaml.safe_dump(agents), "utf-8")
    limits = yaml.safe_load((directory / "execution.yaml").read_text("utf-8"))
    limits.update(sequential_model_loading=False, max_parallel_model_calls=2)
    (directory / "execution.yaml").write_text(yaml.safe_dump(limits), "utf-8")
    policy = yaml.safe_load((directory / "policies.yaml").read_text("utf-8"))
    policy["allowed_providers"].append("vllm")
    (directory / "policies.yaml").write_text(yaml.safe_dump(policy), "utf-8")
    settings = Settings(
        _env_file=None,
        config_dir=directory,
        document_store_dir=tmp_path / "runtime",
        inference_mode="local_pilot",
        local_inference_provider="vllm",
        vllm_base_url="http://vllm:8000",
        vllm_auth_token="synthetic-protocol-test-key",
        vllm_artifact_dir=root,
        pilot_model_id="qwen",
        pilot_profile_id="pa1-example",
        pilot_document_dir=catalog,
        max_concurrent_model_requests=2,
    )
    return settings, model, document_id


def response(model, content='{"value": "synthetic"}'):
    return {
        "id": "chatcmpl-synthetic",
        "object": "chat.completion",
        "model": model.name,
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": content},
            }
        ],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }


def discovery(model, path):
    if path == "/version":
        return {"version": VLLM_VERSION}
    if path == "/v1/models":
        return {
            "object": "list",
            "data": [{"id": model.name, "root": "/models", "max_model_len": model.context_length}],
        }
    raise AssertionError(path)


def sse(model, content='{"value":"synthetic"}'):
    base = {"id": "chatcmpl-synthetic", "object": "chat.completion.chunk", "model": model.name}
    values = [
        {**base, "choices": [{"index": 0, "delta": {"content": content}, "finish_reason": None}]},
        {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        {
            **base,
            "choices": [],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        },
    ]
    return (
        b"".join(b"data: " + json.dumps(v).encode() + b"\r\n\r\n" for v in values)
        + b"data: [DONE]\r\n\r\n"
    )


HPC_MODEL_ROOT = "/home/synthetic/thesishounds/models/synthetic-vllm"


def setup_hpc_vllm(tmp_path):
    """Same synthetic manifest, served through the loopback HPC tunnel (no local weights)."""
    settings, model, document_id = setup_vllm(tmp_path)
    model = model.model_copy(update={"approved_endpoint": "http://127.0.0.1:8001"})
    (settings.config_dir / "models.yaml").write_text(
        yaml.safe_dump({"models": [model.model_dump()]}), "utf-8"
    )
    settings = Settings(
        **{
            **settings.model_dump(),
            "vllm_hpc_serving": True,
            "vllm_base_url": "http://127.0.0.1:8001",
            "vllm_auth_token": "synthetic-hpc-session-key-0123456789",
            "vllm_artifact_dir": None,
        },
        _env_file=None,
    )
    return settings, model, document_id


class ReadySession:
    """Synthetic stand-in for HPCServingSession after a successful attestation."""

    def __init__(self, model, *, ready=True, files=None, root=HPC_MODEL_ROOT):
        self.ready = ready
        self.attested_files = dict(model.serving_artifact.files) if files is None else files
        self.model_root = root
        self.uses = self.lost = 0

    def unavailable(self):
        from app.llm.errors import LLMError

        return LLMError(503, "SYNTHETIC_IDLE [HPC_SERVING_IDLE]")

    async def ensure(self):
        if not self.ready:
            raise self.unavailable()

    def use(self):
        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def scope():
            self.uses += 1
            await self.ensure()
            yield

        return scope()

    def connection_lost(self):
        self.lost += 1


def hpc_discovery(model, path):
    value = discovery(model, path)
    if path == "/v1/models":
        value["data"][0]["root"] = HPC_MODEL_ROOT
    return value
