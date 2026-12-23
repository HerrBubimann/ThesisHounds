"""Layer 2 (Schicht 2, concept v1.3 Phase 3c): qualitative agents in four tracks.

Every agent is a bounded function on the shared document text that returns raw findings in the
S3 contract (``S3RawFinding``). The agents never grade, never read human inputs or layer-1
results and never decide anything: Gate 1-3 (Phase 4) and the human reviewer do.
"""

from app.agents.s2.common import (
    S2_AGENT_SPECS,
    S2AgentSpec,
    S2GraphEdge,
    aggregate_claim_stability,
    dummy_agent,
    run_stability_check,
)
from app.agents.s2.runner import S2_AGENT_ORDER, S2Run, run_s2_layer, unavailable_run

__all__ = [
    "S2_AGENT_ORDER",
    "S2_AGENT_SPECS",
    "S2AgentSpec",
    "S2GraphEdge",
    "S2Run",
    "aggregate_claim_stability",
    "dummy_agent",
    "run_s2_layer",
    "run_stability_check",
    "unavailable_run",
]
