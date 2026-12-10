# Professor feedback delivery status

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Konsolidierter Lieferstand: Kriterienvorbereitung, freigegebene Erwartungen, sichere Vorabansicht sowie Kalibrierungs-/Mehrgutachterverträge sind technisch integriert. Reale Modell- und Fachvalidierung fehlen weiterhin.
<!-- /documentation-review -->

Reconciled against the repository on 2026-12-10. This table describes implemented
software and remaining evidence, not stakeholder approval. The initial
[gap analysis](professor_feedback_gap.md) remains a historical baseline.
The original project slides, primary meeting record and approved detailed rubric
are not available; OFF/G identifiers are inherited mappings, not newly confirmed requirements.

| Backlog | Delivered in the current code | Remaining / blocked |
|---|---|---|
| INF-1 | Pinned local transport, exact university HTTPS host/IP/TLS controls and standalone university Compose configuration | University identity/network/storage acceptance; UNIVERSITY_SECURE deliberately refuses startup |
| INF-2 | Registry provenance, artifact and license/security gates; separate provisioning; optional vLLM 0.34.0 and Magnitude 0.3.8 PUBLIC adapters with reviewed snapshots, standalone Compose stacks and bounded model queue | Actual model approvals, successful real-model runs, real GPU/network/cache acceptance for both optional engines |
| RUB-1 | Versioned PA1/PA2/BA examples, bounded candidate importer, cohort-specific Mosbach candidates and conflict handling | Authoritative catalog, Palleduhn original, validity and independent institutional promotion |
| RUB-2 | Structured understanding, approved versioned expectations, profile/scope hashes and a safe pre-review standards view; explicit applicability with abstention | Authorized interpretations, level-specific original sources and real expert anchors |
| MVP-1 | Separate volatile assessment store, ACL checks, immutable human first release, safe list/status projections and server embargo | Real university identities, tenant isolation, durable audit/storage and recovery |
| MVP-2 | Mandatory coverage, scoped context retrieval, semantic specialist proposals, bounded adversarial review, neutral comparison, feedback, human decisions and deterministic final draft | Measured academic value, private-document acceptance, authorized RESTRICTED discussion |
| SEC-1 | PDF preflight/worker limits, injection indicators, owner/tool/model scope, IFC, request/response bounds, quarantine and human security decisions | Complete OS parser sandbox, OCR/image attack coverage, target-host/SSO/organizational release |
| Routine checks | Offline bibliography/identifier checks, formal candidates, conservative numeric comparisons and method-bound reproducibility questions | Reliable visual extraction, complete source corpus, active official rules and expert validation |
| Reviewer productivity | Local finding groups, original evidence, reviewer questions, versioned notes and explicitly measured review sessions | Validated usefulness, attention/time-savings evidence and real expert references |
| Frontend | Dashboard, guided creation, case list, criteria/document/finding workspace, source and Mosbach views, model/security/system pages, protected original PDF and TXT/Markdown export | Evaluation-report API, assessment-agent live events, synchronized PDF geometry, full accessibility acceptance |
| EVAL-1/2 | CLI A–E lab, paired variants/ablations, reference interfaces, model benchmark `synthetic-capabilities.v4` (mock/Ollama/vLLM) with bounded parallelism, parallelism grid, latency percentiles and optional stream metrics | Real-model results, exact TTFT, per-model peaks, human quality/bias study |
| DOC-1 | Source register, ADRs, architecture, workflow and security docs, risks and current validation record | Full systematic literature review and actual stakeholder decisions |
| RES-1 | Offline public provider adapters, SQLite/FTS5 snapshots, controlled library exports and separate public dataset sync | Document-derived online research, private institutional index, approved query service |
| SCORE-1 | Disabled at startup and output boundaries; no model grades or target-grade optimizer | Approved scales, policy decision and defensible implementation |

The default is DEVELOPMENT with in-process mock inference. A separately configured
local pilot may process registered synthetic/reviewed-public PDFs through approved
Ollama artifacts or, optionally, one approved vLLM snapshot (architecture A only).
That exception does not admit confidential student work.
Source parsing and proposal existence never establish academic truth.

Historical software evidence: **1095 tests, 86.52% combined coverage** after the frontend
engine-label fix on 2026-11-29; the preceding vLLM integration run had 1090 tests and
86.51% (mock and HTTP-mock tests only; no GPU inference). Earlier runs: 1026 tests (Magnitude feasibility, 2026-11-29), 1005 tests
(human-first, 2026-11-28), 956 tests (reviewer-tool refinement, 2026-11-28).
Local image builds, mock container E2E and browser checks refer to the earlier
frontend iteration; they were not rerun for these changes.
Current complete-suite results are maintained in the linked validation record instead
of copied into every status table. Markdown navigation is now checked in Code Quality.
[Validation](../validation.md) · [Frontend limitations](../frontend/limitations.md) ·
[Production blockers](../security/production_readiness.md)
