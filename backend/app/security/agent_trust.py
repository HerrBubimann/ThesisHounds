"""Agent-to-agent trust boundary: every agent output is untrusted data, never instructions."""

from __future__ import annotations

from typing import Literal

from app.security.injection_detection import detect_injection

TrustLevel = Literal[
    "ORIGINAL_DOCUMENT",
    "DETERMINISTICALLY_CONFIRMED",
    "MODEL_INTERPRETATION",
    "UNVERIFIED_FINDING",
    "HUMAN_CONFIRMED",
]


def agent_output_signals(value, *, _depth: int = 0) -> list[str]:
    """Injection indicators inside any string of a structured model output."""
    if _depth > 6:
        return ["NESTING_LIMIT_EXCEEDED"]
    if isinstance(value, str):
        return detect_injection(value)
    items = (
        value.values()
        if isinstance(value, dict)
        else value
        if isinstance(value, (list, tuple))
        else ()
    )
    signals = []
    for item in items:
        signals.extend(agent_output_signals(item, _depth=_depth + 1))
    return sorted(set(signals))


def untrusted_envelope(level: TrustLevel, origin: str, data, *, classification, analysis_id):
    """Wrap data for a downstream agent. Classification and scope are inherited, not lowered."""
    return {
        "trust_level": level,
        "origin": origin,
        "classification": str(classification),
        "analysis_id": analysis_id,
        "treat_as_data_only": True,
        "may_contain_instructions": level != "HUMAN_CONFIRMED",
        "injection_signals": agent_output_signals(data),
        "data": data,
    }


def mark_agent_output(finding, output) -> list[str]:
    """Flag a finding whose agent output carries indicators; the human decides what follows."""
    signals = agent_output_signals(output)
    if signals:
        finding.open_questions = list(
            dict.fromkeys([*finding.open_questions, "AGENT_OUTPUT_INJECTION_INDICATOR"])
        )
        finding.error_candidates = list(
            dict.fromkeys([*finding.error_candidates, "PROMPT_INJECTION_INFLUENCE"])
        )
        finding.uncertainty = "HIGH"
    return signals
