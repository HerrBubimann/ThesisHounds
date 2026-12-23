"""Versioned profile registry shared with the existing adaptive planner, not a second planner."""

import re
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from app.assessments.provenance import content_digest
from app.schemas.domain import StrictModel
from pydantic import Field, model_validator

MethodFamily = Literal[
    "MACHINE_LEARNING",
    "DEEP_LEARNING",
    "STATISTICS",
    "QUALITATIVE",
    "EXPERT_INTERVIEWS",
    "LITERATURE_REVIEW",
    "SOFTWARE_ENGINEERING",
    "DATA_ENGINEERING",
    "ECONOMIC_ANALYSIS",
    "QUANTITATIVE_SURVEY",
    "CONTENT_ANALYSIS",
    "SYSTEMATIC_REVIEW",
    "DESIGN_SCIENCE",
    "CASE_STUDY",
    "EXPERIMENT",
    "UTILITY_ANALYSIS",
    "SOFTWARE_PROTOTYPE",
    "MIXED_METHODS",
]
MethodState = Literal[
    "MENTIONED", "PLANNED", "APPLIED", "PARTIAL", "COMBINED", "IMPLICIT", "UNCLEAR"
]


class MethodCheck(StrictModel):
    id: str
    dimension: Literal["EXISTENCE", "QUALITY", "CONSISTENCY"]
    severity: Literal["HIGH", "MEDIUM", "LOW", "INFO"]
    required_evidence_types: list[str] = Field(min_length=1)
    trigger: str
    rule_or_module: str
    expected_output: str


class MethodProfile(StrictModel):
    schema_version: Literal["method-profile.v1"] = "method-profile.v1"
    id: str
    version: str
    approval_status: Literal["DRAFT", "APPROVED"] = "DRAFT"
    approved_by: str = ""
    approved_at: str = ""
    # Additive concept v1.3 metadata (A3-20, A3-21); defaults keep existing fixtures valid.
    display_name: str = ""
    domain: Literal["DS_TECH", "WI_EMPIRIE", "CROSS"] = "CROSS"
    pitfalls: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    validity_dimensions: list[str] = Field(default_factory=list)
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
        if self.approval_status == "APPROVED" and not (
            self.approved_by.strip() and self.approved_at and date.fromisoformat(self.approved_at)
        ):
            raise ValueError("Method approval requires accountable reviewer and date")
        if len({c.id for c in self.checks}) != len(self.checks):
            raise ValueError("Duplicate method check")
        return self


_NEGATED = re.compile(
    r"\b(?:nicht|nie|keine?|keinen|keinerlei)\s+(?:\w+\s+){0,3}(?:eingesetzt|angewandt"
    r"|durchgeführt|verwendet|genutzt|erhoben|umgesetzt|zum einsatz)|\bnur (?:im ausblick"
    r"|erwähnt|geplant|diskutiert)|\b(?:lediglich|ausschließlich) (?:erwähnt|geplant"
    r"|diskutiert)|\b(?:not (?:used|applied)|future work)\b",
    re.I,
)


def excludes_application(text: str, quote: str) -> bool:
    """Veto explicit disavowals, including ones omitted from a quoted method name."""
    return bool(_NEGATED.search(quote)) or any(
        quote in sentence and _NEGATED.search(sentence)
        for sentence in re.split(r"(?<=[.!?])\s+|\n", text)
    )


def procedure_evidence(text: str, quote: str) -> bool:
    """Require an action, not an isolated method label or literature mention."""
    if excludes_application(text, quote) or re.search(
        r"\b(?:erwähnt|vorgeschlagen|künftig|geplant|zukünftig|im Ausblick|nur diskutiert)\b",
        quote,
        re.I,
    ):
        return False
    return bool(
        re.search(
            r"\b(?:nutz\w+|setzt\w*|verwend\w+|vergleicht|verglich\w*|teilten|führten|"
            r"erhob\w*|durchgeführt|bewertet|aufgeteilt|standardisiert|skaliert|getestet|trainiert|"
            r"interviewt|ausgewertet|angewandt|eingesetzt|erhoben|analysiert|untersucht|gemessen|"
            r"durchführ\w*|befragt|eingeteilt|erstellt|berechnet|verarbeitet|vorverarbeitet|"
            r"conducted|used|applied|trained|evaluated|measured|collected)\b",
            quote,
            re.I,
        )
    )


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
        definitions: dict[str, MethodCheck] = {}
        for profile in profiles:
            for check in profile.checks:
                if definitions.setdefault(check.id, check) != check:
                    raise ValueError("Conflicting shared method check definitions")
        self.version = content_digest([p.model_dump() for p in profiles])

    def method_ids(self) -> list[str]:
        """Single canonical sorted list of method IDs (interface S4, A3-20)."""
        return sorted(self.profiles)

    def catalog_list(self) -> list[dict]:
        """Read-only S4 method catalog for Backend, Gate 1 severities, and P5 Cockpit (A3-20)."""
        return [
            {
                "id": p.id,
                "display_name": p.display_name or p.id.replace("_", " ").title(),
                "domain": p.domain,
                "version": p.version,
                "approval_status": p.approval_status,
                "applicable_work_types": list(p.applicable_work_types),
                "criterion_ids": list(p.criterion_ids),
                "checks": [
                    {"id": c.id, "dimension": c.dimension, "severity": c.severity} for c in p.checks
                ],
                "pitfalls": list(p.pitfalls),
                "alternatives": list(p.alternatives),
            }
            for p in (self.profiles[k] for k in sorted(self.profiles))
        ]

    def checks(self, uses, work_type):
        """An exact quote establishes mention only. Applied status needs separate review."""
        selected: dict[str, dict] = {}
        for use in uses:
            profile = self.profiles.get(use["family"])
            if not (
                profile
                and profile.approval_status == "APPROVED"
                and work_type in profile.applicable_work_types
                and use["use"] == "APPLIED"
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
