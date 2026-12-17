# ThesisHounds

[![CI](https://github.com/HerrBubimann/ThesisHounds/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HerrBubimann/ThesisHounds/actions/workflows/ci.yml)

Lokale Entwicklungsbasis für die unabhängige Zweitbegutachtung von PA1, PA2 und
Bachelorarbeiten. Softwareversion **0.2.0**, Dokumentationsstand **15.12.2026**.
Das ThesisHounds-2.0-Zielbild wird schrittweise umgesetzt.

Standard sind synthetische Dokumente und Mock-Inferenz. Ein gesondert konfigurierter
Pilot kann geprüfte öffentliche PDFs und freigegebene lokale Modellartefakte nutzen.
Vertrauliche Arbeiten und produktiver Hochschulbetrieb sind gesperrt.

## Begutachtung

1. Zugelassenes Dokument, Arbeitstyp und Profil bestätigen. Alternativ eine
   betreiberfreigegebene synthetische/öffentliche Test-PDF hochladen, Seitenfortschritt
   und Extraktionsvorschau prüfen und die Übernahme ausdrücklich bestätigen.
2. Original lesen und eine unabhängige menschliche Erstbewertung verfassen.
   JSON-/YAML-/PDF-/DOCX-Importe sind geprüfte lokale Vorschauen, keine automatische Bewertung.
3. Die unabhängige KI-Prüfung starten. Sie erhält keine menschlichen Bewertungen.
4. Nach Abschluss beider Zweige den Vergleich ausdrücklich freigeben. Zuerst
   Originalbelege und Gegenbelege prüfen; Unterschiede zur Erstbewertung sind optional.
5. Eigene Schlussentscheidungen festhalten, den deterministischen Entwurf prüfen
   und menschlich finalisieren. Export: Druckansicht (HTML, im Browser als PDF
   speicherbar), TXT oder Markdown.

Neue Begutachtungen im Anlegeassistenten verwenden den Ablauf mit unabhängiger
KI-Zweitbewertung ohne Modusauswahl. `MANUAL_ONLY` bleibt für bestehende Fälle und
den API-Vertrag erhalten. Die KI vergibt keine Noten.
[Bedienablauf](docs/frontend/review_workflow.md) · [Einfach erklärt](Erklärungs.md).

## Architektur und Funktionsstand

```mermaid
flowchart LR
  UI[Streamlit] --> API[FastAPI: ACL und Embargo]
  API --> Workflow[AssessmentWorkflow]
  Workflow --> Human[Unabhängige menschliche Erstbewertung]
  Workflow --> Graph[Versionierter Evidenzgraph]
  Graph --> Review[Bestehende lokale Prüfmodule und LLMGateway]
  Review --> Verify[V1–V5-Prüfprotokoll]
  Verify --> Gate{Explizite Serverfreigabe}
  Human --> Gate
  Gate --> Evidence[Evidenz und Gegenbelege]
  Evidence --> Decision[Menschliche Entscheidung und Entwurf]
  Workflow -->|MANUAL_ONLY| Decision
```

| Bereich | Tatsächlicher Stand |
|---|---|
| PDF-Import | UI-Upload, begrenzter Hintergrundworker, Seitenstatus, Text-/Originalvorschau und bestätigte Übernahme für PA1/PA2/BA; keine OCR oder private Uploadfreigabe |
| Evidenz | Versionierter Text-/Claim-Graph, exakte Spans, Unified Findings, V1–V5-Protokoll |
| Katalog | 4 Blöcke, 18 Kriterien, 126 unveränderte Entwurfsfragen: 13 HUMAN_REQUIRED, 113 BLOCKED_APPROVAL |
| Methoden | Elf versionierte, deaktivierte Entwürfe; keine eigenmächtigen normativen Grenzwerte |
| Inferenz | In-Process-Mock; lokale Ollama-, vLLM- und Magnitude-Piloten mit eigenen Voraussetzungen |
| Speicherung | Fälle, Freigaben und SQLite-Evidenzstore im RAM; kein vollständiger Wiederanlauf nach Neustart |
| Evaluation | Separates CLI-Labor und Datensatzverträge; keine nachgewiesene wissenschaftliche Modellqualität |

Die ausführliche [Statusmatrix](docs/architecture/implementation_status.md) trennt
Implementierung, Grenzen und offene Freigaben. Zitatübereinstimmung oder Modellkonsens
bestätigen keine wissenschaftliche Interpretation.

## Schnellstart

Voraussetzungen: Docker mit Linux-Containern und Compose; für native Entwicklung
Python 3.12 und Git. Container pinnen Python 3.12.16; der letzte lokale Testlauf
verwendete Windows/Python 3.12.6. Installation erfolgt aus Hash-Locks.

```powershell
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item .env.example .env }
docker compose build backend frontend
docker compose -f compose.yaml -f compose.ci.yaml up -d --no-build --pull never --wait --wait-timeout 180
```

Oberfläche: [http://localhost:8501](http://localhost:8501). Beenden mit
`docker compose -f compose.yaml -f compose.ci.yaml down`.
Unter Linux/macOS für die erste Zeile `test -f .env || cp .env.example .env` verwenden.
Ohne Docker startet nach der Entwicklungsinstallation (siehe unten)
`.\.venv\Scripts\python.exe infrastructure/scripts/run_dev.py --open` Backend und
Oberfläche gemeinsam im Mock-Modus; Strg+C beendet beide.
Native Installation, Serverbetrieb und Pilotvoraussetzungen: [Setup](docs/setup.md).

## Entwicklung und Validierung

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.lock
.\.venv\Scripts\python.exe infrastructure/scripts/run_ci.py ci
```

Unter POSIX `.venv/bin/python` verwenden. Der lokale `ci`-Befehl ersetzt nicht alle
zusätzlichen Jobs des GitHub-Workflows. Letzter ausgeführter Code-Test vom 13.12.2026:
**1.351 bestanden, 0 Fehler/Skips, 87,53 % kombinierte Zeilen-/Branch-Coverage**.
Bandit und strikter Dependency-Audit waren ohne blockierende Befunde; neun
Compose-Varianten wurden statisch geprüft. Das ist keine neue Image-, GPU-,
Browser- oder Hochschulabnahme. [Prüfbedingungen und Befehle](docs/validation.md).

## Dokumentation

Der [Dokumentationsindex](docs/README.md) ordnet die aktuellen Themen und ihre
zuständigen Dateien. Einstieg:

- [vLLM: optionaler PUBLIC-Pilot, API, Konfiguration und Reproduktion](docs/infrastructure/vllm.md)
- [GPU-Anforderungen](docs/infrastructure/gpu_requirements.md) · [vLLM Security Review](docs/security/vllm_security_review.md) · [ADR 009](docs/decisions/009-optional-vllm-serving.md)
- [Magnitude: optionaler PUBLIC-Pilot, Containerstart und offene Abnahme](docs/infrastructure/magnitude.md)
- [HPC-Cluster DHBW Mosbach: Jobs über die App-Oberfläche oder `hpc_run.py` starten, verfolgen und Ergebnisse abrufen](docs/infrastructure/hpc.md)
- [Ollama/Magnitude: Vergleichsprotokoll ohne erfundene Messwerte](docs/evaluation/inference_engine_comparison.md)
- [Magnitude Security Review](docs/security/magnitude_security_review.md) · [ADR 010](docs/decisions/010-magnitude-public-pilot.md) · [historischer ADR 008](docs/decisions/008-inference-engine-selection.md)
- [Konzept und Diagramme aller Teilsysteme](docs/architecture/concept_and_diagrams.md)
- [Konzept KI-Agentenschicht: Pitch, Flowchart, Claim-Tracing (Entwurf)](docs/architecture/agent_concept/README.md)
- [Scientific Quality Gate, Gegenbelege, NLI, Mehrschicht-Schutz und Restrisiken](docs/architecture/scientific_quality_gate.md)
- [Lokale NLI- und Security-Classifier-Kandidaten](docs/evaluation/security_classifier_and_nli_evaluation.md)
- [Requirements und Umsetzungsstand](docs/requirements/traceability.md)
- [Human-First-Audit, Umsetzung und Testnachweise](docs/architecture/human_first_assessment.md)
- [Automation Bias: Forschungsgrundlage](docs/research/automation_bias.md)
- [Kontrolliertes Reliance-Studienprotokoll](docs/evaluation/human_ai_reliance.md)
- [DHBW-Quellen und Anwendbarkeit](docs/dhbw/mosbach_sources.md)
- [Lokale wissenschaftliche Infrastruktur](docs/research/local_scientific_infrastructure.md)
- [Offene Hochschulfragen](docs/stakeholders/open_questions.md)
- [Frontendnachweise und verbleibende Grenzen](docs/frontend/testing.md)
- [Architektur](docs/architecture.md), [API](docs/frontend/api_integration.md), [Setup](docs/setup.md)
- [Sicherheit](docs/security.md), [Produktionsvoraussetzungen](docs/security/production_readiness.md)
- [Evaluation](docs/evaluation.md), [Anforderungen und Testzuordnung](docs/requirements/traceability.md)
- [Offene Entscheidungen](docs/stakeholders/open_questions.md), [Architekturentscheidungen](docs/decisions/README.md)
- [Entwicklungsregeln](AGENTS.md), [Mitarbeit](docs/contributing.md), [Changelog](CHANGELOG.md)

Die [2.0-Entwurfsquellen](ThesisHounds_2_Implementation/README.md) beschreiben das
Zielbild; den Laufzeitstand beschreiben die aktuellen Projektdokumente.
