import hashlib
import json
from pathlib import Path, PurePosixPath
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal[
    "orchestrator", "content", "methodology", "formal", "specialist", "reviewer", "synthesis"
]

VLLM_VERSION = "0.34.0"


class HardwareRequirements(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    gpu_vendor: Literal["NVIDIA"] = "NVIDIA"
    gpu_count: Literal[1] = 1
    min_compute_capability: float = Field(default=7.5, ge=7.5, allow_inf_nan=False)
    vram_gib: float = Field(gt=0, allow_inf_nan=False)
    ram_gib: float = Field(gt=0, allow_inf_nan=False)


class ServingArtifact(BaseModel):
    """Complete offline safetensors snapshot, reviewed outside the document zone."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    repository: str = Field(pattern=r"^[\w.-]+/[\w.-]+$")
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    tokenizer_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    chat_template_version: str = Field(min_length=1, max_length=100)
    license: str = Field(min_length=1, max_length=200)
    format: Literal["safetensors"] = "safetensors"
    dtype: Literal["float16"] = "float16"
    quantization: Literal["none"] = "none"
    files: dict[str, str] = Field(min_length=3, max_length=1000)
    reviewed_by: str = Field(min_length=1, max_length=100)
    reviewed_at: str = Field(min_length=1, max_length=40)
    license_reviewed: bool = False
    provenance_reviewed: bool = False
    security_reviewed: bool = False

    @model_validator(mode="after")
    def safe_manifest(self):
        for name, digest in self.files.items():
            path = PurePosixPath(name)
            if (
                not name
                or len(name) > 300
                or "\\" in name
                or ":" in name
                or path.is_absolute()
                or path.as_posix() != name
                or any(part in {"", ".", ".."} for part in name.split("/"))
                or path.suffix
                not in {
                    ".safetensors",
                    ".json",
                    ".jinja",
                    ".txt",
                    ".model",
                    ".tiktoken",
                    ".vocab",
                    ".merges",
                }
                or len(digest) != 64
                or any(c not in "0123456789abcdef" for c in digest)
            ):
                raise ValueError("UNSAFE_ARTIFACT_MANIFEST")
        if (
            "config.json" not in self.files
            or not any(name.endswith(".safetensors") for name in self.files)
            or not any("tokenizer" in name for name in self.files)
        ):
            raise ValueError("INCOMPLETE_ARTIFACT_MANIFEST")
        return self

    @property
    def digest(self) -> str:
        return hashlib.sha256(
            json.dumps(self.model_dump(), sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    def deployable(self) -> bool:
        return self.license_reviewed and self.provenance_reviewed and self.security_reviewed


class HuggingFaceArtifact(BaseModel):
    """Operator-reviewed metadata only; never downloads or executes model code."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    repository: str = Field(pattern=r"^[\w.-]+/[\w.-]+$")
    revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    license: str = Field(min_length=1, max_length=200)
    format: Literal["GGUF", "safetensors"]
    quantization: str = Field(min_length=1, max_length=100)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    languages: list[str] = Field(min_length=1, max_length=30)
    structured_output: bool | None = None
    tool_calling: bool | None = None
    reasoning: bool | None = None
    ollama_compatible: bool = False
    license_reviewed: bool = False
    provenance_reviewed: bool = False
    security_reviewed: bool = False
    approval: Literal["CANDIDATE", "APPROVED", "REJECTED"] = "CANDIDATE"
    reviewed_by: str = Field(default="", max_length=100)
    review_date: str = Field(default="", max_length=40)

    def deployable(self) -> bool:
        return all(
            (
                self.approval == "APPROVED",
                self.ollama_compatible,
                self.license_reviewed,
                self.provenance_reviewed,
                self.security_reviewed,
                self.reviewed_by,
                self.review_date,
            )
        )


class ModelDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")
    name: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,199}$")
    manufacturer: str = Field(min_length=1, max_length=100)
    model_family: str | None = Field(default=None, min_length=1, max_length=100)
    version: str | None = Field(default=None, min_length=1, max_length=100)
    expected_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    weights_origin: str | None = Field(default=None, min_length=1, max_length=500)
    provider: str
    engine_version: str | None = Field(default=None, min_length=1, max_length=100)
    local: bool
    enabled: bool = True
    capabilities: list[Literal["chat", "structured_output"]]
    context_length: int = Field(ge=512, le=32768)
    estimated_ram_gib: float = Field(gt=0)
    estimated_vram_gib: float = Field(ge=0)
    allowed_roles: list[Role]
    privacy: Literal["CONFIDENTIAL", "PUBLIC", "SYNTHETIC"] = "CONFIDENTIAL"
    deployment_type: Literal["LOCAL", "UNIVERSITY", "EXTERNAL"] = "EXTERNAL"
    approved_endpoint: str = ""
    data_processing_location: str = "UNVERIFIED"
    allowed_classifications: list[Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]] = []
    network_access: Literal["NONE", "APPROVED_INFERENCE_ONLY", "EXTERNAL"] = "EXTERNAL"
    telemetry_enabled: bool = True
    cloud_features_enabled: bool = True
    license_status: Literal["UNREVIEWED", "APPROVED", "REJECTED"] = "UNREVIEWED"
    security_review_status: Literal["UNREVIEWED", "DEVELOPMENT_ONLY", "APPROVED"] = "UNREVIEWED"
    approval_status: Literal["UNAPPROVED", "DEVELOPMENT_ONLY", "APPROVED"] = "UNAPPROVED"
    huggingface: HuggingFaceArtifact | None = None
    serving_artifact: ServingArtifact | None = None
    streaming_support: bool = False
    hardware_requirements: HardwareRequirements | None = None

    @property
    def inference_engine(self) -> str:
        """Configured adapter identity, separate from the weights' manufacturer.

        Runtime mock substitution is reported separately; this metadata grants no
        provider, endpoint, artifact or security approval.
        """
        if self.provider in {"ollama", "magnitude", "mock", "vllm"}:
            return self.provider.upper()
        return "UNSUPPORTED"

    @model_validator(mode="after")
    def local_tag(self) -> "ModelDefinition":
        if self.local and (":cloud" in self.name or self.name.endswith("-cloud")):
            raise ValueError("Cloud model tags are not local models")
        if self.enabled and self.huggingface and not self.huggingface.deployable():
            raise ValueError("HF artifacts require documented approval before enabling")
        if self.provider == "vllm" and self.enabled and not self.vllm_approved():
            raise ValueError("VLLM_REQUIRES_APPROVED_VERSION_AND_COMPLETE_ARTIFACT")
        return self

    def vllm_approved(self) -> bool:
        artifact = self.serving_artifact
        return bool(
            artifact
            and artifact.deployable()
            and self.model_family
            and self.hardware_requirements is not None
            and self.engine_version == VLLM_VERSION
            and self.version == artifact.revision
            and self.expected_digest == artifact.digest
            and self.streaming_support
            and self.approval_status
            == self.security_review_status
            == self.license_status
            == "APPROVED"
        )


class ModelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    models: list[ModelDefinition] = Field(min_length=1, max_length=30)


class ModelRegistry:
    def __init__(self, models: list[ModelDefinition]) -> None:
        self.models = {model.id: model for model in models}
        if len(self.models) != len(models):
            raise ValueError("Model IDs must be unique")
        if len({(m.provider, m.name) for m in models}) != len(models):
            raise ValueError("Provider/model tags must be unique")

    @classmethod
    def load(cls, path: Path) -> "ModelRegistry":
        return cls(ModelConfig.model_validate(yaml.safe_load(path.read_text("utf-8"))).models)

    def get(self, model_id: str, role: str | None = None) -> ModelDefinition:
        model = self.models.get(model_id)
        if model is None or not model.enabled or (role and role not in model.allowed_roles):
            from app.llm.errors import LLMError

            raise LLMError(422, "Modell oder Agentenrolle ist nicht freigegeben.")
        return model

    def enabled(self) -> list[ModelDefinition]:
        return [model for model in self.models.values() if model.enabled]

    def require_pilot_artifacts(
        self, model_ids: list[str], endpoint: str, provider: str = "ollama"
    ) -> "ModelRegistry":
        if provider not in {"ollama", "vllm"}:
            raise ValueError("PILOT_PROVIDER_NOT_SUPPORTED")
        models = [self.get(key) for key in model_ids]
        for model in models:
            if not (
                model.local
                and model.provider == provider
                and model.deployment_type == "LOCAL"
                and model.approved_endpoint.rstrip("/") == endpoint.rstrip("/")
                and model.approval_status
                == model.license_status
                == model.security_review_status
                == "APPROVED"
                and model.version
                and model.expected_digest
                and model.weights_origin
                and model.allowed_classifications == ["PUBLIC"]
                and not model.telemetry_enabled
                and not model.cloud_features_enabled
                and {"chat", "structured_output"} <= set(model.capabilities)
            ):
                raise ValueError("PILOT_MODEL_ARTIFACT_APPROVAL_REQUIRED")
            if provider == "vllm" and not model.vllm_approved():
                raise ValueError("VLLM_ARTIFACT_APPROVAL_REQUIRED")
        if len(models) > 1 and len({m.manufacturer for m in models}) != len(models):
            raise ValueError("PILOT_VERIFIER_MANUFACTURER_MUST_DIFFER")
        return ModelRegistry(models)
