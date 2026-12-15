"""Versioned profile registry shared with the existing adaptive planner, not a second planner."""

from pathlib import Path
from typing import Literal

import yaml
from app.assessments.provenance import content_digest
from app.schemas.domain import StrictModel
from pydantic import Field, model_validator

MethodState = Literal[
    "MENTIONED", "PLANNED", "APPLIED", "PARTIAL", "COMBINED", "IMPLICIT", "UNCLEAR"
]


class MethodCheck(StrictModel):
    id: str
    dimension: Literal["EXISTENCE", "QUALITY", "CONSISTENCY"]
    required_evidence_types: list[str] = Field(min_length=1)
    trigger: str
    rule_or_module: str
    expected_output: str


class MethodProfile(StrictModel):
    id: str
    version: str
    approval_status: Literal["DRAFT", "APPROVED"] = "DRAFT"
    approved_by: str = ""
    approved_at: str = ""
    detection_signals: list[str] = Field(min_length=1)
    exclusion_signals: list[str] = Field(min_length=1)
    prerequisites: list[str] = Field(min_length=1)
    checks: list[MethodCheck] = Field(min_length=1)
    exceptions: list[str] = Field(min_length=1)
    applicable_work_types: list[Literal["PA1", "PA2", "BA"]] = Field(min_length=1)
    criterion_ids: list[str] = Field(min_length=1)
    reference_ids: list[str] = Field(default_factory=list)
    test_cases: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def approval(self):
        if self.approval_status == "APPROVED" and not (self.approved_by and self.approved_at):
            raise ValueError("Method approval requires accountable reviewer and date")
        if len({c.id for c in self.checks}) != len(self.checks):
            raise ValueError("Duplicate method check")
        return self


class MethodRegistry:
    def __init__(self, directory=None):
        directory = directory or Path(__file__).resolve().parents[3] / "config/method_profiles"
        profiles = [
            MethodProfile.model_validate(yaml.safe_load(p.read_text("utf-8")))
            for p in sorted(Path(directory).glob("*.yaml"))
        ]
        self.profiles = {p.id: p for p in profiles}
        if len(self.profiles) != len(profiles):
            raise ValueError("Duplicate method profile")
        self.version = content_digest([p.model_dump() for p in profiles])

    def checks(self, uses, work_type):
        """An exact quote establishes mention only. Applied status needs separate review."""
        selected = {}
        for use in uses:
            profile = self.profiles.get(use["family"])
            if not (
                profile
                and profile.approval_status == "APPROVED"
                and work_type in profile.applicable_work_types
                and use["use"] in {"APPLIED", "PARTIAL", "COMBINED"}
                and use.get("expert_confirmed")
                and use.get("evidence_ids")
            ):
                continue
            for check in profile.checks:
                # Common checks are executed once; each activating profile is retained.
                entry = selected.setdefault(check.id, {"check": check.model_dump(), "profiles": []})
                if entry["check"] != check.model_dump():
                    raise ValueError("Conflicting shared method check definitions")
                entry["profiles"].append({"id": profile.id, "version": profile.version})
        return list(selected.values())
