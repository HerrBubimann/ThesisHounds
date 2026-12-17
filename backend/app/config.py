"""Validated environment configuration; no prompt or response persistence."""

import re
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import (
    AliasChoices,
    Field,
    HttpUrl,
    SecretStr,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.security.privacy_policy_engine import SecurityMode
from app.security.production_readiness import require_supported_mode


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    deployment_mode: Literal["local", "university"] = "local"
    security_mode: SecurityMode = SecurityMode.DEVELOPMENT
    inference_mode: Literal["mock", "local_pilot"] = "mock"
    local_inference_provider: Literal["ollama", "vllm", "magnitude"] = "ollama"
    magnitude_base_url: HttpUrl | None = None
    magnitude_auth_token: SecretStr | None = None
    magnitude_artifact_dir: Path | None = None
    vllm_base_url: HttpUrl | None = None
    vllm_auth_token: SecretStr | None = None
    vllm_artifact_dir: Path | None = None
    # On-demand vLLM job on the DHBW HPC cluster behind an SSH tunnel to 127.0.0.1:8001.
    # The snapshot is attested on the cluster instead of hashed from vllm_artifact_dir.
    vllm_hpc_serving: bool = False
    hpc_engine_bin: str = Field(
        default="~/thesishounds/engines/vllm/bin/vllm", pattern=r"^(~/|/)[A-Za-z0-9._/-]{1,250}$"
    )
    hpc_model_path: str = Field(
        default="~/thesishounds/models/qwen3-8b", pattern=r"^(~/|/)[A-Za-z0-9._/-]{1,250}$"
    )
    # SLURM HH:MM:SS up to the amdcpu partition maximum of 10 hours.
    hpc_time_limit: str = Field(default="02:00:00", pattern=r"^(0?\d:[0-5]\d:[0-5]\d|10:00:00)$")
    hpc_idle_minutes: int = Field(default=10, ge=2, le=120)
    hpc_queue_timeout_seconds: float = Field(default=900, ge=30, le=3600)
    hpc_startup_timeout_seconds: int = Field(default=900, ge=60, le=3600)
    pilot_model_id: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_-]{0,39}$")
    pilot_verifier_model_id: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_-]{0,39}$")
    pilot_architecture: Literal["A", "E"] = "A"
    pilot_profile_id: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_-]{0,39}$")
    pilot_document_dir: Path | None = None
    ollama_base_url: HttpUrl = HttpUrl("http://ollama:11434")
    university_ollama_hosts: list[str] = Field(default_factory=list)
    university_ollama_ips: list[str] = Field(default_factory=list)
    ollama_ca_file: Path | None = None
    ollama_auth_token: SecretStr | None = None
    enable_public_research: bool = False
    enable_internal_research: bool = False
    enable_ai_scoring: bool = False
    enable_local_language_tool: bool = False
    max_concurrent_model_requests: int = Field(default=1, ge=1, le=4)
    llm_model: str = Field(
        default="qwen3:8b",
        min_length=1,
        max_length=200,
        validation_alias=AliasChoices("ollama_default_model", "llm_model"),
    )
    llm_connect_timeout: float = Field(default=5, gt=0, le=60)
    llm_status_timeout: float = Field(default=10, gt=0, le=60)
    llm_chat_timeout: float = Field(
        default=300,
        gt=0,
        le=1800,
        validation_alias=AliasChoices("ollama_request_timeout", "llm_chat_timeout"),
    )
    llm_max_tokens: int = Field(default=512, ge=1, le=4096)
    llm_context_length: int = Field(default=4096, ge=512, le=32768)
    config_dir: Path = Path(__file__).resolve().parents[2] / "config"
    document_store_dir: Path = Path(tempfile.gettempdir()) / "thesishounds-demo" / "documents"
    public_metadata_dir: Path | None = None
    local_embedding_manifest_dir: Path | None = None
    citation_style_dir: Path | None = None

    @property
    def inference_base_url(self) -> HttpUrl:
        if self.local_inference_provider == "magnitude":
            return self.magnitude_base_url
        if self.local_inference_provider == "vllm":
            if self.vllm_base_url is None:
                raise ValueError("EXPLICIT_LOCAL_VLLM_ENDPOINT_REQUIRED")
            return self.vllm_base_url
        return self.ollama_base_url

    @property
    def inference_auth_token(self) -> SecretStr | None:
        if self.local_inference_provider == "magnitude":
            return self.magnitude_auth_token
        return (
            self.vllm_auth_token
            if self.local_inference_provider == "vllm"
            else self.ollama_auth_token
        )

    @property
    def inference_label(self) -> str:
        if self.inference_mode == "mock":
            return "IN_PROCESS_MOCK_ONLY"
        if self.local_inference_provider == "magnitude":
            return "LOCAL_MAGNITUDE_PILOT"
        if self.vllm_hpc_serving:
            return "HPC_VLLM_PILOT"
        return (
            "LOCAL_VLLM_PILOT" if self.local_inference_provider == "vllm" else "LOCAL_OLLAMA_PILOT"
        )

    @field_validator("llm_model")
    @classmethod
    def require_local_model(cls, value: str, info: ValidationInfo) -> str:
        value = value.strip()
        if (
            not value
            or ("/" in value and info.data.get("local_inference_provider") != "magnitude")
            or ":cloud" in value
            or value.endswith("-cloud")
        ):
            raise ValueError("Use a local model tag, for example qwen3:8b.")
        return value

    @field_validator(
        "vllm_base_url",
        "vllm_auth_token",
        "vllm_artifact_dir",
        "magnitude_base_url",
        "magnitude_auth_token",
        "magnitude_artifact_dir",
        mode="before",
    )
    @classmethod
    def empty_optional_vllm_setting(cls, value):
        return None if value == "" else value

    @model_validator(mode="after")
    def require_internal_ollama(self) -> "Settings":
        require_supported_mode(self.security_mode)
        if self.magnitude_base_url is not None:
            endpoint = self.magnitude_base_url
            if (
                endpoint.scheme != "http"
                or endpoint.host not in {"magnitude", "localhost", "127.0.0.1", "[::1]"}
                or endpoint.port != 10100
                or endpoint.username
                or endpoint.password
                or endpoint.path not in {None, "/"}
                or endpoint.query
                or endpoint.fragment
            ):
                raise ValueError("EXPLICIT_LOCAL_MAGNITUDE_ENDPOINT_REQUIRED")
        if self.local_inference_provider == "magnitude" and (
            self.inference_mode != "local_pilot"
            or self.deployment_mode != "local"
            or self.magnitude_base_url is None
            or self.magnitude_auth_token is None
            or not re.fullmatch(r"[!-~]{16,512}", self.magnitude_auth_token.get_secret_value())
            or self.magnitude_artifact_dir is None
            or self.pilot_architecture != "A"
            or self.max_concurrent_model_requests != 1
        ):
            raise ValueError("MAGNITUDE_REQUIRES_BOUND_SINGLE_MODEL_PUBLIC_PILOT")
        if self.vllm_base_url is not None:
            vllm = self.vllm_base_url
            if (
                vllm.scheme != "http"
                or (vllm.host, vllm.port)
                not in {("vllm", 8000), ("localhost", 8001), ("127.0.0.1", 8001), ("::1", 8001)}
                or vllm.username
                or vllm.password
                or vllm.path not in {None, "/"}
                or vllm.query
                or vllm.fragment
            ):
                raise ValueError("EXPLICIT_LOCAL_VLLM_ENDPOINT_REQUIRED")
        if self.local_inference_provider == "vllm" and (
            self.inference_mode != "local_pilot"
            or self.deployment_mode != "local"
            or self.vllm_base_url is None
            or self.vllm_auth_token is None
            or len(self.vllm_auth_token.get_secret_value()) < 16
            or (self.vllm_artifact_dir is None) != self.vllm_hpc_serving
            or self.pilot_architecture != "A"
        ):
            raise ValueError("VLLM_REQUIRES_LOCAL_ENDPOINT_KEY_ARTIFACT_AND_SINGLE_MODEL_PILOT")
        if self.vllm_hpc_serving and (
            self.local_inference_provider != "vllm"
            or self.vllm_base_url is None
            or (self.vllm_base_url.host, self.vllm_base_url.port)
            not in {("127.0.0.1", 8001), ("localhost", 8001)}
            or not re.fullmatch(r"[A-Za-z0-9_-]{16,200}", self.vllm_auth_token.get_secret_value())
        ):
            # The tunnel ends on loopback only; the key is forwarded to the job via stdin.
            raise ValueError("HPC_SERVING_REQUIRES_LOOPBACK_TUNNEL_AND_URLSAFE_KEY")
        value = self.ollama_base_url
        local = value.host in {"ollama", "localhost", "127.0.0.1", "::1"}
        approved_university = (
            self.deployment_mode == "university"
            and value.host in self.university_ollama_hosts
            and value.scheme == "https"
        )
        if (
            not (local or approved_university)
            or (self.deployment_mode == "local" and value.scheme != "http")
            or value.username
            or value.password
            or value.path not in {None, "/"}
            or value.query
            or value.fragment
        ):
            raise ValueError("Use local HTTP or an explicitly approved university HTTPS host.")
        if self.ollama_auth_token and value.scheme != "https":
            raise ValueError("Authentication requires verified HTTPS.")
        application_root = Path(__file__).resolve().parents[1]
        source_root = (
            application_root.parent
            if (application_root.parent / "pyproject.toml").is_file()
            else application_root
        )
        if self.document_store_dir.resolve().is_relative_to(source_root):
            raise ValueError("Document storage must be outside the source repository.")
        if self.public_metadata_dir and self.public_metadata_dir.resolve().is_relative_to(
            source_root
        ):
            raise ValueError("Metadata snapshots must be outside the source repository.")
        for directory in (self.local_embedding_manifest_dir, self.citation_style_dir):
            if directory and directory.resolve().is_relative_to(source_root):
                raise ValueError(
                    "Reviewed scientific artifacts must be outside the source repository."
                )
        if self.pilot_document_dir and self.pilot_document_dir.resolve().is_relative_to(
            source_root
        ):
            raise ValueError("Pilot documents must be outside the source repository.")
        if self.vllm_artifact_dir and self.vllm_artifact_dir.resolve().is_relative_to(source_root):
            raise ValueError("Serving artifacts must be outside the source repository.")
        if self.magnitude_artifact_dir and self.magnitude_artifact_dir.resolve().is_relative_to(
            source_root
        ):
            raise ValueError("Serving artifacts must be outside the source repository.")
        if self.inference_mode == "local_pilot" and (
            self.deployment_mode != "local"
            or not self.pilot_model_id
            or not self.pilot_profile_id
            or self.pilot_document_dir is None
            or (self.pilot_architecture == "E" and not self.pilot_verifier_model_id)
        ):
            raise ValueError("LOCAL_PILOT_REQUIRES_MODEL_PROFILE_DOCUMENTS_AND_LOCAL_BOUNDARY")
        # These switches cannot activate unfinished or unapproved egress/scoring paths.
        if self.enable_public_research or self.enable_ai_scoring:
            raise ValueError("Public research and AI scoring are not released in this MVP.")
        return self
