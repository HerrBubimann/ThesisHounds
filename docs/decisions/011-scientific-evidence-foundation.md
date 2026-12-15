# ADR 011: versioned evidence within the existing assessment workflow

Date: 2026-12-12. Accepted for the synthetic DEVELOPMENT scope only.

The original assessment stores independent human/AI snapshots in RAM and reviews
example criteria. The separate YAML catalog has 126 draft questions; it was not
an executable official rubric. Replacing the workflow or silently mapping its
coarse judgments onto these questions would invent evidence and authority.

Use the standard-library SQLite engine for typed graph versions, exact spans,
entities, relations, leased jobs, verification events and mirrored human ledger
entries. Composite foreign keys enforce graph/case boundaries. Migration 001 is
additive and transactional; legacy tables are retained. The live workflow opens
`:memory:` and follows the existing case retention and deletion lifecycle.
File-backed stores support migration and lease/restart tests; no HTTP setting
activates them for human review data. Production persistence requires encrypted
storage/key management, authenticated owners, retention/backup approval and
transactional recovery of the complete assessment, not just jobs.

The shared graph begins with exact extracted blocks and inferred chapter types.
Existing scientific claim outputs enrich a new graph version without new claim
extraction or mutation of the first graph. Semantic edges stay INFERRED. A graph
database or broker adds no demonstrated benefit at this bounded scale; reconsider
only after representative traversal/throughput measurements.

Keep existing review/model providers and budget controls. V1 checks anchors;
existing bounded counter-review supplies V2/V3 responsibilities with explicit
limitations. V4 groups exact duplicates and retains conflict candidates and
provenances; V5 is extractive. No panel or model majority establishes truth.
No additional model calls are added by graph building or synthesis.

Seven-state question results are separate from legacy human/coarse AI judgments.
No old yes/no aggregation consumes them. The 126 draft questions are accounted
for as BLOCKED_APPROVAL or HUMAN_REQUIRED. Eleven versioned method drafts remain
inactive. No grade, normative quota or automatic K.o. assessment is introduced.

The scientific evidence projection uses the same server-side release gate as
comparison. Live hash-chain, graph and scientific-snapshot checks supplement the
existing document/catalog/independent-snapshot validation. Evidence precedes an
explicitly selected delta view. Reference access stays local and rights/version/
scope bound; an unavailable original is not semantically verified.

Reconsider these decisions after official rubric/method approvals, representative
expert annotations and measured scientific benefit. Tests establish software
behavior; they do not establish university acceptance or scientific validity.
