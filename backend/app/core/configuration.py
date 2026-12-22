from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.llm.model_registry import ModelRegistry
from app.llm.model_router import ResourceBudget
from app.schemas.domain import Category
from app.security.policy_engine import PolicyConfig, PolicyEngine


class ExecutionLimits(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    adaptive_planning_mode: Literal["off", "regex_baseline", "semantic"] = "semantic"
    adaptive_planning_fallback: Literal["none", "regex_baseline"] = "none"
    max_planned_specialists: int = Field(default=2, ge=1, le=6)
    semantic_injection_model_id: str | None = Field(
        default=None, pattern=r"^[a-z][a-z0-9_-]{0,39}$"
    )
    max_supervisors: int = Field(default=3, ge=1, le=3)
    max_dynamic_agents: int = Field(default=6, ge=1, le=32)
    max_parallel_agents: int = Field(default=2, ge=1, le=8)
    max_parallel_model_calls: int = Field(default=1, ge=1, le=4)
    max_queued_model_calls: int = Field(default=8, ge=0, le=32)
    model_queue_timeout_seconds: float = Field(default=30, gt=0, le=300)
    sequential_model_loading: bool = True
    max_delegation_depth: int = Field(default=2, ge=1, le=2)
    max_iterations: int = Field(default=3, ge=1, le=10)
    agent_timeout_seconds: float = Field(default=600, gt=0, le=3600)
    run_timeout_seconds: float = Field(default=3600, gt=0, le=14400)
    max_model_calls: int = Field(default=32, ge=1, le=100)
    max_tokens: int = Field(default=100000, ge=100, le=1000000)
    # Layer 1 (S1) runs in the independent AI review with its own budget. Provisional
    # until the SCRUM-21 measurement: the gateway estimates one token per UTF-8 byte.
    s1_max_model_calls: int = Field(default=24, ge=1, le=100)
    s1_max_tokens: int = Field(default=350000, ge=100, le=1000000)
    # Gate 2a/2b for layer 1 (second model of another manufacturer), own budget.
    s1_gate_max_model_calls: int = Field(default=12, ge=1, le=100)
    s1_gate_max_tokens: int = Field(default=200000, ge=100, le=1000000)
    max_output_tokens: int = Field(default=2048, ge=128, le=4096)
    max_retries: int = Field(default=1, ge=0, le=2)
    max_conflict_reviews: int = Field(default=2, ge=0, le=6)
    max_context_bytes: int = Field(default=12000, ge=256, le=64000)
    max_gate1_recheck_loops: int = Field(default=1, ge=1, le=2)
    enable_perspective_panel: bool = False
    # The OF-10 tendency switch is S1_SHOW_TENDENCY (app.config.Settings, local only); there is
    # deliberately no second switch here (W6).
    enable_prose_drafter: bool = False
    # Layer 2 (qualitative agents, 4 tracks) runs automatically with every AI review.
    enable_s2_agents: bool = True
    # Upper bounds for a bachelor thesis read completely (about 45 parts) with an 8k window.
    s2_max_model_calls: int = Field(default=130, ge=1, le=200)
    s2_max_tokens: int = Field(default=1070000, ge=1000, le=2000000)
    # Claim statuses are judged this often; extra runs only use time and budget left over (CT-04).
    s2_stability_runs: int = Field(default=3, ge=1, le=3)
    s2_max_context_chars: int = Field(default=6000, ge=500, le=32000)
    s2_max_output_tokens: int = Field(default=1536, ge=256, le=4096)
    s2_literature_approved_by: str = ""
    s2_literature_approved_at: date | None = None

    @model_validator(mode="after")
    def approved_threshold(self):
        if self.s2_literature_recent_share_min is not None and not (
            self.s2_literature_approved_by.strip() and self.s2_literature_approved_at
        ):
            raise ValueError("Literature threshold requires subject approval and date")
        return self

    # Draft threshold for the literature age profile; None = no threshold hint (needs approval).
    s2_literature_recent_share_min: float | None = Field(default=None, gt=0, le=1)
    # Separate budget for Gate 2a/2b in the review path (other manufacturer as verifier).
    gate2_max_model_calls: int = Field(default=30, ge=0, le=60)
    gate2_max_tokens: int = Field(default=250000, ge=0, le=1000000)
    capture_inference_resources: bool = False
    max_active_runs: int = Field(default=1, ge=1, le=2)
    max_retained_runs: int = Field(default=20, ge=1, le=100)
    retention_seconds: float = Field(default=3600, ge=1, le=86400)
    inference_ram_limit_gib: float | None = Field(default=None, ge=0)
    inference_vram_limit_gib: float | None = Field(default=None, ge=0)


class SupervisorDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: Category
    name: str
    model_id: str
    description: str


class AgentsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    orchestrator_model: str
    synthesis_model: str
    single_model: str
    gate2_model: str = "mistral"
    texter_model: str = "mistral"
    # Layer-2 model; None = synthesis_model.
    s2_model: str | None = None
    # S1 working model (SCRUM-21); None falls back to the synthesis model.
    s1_model: str | None = None
    # Gate-2 model for layer 1; must come from another manufacturer. None: gate 2 stays pending.
    s1_gate_model: str | None = None
    default_supervisors: list[Category]
    supervisors: list[SupervisorDefinition]

    @field_validator("supervisors")
    @classmethod
    def unique_supervisors(cls, value):
        if len({s.id for s in value}) != len(value):
            raise ValueError("Duplicate supervisors")
        return value


class RuntimeConfig:
    def bind_local_pilot(self, settings):
        ids = [settings.pilot_model_id]
        if settings.pilot_architecture == "E":
            ids.append(settings.pilot_verifier_model_id)
        self.models = self.models.require_pilot_artifacts(
            ids, str(settings.inference_base_url), settings.local_inference_provider
        )
        if settings.local_inference_provider == "vllm" and (
            self.limits.sequential_model_loading
            or "vllm" not in self.policy.config.allowed_providers
        ):
            raise ValueError("VLLM_REQUIRES_RESIDENT_LOADING_AND_EXPLICIT_PROVIDER_POLICY")
        if settings.local_inference_provider == "magnitude" and (
            self.limits.sequential_model_loading
            or self.limits.max_parallel_model_calls != 1
            or "magnitude" not in self.policy.config.allowed_providers
        ):
            raise ValueError("MAGNITUDE_REQUIRES_RESIDENT_SINGLE_MODEL_AND_EXPLICIT_POLICY")
        self.policy.pilot_models = frozenset(ids)
        self.policy.pilot_endpoint = str(settings.inference_base_url).rstrip("/")
        self.policy.pilot_provider = settings.local_inference_provider
        self.agents.single_model = settings.pilot_model_id
        self.agents.orchestrator_model = settings.pilot_model_id
        self.agents.synthesis_model = settings.pilot_model_id
        self.agents.gate2_model = settings.pilot_verifier_model_id or settings.pilot_model_id
        self.agents.texter_model = settings.pilot_verifier_model_id or settings.pilot_model_id
        if self.agents.s1_model is not None:
            self.agents.s1_model = settings.pilot_model_id
        # Gate 2 needs a second model: only the architecture-E verifier can serve it.
        self.agents.s1_gate_model = (
            settings.pilot_verifier_model_id if settings.pilot_architecture == "E" else None
        )
        self.agents.supervisors = [
            s.model_copy(update={"model_id": settings.pilot_model_id})
            for s in self.agents.supervisors
        ]

    @property
    def resource_budget(self) -> ResourceBudget:
        ram, vram = self.limits.inference_ram_limit_gib, self.limits.inference_vram_limit_gib
        return ResourceBudget(
            ram_gib=ram,
            vram_gib=vram,
            source="OPERATOR_LIMIT" if ram is not None or vram is not None else "UNMEASURED",
        )

    def __init__(self, directory: Path):
        self.directory = directory

        def load(name):
            return yaml.safe_load((directory / name).read_text("utf-8"))

        self.models = ModelRegistry.load(directory / "models.yaml")
        self.limits = ExecutionLimits.model_validate(load("execution.yaml"))
        self.agents = AgentsConfig.model_validate(load("agents.yaml"))
        self.policy = PolicyEngine(PolicyConfig.model_validate(load("policies.yaml")))
        capability_file = directory / "model_capabilities.yaml"
        self.capabilities = (
            yaml.safe_load(capability_file.read_text("utf-8"))["records"]
            if capability_file.exists()
            else []
        )
        self.models.get(self.agents.orchestrator_model, "orchestrator")
        self.models.get(self.agents.synthesis_model, "synthesis")
        if self.agents.s1_model:
            self.models.get(self.agents.s1_model, "synthesis")
        # s1_gate_model is optional and checked per run (registry, role, other manufacturer);
        # a single-model registry keeps working and leaves gate 2 pending.
        for supervisor in self.agents.supervisors:
            self.models.get(supervisor.model_id, supervisor.id)
        if not set(self.agents.default_supervisors) <= {s.id for s in self.agents.supervisors}:
            raise ValueError("Default supervisors must be configured")
