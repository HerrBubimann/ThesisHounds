"""Structured scientific error catalogue for human corrections and local evaluation.

Classes are assigned by humans (or proposed by deterministic rules). They feed local
evaluation only: no automatic model training, no routing change, no cross-assessment export.
"""

from __future__ import annotations

from typing import Literal, get_args

ScientificErrorClass = Literal[
    "FALSE_CLAIM",
    "FABRICATED_EVIDENCE",
    "MISINTERPRETED_EVIDENCE",
    "MISSING_CONTEXT",
    "UNSUPPORTED_CRITICISM",
    "WRONG_METHODOLOGY",
    "WRONG_RUBRIC",
    "NUMERICAL_ERROR",
    "SOURCE_MISINTERPRETATION",
    "OVERGENERALIZATION",
    "DUPLICATE_FINDING",
    "AGENT_ERROR_PROPAGATION",
    "PROMPT_INJECTION_INFLUENCE",
]
SCIENTIFIC_ERROR_CLASSES: tuple[str, ...] = get_args(ScientificErrorClass)

# Legacy feedback reasons -> suggested class. A suggestion never replaces a human choice.
REASON_TO_ERROR_CLASS: dict[str, str] = {
    "WRONG_STATEMENT": "FALSE_CLAIM",
    "FACTUAL_ERROR": "FALSE_CLAIM",
    "MISSING_CONTEXT": "MISSING_CONTEXT",
    "WRONG_CRITERION": "WRONG_RUBRIC",
    "SOURCE_ERROR": "SOURCE_MISINTERPRETATION",
    "UNJUSTIFIED_CRITICISM": "UNSUPPORTED_CRITICISM",
    "DUPLICATE": "DUPLICATE_FINDING",
}


def deterministic_error_candidates(finding) -> list[str]:
    """Error classes that deterministic checks already point to. Candidates, not verdicts."""
    candidates = []
    if finding.evidence_status == "REJECTED":
        candidates.append("FABRICATED_EVIDENCE")
    if finding.evidence_status == "CONTEXT_REQUIRED":
        candidates.append("MISSING_CONTEXT")
    if finding.claim_type == "ABSENCE" and finding.evidence_status != "QUOTE_MATCHED":
        candidates.append("UNSUPPORTED_CRITICISM")
    if any(c.get("concern") == "OVERGENERALIZATION" for c in finding.claim_checks):
        candidates.append("OVERGENERALIZATION")
    return list(dict.fromkeys(candidates))
