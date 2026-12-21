# Anforderungen und Testzuordnung

## ThesisHounds 2.0 · Stand 13.12.2026

Baseline: commit `bfa9505c9e4024e336db65117742a72cf3a0bc9c`, 1297 passing tests.
Current checks are recorded in [validation](../validation.md). I = implemented
software; P = partial; F = subject/organizational approval pending; O = optional.
Paths below are actual repository paths, not target-concept guesses.

PDF import (15.12.2026): `assessments/pdf_import.py` extends the existing workflow,
`pdf_worker.py` provides bounded real extraction and page progress, and
`frontend/pdf_import.py` provides explicit preview/adoption. Program/cohort proposal
(17.12.2026): `assessments/study_detection.py`, evidence
`tests/unit/test_study_detection.py` and `tests/integration/test_pdf_study_detection.py`;
form display/correction and server-side confirmation at adoption are still open. Software evidence:
`tests/unit/test_pdf_import.py`, `tests/integration/test_pdf_import.py`,
`tests/integration/test_pdf_import_frontend.py`,
`tests/security/test_pdf_import_boundaries.py`. I: PA1/PA2/BA test uploads,
all-page/chunk accounting, errors/retry/ACL/erasure and human-first gates.
P/F: OCR, verified visual extraction, partial-adoption policy, authenticated private
operation and complete encrypted restart recovery remain unavailable/unapproved.
Original/offset links last for the volatile case lifetime, not a production archive.

Reviewer feedback and catalog import (SCRUM-61): `HumanReviewSubmission.feedback`
(free text per review-form section 1–4), `assessments/catalog_import.py` (deterministic
PDF/DOCX extraction, matching and edits), `assessments/catalog_draft_workflow.py`
(per-case DRAFT inside the existing workflow) and `frontend/catalog_import.py`.
Software evidence: `tests/unit/test_catalog_import.py`,
`tests/integration/test_reviewer_feedback.py`,
`tests/integration/test_reviewer_feedback_ui.py`,
`tests/security/test_catalog_import_boundaries.py`. I: feedback without import, frozen
snapshot, PDF/DOCX drafts, flags, ID/human-question preservation, bad files and AI
separation. F: activation of an imported catalog requires accountable subject approval.

The dependency audit also led to removal of the unused LangGraph wrapper and its
orjson/LangSmith/SDK tree. `core/orchestrator.py` preserves its fixed sequence in
Python; `test_json_dependency_boundary.py` tests the clean dependency boundary.
Details: [ADR 012](../decisions/012-remove-unused-langgraph-json-dependencies.md).

| Request | Actual implementation / reuse | Status and remaining work | Test evidence |
|---|---|---|---|
| 1 Evidence Graph | `assessments/evidence_graph.py:build_graph/enrich_graph` | I text graph; P semantic/layout completeness | `test_thesishounds2_contracts.py` |
| 2 Common evidence | Existing extraction/LocalContextIndex; graph passed to independent reviewer | I common version and claim reuse; no repeated model extraction | same; scientific workflow |
| 3 Finding contract | `contracts.py:UnifiedFinding`, `verification.py` projection | I; legacy raw findings retained separately | contracts, workflow |
| 4 Orchestrator | Existing reviewer/planner/ExecutionEngine; `evidence_store.py` jobs | P root integration and library leases/DAG; complete recovery pending | store ORCH-03/04 |
| 5 DHBW framework | Original YAML and `catalog.py:ScientificCatalog` | I identity/disposition; F official execution/thresholds | CAT-01 |
| 6 Seven answers | `contracts.py:Answer/QuestionResult`, conservative legacy mapping | I contract; no silent old aggregation | CAT-02/DATA-01 |
| 7 Three dimensions | `QuestionResult.dimension`, method check dimensions | I metadata/validation; F per-question rules | contract tests |
| 8 Method framework | `methods.py`, `config/method_profiles/` | I 11 drafts/activation gate; F normative use | ORCH-01/02 |
| 9 Four tracks | Existing scientific prompts/consistency, citations and numerical checks | P evidence-bound candidates; expert validation absent | scientific reasoning/evidence tests |
| 10 Research Alignment | Existing relationship/claim checks, shared graph | P candidates, no expert truth proof | scientific reasoning tests |
| 11 Reproducibility | Existing method-bound report, draft profiles | P documented questions, not code execution | reviewer intelligence tests |
| 12 Citation Integrity | Existing offline citation checks; `knowledge/reference_library.py` | P original passage contract; F licensed originals/semantic review | reference tests, offline source tests |
| 13 Contribution | Existing claim types/prompts and contribution questions | P bounded interpretation, no global novelty claim | scientific reasoning tests |
| 14 Validity | Existing method concerns and draft method checks | P questions; F expert applicability | methods/scientific tests |
| 15 Cross-finding | `verification.py` exact dedup/provenance/conflict candidates | I exact grouping; P semantic causes | VER-02/03 |
| 16 Five stages | `verification.py:scientific_review` | I conservative V1–V5 records; V2/V3 reuse existing review; O panel | VER-01 through VER-05 |
| 17 Reference Library | `knowledge/reference_library.py`, existing source/approval types | I local envelope/gates; F populated curated corpus | references SEC-06 |
| 18 Cockpit | Existing Explorer/PDF; new scientific panel, opt-in delta | I text/counter/coverage; P synchronized PDF geometry/accessibility | workflow and frontend tests |
| 19 Human ledger | Existing ledger/revisions; live validation and SQL mirror | I volatile version/history; F archival identity/storage | UI-02/03, store tests |
| 20 Evaluation | Existing lab/metrics, new dataset governance and graph projection | I technical runner; F real references/studies/release thresholds | EVAL-01/02, advanced evaluation |
| 21 Security | Existing ACL/embargo/IFC; new scientific integrity boundary | I synthetic software; F production identity/encryption/host | full security suite |
| 22 Resources/restart | Existing call/token/time/semaphore controls; job lease library | P bounded library retry; complete live case recovery blocked | execution/gateway/store tests |
| 23 Tests | Existing pytest Unit/Integration/Security/AppTest/mock HTTP E2E plus 2.0 cases | I automated regressions; Docker/GPU/real-host evidence separate | validation record |

Symbols without a package prefix are under `backend/app/assessments/`.
No row claims stakeholder approval or scientific validity. Current implementation
details and P0–P4 boundaries: [delivery status](../architecture/implementation_status.md).

### Minimum matrix mapping

| Supplied ID | Executable coverage / limit |
|---|---|
| SEC-01 | `test_human_first_policy.py:test_complete_embargo_route_sweep`, new scientific boundary test |
| SEC-02 | new store cross-case/FK and scientific ACL tests; existing evidence explorer |
| SEC-03 | human-first invalid/mutated snapshots and new scientific/ledger mutation tests |
| SEC-04 | human-first parallel release and revision tests; atomic store claim/ledger tests; multi-worker case recovery unsupported |
| SEC-05 | existing injection controls/PDF preflight/security workflow tests; full visual/OCR host acceptance pending |
| SEC-06 | new local reference denial plus existing egress/academic privacy tests |
| SEC-07 | new MANUAL_ONLY zero graph/job/call E2E and existing finalization sweep |
| SEC-08 | new restart-denies-old-ID test; file job recovery tested separately, complete case recovery not delivered |
| DATA-01 | additive old-table preservation/rollback test and conservative legacy-answer mapping; original live case store was volatile |
| DATA-02 | graph anchor/version/reference validation and invalid quote audit-only test |
| DATA-03 | new incomplete-extraction NOT_VERIFIABLE test and existing complex-object tests |
| DATA-04 | graph document version mismatch; existing changed snapshot refusal; revision creates a new case rather than silently mutating jobs |
| CAT-01 | new PA1/PA2/BA 4/18/126 tests and 13 HUMAN_REQUIRED checks |
| CAT-02 | parameterized seven-state evidence/absence/N/A contract tests |
| ORCH-01 | draft profile/mention tests and existing semantic planning tests |
| ORCH-02 | synthetic approved ML/interview shared-check dedup test; shipped profiles stay DRAFT |
| ORCH-03 | two-connection atomic claim, lease expiry, stale worker and idempotent finish tests |
| ORCH-04 | bounded retry/deadline/dependency failure and PARTIAL coverage tests; live partial release disabled |
| VER-01 | exact quote cannot verify interpretation; existing adversarial disagreement tests |
| VER-02 | counterevidence survives challenged review and conflicting findings |
| VER-03 | exact duplicate groups retain both module provenances |
| VER-04 | low-certainty output is OPEN_QUESTION; no factual error promotion |
| VER-05 | extractive synthesis references only existing verified-stage findings |
| UI-01 | protected scientific projection precedes delta, checkbox defaults false; existing no-default-adoption UI tests |
| UI-02 | existing concurrent revision UI/API tests; new SQL hash/revision test |
| UI-03 | manual E2E and existing deterministic draft/finalization tests |
| EVAL-01 | existing synthetic academic/adversarial minimal fixtures; exact matching benchmarks; no real-model accuracy claim |
| EVAL-02 | frozen-test tuning rejection, split leakage, label mutation and manifest-bound lab checks |

Full test paths use `tests/unit/`, `tests/integration/` and `tests/security/`;
new modules are named `test_thesishounds2_*`. Matrix IDs describe scope, not a
claim that a test replaces OS/network, scientific or institutional acceptance.
