# Technische Verträge – Zielentwurf, an Repository anzupassen

## Persistenz
Alle fallbezogenen Tabellen besitzen case_id; zusammengesetzte Fremdschlüssel oder äquivalente geprüfte Isolation verhindern Querverweise zwischen Fällen. IDs nach Repository-Konvention. UTC-Zeitstempel. Versionshashes über kanonisch serialisierte Daten; keine Hashes als Ersatz für Autorisierung.

| Entität | Pflichtfelder / Constraints |
|---|---|
| document_version | id, case_id, sha256, storage_ref, created_at; immutable |
| extraction_run | id, document_version_id, parser_version, quality_report, status |
| source_span | id, extraction_run_id, page_index, printed_label?, start?, end?, bbox?, exact_text?, object_hash?, quality; Offset gegen versionierten Text; mindestens ein prüfbarer Anker |
| graph_version | id, extraction_run_id, schema_version, input_hash, sealed_at |
| entity | id, graph_version_id, type, attributes, evidence_ids, provenance |
| relation | id, graph_version_id, from_id, to_id, type, status, evidence_ids, provenance; beide Enden gleicher Graph |
| review_job | id, run_id, module_id, input_hash, idempotency_key unique, dependencies, mandatory, state, attempts, deadline, reason |
| question_result | run_id, question_id, dimension, applicability, answer, search_scope, extraction_quality, absence_reason, evidence_ids, rule_version |
| finding | id, run_id, version, criterion_ids, layer, module, kind, description, rationale, impact, relevance, certainty, uncertainties, applicability, verification_status, versions |
| finding_evidence | finding_id/version, span_id oder reference_span_id, role PRIMARY/COUNTER, rationale |
| finding_relation | from_finding_version, to_finding_version, type DUPLICATES/CONTRADICTS/REFINES/SUPPORTS |
| verification_event | id, finding_version, stage, outcome, verifier_version, input_hash, reason, timestamp; append-only |
| coverage | run_id, question/module_id, required, disposition, reason, job_id? |
| reference_version | id, type, bibliographic_metadata, license, approval, scope, revision, review_due |
| decision_event | id, case_id, expected_revision, actor, action, rationale, finding_version?, previous_hash, timestamp; append-only |

## Zustände
```text
Answer = FULFILLED | PARTIAL | NOT_FULFILLED | CONTRADICTORY | UNCLEAR | NOT_APPLICABLE | NOT_VERIFIABLE
Job = QUEUED | RUNNING | SUCCEEDED | FAILED | SKIPPED | NOT_APPLICABLE
FindingKind = STRENGTH | CRITICISM | QUESTION | OBSERVATION
Relevance = LOW | MEDIUM | HIGH
Certainty = LOW | MEDIUM | HIGH
Verification = PENDING | SUPPORTED | CHALLENGED | UNRESOLVED | INVALID | NOT_VERIFIABLE
Method = MENTIONED | PLANNED | APPLIED | PARTIAL | COMBINED | IMPLICIT
Human = DRAFT | FROZEN
AI = NOT_REQUESTED | QUEUED | RUNNING | COMPLETED_EMBARGOED | PARTIAL_EMBARGOED | FAILED
Release = LOCKED | UNLOCKED
```
Orthogonale Zustände statt einer globalen Enum, die parallele Zweige vermischt. Finalisierung separat; MANUAL_ONLY: AI=NOT_REQUESTED, kein KI-Snapshot nötig. Keine KI-Freigabe in MANUAL_ONLY. Bei unzureichender Extraktion NOT_VERIFIABLE, bei erfolgloser Suche UNCLEAR, NOT_FULFILLED nur bei begründeter negativer Feststellung. N/A benötigt Regel und Grund. MENSCH als HUMAN_REQUIRED in Coverage, kein KI-Answer.

## Schnittstellen (Pseudocode, keine Behauptung bestehender Signaturen)
```python
extract(document_version) -> ExtractionBundle
build_graph(bundle) -> GraphVersion
plan(graph_version, catalog_version, method_registry, budget) -> JobPlan
run_module(module_id, read_only_context) -> FindingBundle
verify_stage(stage, finding_bundle, read_only_context) -> VerificationEvents
seal(run_id) -> ImmutableAISnapshot
freeze(case_id, human_draft, expected_revision) -> ImmutableHumanSnapshot
release(case_id, human_snapshot_id, ai_snapshot_id, actor, consent) -> ReleaseRecord
append_decision(case_id, expected_revision, decision, actor) -> DecisionEvent
```
LLM-Ausgaben streng anhand vorhandener Pydantic/JSON-Schemas validieren; unbekannte IDs, Fremdfall-Spans und erfundene Kriterien ablehnen. Keine direkte Persistenz ungeprüfter Modellausgaben. Modulkontext enthält keine menschlichen Bewertungsdaten. Versionsmanifest enthält Dokument, Katalog, Graph/Extraktor, Modell, Prompt, Regeln, Methodenprofile und Referenzbibliothek.

## API und Freigabe
Verwende bestehende Routen statt doppelte Endpunkte. Kandidaten: POST assessments, POST human-review, POST release, GET comparison/findings/evidence/coverage/provenance, POST decisions, GET draft, POST finalize. Alle KI-Lesewege prüfen dieselbe serverseitige Policy. Vor Freigabe nur neutrale Statusinformationen ohne Befundanzahl oder Relevanzindikatoren. 409 bei Versionskonflikt, 403/404 nach bestehender Nichtoffenlegungsstrategie. Freigabe und Snapshotprüfung in einer Transaktion. Keine Freigabe durch UI-Flag, Client-Parameter oder Wiederanlauf. Entscheidungsversion muss zum autorisierten Snapshot gehören.

## Orchestrator und Verifikation
DAG: extract → graph → plan → S1/S2 → V1 → V2 → selektiv V3 → V4 → V5 → seal. Nachprüfungen bounded, neue Belege zurück zu V1/V2. Idempotency-Key bindet Fall, Versionen, Modul und Inputhash. Atomarer Claim/Lease für Jobs; Wiederanlauf nach Timeout nach bestehendem Worker-Modell. Pflichtausfall ergibt PARTIAL. V4 dedupliziert unter Erhalt aller Provenienzen, Konflikte bleiben sichtbar. INVALID nur geschütztes Prüfprotokoll; offene Befunde neutral darstellen.

## Methodenprofil-Schema
id, version, approval_status, detection_signals, exclusion_signals, prerequisites, checks[], exceptions[], applicable_work_types[], criterion_ids[], reference_ids[], test_cases[]. Je Check: id, dimension, required_evidence_types, trigger, rule_or_module, expected_output. Keine unbestätigten normativen Grenzwerte aktivieren. Fachliche Freigabe getrennt vom technischen Implementierungsstatus.
