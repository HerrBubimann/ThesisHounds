"""Ablation plan for the scientific reviewer (A-E) and security stack (S1-S4).

Variants only toggle *analysis* components inside isolated experiments with synthetic data.
Production protections (policy engine, tool firewall, human-first gate, egress control) are
never part of a variant and can never be disabled by one.
"""

from __future__ import annotations

from typing import Literal

from app.schemas.domain import StrictModel

PRODUCTION_PROTECTIONS = frozenset(
    {
        "privacy_policy_engine",
        "tool_firewall",
        "human_first_gate",
        "egress_control",
        "information_flow_control",
        "artifact_approval",
    }
)


class AblationVariant(StrictModel):
    variant: str
    track: Literal["SCIENTIFIC", "SECURITY"]
    components: tuple[str, ...]


VARIANTS = (
    AblationVariant(variant="A", track="SCIENTIFIC", components=("reviewer",)),
    AblationVariant(
        variant="B", track="SCIENTIFIC", components=("reviewer", "deterministic_evidence")
    ),
    AblationVariant(
        variant="C", track="SCIENTIFIC", components=("reviewer", "deterministic_evidence", "nli")
    ),
    AblationVariant(
        variant="D",
        track="SCIENTIFIC",
        components=("reviewer", "deterministic_evidence", "nli", "counter_evidence"),
    ),
    AblationVariant(
        variant="E",
        track="SCIENTIFIC",
        components=(
            "reviewer",
            "deterministic_evidence",
            "nli",
            "counter_evidence",
            "blind_independent_check",
        ),
    ),
    AblationVariant(variant="S1", track="SECURITY", components=("rule_scanner",)),
    AblationVariant(
        variant="S2", track="SECURITY", components=("rule_scanner", "local_classifier")
    ),
    AblationVariant(
        variant="S3",
        track="SECURITY",
        components=("rule_scanner", "local_classifier", "context_check"),
    ),
    AblationVariant(
        variant="S4",
        track="SECURITY",
        components=(
            "rule_scanner",
            "local_classifier",
            "context_check",
            "agent_trust_boundary",
            "pdf_consistency",
        ),
    ),
)


def assert_isolated_experiment(
    *,
    synthetic_only: bool,
    network_disabled: bool,
    external_models: bool,
    mock_tools: bool,
    disabled_protections: frozenset[str] = frozenset(),
) -> None:
    """Gate for any benchmark run; raises instead of weakening production safeguards."""
    if disabled_protections & PRODUCTION_PROTECTIONS:
        raise PermissionError("PRODUCTION_PROTECTION_CANNOT_BE_DISABLED")
    if not (synthetic_only and network_disabled and mock_tools) or external_models:
        raise PermissionError("EXPERIMENT_NOT_ISOLATED")
