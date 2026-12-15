# Systemarchitektur

Stand: 15.12.2026. Modularer Python-Monolith mit FastAPI als Sicherheitsinstanz
und Streamlit als Oberfläche. `AssessmentWorkflow` koordiniert unabhängige
Bewertungen; die separate `/api/v1/runs`-Stufenkette dient Legacy-Experimenten.
Beide nutzen denselben lokalen Modellgateway und dieselben Ressourcen-/Privacygrenzen.

## Datenfluss und Human-First

```mermaid
flowchart LR
  Intake[Zugelassenes Dokument und bestätigtes Profil] --> Human[Menschliche Erstbewertung]
  Intake --> Extract[Geschützte Extraktion]
  Extract --> Graph[Versionierter Evidenzgraph]
  Graph --> Plan[Bestehender Planner und lokale Prüfmodule]
  Plan --> V1[V1 Ankerprüfung]
  V1 --> V23[V2 Interpretation und V3 Gegenprüfung]
  V23 --> V4[V4 Konflikte und Dubletten]
  V4 --> V5[V5 Extraktive Synthese]
  V5 --> Seal[KI-Snapshot unter Embargo]
  Human --> Freeze[Unveränderlicher menschlicher Snapshot]
  Seal --> Gate{Serverfreigabe mit Versionsprüfung}
  Freeze --> Gate
  Gate --> Evidence[Originalbelege und Gegenbelege]
  Evidence --> Ledger[Menschliche Entscheidung und Entwurf]
  Intake -->|MANUAL_ONLY ohne KI-Jobs| Human
```

Im manuellen Modus führt der menschliche Freeze direkt zu menschlichen
Schlussentscheidungen. Im assistierten Modus sind vollständige unabhängige
Snapshots und ausdrückliche Freigabe erforderlich. Kein Modul erhält die
menschliche Erstbewertung als KI-Eingabe. [Zustände](architecture/human_first_assessment.md),
[Offenlegung](architecture/review_embargo.md).

## Komponenten

Pfade in dieser Tabelle liegen unter `backend/app/`.

| Komponente | Verantwortung |
|---|---|
| `api/assessments.py` | Fallgebundene Routen und explizite Antwortverträge |
| `workflows/assessment_workflow.py` | Anlage, ACL, Zustände, Freeze, Freigabe, Lebenszyklus und Finalisierung |
| `assessments/pdf_import.py`, `services/pdf_worker.py` | Flüchtige Importjobs im bestehenden Workflow, begrenzte Extraktion mit Seitenfortschritt, Vorschau und explizite versionsgebundene Übernahme |
| `assessments/record.py`, `state.py`, `integrity.py` | Kopierbare Falldaten, Übergänge, Bindungs- und Integritätsprüfung |
| `services/document_intelligence.py`, `context_management.py` | Textstruktur, exakte Offsets und begrenzte Kontextauswahl |
| `assessments/evidence_graph.py` | Strukturgraph und neue Version aus vorhandenen Claim-Ausgaben; keine zusätzliche Claim-Extraktion |
| `assessments/contracts.py`, `verification.py` | Unified Findings, sieben Antwortzustände und V1–V5-Projektion |
| `assessments/catalog.py`, `methods.py` | Katalogidentität, ehrliche Abdeckung und versionierte Methodenentwürfe |
| `assessments/evidence_store.py`, `migrations/001_evidence.sql` | Relationale Evidenz, atomare Job-Claims/Leases und Ledger-Spiegel |
| `assessments/ai_review.py`, `agents/adaptive_assessment.py` | Verbindliche Beispielkriterien und kontrollierte Zusatzplanung |
| `agents/academic_review.py` | Begrenzte lokale wissenschaftliche/technische Prüfpfade und gemeinsames Ergebnis |
| `llm/gateway.py` und `llm/providers/` | Policy, Routing, Kontext-/Tokenreservierung, begrenzte Queue und lokale Provider |
| `research/`, `knowledge/` | Offline-Quellen, institutionelle Kandidaten und lokale Referenzverträge |
| `evaluation/` | Eigenständige synthetische Versuche, Referenzschnittstellen und Datensatzgrenzen |

## Prüfmodule und wissenschaftliche Aussage

Der PDF-Eingang prüft vor dem Parser eine operatorseitige Freigabe der exakten
Dateibytes. Er verwendet dieselbe ACL, Aufgabenverwaltung und Fallanlage wie der
übrige Workflow; weder ein weiterer Assessmentstore noch ein Modelltransport
wird eingeführt. Originalbytes liegen bis zur Übernahme im Importjob, danach
im vorhandenen Fall. SQLite bleibt unverändert `:memory:`; keine Migration ist
erforderlich. Die Operatorablage enthält für neue Uploads nur Freigabemetadaten.
Eine vollständige Textextraktion garantiert keine vollständige semantische
KI-Analyse: bestehende Kontext-, Budget- und Abdeckungsnachweise gelten weiterhin.

Das Prüfbündel umfasst wissenschaftliche Bewertung, Formalien/Quellen, Sprache,
Retrieval, Zitierformat und numerische Konsistenz. Wissenschaftliche Bewertung und
Formalien/Quellen sind erforderliche Pfade; Ausfälle optionaler Dienste bleiben
sichtbare Einschränkungen. Parallelität wird durch vorhandene Semaphoren, Aufruf-/
Tokenbudgets und Timeouts begrenzt; sechs Pfade bedeuten keine sechs gleichzeitigen Modelle.

Die vier fachlichen Spuren Argumentation, Methodik, Literatur und Qualität/Balance
verwenden gemeinsame Dokumentversionen. Research Alignment, Validität, Beitrag und
Reproduzierbarkeit liefern begrenzte Kandidaten und Rückfragen. Exakte Zitate
beweisen den Fundort, nicht die Interpretation. Semantische Graphkanten bleiben
INFERRED. [Wissenschaftliche Verarbeitung](architecture/scientific_consistency.md).

## Versionen, Persistenz und Grenzen

Dokument/Katalog, unabhängige Snapshots, wissenschaftliche Projektion und Ledger
werden auf Bindung und Integrität geprüft. Geänderte Originale erfordern einen
neuen Fall; alte Freigaben werden nicht auf neue Daten übertragen. Unified Findings
führen Modell-, Prompt-, Graph-, Parser-, Regel-, Methoden- und Referenzversionen.

Der laufende Assessmentstore und seine SQLite-Verbindung sind flüchtig (`:memory:`).
Dateibasierte Tests prüfen Migrationen, Fall-FKs, Claims/Leases und Idempotenz,
aber keine vollständige verschlüsselte Fall-Recovery. Fälle werden bei Löschung,
TTL oder Shutdown bereinigt. Betrieb mit mehreren Workern/Replikaten ist nicht unterstützt.
Öffentliche Metadatensnapshots und Modellartefakte haben einen separaten Lebenszyklus.
[Provenienz](architecture/assessment_provenance.md), [Ledger](architecture/human_decision_ledger.md),
[Aufbewahrung](security/data_retention.md).

Der DHBW-Katalog mit 126 Fragen ist ein separater Entwurf: 13 HUMAN_REQUIRED,
113 BLOCKED_APPROVAL. Die ausführbaren Beispielprofile sind kein offizieller
126-Fragen-Lauf. Alle elf Methodenprofile sind DRAFT. Sieben Frageantworten werden
nicht in die alte Ja/Nein-Aggregation eingespeist. Produktionsmodi, KI-Noten,
unautorisierte externe Recherche und Teilfreigabe bleiben gesperrt.

## Legacy-Experimente und Entscheidungen

Die sieben Legacy-Operationen werden in fester Reihenfolge direkt in Python
ausgeführt. Der nur dafür verwendete LangGraph-/SDK-/Telemetry-Abhängigkeitsbaum
wurde entfernt; es gibt keinen zusätzlichen Broker oder Graphdatenbankserver.
[ADR 011](decisions/011-scientific-evidence-foundation.md),
[ADR 012](decisions/012-remove-unused-langgraph-json-dependencies.md).

[Funktionsstand](architecture/implementation_status.md) · [Frontend](frontend/architecture.md) ·
[API](frontend/api_integration.md) · [Sicherheit](security.md) · [Setup](setup.md).
