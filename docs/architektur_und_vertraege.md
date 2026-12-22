# Technische Architektur, Verträge, Frontend und REST-API

> **Dokumentstatus:** Kanonische technische Referenz (**IST-Codebestand Stand 21.12.2026**, App-Version `0.2.0`, Branch `feature/qualitaetsfilter-gates-fliesstext` auf `793a460`).
> Konzeptionelles Zielbild (**SOLL**, Gesamtkonzept v1.3, 11.12.2026): [Gesamtkonzept](gesamtkonzept.md) · [Interaktiver Workflow](gesamtkonzept_workflow.html).
> Laufender Liefer- und Messstand: [Status & Validierung](status_und_validierung.md) · [Sicherheit & Datenschutz](sicherheit_und_datenschutz.md) · [Setup & Betrieb](setup_und_betrieb.md) · [Entscheidungen & Offene Fragen](entscheidungen_und_offene_fragen.md).

Dieses Dokument konsolidiert die technische Systemarchitektur, alle serverseitigen Zustands-, Embargo-, Ledger-, Kontext-, Verifikations- und Planungsverträge sowie die Streamlit-Oberfläche und den vollständigen REST-API-Vertrag. Alle Aussagen trennen strikt zwischen tatsächlich implementiertem **IST-Code** und dem **SOLL-Zielbild (Gesamtkonzept v1.3)**.

---

## 1. System- und Datenfluss-Architektur (IST)

ThesisHounds ist ein modularer Python-Monolith (Python 3.12) mit **FastAPI** als alleiniger Sicherheits-, Zustands- und Policy-Instanz sowie **Streamlit** als zustandsloser Bedienoberfläche ohne Node-/React-Buildkette.

### 1.1 Kernprinzipien & Verbindliche Grenzen

- **Ein Workflow, ein Gateway:** `AssessmentWorkflow` koordiniert alle unabhängigen Begutachtungen; `LLMGateway` bündelt Policy, Routing, Budget-/Tokenreservierung, Admission-Queue und Provider-Transport. Es existieren kein zweiter Fallstore, kein zweiter Modelltransport, kein externes Agenten-Framework und keine Bewertungs-/Noten-Engine (siehe [AGENTS.md](../AGENTS.md)).
- **Reine Python-Ausführung ohne LangGraph (ADR-012):** Die 7 Legacy-Operationen in `backend/app/core/orchestrator.py` laufen seit 12.12.2026 direkt in Python. `langgraph`, `langgraph-sdk`, `langsmith` und das davon gezogene `orjson 3.13.0` (4 ungepatchte Advisories `PYSEC-2026-4403..4406`) wurden vollständig entfernt (siehe [Entscheidungen & Offene Fragen](entscheidungen_und_offene_fragen.md)). Auch das Zielbild (Gesamtkonzept v1.3) wird ausschließlich in reinem Python innerhalb von `AssessmentWorkflow` + `LLMGateway` umgesetzt.
- **Shared Evidence Graph (ohne Neo4j / ohne Broker):** `backend/app/assessments/evidence_graph.py` erzeugt per `build_graph` aus dem extrahierten Originaltext exakte versionierte Textspannen und Strukturkandidaten (`OBSERVED`). `enrich_graph` (für Kriterien-Claims) und `enrich_graph_with_s2` (für typisierte `S2GraphEdge`-Kanten `SUPPORTS`/`CONTRADICTS`/`LIMITS`/`USES` aus Schicht 2) erzeugen jeweils eine neue unveränderliche Graphversion ohne erneute Extraktion und ohne zusätzliche LLM-Aufrufe; semantische Kanten bleiben stets an verifizierten Spans verankert und `INFERRED`.
- **SQLite `EvidenceStore` (`:memory:` flüchtig, Einzelprozess):** `backend/app/assessments/evidence_store.py` wendet beim Start die additive, transaktionale Migration `backend/app/assessments/migrations/001_evidence.sql` im flüchtigen In-Memory-SQLite-Store an:
  - **7 Tabellen:** `graph_version`, `source_span`, `entity` (mit Index `entity_type`), `relation`, `review_job`, `verification_event`, `decision_event`.
  - **Fall-Isolation:** Zusammengesetzte Fremdschlüssel `(case_id, ...)` und `ON DELETE CASCADE` verhindern fallübergreifende Zugriffe; `review_job` unterstützt atomare Leases (`claim_token`, `lease_until`) und eindeutige `idempotency_key`s.
  - **Unveränderlichkeit:** Sechs `BEFORE UPDATE`-Trigger (`immutable_graph`, `immutable_span`, `immutable_entity`, `immutable_relation`, `immutable_verification`, `immutable_decision`) weisen Mutationen ab.
  - **Betriebsgrenzen:** Im Live-Betrieb ist der gesamte Fall- und SQLite-Store **flüchtig (`:memory:`)** — ein Backend-Neustart löscht alle aktiven Fälle und Freigaben. Dateibasierte SQLite-Tests prüfen Migrationen, Rollbacks, Leases und Idempotenz, belegen aber keine verschlüsselte Produktions-Recovery oder revisionssichere Archivierung. Es darf **genau ein Uvicorn-Worker** laufen (kein Multi-Worker-/Replikatbetrieb).

### 1.2 IST-Datenfluss (Code-Realität vs. SOLL)

```mermaid
flowchart LR
  Intake["Bestätigtes Dokument & Profil"] --> Human["Unabhängige menschliche Erstbewertung"]
  Intake --> Extract["Geschützte Extraktion & LocalContextIndex"]
  Extract --> Graph["Versionierter EvidenceGraph (SQLite :memory:)"]
  Graph --> Plan["AISecondReviewer, Planner & lokale Prüfmodule"]
  Graph -->|"automatisch (enable_s2_agents, Default AN)"| S2["Schicht 2: 4 Spuren / 9 Agenten (eigenes Budget)"]
  S2 --> Funnel["Gate 1 → Gate 2a/2b → Standardregel → Gate 3 (CT-03)"]
  Plan --> Funnel
  Plan --> V1["Quality Gate (1–3) & V1 Anker"]
  V1 --> V23["Blind Review, NLI & V2/V3 Gegenprüfung"]
  V23 --> V4["V4 Exakte Dubletten & Konflikte"]
  V4 --> V5["V5 Extraktive Synthese (0 extra LLM-Calls)"]
  V5 --> S1["Schicht 1 (optional, eigenes Budget)"]
  S1 --> Seal["KI-Snapshot unter Embargo"]
  Human --> Freeze["Unveränderlicher HUMAN_INITIAL_REVIEW"]
  Seal --> Gate{"AssessmentWorkflow.released()"}
  Freeze --> Gate
  Gate --> Evidence["Belege & Gegenbelege (Delta opt-in)"]
  Evidence --> Ledger["Human Decision Ledger & deterministischer Entwurf"]
  Intake -->|"MANUAL_ONLY (0 KI-Jobs/-Calls)"| Human
```

### Schnittstellen der qualitativen Prüfung

- **P1 und Schicht 2.** AssessmentWorkflow erzeugt die erste Graphversion und liest in assessments/research_core.py die expliziten Deklarationen zu Problem, Ziel, Haupt- und Teilfragen sowie Abgrenzung. Der Agentenpfad nutzt diese Spannen oder einen gekennzeichneten Einleitungsauszug. Er erhält weder menschliche Eingaben noch Antworten der Schicht 1. Maskierung erhält die Zeichenpositionen. Geprüfte Zitate müssen auch im Original stimmen.
- **Planung.** In D und E startet die semantische Diagnose unabhängig vom Ergebnis der Pflichtprüfung. Ihr einzelner Aufruf belastet das S2-Budget. Die Legacy-Prüfung kann bei Eskalation dieselbe Diagnose nutzen. Bei deaktivierter Schicht 2 bleibt ihr bisheriger Ablauf erhalten. Die Vergleichsarchitekturen A bis C bleiben unverändert.
- **S3 und P4.** S2Run enthält pro Befund die Eingabedaten S3RawFinding und eine daraus erzeugte Ansicht UnifiedFinding v2 im Zustand RAW. Gemeinsame Schlüssel sind finding_id, module, kind und criterion_ids. Beide Relevanzfelder der Rohansicht bleiben leer. Gate 1 prüft die Fundstellen unabhängig, trennt Gegenbelege und berechnet die Relevanz. severity_source unterscheidet Profilwerte von der technischen Voreinstellung INFO. Lokale Literaturkandidaten haben snapshotgebundene IDs. Die Identität eines Kandidaten belegt keine Pflicht zur Zitation.
- **S4 und S5.** Die Methodenliste kommt aus MethodRegistry. CockpitFilterPackage.s2_artifacts bündelt Belegkarte, Abdeckung der Forschungsfragen, Fadenkarte, Methoden-Memo, Literaturinformationen und Agentenstatus. Rohartefakte sind Prüfmaterial. Für die Übernahme gelten ausschließlich die nach P4 zulässigen IDs. Beide Ansichten bleiben an released() und den wissenschaftlichen Snapshot gebunden.
- **Graph und CT-03.** Die Belegkarte setzt keine S1-Antwort. Gate 3 verknüpft kritische Einträge nur mit einem zugelassenen Claim-Befund derselben ID, desselben Status und derselben Fundstelle. Gedeckte Einträge ohne Kritik bleiben als separat nachgeprüfte Belege möglich. Der Workflow schreibt geeignete Kanten nach der Filterung in eine neue Graphversion. Die ursprüngliche Fassung bleibt unverändert.
- **Betriebsgrenzen.** Ein gescheiterter Agent verwirft seine Kanten. Zeit-, Budget-, Parser- und Extraktionsprobleme erscheinen im Laufbericht. Ein lokaler Modelllauf trägt bis zur gesonderten Validierung UNVALIDATED. Der Literatur-Gateway bleibt gesperrt. DRAFT-Profile und eine nicht freigegebene Aktualitätsschwelle bleiben inaktiv.

*Abgrenzung zum Zielbild:* Die Zielarchitektur nach Gesamtkonzept v1.3 (Schicht 1 über alle 126 DHBW-Prüffragen + Palleduhn/Betreuer-Preset, Schicht 2 mit 4 Spuren / 9 Agenten, 3 Gates inkl. Gate-2a-Semantikprüfung und Gate-3-Panel/Kolloquium sowie KI-Fließtext-Entwurf nach Entscheidung) ist im [Gesamtkonzept](gesamtkonzept.md) inkl. vollständiger 14-Punkte-IST/SOLL-Abgleichtabelle dokumentiert.

### 1.3 Backend-Komponentenübersicht (`backend/app/`)

| Komponente | Verantwortung (IST) |
|---|---|
| `main.py` | FastAPI-App-Factory, Lifespan, `PinnedInferenceTransport`, Security-Header-Middleware, `RequestBodyLimitMiddleware`, Sanitizing-Exception-Handler, `/health`, `/api/v1/security/status`. |
| `api/assessments.py` | Alle 62 fallbezogenen und Konfigurations-Routen unter `/api/v1/assessments` (inkl. S4 `GET /methods`, `GET /s2-results`, `GET /quality-filter`, `GET/POST /prose-draft`, `POST /prose-draft/revisions`, Schicht-1-Routen `/s1-results`, `/human-questions`, `/human-aids`) mit strikten Pydantic-Antwortmodellen. |
| `api/routes.py`, `api/control.py`, `api/hpc.py` | Basis-/Providerstatus, Legacy-Steuerung (`/runs`, `/agents`, `/system/resources`) und HPC-Batch-Router (`/api/v1/hpc/*`). |
| `workflows/assessment_workflow.py` | Zentrale Fallsteuerung: Anlage, ACL, Zustandsübergänge, Freeze, `released()`-Embargo, Ledger, Entwurf, Finalisierung, TTL/Löschung. |
| `assessments/record.py`, `state.py`, `integrity.py` | Kopierbare Fall-Records, orthogonale Zustandsmaschinen, Bindungs- und Live-Integritätsprüfungen. |
| `assessments/contracts.py`, `finding_interfaces.py`, `verification.py` | `UnifiedFinding` (`unified-finding.v1`/`v2` mit getrennter `scientific_relevance` und 5-stufiger `evidence_certainty`), `FindingState`-Zustandsmaschine, `QuestionResult` (`question-result.v1`, 7-Stufen-`Answer`), `VersionManifest` (9 Felder), `VerificationEvent`, S3-/S5-Verträge (`S3RawFinding`, `S1GateReport`, `CockpitFilterPackage`, `ProseDraftPayload`) sowie konservative V1–V5-Projektion. |
| `assessments/relevance_rules.py`, `gate1.py`, `gate2.py`, `gate3.py`, `standard_rule_bridge.py`, `quality_funnel.py`, `prose_drafter.py` | 3-Gate-Qualitätsfilter (Gate 1 Python + `relevance-rules.v3` → Gate 2a/2b herstellerverschiedener Skeptiker → Post-Gate-Standardregel mit `show_tendency` AUS → Gate 3 Cross-Finding, CT-03, Block-Karten 1–4, 5–10 Kolloquiums-Fragen, optionales Panel Default AUS), Abfangquoten-Metriken (`compute_funnel_metrics`) sowie Post-Ledger-Fließtext-Entwurf; `report.py` filtert zusätzlich vom Qualitätsfilter verworfene Befunde (ADR-013). |
| `assessments/evidence_graph.py`, `evidence_store.py`, `migrations/001_evidence.sql` | Versionierter Evidenzgraph (`build_graph`/`enrich_graph`/`enrich_graph_with_s2`), relationaler SQLite-Evidenzspeicher, atomare Job-Claims/Leases, `decision_event`-Spiegel. |
| `assessments/catalog.py`, `methods.py` | DHBW-Katalogidentität (`4/18/126`: 13 `HUMAN_REQUIRED`, ohne Schicht-1-Lauf 113 `BLOCKED_APPROVAL`; mit Lauf `REVIEWED` bzw. `NOT_RUN` bei gescheitertem Aufruf) und `MethodRegistry` (**18 vereinheitlichte `DRAFT`-Profile** unter `config/method_profiles/` inkl. `severity` je Checkpunkt und Konzept-Metadaten, ausgeliefert über S4 `GET /api/v1/assessments/methods`). |
| `assessments/s1_executor.py`, `s1_gate.py`, `s1_handlers.py`, `s1_doc_handlers.py`, `s1_source_handlers.py`, `s1_text_handlers.py`, `s1_checks.py`, `s1_subchecks.py`, `standard_rule.py` | Schicht 1 (Entwurf, `ENABLE_S1_EXECUTOR`, Default aus): 113 automatisierbare Katalogfragen, 31 Regel-Handler, KI-Fragen gebündelt je Kriterium mit Text aus den per Überschrift erkannten Suchbereichen. Pro Aufruf werden höchstens 12.000 Textzeichen ausgewählt. Bei bekanntem Modellfenster prüft der Executor die serialisierte Anfrage einschließlich Seitenlisten, Schema und Antwortreserve. Bei Platzmangel berechnet er Ausschnitte, Seiten und Abdeckung gemeinsam neu. Bleibt im Modellfenster kein Platz für Dokumenttext, entfällt der Aufruf (`BUDGET_EXHAUSTED`, Abdeckung `NOT_RUN`). Fehlende Kapitel oder Seiten bleiben davon getrennt (`CONTEXT_INCOMPLETE`). Ein begründetes „nein“ ohne Zitat setzt die vollständige Übermittlung des abgegrenzten Suchbereichs bzw. der vorgesehenen Stichprobe voraus. Gate 1 (Zitat aus dem Suchbereich der Frage, Normalisierung, max. drei Sätze) in Python; Gate 2 (`s1_gate.py`, zweites Modell eines anderen Herstellers, eigenes Budget): 2a prüft blind, ob das Zitat jeder erfüllten Modellantwort (Exzellenz- und Kernfrage; ein Zitat belegt nur den Ort) die Aussage trägt (plus NLI-Flags), 2b sucht Gegenbelege zu nicht erfüllten Kernfragen im Rest der Arbeit; Gate 2 (`s1-gate2.v3`) kann nur bestätigen oder herabstufen. Bei einem fehlgeschlagenen Aufruf oder einer fehlenden oder mehrfach gelieferten Antwort bleibt die betroffene Frage `PENDING` und zählt nicht in der Standardregel. Gate 2b verteilt bis zu 12.000 Zeichen gleichmäßig über die verfügbaren Kapitel und verteilt ungenutzte Anteile kurzer Kapitel weiter. Die Auswahl berücksichtigt die serialisierte Anfrage und die Antwortreserve. Ein Gegenbeleg muss innerhalb der tatsächlich übermittelten Ausschnitte liegen. Passt kein Resttext ins Modellfenster, bleibt die Prüfung ausstehend. Danach Standardregel ohne I/O, ohne Punkte, Tendenz nur hinter `show_tendency`. |
| `assessments/ai_review.py`, `rubric_understanding.py`, `quality_gate.py`, `independent_verification.py`, `counter_evidence.py`, `error_taxonomy.py` | Kriteriumsweiser Zweitreview, `AcademicContext`, 10-stufiges Quality Gate, blinde Gegenprüfung, 6-stufige Absenz-Taxonomie, 13 wissenschaftliche Fehlerklassen. |
| `assessments/scientific_consistency.py`, `adversarial_verification.py`, `report.py` | Wissenschaftliche Claims/Relationen, begrenzte Gegenprüfung, deterministischer Bericht (`human-confirmed-report.v1`). |
| agents/s2/ | Vier Spuren mit neun Agenten. Argumentation umfasst Claim-Tracing mit bis zu drei Suchrunden und bis zu drei Urteilen je Aussage, sachliche Analyse und Roten Faden. Die beiden letzten nutzen dieselbe Kapitellesung aus `reading.py`. Der Methoden-Advocatus verwendet den bestehenden Planner. Zahlenkonsistenz und Stärken bilden die dritte Spur. Die Literaturspur prüft Aktualität und Pflichtliteratur offline. Gegenpositionen brauchen einen lokalen Bestand. Der Runner verwendet LLMGateway, ein eigenes Budget und eine maskierte Dokumentkopie. Der Referenz-Dummy gehört nur zur Testschnittstelle. |
| `agents/adaptive_assessment.py`, `agents/academic_review.py`, `assessments/routine_checks.py` | Semantischer Methoden-Planner, lokales Prüfbündel (Wissenschaft, Formalia/Quellen, Sprache, Retrieval, Zitierstil, `numerical_consistency()`). |
| `services/document_intelligence.py`, `context_management.py`, `document_store.py`, `hpc_job_service.py` | Text-/Strukturextraktion mit exakten Offsets, `LocalContextIndex`, Offline-PUBLIC-PDF-Katalog, asynchroner HPC-Subprozess-Wrapper. |
| `llm/gateway.py`, `model_registry.py`, `model_router.py`, `artifacts.py`, `providers/` | Policy-Gateway, deterministischer Router, Manifest-Prüfung, Adapter (`DemoProvider`, `OllamaProvider`, `VLLMProvider`, `MagnitudeProvider`). |
| `security/`, `validation/`, `research/`, `knowledge/`, `evaluation/` | ACL/IFC/Egress/Injection/PDF-Konsistenz, lokales NLI & `numeric_checks`, Offline-Quellen/DOI/ISBN, institutionelle Kandidaten & `reference_library.py`, isoliertes A–E-Evaluationslabor. |

### 1.4 Kern-Datenverträge (`assessments/contracts.py`)

- **7-Stufen-Antwortvertrag (`QuestionResult` / `Answer`):** `FULFILLED`, `PARTIAL`, `NOT_FULFILLED`, `CONTRADICTORY`, `UNCLEAR`, `NOT_APPLICABLE`, `NOT_VERIFIABLE`; kombiniert mit Dimension (`EXISTENCE | QUALITY | CONSISTENCY`), Anwendbarkeit (`APPLICABLE | NOT_APPLICABLE | UNCERTAIN`) und Extraktionsqualität (`SUFFICIENT | INCOMPLETE | UNREADABLE`).
  - *Erzwungene Invarianten:* Unzureichende Extraktion erlaubt nur `NOT_VERIFIABLE`, `NOT_APPLICABLE` oder `UNCLEAR`. `NOT_FULFILLED` verlangt `search_scope`, `absence_reason` und `rule_version` bei `extraction_quality == SUFFICIENT`. `FULFILLED`/`PARTIAL` verlangen `evidence_ids`; `CONTRADICTORY` verlangt `evidence_ids` **und** `counter_evidence_ids`. Legacy-Ja/Nein-Antworten werden konservativ zu `UNCLEAR` migriert und speisen nie still die alte binäre Aggregation.
- **`UnifiedFinding` (`unified-finding.v1` / `unified-finding.v2`, ADR-013):** Trennt strikt **Relevanz** (`scientific_relevance`: `HIGH | MEDIUM | LOW | STRENGTH`, ausschließlich per versionierter Regeltabelle `relevance-rules.v3` in Gate 1 gesetzt; synchronisiert zum Legacy-Feld `relevance`) und **Belegsicherheit** (`evidence_certainty`: `VERIFIED_HARD | VERIFIED_INTERPRETED | CHALLENGED | UNCERTAIN | NOT_ASSESSABLE`, v1-Werte bleiben rückwärtskompatibel und migrierbar), ergänzt `FindingState`-Zustandsübergänge (`RAW` → `GATE1_*` → `GATE2_*` → `SYNTHESIZED`), `question_id`, `block_id`, `primary_evidence[]`, `counter_evidence[]`, `quote_supports_claim`, `panel_consensus`, `provenance[]` und das 9-Feld-`VersionManifest`. `scientific_truth_verified` ist unveränderlich `False`.
- **Orthogonale Zustandsmaschinen:** Menschlicher Fortschritt (`DRAFT | FROZEN`), KI-Ausführung (`NOT_REQUESTED | QUEUED | RUNNING | COMPLETED_EMBARGOED | PARTIAL_EMBARGOED | FAILED`), Freigabe (`LOCKED | UNLOCKED`), Job-Zustand (`QUEUED | RUNNING | SUCCEEDED | FAILED | SKIPPED | NOT_APPLICABLE`) und Befund-Verifikation werden sauber getrennt verwaltet, während öffentliche Kompatibilitätslabels stabil bleiben.

---

## 2. Human-First State Machine & Serverseitiges Embargo

### 2.1 Bestätigte Anlage, Erstbewertung & `MANUAL_ONLY`

- **Bestätigte Bindung (`profile_confirmed: true`):** Bei `POST /api/v1/assessments` bindet der Server Dokumenttext/-metadaten, Katalog/Profil, institutionellen Regelstand, `AcademicContext` und Modus (`AI_ASSISTED` oder `MANUAL_ONLY`) in einem unveränderlichen Bindungs-Hash. Beispiel- oder Experimentprofile erhalten dadurch keine Hochschulverbindlichkeit. Jede Änderung am Original oder Profil erfordert einen neuen Fall; bestehende Freigaben werden nie übertragen.
- **Strikte Branch-Isolation:** Die unabhängige KI erhält ausschließlich Kopien von Dokument, Katalog, freigegebenem Kriterienkontext, lokalen Prüfdaten und Budgets. Menschliche Entwürfe, Importvorschauen, Erstbewertungen, Notenannahmen und Schlussentscheidungen gelangen **niemals** in den KI-Kontext. Beide Zweige können parallel laufen.
- **Menschliche Erstbewertung & Freeze (`HUMAN_INITIAL_REVIEW`):**
  - Pflichtkriterien müssen vollständig, mit eindeutigen IDs sowie nicht-leeren `observations` und `rationale` vorliegen (Whitespace-only wird abgewiesen). Optionale Kriterien dürfen fehlen; begründetes `NOT_ASSESSABLE` ist zulässig. Es gibt keine Quoten für Stärken/Schwächen/Rückfragen.
  - **Lokale Importvorschau (`JSON`/`YAML`/`PDF`/`DOCX`):** `POST /human-review/import-preview` extrahiert ausschließlich lokal Originaltext, Feldzuordnung, unbekannte Felder und fehlende Kriterien — **null KI-Vervollständigung**. Eine bestätigte Vorschau ersetzt nicht die vollständige Einreichung und ist per `DELETE` verwerfbar.
  - Der eingefrorene `HUMAN_INITIAL_REVIEW` ist unveränderlich. Spätere Korrekturen erfolgen ausschließlich über versionierte Einträge im Decision Ledger, Feedback oder Notizen.
- **`MANUAL_ONLY`-Pfad:** Startet **0 KI-Jobs** und **0 Modellaufrufe**, erzeugt keinen KI-Evidenzgraphen und benötigt kein Embargo-Freigabetor. Nach dem menschlichen Freeze folgen direkt `GET/POST /decisions` (`KEEP_HUMAN`), `GET /draft` und `POST /finalize`. Die nachträgliche Bestätigung `POST /manual-review` im assistierten Modus ist ein separater Schritt nach Freigabe (Umgehung des gesperrten Diskussions-LLM) und **kein** Embargo-Bypass.
- **Fehler-, Abbruch- und Neustartsemantik:** Pflichtausfälle, Timeouts oder Abbrüche versetzen den Fall in einen gesperrten Endzustand (ein neuer Fall ist erforderlich). Alle Freigabe- und Revisionsschritte laufen synchron ohne `yield` in einem Backendprozess. Ein Neustart verwirft alle flüchtigen Fälle und Zuweisungen; alte IDs oder UI-Flags geben nichts frei.

### 2.2 Serverseitiges Embargo (`AssessmentWorkflow.released()`)

`AssessmentWorkflow.released()` ist das **alleinige Offenlegungstor** für sämtliche generierten Inhalte (Vergleich, wissenschaftliche Evidenz, Provenienz, Belegkarten, akademische Prüfungen, Feedback, Notizen, Entwurf, Finalisierung und assistierter Ledger). Das Flag `ai_released` allein genügt nicht, solange eine der folgenden Bedingungen fehlt. Ein direkt im Prozess gesetztes Flag öffnet nichts, solange der passende Ledger-Eintrag `AI_RELEASE` fehlt (siehe §3.1). Bei jedem Zugriff prüft `released()` erneut:

1. Objektautorisierung (ACL),
2. unveränderte Dokument-, Katalog- und `AcademicContext`-Bindung,
3. Integrität beider unabhängiger Snapshots (menschlich & KI),
4. Vollständigkeit der menschlichen Erstbewertung,
5. vollständige KI-Pflichtabdeckung ohne Fehler-/Abbruchzustand (Teilfreigabe `PARTIAL` ist **explizit deaktiviert**),
6. Modus `AI_ASSISTED` und ausdrückliche menschliche Freigabe (`POST /release {confirmed: true}`),
7. Live-Integrität der Ledger-Hashkette sowie der versiegelten Graph- und Wissenschaftsprojektion.

Auch `status()` validiert eine behauptete Freigabe vor jeder Analyseprojektion. Fremde oder nicht existierende Fall-IDs liefern einheitlich **HTTP 404** (kein Informationsleck über Existenz).

| Oberfläche / Endpunkt | Verhalten vor Freigabe (Embargo aktiv) |
|---|---|
| `GET /assessments`, `GET /assessments/{id}` | Ausschließlich neutraler Ausführungszustand & Katalogmetadaten; **keine** Modelltexte, Fehlerdetails, Befundanzahlen, Graphzahlen, Relevanzsignale, Noten oder dynamischen Pläne. |
| `GET /document`, `GET /original-pdf` | Nur autorisiertes Quelldokument; keinerlei generierte Annotationen. |
| `GET/POST /human-review`, `/import-preview` | Nur eigene menschliche Eingaben; niemals KI-Inhalte. |
| `GET /comparison`, `/scientific-evidence`, `/provenance`, `/s1-results`, `/human-aids`, `/findings/{id}/evidence` | **HTTP 409** (bei Integritätsbruch ebenfalls blockiert). |
| `GET /human-questions` | Nur statischer Katalogtext der 13 `MENSCH`-Fragen und der 18 DHBW-Kriterien, keine KI-Inhalte. |
| `PUT /human-aids/inputs` | Nimmt nur menschliches Hilfsmaterial an (Aufgabenstellung, Zustimmungstext, Plagiatsbericht); Antwort nur Metadaten, kein Echo, nie Bindung/KI-Eingang. |
| `GET/POST /academic-checks`, `/academic-decisions`, `/discussion`, `/finding-feedback`, `/reviewer-notes`, `/review-methods`, `/reviewer-time` | **HTTP 409** (Dokument-Sicherheit `/document-security` erst nach menschlichem Freeze prüfbar). |
| `GET /draft`, `POST /finalize`, `GET /decision-ledger` (assistiert) | **HTTP 409** (`MANUAL_ONLY` erlaubt menschlichen Ledger/Entwurf direkt nach Freeze). |
| `POST /api/v1/chat` | Gesperrt auf feste Konnektivitäts-Fixture (`{"prompt": "Test"}`); beliebiger Falltext abgewiesen. |
| `/api/v1/runs*`, `/api/v1/agents*` | Strikt isolierte synthetische Legacy-Diagnose (`synthetic-demo`), im `local_pilot`-Modus gesperrt; Assessment-KI-Agenten werden dort **nicht** registriert. |
| SSE / WebSocket / Export-Endpunkte | Nicht implementiert. |

Jede erfolgreiche und fehlgeschlagene HTTP-Antwort setzt verbindlich `Cache-Control: no-store, max-age=0`, `Pragma: no-cache`, `X-Content-Type-Options: nosniff` und `Referrer-Policy: no-referrer`. Rohe Ausnahme- oder Eingabetexte werden sanitisiert unterdrückt.

---

## 3. Human Decision Ledger & Provenienz

### 3.1 Append-Only Human Decision Ledger

- **Struktur & SQLite-Spiegel:** Maßgeblich ist `Assessment.decision_ledger` im RAM. Vor dem Anhängen prüft `EvidenceStore.append_decision()` den Eintragshash sowie Revision und Vorgängerhash gegen den letzten SQLite-Eintrag und schreibt `decision_event` transaktional. Der Trigger `immutable_decision` sperrt `UPDATE`. Der Spiegel teilt den Löschzyklus des Falls. Bei `AssessmentWorkflow.get()` prüft `validate_binding()` die vorhandene RAM-Kette ab Sequenz 1 auf Reihenfolge, Vorgängerhash, Fallbindung und Eintragshash. Seit Runde 4 vergleicht `validate_ledger_evidence()` dabei auch Anzahl und letzten Hash mit SQLite (`LEDGER_HEAD_MISMATCH`) und den wirksamen Zustand mit den Einträgen (`LEDGER_STATE_MISMATCH`): Erstbewertung, Freigabe, Entscheidungen, Diskussion, Feedback, Notizen, Fachentscheidungen, Sicherheitsprüfung, Methodenbestätigung und Abschluss. Alle werden erst nach erfolgreichem Ledger-Eintrag wirksam. Werden beide Kopien gekürzt und der Zustand passend zurückgesetzt, bleibt das unerkannt. Dafür fehlt ein externer Anker (`PI-06`). Löschen bleibt auch bei verletzter Integrität möglich.
- **12 dokumentierte Herkünfte (`origin`):** `HUMAN_INITIAL_REVIEW`, `AI_INDEPENDENT_REVIEW`, `AI_RELEASE`, `HUMAN_DOCUMENT_SECURITY_REVIEW`, `HUMAN_METHOD_CONFIRMATION`, `HUMAN_FINAL_REVIEW`, `DISCUSSION`, `HUMAN_FINDING_FEEDBACK`, `HUMAN_REVIEWER_NOTE`, `HUMAN_ACADEMIC_DECISION`, `HUMAN_DRAFT_REVISION`, `FINAL_HUMAN_APPROVAL`.
- **7 Auflösungslabels (`resolution`):** `KEEP_HUMAN`, `ADOPT_AI`, `MERGE`, `CORRECT_AI`, `REJECT_AI`, `FURTHER_REVIEW`, `LEAVE_OPEN`.
- **Optimistische Nebenläufigkeit:** `POST /decisions` und `POST /reviewer-notes` verlangen `expected_revision` (Default `0` bei Erstanlage, sonst zuletzt gelesene Revision). Abweichungen scheitern mit **HTTP 409 (`REVIEW_REVISION_CONFLICT`)** ohne jeden Verlaufseintrag. Neue Entscheidungen zu einem Kriterium hängen eine neue Revision an und ersetzen die Anzeige, niemals die Historie.
- **Explizite Übernahme & Deterministischer Bericht (IST):**
  - `include_ai_finding` hat keine Vorauswahl. Befunde mit offenem Ablehnungs- oder `INSUFFICIENT_EVIDENCE`-Feedback bzw. `BLOCKED`-Quality-Gate dürfen nicht übernommen werden (`FINDING_QUALITY_GATE_BLOCKED`).
  - Begründeter Dissens darf offenbleiben; auch bei **100 % Ablehnung aller KI-Vorschläge** bleibt die saubere Finalisierung möglich.
  - Jede inhaltliche Kriterienentscheidung verlangt eine Begründung und bindet ausgewählte Befund-IDs/Version 1 sowie den versiegelten Wissenschafts-Snapshot.
  - `GET /draft` erzeugt im IST einen **100 % deterministischen** Entwurf (`human-confirmed-report.v1`) ohne LLM-Aufruf (im Zielbild Gesamtkonzept v1.3 folgt nach dem Ledger ein optionaler KI-Fließtext-Entwurf mit Befund-ID je Satz und Gate-1-Nachprüfung; siehe [Gesamtkonzept](gesamtkonzept.md)).
- **Identitäts- und Nachweisgrenze:** Entwicklungs-Akteure tragen ausdrücklich `identity_verified: false` (`synthetic-demo` ist **kein** Hochschul-SSO). Die Hashkette erkennt lokale In-Memory-Mutationen, ersetzt aber weder kryptografisch signierte Authentizität noch ein revisionssicheres Langzeitarchiv.

#### Prüfumfang der Snapshots (PI-06, IST)

[`content_digest()`](../backend/app/assessments/provenance.py) berechnet ungeschlüsseltes SHA-256 über UTF-8-JSON mit sortierten Schlüsseln, `ensure_ascii=False` und `default=str`. [`validate_binding()`](../backend/app/assessments/integrity.py) prüft folgende Werte getrennt.

| Prüfwert | Erfasste Daten und Grenzen |
|---|---|
| `confirmed_binding` | Dokument, Katalogprofil, institutionelle Regeln, akademischer Kontext und Modus des RAM-Falls. Kein erneutes Einlesen der Konfigurationsdateien. Agenten und Limits stehen in der Provenienz außerhalb dieser Bindung. Sie enthält weder Policy-Version noch Prompt-Text-Hash. Eine Promptversion allein belegt den Wortlaut nicht. |
| `human_snapshot` und `ai_snapshot` | Bei vorhandenem Snapshot umfasst `integrity_sha256` alle übrigen Felder einschließlich Inhalt, Zeit und Akteur (Mensch mit `principal().subject`, KI mit `null`). Zusätzlich prüft der Workflow den Inhalt gegen die aktuelle Bewertung sowie Fall-ID, Herkunft, Dokument- und Kataloghash. Die Erstbewertungseinträge im Ledger tragen `review_id` und `snapshot_sha256`. Den menschlichen Snapshot vergleicht der Workflow bei jedem Lesen, den KI-Snapshot bei der Freigabe und danach über `AI_RELEASE`. |
| `scientific_snapshot_hash` | Bei gesetztem Hash prüft der Workflow Graph oder `null`, wissenschaftliches Review und Qualitätsfilter sowie jeweils nur nichtleere `s1_results` und `s2_results`. Die Dokumentzuordnung eines vorhandenen Graphen prüft er separat. |

**Freigabe und Audit.** Nach den Freigabeprüfungen schreibt `release_ai()` zuerst den Ledger-Eintrag `AI_RELEASE` mit den Hashes beider Snapshots und dem `scientific_snapshot_hash`. Danach setzt es `ai_released` und erzeugt das RAM-Ereignis `AI_RELEASED_FOR_HUMAN_VALIDATION`. Jeder Zugriff vergleicht den letzten Eintrag mit dem aktuellen Stand. Eine getrennte Freigabeidentität gibt es nicht. Weder die RAM-Ereignisse noch die vom [AuditService](../backend/app/security/audit_service.py) angehängten JSONL-Metadaten bilden eine Hashkette. Für konsistent neu berechnete Selbstprüfwerte fehlen ein unabhängiger Vertrauensanker, Signaturen und eine vertrauenswürdige Zeitbestätigung.

Die [Mutationstests](../tests/integration/test_snapshot_integrity.py) prüfen einzelne Änderungen am synthetischen Fall und unterscheiden die Prüfung des Snapshot-Hashes vom Vergleich mit den aktuellen Falldaten.

### 3.2 Provenienz (`GET /api/v1/assessments/{id}/provenance`)

- **Zugriff & Klassifikation:** Unterliegt demselben ACL- und `released()`-Gate wie `/comparison`. Neue Provenienzdatensätze erben stets die höchste beteiligte Schutzklasse.
- **Erfasste Bindungen:**
  - *Bei Fallanlage:* Dokument-ID und Seitenhash als Dokumentversion, Katalog-ID/-Version/-Status/-Hash, DHBW-Richtlinienstand samt Herkunft, eingefrorener `AcademicContext` mit Hash/Freigabe, App-/Workflow-/Agenten-/Limit-Versionen.
  - *Je Befund:* `VersionManifest` (fehlende historische Felder: `legacy:unknown`), Modell-ID/-Digest, belegte Quantisierung (bei Mock/unfreigegebenen Artefakten `null`), Promptversion, Parameter, Routing-Entscheidung, Kontextauswahl-Trace, Ressourcen, Verifikationsstatus/-runden sowie adaptive Planungsdaten (`adaptive_planning`).
  - *Lokale Metadatenprüfungen:* Nur tatsächlich ausgeführte Prüfungen mit Provider, Snapshot-Digest, Prüfzeit und Prüfumfang; nicht ausgeführte Recherche wird niemals als verwendet gemeldet.
- **Operator-Git-SHA (`THESISHOUNDS_GIT_SHA`):** Nur vollständige 40- oder 64-stellige Hexwerte werden übernommen und als operatorgemeldet markiert. Ohne Nachweis bleibt das Feld `null`/`UNKNOWN`; für einen geänderten Arbeitsbaum wird niemals ein Commit-Hash erfunden.
- **Grenzen der Reproduzierbarkeit:** Konfigurationsnachvollziehbarkeit bedeutet **keine bitgenaue Reproduzierbarkeit** — selbst bei `temperature=0` können Hardware, Kernels, Quantisierung, Scheduler und Modellserver Ergebnisse verändern. Ein Modellmanifest-Digest beweist außerdem nicht die Integrität eines kompromittierten Inferenzservers.

---

## 4. Kontextmanagement, Rubric Understanding & Erwartungsverträge

### 4.1 Lokales Kontextmanagement (`services/context_management.py`)

`LocalContextIndex` integriert sich direkt in `AISecondReviewer` und den Challenge-Pfad (keine zweite RAG-Plattform, keine Persistenz, keine Telemetrie):

- **Chunking & Hybrides Ranking:** Heuristisches Satz-/Absatz-/Kapitel-Chunking bewahrt Originalspannen, Seiten, Kapitel, Zuverlässigkeit, Analyse-/Dokument-ID und Schutzklasse. Das Ranking kombiniert:
  1. threadgeschützte, pro Dokument wiederverwendete In-Memory-**SQLite-FTS5 (BM25)**-Suche,
  2. lokale **128-dimensionale Feature-Hash-Embeddings** (Cosinus-Ähnlichkeit; ausdrücklich **keine** vortrainierten neuronalen Embeddings),
  3. ein kleines **DE/EN-Begriffslexikon**,
  4. deterministisches **Kapiteldiversitäts-RRF-Reranking** (Reciprocal Rank Fusion).
  - *Optionaler lokaler Encoderpfad (Qwen3/E5/BGE-M3):* Als RRF-Vergleichspfad vorbereitet, aber ohne Artefakt-, Lizenz-, Privacy- und Laufzeitfreigabe explizit blockiert.
- **Scope & harte Größen-/Fenstergrenzen:**
  - Genau ein Index pro Analyse und Dokument; fremder Scope wird abgewiesen; serverseitige `allowed_pages` gelten auch für erweiterte Suchen; menschliche Erstbewertungen fließen niemals in Suchanfragen ein.
  - Dokumente über **2 MB** oder mehr als **4096 Chunks** werden kontrolliert abgewiesen.
  - `max_context_bytes` (Default `12.000`) begrenzt die Auswahl; zusätzlich wird der tatsächlich serialisierte Prompt (kompaktes JSON ohne optionale Trennzeichen-Leerzeichen, inkl. JSON-Schema, UTF-8, Rollen, Gateway-Reserve und `max_output_tokens`) konservativ gegen das registrierte Modellfenster geprüft. Niedriger priorisierte Chunks werden verworfen; passt schon der feste Prompt nicht, schlägt die Teilaufgabe geschlossen fehl.
- **Trace-Gründe & Enthaltungspflicht:** Der kompakte Trace (ohne zusätzliche Dokumentinhalte) unterscheidet `NO_RETRIEVAL_HITS`, `CONTEXT_BYTE_LIMIT` und `MODEL_CONTEXT_LIMIT` sowie gefundene, entfernte und ausgewählte Chunks.
  - Fehlende Treffer ergeben `UNCLEAR`, bekannte Extraktionslücken `NOT_VERIFIABLE` — fehlende Treffer beweisen niemals Abwesenheit (`ABSENCE`-Kandidaten lösen eine erweiterte lokale Suche aus und bleiben menschlich zu klären).
  - Leerer Kontext führt zu `NOT_ASSESSABLE` bei Pflichtkriterien (ohne semantischen Modellaufruf) bzw. `NOT_EXECUTED_NO_CONTEXT` bei Spezialisten (zählt niemals als `COMPLETED`).
  - Ein Originalzitat außerhalb des tatsächlich übergebenen Modellkontexts gilt als unzureichend belegt, selbst wenn es im Dokument vorkommt.
- **Erstseiten-Identitätsmaskierung:** Identitätsheader auf der ersten Seite können lokal längenerhaltend maskiert werden, während bewertungsrelevante Fach-/Methodenangaben im Text erhalten bleiben. Dies ist ausdrücklich **keine** allgemeine Anonymisierung oder De-Identifizierung; Originalzitate werden weiterhin gegen das lokale Original geprüft.

### 4.2 Rubric Understanding & Versionierte Erwartungsverträge (`assessments/rubric_understanding.py`)

- **Arbeitsunabhängige Vorbereitung:** Akzeptiert ausschließlich Katalog + bestätigten `(program, cohort, work_type)`-Scope — keinerlei Dokument-, Human-Review-, Modell- oder Netzwerkzugriff. Es entstehen keine neuen amtlichen Kriterien.
- **`CATALOG_RESTATEMENT_ONLY` vs. freigegebener `AcademicContext`:**
  - Die verlustfreie Grundwiedergabe (`CATALOG_RESTATEMENT_ONLY`) ist für bestehende `EXAMPLE`/`EXPERIMENT`-Kataloge zulässig (`official_source` bezeichnet bei diesen ausdrücklich **keine** amtliche DHBW-Quelle; Niveau bleibt unbekannt, zusätzliche Anker/Regeln leer).
  - Für `APPROVED`-Kataloge ist ein explizit freigegebener `AcademicContext` zwingend erforderlich.
  - `AcademicContextRegistry.approve` verlangt die serverseitige Berechtigung **`approve_rubric`**. Das Demo-Konto `synthetic-demo` besitzt sie nicht und erhält **HTTP 403 (`RUBRIC_APPROVAL_NOT_AUTHORIZED`)**; Client-Felder oder Rollennamen können das Recht nicht erteilen.
- **Erwartungsstruktur & 7 Aspekte:** Jeder Eintrag bindet ein bestehendes Kriterium über genau einen der 7 Aspekte (*Eigenständigkeit, methodische Tiefe, Literaturarbeit, Nachvollziehbarkeit, Argumentation, Evaluation, Formalia*) sowie die Einordnung **`CONFIRMED_CRITERION`** (muss die referenzierte Kriteriumsquelle tragen) oder unverbindliche **`METHODOLOGICAL_RECOMMENDATION`**. PA1-Niveaus werden nie nach PA2/BA kopiert, fremde Jahrgänge nie als Fallback genutzt, und für Wirtschaftsinformatik entsteht ohne Originalkatalog kein amtlicher Maßstab.
- **Ablage, Integrität & Anker-Schutz:**
  - Ausschließlich `PUBLIC`-Konfigurationen unter `config/institutions/dhbw/mosbach/academic_context/` als inhaltsadressierte, exklusiv neu angelegte Dateien `context-<sha256>.json` + `approval-<sha256>.json` (hartes Größenlimit **200.000 Bytes** vor dem Schreiben).
  - **Kein implizites „latest“:** Zwei freigegebene Versionen im selben Scope blockieren die Auflösung und verlangen Operator-Reconciliation. Ein Profilhashwechsel entwertet bestehende Kontexte.
  - Vollvalidierung erfolgt einmal pro Reviewlauf (kein request-übergreifender Autorisierungscache); `model_copy`-Mutationen werden an den Grenzen erneut validiert.
  - `evaluation_anchors` dürfen ausschließlich IDs desselben Kriteriums referenzieren und werden in der menschlichen Vorabansicht (`GET /academic-context`) sowie unter ankerfreien Bedingungen vollständig entfernt.
  - **Aktueller Stand:** Ausgeliefert sind Schema, Vorbereitung und Freigabeschnittstelle; es existieren **keine fachlich bestätigten DHBW-Erwartungsdokumente** (`BLOCKED_BY_EXTERNAL_REQUIREMENTS`).

### 4.3 Fünf Versionierte Vertragsbausteine (A–E)

| Baustein / Vertragsversion | Zweck & zulässiger Input | Ausgabe & Grenzen |
|---|---|---|
| **A** `catalog-restatement.v1`, `academic-context.v1` | Kriterienverständnis ausschließlich aus Katalog, Quellen und bestätigtem Scope (deterministisch bzw. durch `approve_rubric` ergänzt). | `CriterionUnderstanding`; kein Dokumentzugriff, keine Bewertung. |
| **B** `criterion-review.v4` | Bestehender Systemprompt + je Kriterium freigegebene Interpretation/Erwartung + begrenzte `untrusted` Originalpassagen. | `AIObservation` (Deutsch, JSON-Schema, belegbezogene Enthaltung); keine Note, keine Gewichtsänderung, keine Tools. |
| **C** `scientific-flow.v2` *(Prozessvertrag, 0 extra LLM-Calls)* | Vorhandene wissenschaftliche Claims/Relationen (`Problemstellung`, `Durchführung` etc.) + Originalspannen/Struktur. | Kandidatengraph mit exakten Fundstellen; kein Abwesenheitsschluss aus Retrieval, keine bewiesene Wahrheit. |
| **D** `perspective-comparison.v1` *(Prozessvertrag)* | Unabhängige, freigegebene menschliche und KI-Snapshots nach `released()`. | Deterministischer Vergleich; Diskussion separat privacy-gegatet. |
| **E** `human-confirmed-report.v1` *(Prozessvertrag)* | Menschliche Kriterienentscheidungen + explizit ausgewählte Befunde. | Deterministisches `build_report` und menschliche Finalisierung; im IST keine LLM-Kritik oder Notenänderung. |

---

## 5. Wissenschaftliche Konsistenz, Quality Gate & Adaptive Planung

### 5.1 Wissenschaftliche Claims, Numerik & Lokale Prüfpfade

- **Claims & Beziehungen (`assessments/scientific_consistency.py`):** `AIObservation.scientific_claims` unterscheidet 7 Claim-Kategorien (*Tatsachenbehauptung, Hypothese, eigenes Ergebnis, Schlussfolgerung, methodische Annahme, Verallgemeinerung, literaturbasierte Aussage*; max. **6 Kandidaten pro Kriterium**). Geerdete Beziehungen (`ALIGNED`, `POSSIBLE_CONTRADICTION`, `UNANSWERED`, `UNSUPPORTED_CONCLUSION`) verlangen unterschiedliche echte Spans und Aspekte — ein `GROUNDED_PROPOSAL` ist kein bestätigter Mangel.
- **Evidenzqualität vs. Verifikation:** Die 5 bestehenden Befund-Evidenzstufen (`DIRECT_EVIDENCE`/`MULTIPLE_EVIDENCE`, `INFERRED`, `CONTRADICTORY`, `INSUFFICIENT`, `NOT_ASSESSABLE`) bleiben strikt vom mechanischen `evidence_status` und vom wissenschaftlichen `verification_status` getrennt.
- **Numerische Konsistenz (`assessments/routine_checks.py::numerical_consistency`, `validation/numeric_checks.py`):**
  - Verwendet `Decimal`-Arithmetik auf extrahiertem Originaltext (Prozentangaben `k von n ... p %` mit Rundungstoleranz sowie widersprüchliche Kennzahlen zu demselben Begriff).
  - **Kontext-Guardrail:** Kennzahlvergleiche erfordern übereinstimmende **Experiment-, Modell-, Datensatz- und Split-Angaben**; unterschiedliche Seeds, Runs, Folds oder Aggregationsarten verhindern voreilige Konfliktmeldungen.
  - Mehrdeutige Werte, Tabellen, Intervalle und unlesbare Abbildungen bleiben ungeprüfte Kandidaten (keine Einheiten-/SymPy-/Chart-Pixel-Prüfung).
- **Weitere lokale Prüfbausteine (IST-Grenzen):**
  - `knowledge/method_rules.py`: 6 Startregeln, alle `PENDING_EXPERT_CONFIRMATION` und `binding_for_dhbw=False` (`rules_for` liefert standardmäßig 0 aktive Regeln; keine pauschale Mindeststichprobe).
  - `research/claim_support.py`: 7 Aspekte (*Existenz, bibliografische Angaben, Version, Rückruf/Korrektur, Inhalt verfügbar, Claim-Stütze, Kontext*; ohne Volltext `limited_verification=True`); noch nicht in `research/citations.py` eingehängt (dort bleibt `semantic_support = MANUAL_REVIEW_REQUIRED`).
  - `security/pdf_consistency.py`: `unicode_anomalies` (gemischte Schriften, Bidi-Steuerzeichen, Tag-Zeichen) ist in `inspect_document` aktiv; `compare_text_layers` meldet mangels OCR-Engine `OCR_NOT_AVAILABLE`.
  - Optionale Dienste (**GROBID**, **LanguageTool**, **citeproc**, gelernte Embeddings) benötigen gesonderte Freigaben; fehlende Dienste werden niemals als bestandene Fachprüfung ausgewiesen.

### 5.2 10-Stufen Quality Gate, V1–V5 & Abgleich zum Gesamtkonzept v1.3 (3 Gates)

`assessments/quality_gate.py` läuft nach `update_evidence` für jeden Haupt- und Zusatzbefund (`scientific_truth_verified` ist immer `False`; Gesamtstatus: `BLOCKED`, `HUMAN_ATTENTION` oder `TECHNICAL_CHECKS_PASSED` — es existiert kein Status „freigegeben“; `decide` verweigert `BLOCKED`/fehlende Gate-Befunde mit `FINDING_QUALITY_GATE_BLOCKED`):

| Schritt | Prüfung im `quality_gate.py` (IST) | Charakter | Mapping zu Gesamtkonzept v1.3 (3 Gates SOLL) |
|---:|---|---|---|
| **1–3** | Kriterium im Profil (1), Dokumenthash (2), neu berechnetes Originalzitat (3) | Deterministisch, **blockierend** (`BLOCKED`) | **Gate 1 (Hard Gate · Python)** + `verification.py` **V1** *(SOLL ergänzt deterministische `relevance_rules`-Tabelle & Re-Check neuer Zitate aus Gate 3 / Fließtext)* |
| **4** | Semantische Stütze via lokalem NLI (`validation/nli.py`) | Zusatz-Evidenz (`NOT_RUN` ohne Artefakt; 4 deterministische Flags aktiv) | **Gate 2a (Skeptiker · Semantik `quote_supports_claim`)** + **V2** |
| **5** | Gegenbeleg-Suche (`counter_evidence.py`, eigene Fundstelle ausgeschlossen, `CANDIDATE_UNVERIFIED`) | Hinweis (`SearchScope`) | **Gate 2b (Skeptiker · Gegenbeleg)** + **V3** |
| **6–7** | Fachliche Schlussfolgerung (6: nur strukturelle/numerische Hinweise) & methodische Einordnung (7: immer Mensch) | Hinweis / Mensch | Übergang **Gate 1 / Gate 2** (unbestätigte Methodik bleibt offen) |
| **8** | Sicherheitskontext (Scan-Report-Status, Auffälligkeiten auf zitierter Seite) | Hinweis | **Schutzschicht (G10)** / Prüfprotokoll |
| **9** | Unabhängige Gegenprüfung (Blind Review + begrenzte adversariale Prüfung) | Hinweis (Konsens ≠ Wahrheit) | **Gate 2a/2b (anderer Hersteller)** + **V2/V3** *(SOLL-Routing: alle `HIGH`, alle Stärken, alle S1-Kernfragen-`nein`)* |
| **10** | Kennzeichnung `human_review_status = PENDING` | Immer | **Gate 3 (Synthese)** / Cockpit *(IST `verification.py`: **V4** exakte Dublettengruppen mit Provenienz + Konfliktkandidaten; **V5** rein extraktive Synthese; 3-Perspektiven-Panel im IST deaktiviert)* |

- **6-stufige Absenz-Taxonomie (`assessments/counter_evidence.py::classify_absence`):** `PRESENT_VERIFIED`, `NOT_FOUND_IN_SEARCHED_SECTIONS`, `NOT_FOUND_IN_FULL_RELIABLE_EXTRACTION`, `NOT_VERIFIABLE_EXTRACTION_LIMITED`, `NOT_VERIFIABLE_DATA_MISSING`, `SCIENTIFICALLY_CONTRADICTED`. Nur der letzte Status erlaubt eine Fehlerformulierung; gerankte Suche liefert für Abwesenheitsbehauptungen höchstens `NOT_FOUND_IN_SEARCHED_SECTIONS`.
- **Blinde unabhängige Zweitprüfung (`assessments/independent_verification.py`):** Läuft in `ai_review` vor `verify_finding` für verifizierte Hauptbefunde. Der zweite Reviewer (anderer Hersteller, sofern verfügbar) erhält **ausschließlich** das Kriterium und kriteriumsbasiert gesuchte Passagen — niemals Befund, Begründung oder Urteil des ersten Modells. Deterministischer Abgleich: `SAME_JUDGMENT`, `DIFFERENT_JUDGMENT`, `UNDETERMINED`, `UNAVAILABLE`. Abweichung, ungültiges Zitat oder Injection-Indikator setzen `conflict` und `BLIND_REVIEW_NOT_CONFIRMED`.
- **Lokales NLI & 4 deterministische Sanity-Flags (`validation/nli.py`):** Premise = Originaltext, Hypothese = KI-Behauptung (`ENTAILMENT | NEUTRAL | CONTRADICTION`). Überlappende Fenster; passt ein Fenster nicht ins Modellfenster, erfolgt **`INPUT_TOO_LONG`** statt stiller Kürzung. Unabhängig vom (derzeit nicht installierten) NLI-Modell (`nli_backend = None` → `NOT_RUN`) prüfen 4 deterministische Flags: (1) Zahl fehlt in Premise (DE/EN-Notation), (2) Negations-Asymmetrie, (3) verlorene Einschränkung (`nur`/`wenn`/`falls`), (4) Jahreszahl fehlt in Premise. `LocalTransformersModel` lädt nur lokal (`local_files_only`, kein `trust_remote_code`) nach vollständiger Hash-Prüfung.
- **6-Schicht-Prompt-Injection-Abwehr (Detection L1–L5 vs. Prevention L6):**
  - *Detection (L1–L5):* **L1** PDF-Preflight (`pdf_security`), **L2** Extraktion & Unicode/Bidi (`inspect_document`: `NOT_SCANNED`, `PARTIALLY_SCANNED`, `POLICY_VIOLATION_BLOCKED`), **L3** zeilenweiser Produktionsscan mit `inspect_document` auch im Injection-Benchmark. Nur im separaten Fensterexperiment arbeitet ein fensterbasierter `SecurityClassifier`/`RuleClassifier` (`scan_pages` mit überlappenden Fenstern, `ScanCoverage` mit `truncated=False` und `skipped`, kein stilles Verwerfen; kein ML-Classifier-Artefakt installiert), **L4** Akademische Kontext-Abstufung (kann Quarantäne für eine Zeile und die Planner-Sperre für das gesamte Dokument verhindern, erweitert keine ACL-Rechte), **L5** Agenten-Ausgabegrenze (`security/agent_trust.py`: Gegenprüfer-Ausgaben mit Indikatoren setzen `AGENT_OUTPUT_INJECTION_INDICATOR`, `PROMPT_INJECTION_INFLUENCE`, Konflikt und hohe Unsicherheit).
  - *Server-Side Prevention (L6 — maßgebliche Sicherheitsgrenze):* Privacy Policy Engine, Tool-Firewall, Egress-Policy, Information Flow Control (IFC) und Human-First-Embargo. Die Rechteprüfung ist unabhängig von der Erkennung. Verfügbarkeit und Gate-Ergebnis können jedoch vom Detektor abhängen (Details: [Sicherheit & Datenschutz](sicherheit_und_datenschutz.md)).
- **13 wissenschaftliche Fehlerklassen (`assessments/error_taxonomy.py`):** `FALSE_CLAIM`, `FABRICATED_EVIDENCE`, `MISINTERPRETED_EVIDENCE`, `MISSING_CONTEXT`, `UNSUPPORTED_CRITICISM`, `WRONG_METHODOLOGY`, `WRONG_RUBRIC`, `NUMERICAL_ERROR`, `SOURCE_MISINTERPRETATION`, `OVERGENERALIZATION`, `DUPLICATE_FINDING`, `AGENT_ERROR_PROPAGATION`, `PROMPT_INJECTION_INFLUENCE`. Deterministische `error_candidates` sind reine Vorschläge; menschliche Zuweisungen (`FindingFeedback.error_class`) dienen ausschließlich lokaler Evaluation — kein automatisches Training, keine Routing-Änderung.

### 5.3 Gehärtete Semantische Prüfplanung & Methodenprofile

`agents/adaptive_assessment.py::plan_specialists` ergänzt `AISecondReviewer.review` für Architektur D/E erst **nach** vollständiger Prüfung aller Pflichtkriterien (kein zweiter Orchestrator):

- **7 Methodenzustände (`assessments/methods.py`):** `MENTIONED | PLANNED | APPLIED | PARTIAL | COMBINED | IMPLICIT | UNCLEAR`. Automatische Zusatzagenten dürfen ausschließlich auf nachweisbar `APPLIED`-Verfahren mit exakter Originalspanne referenzieren (`APPLIED` bleibt eine Modellbehauptung und muss menschlich bewertet werden).
- **Vereinheitlichte Methodenprofile & S4-Quelle (21.12.2026, ADR-014):**
  - **Einzige Quelle (`config/method_profiles/` → `MethodRegistry` → S4 `GET /api/v1/assessments/methods`):** **18 versionierte `DRAFT`-YAML-Dateien** (`case_study`, `content_analysis`, `data_engineering`, `deep_learning`, `design_science`, `economic_analysis`, `experiment`, `expert_interviews`, `literature_review`, `machine_learning`, `mixed_methods`, `qualitative`, `quantitative_survey`, `software_engineering`, `software_prototype`, `statistics`, `systematic_review`, `utility_analysis`) decken alle 18 Familien aus `adaptive_assessment.METHOD_CHECKS` und `MethodConfirmation.family` 1:1 ab. Jeder Checkpunkt trägt `severity` (`HIGH`/`MEDIUM`/`LOW`/`INFO`), jedes Profil additiv `display_name`, `domain`, `pitfalls`, `alternatives`, `validity_dimensions`. Alle 18 Profile bleiben bis zur fachlichen Freigabe strikt **`DRAFT`** und deaktiviert (`MethodRegistry.checks` verlangt Fachfreigabe, bestätigte Verwendung und Belege; gemeinsame Checks werden unter Erhalt aller Profilprovenienzen dedupliziert).
  - **Frontend (`frontend/assessment_review.py`):** Bezieht die Methodenauswahl über S4 (`GET /api/v1/assessments/methods`, sicherer Fallback auf `MethodRegistry`) statt der früheren 9 hardcodierten Werte — die frühere Drei-Wege-Drift (11 Config / 9 UI / 13 Konzept) ist behoben.
- **Serverseitige Kontrollen für `SemanticPlan` / `SpecialistProposal`:**
  - Ein Modell darf weder Modell-ID, Supervisor, Python-Code, Tool-Schema, Netzziel noch Delegationsrechte angeben (unbekannte Felder werden abgewiesen).
  - Der Server leitet daraus eine reguläre `AgentSpec` ab (Sicherheitsrolle `specialist`, ausschließlich Tool `document.read`, Kategorie aus dem Katalog, geroutetes Modell, Parent-Scope, kein Delegationsrecht) und prüft sie erneut in Factory und Registry.
  - Quellenreferenzen müssen im tatsächlich übergebenen Kontext liegen und ein eindeutiges Originalzitat treffen; Seite/Offsets werden serverseitig berechnet (keine erfundenen Modell-Offsets).
  - Planung, Zusatzprüfungen, Retries und Gegenprüfungen teilen dasselbe `CallBudget` (kein Budgetreset); Duplikate über identische `(criterion, method, task)`-Paare werden abgewiesen; erkannte Prompt-Injections blockieren die Zusatzplanung vollständig.
- **Konfiguration & Betriebszustände (`config/execution.yaml`):** Standard sind `adaptive_planning_mode: semantic` (Alternativen: `off`, `regex_baseline`), `adaptive_planning_fallback: none` und `max_planned_specialists: 2`.
  - Ein expliziter Fallback `adaptive_planning_fallback: regex_baseline` greift **nur bei 503/504** (Nichtverfügbarkeit/Timeout) und wird zwingend als **`EXPLICIT_REGEX_FALLBACK_NOT_SEMANTIC`** markiert (kein verdeckter Ersatz bei abgelehntem Plan, Privacy-/Scope-Fehler oder Budgetende; im Evaluationslabor erfüllt er nicht den semantischen C-Arm; siehe [Evaluation & Forschung](evaluation_und_forschung.md)).
  - Weitere Zustände: `VALIDATED_PROPOSAL`, `NOT_NEEDED_BY_REVIEW` (bei E ohne zusätzlichen LLM-Call), `NOT_EXECUTED_NO_CONTEXT`, `REJECTED_REQUIRES_HUMAN`, `UNAVAILABLE_REQUIRES_HUMAN`, `NO_CONTEXT_REQUIRES_HUMAN`, `BLOCKED_INJECTION_REQUIRES_HUMAN`, `PLANNING_INCOMPLETE`.

---

## 6. Frontend-Architektur, Cockpit & Vollständige REST-API

### 6.1 Streamlit-Architektur, Module & Polling-Verhalten (IST)

- **Technologiestack:** `streamlit==1.67.0`, `httpx==0.28.1`, `streamlit-pdf==2.1.0` (`frontend/requirements.lock`, Container `python:3.12.16-slim-bookworm`, UID/GID `10001:10001`). Keine Node-/React-Toolchain, keine externen CDNs/Fonts/Tracker, keine Browser-Persistenz (`localStorage`/`IndexedDB`).
- **12 Navigationsseiten (`frontend/navigation.py`):**
  - **ARBEITSBEREICH (`WORK_PAGES`, 5):** `Dashboard`, `Neue Begutachtung`, `Meine Begutachtungen`, `Quellenprüfung`, `DHBW-Richtlinien`.
  - **Technik & Verwaltung (`TECH_PAGES`, 7, im Expander):** `Agent Control Center`, `Model Center`, `Evaluation Lab`, `HPC Batch`, `Security Center`, `Systemstatus`, `Einstellungen`.

| Frontend-Modul (`frontend/`) | Verantwortung |
|---|---|
| `app.py` | App-Shell (`layout="wide"`), lädt `/api/v1/security/status`, zeigt Testmodus-Banner, steuert 12 Seiten, bewahrt Sitzungsentwürfe bei Backend-Ausfall. |
| `navigation.py` | Sidebar-Routing (`WORK_PAGES`/`TECH_PAGES`), Sitzungs-`assessment_id`, Engine-Label-Projektion (`LOCAL_OLLAMA_PILOT`, `LOCAL_VLLM_PILOT`, `LOCAL_MAGNITUDE_PILOT`, sonst Mock). |
| `pages.py` | `Dashboard`, 5-Schritte-Anlageassistent, Fallliste, `Quellenprüfung`, `DHBW-Richtlinien`, `Model Center`, `Evaluation Lab`, `Security Center`, `Systemstatus` (1-s-Fragment), `Einstellungen` (Layout + explizites Sitzungsleeren). |
| `assessment_review.py` | Fallkopf/Stepper/Nächster Schritt inkl. aktivem Betreuer-Preset, KI-Status (5-s-Fragment), Erstbewertung inkl. `academic-context`-Ansicht, statischer 13-`MENSCH`-Fragen-Checkliste (`/human-questions`) und optionaler Schicht-1-Erfassung (13 `MENSCH`-Antworten, 18 DHBW-Kriterien mit Tendenz/„nicht relevant“), `human-review/start`, Importvorschau & JSON-Sitzungsbackup, `MANUAL_ONLY`, Freigabe, 6 Post-Release-Tabs (inkl. `Schicht 1 (Katalog)`), `reviewer_workspace` (Timer, Notizen, 18 Methodenfamilien via S4 `/methods`), S2-Befundzuordnung (`include_s2_finding_ids`), `scientific_evidence`, `document-security`, `draft`, `case_admin`. |
| `s1_view.py` | Schicht-1-Cockpitansichten: zuschaltbare Pre-Release-Checkliste der 13 `MENSCH`-Fragen (`/human-questions`, 0 KI-Inhalt) und Post-Release-Ansicht für `/s1-results` (`research_core` mit `MODEL_INTERPRETATION`-Hinweis, Standardregel-Zählungen ohne Tendenz/Punkte, gefilterte S1-Befunde, Preset-Abweichungen, Sub-Checks, SCRUM-21-Budget und `human_adjusted_rule`) sowie `render_human_aids` (Materialimport und Hinweise zu `MENSCH`-Fragen über `/human-aids`); beides in `MANUAL_ONLY` und vor Freigabe gesperrt. |
| `evidence.py` | `document_reader` (Textleser + seitenübergreifende Suche + `extraction_warnings` + `render_original_pdf` via `st.pdf`), `review_explorer` (3 Spalten oder 3 Tabs, Delta-Toggle default AUS, Filter), `finding_card` (Beleg/Gegenbeleg nebeneinander, Quality-Gate/NLI/Blind-Expander), `evidence_card`. |
| `sources.py` | Lokaler Quelleninspektor (nur freigegebene Fälle): Literaturfilter, DOI/ISBN/Snapshot-SHA-256/Retraction-Abdeckung, Originalspanne auf Klick. |
| `hpc.py` | Seite `HPC Batch`: prüft `/api/v1/hpc/config`, startet Jobs (`POST /api/v1/hpc/jobs`), zeigt Statuskarten, Log-Tail, Cancel/Delete und `summary.json`/`results.jsonl` (erste 50 Einträge). |
| `api_client.py`, `egress.py` | Einziger HTTP-Client (`request_backend`, `request_pdf`) über `PinnedBackendTransport`; Host-/Port-/DNS-Pinning, Timeouts, 8-MB-Limit für normale Antworten, bis 30 MB für Original-PDFs, PDF-Magic-Prüfung, feste deutsche Fehlertexte (`DOMAIN_ERROR_MESSAGES`). |
| `revision_editor.py` | Optimistische Nebenläufigkeit je `(path, scope, target)`: hält gelesene `revision`, erkennt Drift, zeigt Diff-Expander, verlangt expliziten Abgleich ohne Entwurfsverlust oder Auto-Retry. |
| `retention.py` | `@st.fragment(run_every="30s")` lokaler Countdown aus Backend-`expires_at` (`Europe/Berlin`), Warnung ≤ 5 min und bei Ablauf; verlängert nie die Server-TTL. |
| `design.py`, `viewmodels.py` | Lokale CSS-Tokens (`#9F2338`, `#202735`, `#F6F7F9`, `#245FCC` 3-px-Fokusring, `prefers-reduced-motion`), neutrale Status-Badges, Screenreader-Stepper-Text; reine Projektionen (`HUMAN_FIELD_LIMITS`: Beobachtung/Begründung 1000 Zeichen, Stärken/Schwächen/Fragen/Referenzen 600 Zeichen; `human_draft_export`; `human_review_gaps`). |
| `report_export.py` | Eigenständige, HTML-escapte A4-Druckansicht (`draft_html`) des deterministischen Entwurfs (0 JS, 0 externe Assets, CSP-Meta `default-src 'none'`, `noindex`, `RESTRICTED`-Hinweis, Browser-PDF-Druck). |
| `control_center.py` | Ausdrücklich als Legacy-A–D-Demo markiert (`Agent Control Center`), 5-s-Aktivfragment, Allowlist-Graphviz-DOT-Renderer, Legacy-Befundreview. |

- **Fragment- & Polling-Verhalten (verifizierter Live-Code):**
  - *Bedarfsgesteuerte `@st.fragment`s ohne Timer:* `render_document_text`, `render_original_pdf`, `review_explorer` — jeder Rerun fragt FastAPI erneut ab, sodass ACL, Embargo und PDF-Policy nie clientseitig zwischengespeichert werden.
  - *Aktives 5-s-Fragment:* `assessment_review.py::render_active_status` und `control_center.py::render_active_run_status` (`@st.fragment(run_every="5s")`, GET-only, **nur während aktiver Läufe**).
  - *30-s-Lokalfragment:* `retention.py::render_retention` (0 HTTP-Requests).
  - *1-s-Fragment auf `Systemstatus`:* `pages.py::render_system_status` pollt `/health` und `/api/v1/system/resources` per `@st.fragment(run_every="1s")`, solange die Seite geöffnet ist.
  - *Blockierendes 5-s-Polling in `hpc.py`:* `frontend/hpc.py` verwendet bei aktiven HPC-Jobs (`PENDING`..`RUNNING`) ein blockierendes `time.sleep(5)` + `st.rerun()` (kein `@st.fragment`).

### 6.2 Human-First UI-Workflow: IST (14.12.2026) vs. Gesamtkonzept v1.3 Cockpit (SOLL)

Im **IST** bietet jeder geöffnete Fall einen einheitlichen Kopf (Titel, Klassifikations-/Zustands-Badges, visueller + Screenreader-Stepper, `Ihr nächster Schritt`, lokaler `expires_at`-Countdown) sowie die `Fallverwaltung` am Seitenende. Der 5-Schritte-Assistent erlaubt neben serverseitigen Dokumenten einen betreibergebundenen Upload freigegebener synthetischer/öffentlicher PDFs; freie private Uploads bleiben gesperrt. Seitenfortschritt, Text-/Originalvorschau und Hashbestätigung gehen der Übernahme voraus. Der regelbasierte Deckblattvorschlag für Studiengang/Jahrgang ist unverbindlich und ersetzt keine Nutzerbestätigung. Neue Assistentenfälle verwenden `AI_ASSISTED`; `MANUAL_ONLY` bleibt für bestehende Fälle und den API-Vertrag erhalten. Die unabhängige Erstbewertung unterstützt optionales Prüferfeedback je Abschnitt 1–4 und insgesamt; es wird im Snapshot eingefroren und nie in den KI-Zweig gegeben. JSON/YAML/PDF/DOCX-Bewertungsimporte bleiben lokale Vorschauen; ein optionaler PDF-/DOCX-Katalogimport bleibt ein editierbarer fallbezogener `DRAFT` ohne Modell. Nach expliziter Freigabe öffnet sich der 5-Tab-Arbeitsbereich (`Übersicht`, `Belege & Befunde`, `Entscheidungen`, `Gutachten`, `Weitere Prüfungen`); in `MANUAL_ONLY` verkürzt sich die Oberfläche auf 3 Tabs (`Schlussentscheidungen`, `Gutachtenentwurf`, `Weitere Prüfungen`).

| Dimension | Live-Frontend IST (14.12.2026) | Gesamtkonzept v1.3 Cockpit SOLL ([Gesamtkonzept](gesamtkonzept.md)) | Gap / Abgleich |
|---|---|---|---|
| **Anlage & Betreuer-Preset** | 5-Schritte-Assistent (`PA1`/`PA2`/`BA`, `DS-AI`/`WI`, Jahrgang, serverseitiges Dokument oder freigegebener betreibergebundener PDF-Upload, Beispiel-/Experimentprofil und **`supervisor_preset`** Default `neutral`); Preset im Fallkopf und in Provenienz/Snapshot gebunden. Neue Assistentenfälle sind `AI_ASSISTED`. | Ergänzt **`supervisor_preset`** (Default `"Neutral"`) für Palleduhn-„?“-Regeln, hash-gebunden und als Preset-Badge sichtbar. | `MANUAL_ONLY` bleibt im API-Vertrag und für bestehende Fälle erhalten; Uploads sind auf synthetische/freigegebene öffentliche Dokumente begrenzt. Fachliche Freigabe der Palleduhn-Werte (`SCRUM-20`) steht aus. |
| **Erstbewertung** | Beispielprofile (3 Kriterien) bzw. PA1-Experimentprofil; volles Kriterienformular; optionales Abschnitts-/Gesamtfeedback sowie optionale Erfassung der 13 `MENSCH`-Antworten und 18 Katalogkriterien vor Freigabe; Antworten bleiben aus dem KI-Zweig ausgeschlossen. | **4 Blöcke · 18 DHBW-Kriterien** + kompakte Checkliste der **13 `MENSCH`-Fragen** (`1.2-M1`, `2.5`, `4.4-M1` etc.). | Das 6-Kriterien-Profilformular bleibt (`W15`); Kataloginputs werden im unveränderlichen Snapshot gehalten. 113 Katalogfragen bleiben bis zur Fachfreigabe `BLOCKED_APPROVAL` (`ENABLE_S1_EXECUTOR`, Default aus). |
| **Cockpit-Reihenfolge & PDF** | 5 Tabs; **neutrale Belege & Gegenbelege zuerst**, Delta-Vergleich per Checkbox **standardmäßig AUS**; Textleser + `st.pdf` ohne synchronisierte Highlight-Boxen. | **Evidenz vor Tendenz** + 4-Blöcke-Ansicht, harte Befunde sofort mit Beleg, `CHALLENGED`/unsichere Befunde eingeklappt, synchronisierte PDF-Markierung, Tendenz nur hinter Flag `OF-10` (Punkte AUS `G12`). | Anti-Bias-Default (Evidenz zuerst, Delta opt-in) im IST vorhanden; 4-Blöcke-Gruppierung, PDF-Bounding-Box-Sync und `OF-10`-Flag fehlen. |
| **Spezial-Ansichten** | `Quellenprüfung` als eigene Seite + Tab `Weitere Prüfungen`; freigegebene Belegkarte, Fadenkarte, Memo und Literaturartefakte im Entscheidungsbereich. | **4 Spezial-Tabs im Cockpit:** (1) Belegkarte (Claim-Tracing), (2) Literatur, (3) Kolloquiums-Fragen (5–10), (4) Prüfprotokoll (G10 + Verwerfungs-Trichter). | Teildaten vorhanden (`scientific_evidence`, `provenance`, `document-security`), dedizierte Tabs sind eine eigene Cockpit-Aufgabe. |
| **Methodenfamilien** | **18** vereinheitlichte `DRAFT`-Profile aus `config/method_profiles/` über S4 `GET /api/v1/assessments/methods` im Backend & Frontend. | Versionierte DS/Tech- & WI/Empirie-Profile inkl. `severity` für den `Methoden-Advocatus-Diaboli`. | Technische Drei-Wege-Drift behoben; fachliche Freigabe der 18 `DRAFT`-Profile steht aus. |
| **Entscheidungen & Fließtext** | `Human Decision Ledger` (`expected_revision`, 409, 7 Labels, keine Vorauswahl); **deterministischer Entwurf** + HTML-Druckansicht (Browser-PDF) und TXT (kein Markdown-Export: übernommener Modelltext erreicht keinen Markdown-Viewer). | Identischer Ledger; danach **KI-Fließtext-Entwurf** (`mistral-small3.2:24b`) nur aus `ADOPT`/`MERGE`/`CORRECT` mit Befund-ID je Satz + Gate-1-Nachprüfung (`MANUAL_ONLY` deterministisch); freie Nachbearbeitung. | Ledger & HTML-Druckansicht bereits im IST; KI-Fließtext-Generator erst nach `RESTRICTED`-Privacy-Freigabe & Modellabnahme. |
| **Freie KI-Diskussion** | Formular für `POST /discussion` im Tab `Entscheidungen` vorhanden, serverseitig durch `RESTRICTED`-Gate blockiert (`POST /manual-review` entsperrt Entscheidungen). | Explizit **Out-of-Scope (`TH-13`)**. | Effektiv blockiert; dead UI-Formular nach endgültiger `TH-13`-Bestätigung entfernbar. |

### 6.3 Vollständiger REST-API-Vertrag (verifiziert gegen `backend/app/`)

Die Live-Endpunkte (87 Operationen im OpenAPI-Schema) wurden direkt gegen `backend/app/main.py` sowie `backend/app/api/{routes,control,assessments,hpc}.py` abgeglichen. Im nativen Entwicklungsmodus liefert `http://localhost:8000/docs` das generierte OpenAPI-Schema. Es gibt ausdrücklich **keine** HTTP-API für Evaluationsberichte.

#### Zentraler Frontend-Transport, Timeouts & HTTP-Fehlercodes (`api_client.py`, `egress.py`)

- **Transport-Pinning (`PinnedBackendTransport`):** Zulässig sind ausschließlich `("http", "backend", 8000) -> {"172.30.10.2"}`, `("http", "localhost", 8000) -> {"127.0.0.1", "::1"}`, `("http", "127.0.0.1", 8000) -> {"127.0.0.1"}`, `("http", "::1", 8000) -> {"::1"}`. Einzelner DNS-Lookup an geprüfte IP gepinnt, `trust_env=False`, `retries=0`, `follow_redirects=False`. Userinfo, Query-Strings, Fragmente, `//`-Pfade, Methoden außerhalb `{GET, POST, DELETE}` (`PUT` nur für `/api/v1/assessments/<ID>/human-aids/inputs`), Kwargs außerhalb `{"json"}` sowie Pfade außerhalb `/health` oder `/api/v1/*` werden abgewiesen.
- **Timeouts & Größenlimits:** `GET`/`DELETE` fest **15 s**; `POST` via `FRONTEND_REQUEST_TIMEOUT` (Default **320 s**, `0 < t <= 1800`, muss `LLM_CHAT_TIMEOUT + LLM_STATUS_TIMEOUT` übersteigen); normale Antworten maximal **8.000.000 Bytes**, Original-PDF-Abrufe maximal **30.000.000 Bytes**. `request_pdf` verlangt Pfadende `"/original-pdf"`, `Content-Type: application/pdf` und `%PDF-`-Header.
- **Sanitisierte Fehlerübersetzung:** Rohe Backend-`detail`-Texte, HTML oder Stacktraces werden nie angezeigt. Feste deutsche Meldungen decken **HTTP `401`, `403`, `404`, `405`, `408`, `409`, `413`, `422`, `423` (Dokumentsicherheitssperre), `429`, `502`, `503`, `504`** sowie die festgelegten `(status, code)`-Einträge in `DOMAIN_ERROR_MESSAGES` ab (u. a. `(409, "REVIEW_REVISION_CONFLICT")`, `(403, "ORIGINAL_PDF_NOT_CLEARED_FOR_PREVIEW")`, `(403, "MANUAL_ONLY_AI_DISABLED")`, `(403, "S1_EXECUTOR_DISABLED")`, `(409, "S1_RESULTS_UNAVAILABLE")`, `(422, "REVIEW_IMPORT_CONFIRMATION_REQUIRED")`).

#### Kern-, System- und Legacy-Steuerungsendpunkte (`main.py`, `routes.py`, `control.py` — 18 Routen)

| Methode | Pfad | Zweck & Schutzgrenzen |
|---|---|---|
| `GET` | `/health` | Backend-Liveness (auch ohne geladene Modelle gesund). |
| `GET` | `/api/v1/security/status` | `SECURITY_MODE`, Inferenzlabel, `classification_default` (`RESTRICTED`), `sperrvermerk`, `identity` (`SYNTHETIC_DEMO_ONLY`), `network` (`HOST_ACCEPTANCE_PENDING`), `retention_seconds`, aktivierte Modelle, Readiness-Blocker. |
| `GET` | `/api/v1/status` | Backend-/Provider-/Standardmodell-Status inkl. `inference_engine` & `provider_status` (Legacy-Feld `ollama` meldet `not_configured` unter vLLM/Magnitude). |
| `GET` | `/api/v1/models` | Lokale Modellliste (Name, Größe, Digest). |
| `GET` | `/api/v1/models/status` | Registry-Einträge, providergebundene Discovery, aktive Engine, `engine_comparison` (Ollama/vLLM/Magnitude, ungemessene Vergleiche `null`; Mock ≠ reales Artefakt). |
| `GET` | `/api/v1/models/capabilities` | Empirische Capability-Records (derzeit leer) + `engine_results` (`configuration_is_approval: false`). |
| `POST` | `/api/v1/chat` | Feste synthetische Konnektivitätsprobe (nur `{"prompt": "Test"}`). |
| `GET` | `/api/v1/agents` | Statische Agentendefinitionen & ACL-gefilterte Legacy-Instanzen (keine Assessment-Agenten). |
| `GET` | `/api/v1/agents/{agent_id}` | Laufzeitstatus eines ACL-geprüften Legacy-Agenten. |
| `GET` / `POST` | `/api/v1/runs` | Legacy-A–D-Läufe listen / starten (HTTP 202, nur `synthetic-demo`, gesperrt in `local_pilot`). |
| `GET` | `/api/v1/runs/{run_id}` | Status, Fortschritt, Metriken, Snapshots, Ausgabe eines Legacy-Laufs. |
| `GET` | `/api/v1/runs/{run_id}/graph` | Agentenknoten und Parent-Child-Kanten des Legacy-Laufs. |
| `GET` | `/api/v1/runs/{run_id}/findings` | Befunde, Evidenz, Reviews und Konflikte des Legacy-Laufs. Bewusste Ausnahme vom `released()`-Embargo: Legacy-Läufe haben keine Human-First-Phase, verarbeiten ausschließlich das servereigene `synthetic-demo` (`RunRequest.document_id` ist ein Literal) und sind im `local_pilot` gesperrt. |
| `POST` | `/api/v1/runs/{run_id}/cancel` | Laufenden Legacy-Lauf abbrechen. |
| `DELETE` | `/api/v1/runs/{run_id}` | Legacy-Lauf inkl. Dokument, Agenten und Befunden löschen (HTTP 204). |
| `POST` | `/api/v1/runs/{run_id}/findings/{finding_id}/review` | Fallgebundenes Legacy-Befundreview (`ACCEPTED`/`REJECTED`, Notiz, optional `edited_statement`; fremde Run-IDs: 404). |
| `GET` | `/api/v1/system/resources` | OS-CPU/RAM, aktive Läufe/Agenten, aktive Engine; bei offenem Assessment-Embargo werden vLLM-Aktivitätsmetriken und Zähler unterdrückt (`null`). |

### Fallbezogene Endpunkte

Prefix: `/api/v1/assessments` (`backend/app/api/assessments.py` — **62 Routen**, gesamt **87 Operationen im OpenAPI-Schema**). Alle fallbezogenen Endpunkte prüfen Objekt-ACL; fehlende oder fremde `{assessment_id}` liefern einheitlich **HTTP 404**.

| Methode | Pfad-Suffix | Zweck & Schutzgrenzen |
|---|---|---|
| `GET` / `POST` | `` *(Sammlung)* | ACL-gefilterte Metadatenliste (embargo-sicher) / Fall anlegen (HTTP 201, `profile_confirmed: true`). |
| `GET` | `/methods` | **S4-Methodenkatalog (`MethodCatalogResponse`):** Einzige kanonische Liste aller 18 versionierten Methodenprofile (`config/method_profiles/`, aktuell sämtlich `DRAFT`) inkl. `domain`, `approval_status`, `pitfalls`, `alternatives` und Check-`severity` für Backend & UI (0 KI, keine Falldaten). |
| `GET` | `/profiles` | Angebotene `PUBLIC`-Kataloge ohne `CANDIDATE`-Status (`EXAMPLE`/`EXPERIMENT`). |
| `GET` | `/pilot-documents` | Registrierte `PUBLIC`-Pilot-PDFs aus `PILOT_DOCUMENT_DIR` (503 bei Katalogfehler/-drift). |
| `POST` | `/pdf-imports` | Betreibergebundenen Upload annehmen und begrenzten Extraktionsworker starten (HTTP 202; höchstens 30.000.000 Bytes). |
| `GET` | `/pdf-imports/{import_id}` | Importstatus und tatsächlich verarbeiteten Seitenfortschritt lesen. |
| `GET` | `/pdf-imports/{import_id}/document` | Extrahierte Vorschau und Originaloffsets des zugriffsgeschützten Imports lesen. |
| `GET` | `/pdf-imports/{import_id}/original-pdf` | Originalbytes des eigenen Imports für die lokale Vorschau abrufen. |
| `POST` | `/pdf-imports/{import_id}/cancel` · `/retry` · `/adopt` | Import abbrechen, bis zu drei Versuche ausführen oder nach Hash-/Rechte-/Vollständigkeitsprüfung ausdrücklich übernehmen. |
| `DELETE` | `/pdf-imports/{import_id}` | Import und zugehörige flüchtige Daten löschen. |
| `POST` | `/rules-preview` | Validierte Vorschau der Mosbacher Richtlinien für `(program, cohort, work_type)` (keine Freigabe). |
| `POST` | `/academic-context/template` | Arbeitsunabhängigen `PENDING`-`AcademicContext`-Entwurf für Profil/Studiengang/Jahrgang erzeugen. |
| `POST` | `/academic-context/approve` | Typisierten `AcademicContext` freigeben; erfordert serverseitiges Recht `approve_rubric` (Demo: **403**, Drift/Fehler: **409**). |
| `GET` | `/{assessment_id}` | Neutraler öffentlicher Fallstatus inkl. `expires_at` und `supervisor_preset` (keine embargo-geschützten KI-Inhalte/Zahlen). |
| `GET` | `/{assessment_id}/academic-context` | Zugewiesener eingefrorener Kriterien-/Erwartungsstand vor Erstbewertung (ohne KI-Bewertungen und ohne Ankerbeispiele). |
| `GET` | `/{assessment_id}/document` | Zugewiesener extrahierter Dokumenttext. |
| `GET` | `/{assessment_id}/original-pdf` | Erneut geprüfte `PUBLIC`-Pilot-PDF (`application/pdf`, `inline; filename="review-document.pdf"`); 404 bei synthetischen Fixtures, **403** bei Sicherheitsindikatoren, **409** bei Versionsdrift. |
| `POST` | `/{assessment_id}/human-review/start` | Idempotenter Start-Zeitstempel der menschlichen Erstbewertung. |
| `POST` / `GET` | `/{assessment_id}/human-review` | Vollständige unabhängige Erstbewertung einfrieren (`HUMAN_INITIAL_REVIEW`) / eigenen eingefrorenen Snapshot lesen. |
| `POST` / `GET` / `DELETE` | `/{assessment_id}/human-review/import-preview` | Lokale JSON/YAML/PDF/DOCX-Importvorschau erzeugen (0 KI, 422 bei Ablehnung, 409 nach Freeze/Drift) / abrufen / verwerfen. |
| `POST` / `GET` / `DELETE` | `/{assessment_id}/catalog-import-preview` | Optionalen PDF-/DOCX-Katalog als fallbezogenen `DRAFT` ohne KI importieren, lesen oder verwerfen; bestehende IDs und menschliche Fragen bleiben unverändert. |
| `POST` | `/{assessment_id}/catalog-import-preview/edits` | Explizite Bearbeitungen am nicht aktivierbaren Katalogentwurf speichern. |
| `POST` | `/{assessment_id}/ai-review` | Unabhängigen KI-Zweig asynchron starten (HTTP 202; 403 in `MANUAL_ONLY`). Mit `ENABLE_S1_EXECUTOR` läuft darin Schicht 1 mit eigenem Aufruf-/Tokenbudget (`s1_max_model_calls`, `s1_max_tokens`); ein Fehler setzt nur `s1_status: FAILED`, nie den KI-Zweig auf `FAILED`. |
| `POST` | `/{assessment_id}/release` | Explizite Vergleichsfreigabe (`{confirmed: true}`) nach beiden vollständigen Snapshots. |
| `GET` | `/{assessment_id}/comparison` | **Gegatet durch `released()` (409 vor Freigabe):** Vergleichsprojektion inkl. `review_worklist` (`ReviewWorklistResponse`) und `scientific_evidence`. |
| `GET` | `/{assessment_id}/scientific-evidence` | **Gegatet durch `released()` (409):** `ScientificEvidenceResponse` (Graph-Spannen, 126-Fragen-Abdeckung, Relationen, V1–V5-Events, ungültige Fundstellen nur im Prüfprotokoll). |
| `GET` | `/{assessment_id}/s2-results` | **Gegatet durch `released()` (409):** Schicht-2-Laufbericht (`S2ResultsResponse`, `s2-run.v1`): Status je Agent inkl. Methodik-Planner (`COMPLETED`/`PARTIAL`/`NOT_RUN`/`FAILED`/`DISABLED` mit Grundcode), Rohbefunde und ungewichtete UnifiedFindings vor Gate 1, Claim-Tracing-Karte, Budget; `automatic_grade_effect=false`. `bibliography_spans` listet alle als Literatur klassifizierten Blöcke mit ID, Seite und halboffenem Zeichenbereich. `gate_changes` kopiert `audit_protocol.s2_gate_changes` aus dem gebundenen Filterpaket. Jeder durch Gate 2 geleitete S2-Befund und jeder Kriterienbefund ohne Fragen-ID bleibt als Kopie nach Gate 1 mit Originalzustand, Belegen, letztem Gate-2-Ereignis, Grundcodes, Scan-Herkunft, Zeitpunkt und bekannten Modell-/Versionsdaten sichtbar. Dieser Stand vor Gate 3 erteilt keine Übernahmeberechtigung. `gate1_rejections` listet die in Gate 1 abgelehnten S2-Befunde mit Grundcode. Zusätzlich `adoptable_finding_ids` (nach Gate 1–3 übernehmbar), `assigned_to` (aktuelle Zuordnung im Ledger) und `suggested_criterion` (reiner Anzeigevorschlag, nicht vorausgewählt). 409 `S2_RESULTS_UNAVAILABLE`, wenn Schicht 2 nicht lief. |
| `GET` | `/{assessment_id}/quality-filter` | **Gegatet durch `released()` (409):** S5-Cockpit-Paket (`CockpitFilterPackage`: Block-Karten 1–4, Kolloquiums-Fragen, Prüfprotokoll, CT-03-Verknüpfungen, S1-Gate-Report, Standardregel mit `show_tendency` AUS, optionales Panel AUS). |
| `GET` / `POST` | `/{assessment_id}/prose-draft` | **Gegatet durch `released()` + vollständigen Decision Ledger (409 davor, 403 in `MANUAL_ONLY`):** Post-Ledger-Fließtext-Entwurf nach Palleduhn Kap. 3.5 (nur übernommene Befunde, Befund-IDs je Satz, Gate-1-Nachprüfung; KI-Texter respektiert `PolicyEngine` für `RESTRICTED`, deterministischer Fallback aktiv). Jeder Entwurf trägt `ledger_basis_sha256`; ein gespeicherter Entwurf, dessen Ledger-Auswahl sich geändert hat, wird nicht ausgeliefert (GET erzeugt deterministisch neu mit Warnung, `GET /quality-filter` meldet `prose_draft_stale`). |
| `POST` | `/{assessment_id}/prose-draft/revisions` | **Gegatet durch `final_review_record()` (409 vor Freigabe/Ledger, 409 bei `expected_revision`-Konflikt):** Speichert menschliche Entwurfsüberarbeitungen append-only als `HUMAN_DRAFT_REVISION` im Decision Ledger (auch in `MANUAL_ONLY`, 0 KI-Aufrufe). Der Text wird deterministisch gegen die aktuelle Ledger-Auswahl validiert (`mode="HUMAN_REVISED"`, Zähler für unverknüpfte/markierte Sätze und Gate-1-Nachprüfung in Antwort und Ledger-Eintrag); auf veraltetem Entwurf → 409 `PROSE_DRAFT_STALE_REGENERATE`. |
| `GET` | `/{assessment_id}/provenance` | **Gegatet durch `released()` (409):** Vollständiges Provenienz- und Ressourcenmanifest inkl. `adaptive_planning`, `supervisor_preset` und `s1_results_sha256`. |
| `GET` | `/{assessment_id}/s1-results` | **Gegatet durch `released()` (409), danach `ENABLE_S1_EXECUTOR` (403):** liest nur das im unabhängigen KI-Lauf einmal berechnete Schicht-1-Ergebnis (`S1ResultsResponse`: Coverage, Befunde, Teilprüfungen, `research_core` mit `MODEL_INTERPRETATION`-Provenienz, `gate_routes`, `gate_report`, Standardregel-Zählungen, `scope_deviation`, Budget mit gemessenem Verbrauch, Digest); kein Lauf über GET, ohne Ergebnis **409** `S1_RESULTS_UNAVAILABLE`. `gate_changes` projiziert die gespeicherte Erstantwort, bei neuen Läufen ursprüngliche Begründungen und UTC-Entscheidungszeit, Gate-Urteil, effektive Antwort, Regelzulassung, Grundcodes, Modell und Gate-Version. Eine Gegenstelle wird über den Locator aus den Dokumentseiten gelesen. Bei Altständen bleibt die Ableitung aus der Route gekennzeichnet, die Zeit des nachgelagerten Filterereignisses kann ersatzweise vorliegen. Zusätzlich `human_adjusted_rule`: dieselbe Standardregel nach Freigabe deterministisch neu gezählt mit den menschlichen Eingaben „nicht relevant“ (G5) und `4.4-M1` (Zustimmung); `null` ohne solche Eingaben. Das gespeicherte unabhängige Ergebnis und sein Digest bleiben unverändert. Schicht 1 läuft parallel zu Schicht 2 (eigene Kopie, eigene Budgets, kein Zugriff auf Schicht-2-Ergebnisse) und wird nur gespeichert, wenn Schicht 2 erfolgreich ist. `UnifiedFinding.versions.catalog` = `<version>@sha256:<Katalogdigest>`. |
| `GET` | `/{assessment_id}/human-questions` | Die 13 `MENSCH`-Fragen und die 18 DHBW-Kriterien (`criteria` mit `not_relevant_allowed`) als statischer Katalogtext; vor Freigabe lesbar, ohne KI-Inhalt (`ai_answer_allowed: false`). |
| `POST` | `/{assessment_id}/human-review` | Additive optionale Felder `question_answers` (nur `MENSCH`-IDs, `ja`/`nein`/`unklar`/`nicht_anwendbar` nur mit Katalogausnahme) und `catalog_criteria` (18 Katalog-IDs, Tendenz `--`…`++` oder `not_relevant` nur bei `nicht_relevant ≠ nie`, nie beides); Verstoß **422** `HUMAN_CATALOG_INPUT_INVALID`. Bestandteil des unveränderlichen `HUMAN_INITIAL_REVIEW`-Snapshots; nie KI-Eingang. |
| `PUT` | `/{assessment_id}/human-aids/inputs` | Menschliches Hilfsmaterial (`HumanAidInputs`: Aufgabenstellung, Zustimmungstext, Plagiatsbericht als Liste `passage`/`source`/`similarity`, Pflichtbestätigung Testmaterial). Antwort `HumanAidInputSummary` nur mit Metadaten; nicht Teil der Bindung, der KI-Eingaben oder der Regel. |
| `GET` | `/{assessment_id}/human-aids` | **Gegatet durch `released()` (409):** `HumanAidsResponse` mit deterministischen Hinweisen zu `1.2-M1`, `4.1-M1`, `4.4-M1`, `4.5-M1` (`human-aids.v1`, `model_calls: 0`, `rule_input: false`, `ai_answer_allowed: false`). Fundorte belegen nur den Ort; eine Bildfläche ist kein Unterschriftsnachweis. In `MANUAL_ONLY` gesperrt. |
| `GET` | `/{assessment_id}/findings/{finding_id}/evidence` | **Gegatet durch `released()` (409):** Einzelbelegkarte mit Originaltext und Gegenbeleg-Kandidaten. |
| `GET` / `POST` | `/{assessment_id}/academic-checks`, `/{assessment_id}/academic-decisions` | **Gegatet durch `released()` (409):** Lokale Formal-/Quellenprüfungen abrufen / menschliche Annahme- oder Ablehnungsentscheidung speichern. |
| `GET` / `POST` | `/{assessment_id}/document-security`, `/{assessment_id}/document-security/review` | Dokumentsicherheits-Scanbefunde prüfen & menschliche Freigabeentscheidung nach Erstbewertung erfassen. Beide Antworten zeigen für `OPTIONAL_LOCAL_MODEL` vor KI-Freigabe einen festen Hinweis. Erst nach `released()` ist die Modellbegründung sichtbar. |
| `POST` | `/{assessment_id}/finding-feedback` | **Gegatet durch `released()` (409):** Strukturiertes Befundfeedback (`ACCEPT`..`MANUAL_REVIEW_REQUIRED`, optionale `error_class`). |
| `POST` | `/{assessment_id}/reviewer-notes` | **Gegatet durch `released()` (409):** Versionierte Gutachternotizen mit `expected_revision` (409 bei Konflikt) und Opt-in `include_in_draft`. |
| `POST` | `/{assessment_id}/review-methods` | **Gegatet durch `released()` (409):** Bestätigung angewandter Methoden mit wörtlichem Belegzitat. |
| `POST` | `/{assessment_id}/reviewer-time` | **Gegatet durch `released()` (409):** Explizite `START`/`STOP`-Zeiterfassung im Arbeitsbereich. |
| `POST` | `/{assessment_id}/discussion` | **Gegatet durch `released()` (409):** Weiterleitung von `RESTRICTED`-Eingaben an Modelle derzeit durch Privacy-Gate blockiert. |
| `POST` | `/{assessment_id}/manual-review` | Dokumentierte manuelle Prüfung ohne KI-Diskussion (`{confirmed: true}`), schaltet Schlussentscheidungen frei. |
| `GET` / `POST` | `/{assessment_id}/decisions` | Kriterienentscheidungen lesen / versioniert speichern (`expected_revision`, 409 bei Konflikt, 7 `resolution`-Labels, kein Default für `include_ai_finding`); nach Freeze auch in `MANUAL_ONLY`. Optional `include_s2_finding_ids` (≤ 7): Die Gutachter:in ordnet übernehmbare Schicht-2-Befunde selbst dem Kriterium zu — jeder Befund nur einmal (409 `S2_FINDING_ALREADY_ASSIGNED`), nur nach Gate 1–3 (409 `S2_FINDING_NOT_ADOPTABLE`), nicht mit `KEEP_HUMAN`/`REJECT_AI`/`FURTHER_REVIEW`/`LEAVE_OPEN` (422), nie in `MANUAL_ONLY` (403); übernommene Befunde fließen mit Befund-ID und Zitat in den Post-Ledger-Fließtext. |
| `GET` | `/{assessment_id}/decision-ledger` | Vollständiger versionierter Entscheidungsverlauf (in `AI_ASSISTED` embargo-gegatet; in `MANUAL_ONLY` ab Freeze lesbar). |
| `GET` / `POST` | `/{assessment_id}/draft`, `/{assessment_id}/finalize` | Deterministischen Gutachtenentwurf abrufen (`READY_FOR_FINALIZATION`) / unveränderlich finalisieren (`{confirmed: true}`). |
| `POST` / `DELETE` | `/{assessment_id}/cancel`, `/{assessment_id}` | Fall abbrechen (terminal) / flüchtigen Fall löschen (HTTP 204; Pilot-Dokumentkatalog bleibt erhalten). Vor dem Löschen wird ein inhaltsfreies `DELETE`-Audit-Ereignis geschrieben (ebenso beim Ablauf der Aufbewahrungsfrist). Scheitert dieser Eintrag, wird der Fall nicht gelöscht. Beim Ablauf betrifft das nur diesen Fall, die übrigen werden weiter gelöscht. |

#### HPC-Batch-Endpunkte (`backend/app/api/hpc.py`, Prefix `/api/v1/hpc` — 7 Routen)

Operator-Entwicklungspfad mit der SSH-Identität des Operators: Der Router wird nur bei `deployment_mode = "local"` eingebunden (die 87 Operationen gelten für diesen Modus; in `university` fehlen die 7 HPC-Routen). Jede Route prüft `process` (sonst 403 `HPC_ACTOR_DENIED`). Die Middleware weist allen Anfragen dieselbe Demo-Identität mit diesem Recht zu. Damit fehlt die Trennung von Operator und Benutzer. Ein Abbruch ruft auf dem Cluster `scancel` auf. `CANCELLED` steht dort nur, wenn die Warteschlange den Job nicht mehr führt, sonst `CANCEL_UNCONFIRMED` (nicht am Cluster geprüft). `models`, `prompts`, `time_limit` und `mem` sind per Pattern eingeschränkt (kein führendes `-`, keine Steuerzeichen). `hpc_job_service.require_safe_argv` prüft vor dem Start erneut. Der Subprozess erbt keine Token-/Key-/Passwort-Variablen (`hpc_subprocess_env`), und `hpc_run.py` erweitert keine abgekürzten Optionen (`allow_abbrev=False`). Hintergrund: [Prompt-Injection-Analyse](berichte/2026-12-22_prompt_injection_sicherheitsanalyse.md), `SEC-R7`.

| Methode | Pfad-Suffix | Zweck & Schutzgrenzen |
|---|---|---|
| `GET` | `/config` | Meldet `{"configured": bool}` (prüft nicht-leeres `HPC_USER=` in gitignorierter `.env.hpc`). |
| `GET` / `POST` | `/jobs` | HPC-Jobs listen (neueste zuerst) / SLURM-Inferenzjob über `hpc_run.py infer` starten (HTTP 202; 409 `HPC_NOT_CONFIGURED`). **Bekannte IST-Grenze:** `HPCJobRequest` akzeptiert nur `engine`, `models`, `gpu`, `time_limit`, `cpus`, `mem`, `repeats`, `prompts` — die für native `vllm`/`magnitude`-Jobs zwingenden Clusterpfade (`--engine-bin`, `--model-path`, `--seed-config`, `--startup-timeout`) fehlen in UI/API; über `/api/v1/hpc/jobs` laufen derzeit nur **Ollama**-Jobs erfolgreich (Details: [Setup & Betrieb](setup_und_betrieb.md)). |
| `GET` | `/jobs/{job_id}` | Jobstatus (`PENDING`..`COMPLETED`/`FAILED`/`CANCELLED`), `run_id`, `slurm_job_id`, letzte 30 Logzeilen, Fehler. |
| `GET` | `/jobs/{job_id}/results` | Geparste `summary.json` und `results.jsonl`-Einträge im Status `COMPLETED`. |
| `POST` / `DELETE` | `/jobs/{job_id}/cancel`, `/jobs/{job_id}` | Subprozess beenden und als `CANCELLED` markieren / beendeten Jobdatensatz löschen (HTTP 204; 409 solange aktiv). |

### 6.4 Frontend-Sicherheitsgrenzen & Testabdeckung

- **Sicherheitsgrenzen:**
  - FastAPI setzt ACL, Embargo (`released()`), Klassifikation, Sperrvermerk, Tool-Firewall und Produktionssperre durch; ausgeblendete Streamlit-Elemente sind UX, niemals Sicherheitskontrollen.
  - `frontend/.streamlit/config.toml` härtet die UI (`gatherUsageStats = false`, `headless = true`, `enableCORS = true`, `enableXsrfProtection = true`, `fileWatcherType = "none"`, `maxUploadSize = 20`, `showErrorDetails = "none"`, `toolbarMode = "minimal"`, ausschließlich Systemfonts `Arial, sans-serif` / `monospace`). Keine externen Fonts, Tracker, Cloud-PDF-Dienste oder dokumentabhängigen Suchlinks.
  - `streamlit-pdf==2.1.0` wird aus gehashtem `frontend/requirements.lock` installiert (Worker, CMaps und Standardfonts gebündelt), erhält nur geprüfte Rohbytes aus `request_pdf` (keine URLs) und fällt bei Sicherheitsindikatoren auf die extrahierte Textansicht zurück.
  - Alle Benutzer-, Dokument- und Befundtexte werden über `st.text(...)` oder `html.escape` gerendert; der Graphviz-DOT-Builder (`control_center.py`) akzeptiert ausschließlich feste Allowlist-Enums für `roles`/`states`; `report_export.py::draft_html` erzeugt statisches, JS-freies HTML mit `meta robots=noindex`.
  - Keine Browser-Persistenz, kein automatischer Retry schreibender Requests (`POST`/`DELETE`), keine UI-Freigabeschalter für Modelle oder Profile, keine automatische Übermittlung an Hochschulsysteme. `DEVELOPMENT` nutzt eine gemeinsame synthetische Demo-Identität (`DEMO_PRINCIPAL`).
- **Automatisierte Tests & offene Browser-/Barrierefreiheits-Gates:**
  - *Automatisierte Pytest-Suite (Coverage-Gate ≥ 80 % kombiniert; aktueller Messstand in [Status & Validierung](status_und_validierung.md)):* `tests/integration/test_frontend.py`, `test_frontend_workspace.py`, `test_assessment_frontend.py`, `test_frontend_read_api.py`, `test_evidence_explorer.py`, `test_review_revisions.py`, `test_review_fragments.py`, `test_review_worklist.py`, `test_reviewer_workspace_ui.py`, `test_thesishounds2_workflow.py`, `test_frontend_rework.py`, `tests/unit/test_frontend_viewmodels.py`, `tests/unit/test_run_dev.py` sowie Transport-/Escaping-/Error-Tests unter `tests/security/`.
  - *Synthetische Browser-QA:* `scripts/frontend_browser_qa.py` unterstützt lokale synthetische Chrome-/CDP-Prüfungen (ausschließlich `synthetic-demo`, niemals echte Arbeiten). In den letzten Prüfläufen war die reale Browser-Ausführung mangels lokalem Browser-Host blockiert — Streamlit-AppTests und In-Process-API-Tests sind funktionale Softwareprüfungen und **keine** Browser-, GPU- oder WCAG-Abnahme.
  - *5 offene Frontend-Abnahmepunkte:* (1) Vollständige Tastaturbedienung, sichtbarer Fokus und eindeutige Feld-/Fehlermeldungen; (2) Screenreader, Zoom, Kontrast, lange Inhalte und Desktop-/Tablet-/Schmalansichten; (3) reale Original-PDF-Bedienung und bestätigte Layout-Koordinatengeometrie für synchronisierte Markierungen; (4) Nutzervalidierung von Evidenz-vor-Delta und expliziter Befundübernahme; (5) Zielhost, reale Modellartefakte, unterstützte Browser und Parsergrenzen.

---

*Verwandte kanonische Dokumente:* [Dokumentations-Index](README.md) · [Gesamtkonzept](gesamtkonzept.md) · [DHBW & Katalog](dhbw_und_katalog.md) · [Sicherheit & Datenschutz](sicherheit_und_datenschutz.md) · [Setup & Betrieb](setup_und_betrieb.md) · [Entwicklung & CI](entwicklung_und_ci.md) · [Status & Validierung](status_und_validierung.md) · [Entscheidungen & Offene Fragen](entscheidungen_und_offene_fragen.md) · [Evaluation & Forschung](evaluation_und_forschung.md).
