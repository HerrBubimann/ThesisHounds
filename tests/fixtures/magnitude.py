"""Synthetic GGUF bytes and reviewed-wire fixtures; no executable model or approval."""

import hashlib
import json

import yaml
from app.config import Settings
from app.core.configuration import RuntimeConfig
from app.llm.gateway import LLMGateway
from app.llm.model_registry import (
    MAGNITUDE_VERSION,
    MagnitudeArtifact,
    ModelDefinition,
    ModelRegistry,
)

from tests.fixtures.pilot import pilot_setup


def setup_magnitude(tmp_path):
    directory, catalog, document_id = pilot_setup(tmp_path)
    root = tmp_path / "synthetic-gguf"
    root.mkdir()
    data = b"GGUFSYNTHETIC_PROTOCOL_TEST_NOT_EXECUTABLE_WEIGHTS"
    (root / "synthetic.gguf").write_bytes(data)
    artifact = MagnitudeArtifact(
        repository="synthetic/protocol-fixture",
        revision="b" * 40,
        filename="synthetic.gguf",
        sha256=hashlib.sha256(data).hexdigest(),
        chat_template_version="SYNTHETIC_TEMPLATE",
        license="SYNTHETIC_NOT_A_REAL_LICENSE",
        quantization="SYNTHETIC",
        reviewed_by="SYNTHETIC_NOT_REAL_APPROVAL",
        reviewed_at="2026-11-29",
        license_reviewed=True,
        provenance_reviewed=True,
        security_reviewed=True,
    )
    original = ModelRegistry.load(directory / "models.yaml").get("qwen")
    model = ModelDefinition.model_validate(
        {
            **original.model_dump(),
            "name": "local:synthetic/model.gguf",
            "provider": "magnitude",
            "engine_version": MAGNITUDE_VERSION,
            "version": artifact.revision,
            "expected_digest": artifact.sha256,
            "magnitude_artifact": artifact.model_dump(),
            "streaming_support": True,
            "approved_endpoint": "http://magnitude:10100",
        }
    )
    (directory / "models.yaml").write_text(yaml.safe_dump({"models": [model.model_dump()]}), "utf8")
    agents = yaml.safe_load((directory / "agents.yaml").read_text("utf8"))
    for name in ("single_model", "orchestrator_model", "synthesis_model"):
        agents[name] = model.id
    for supervisor in agents["supervisors"]:
        supervisor["model_id"] = model.id
    (directory / "agents.yaml").write_text(yaml.safe_dump(agents), "utf8")
    limits = yaml.safe_load((directory / "execution.yaml").read_text("utf8"))
    limits.update(sequential_model_loading=False, max_parallel_model_calls=1)
    (directory / "execution.yaml").write_text(yaml.safe_dump(limits), "utf8")
    policy = yaml.safe_load((directory / "policies.yaml").read_text("utf8"))
    policy["allowed_providers"].append("magnitude")
    (directory / "policies.yaml").write_text(yaml.safe_dump(policy), "utf8")
    settings = Settings(
        _env_file=None,
        config_dir=directory,
        document_store_dir=tmp_path / "runtime",
        inference_mode="local_pilot",
        local_inference_provider="magnitude",
        magnitude_base_url="http://magnitude:10100",
        magnitude_auth_token="synthetic-protocol-test-key",
        magnitude_artifact_dir=root,
        pilot_model_id=model.id,
        pilot_profile_id="pa1-example",
        pilot_document_dir=catalog,
    )
    return settings, model, document_id


def gateway(settings, provider):
    config = RuntimeConfig(settings.config_dir)
    config.bind_local_pilot(settings)
    return LLMGateway(
        config.models, {"magnitude": provider}, config.policy, sequential_loading=False
    )


def response(model, content='{"value":"synthetic"}'):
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
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "total_tokens": 15,
            "prompt_tokens_details": {"cached_tokens": 0},
        },
        "timings": {"prompt_ms": 20, "predicted_ms": 30, "time_to_first_token_ms": 25},
    }


def inventory(model):
    return {"object": "list", "data": [{"id": model.name, "object": "model", "owned_by": "local"}]}


def sse(model, content='{"value":"synthetic"}'):
    base = {"id": "chatcmpl-synthetic", "object": "chat.completion.chunk", "model": model.name}
    values = [
        {**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": content}}]},
        {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        {
            **base,
            "choices": [],
            "usage": response(model)["usage"],
            "timings": response(model)["timings"],
        },
    ]
    return (
        b"".join(b"data: " + json.dumps(v).encode() + b"\r\n\r\n" for v in values)
        + b"data: [DONE]\r\n\r\n"
    )
