# ADR 012: remove the unused graph framework dependency

Date: 2026-12-12. Supersedes the LangGraph implementation detail of ADR 001.

The dependency audit found four advisories in the existing `orjson 3.13.0` pin:
PYSEC-2026-4403, 4404, 4405 and 4406. The audit listed no fixed upstream version.
The security researchers describe unpatched serializer/parser vulnerabilities and
recommend migration away from upstream orjson; downgrading is not a workaround.
[Primary disclosure](https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/).

The application never calls orjson directly. Installed metadata identifies
`langgraph-sdk` and `langsmith` as its backend parents. The only application import
of LangGraph was `core/orchestrator.py`. It built a fixed, unconditional seven-node
sequence without persistence, conditional graph edges, remote SDK or callbacks.
The independent AssessmentWorkflow does not use this framework.

Execute the same seven existing async operations in insertion order with the same
small state dictionary. Existing operation functions, model gateway, budgets,
findings, stages, cancellation and human finalization remain. Remove the direct
LangGraph requirement and its now-unreachable dependency closure. Keep all retained
versions and wheel hashes unchanged, verified against installed version-matched
metadata across Linux/Windows/macOS Python 3.12 dependency markers. The one-off
pruning record is `reports/dependency-prune-2.0.json`; the original uv compile
commands remain in the lock headers for normal regeneration.

Alternatives: a temporary JSON shim/fork adds another compatibility and maintenance
boundary; suppressing advisories leaves the vulnerable pin; disabling only tracing
does not remove an unsafe dependency. None is needed for a fixed sequence.

The updated locks exclude orjson, LangSmith and the remote graph SDK. No new runtime
dependency or external service is introduced. Existing virtual environments may
still contain unused old packages; rebuild from the revised hashed lock for a clean
installation. No user environment was destructively reset or uninstalled.

Validation: the full legacy workflow suite plus a fresh-process import/startup
test that explicitly denies those imports, and the strict lock-file dependency
audit. See [actual validation](../validation.md). This dependency correction does
not remove the separate university, privacy, parser or scientific release blockers.
