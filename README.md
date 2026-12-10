# ThesisHounds

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](docs/project_status.md) · [Aktuelle Prüfnachweise](docs/validation.md).
> Einstieg für den unabhängigen Zweitreview: Kriterienkontext vorab lesbar, Beurteilbarkeit explizit, KI-Inhalte erst nach Freigabe. Prüfzahlen werden im zentralen Validierungsnachweis geführt.
<!-- /documentation-review -->

[![CI](https://github.com/HerrBubimann/ThesisHounds/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HerrBubimann/ThesisHounds/actions/workflows/ci.yml)

Lokale Entwicklungsbasis zur unabhängigen Zweitbegutachtung von PA1, PA2 und
Bachelorarbeiten. **Version 0.2.0, Dokumentationsstand 10.12.2026.**
FastAPI bleibt Sicherheitsinstanz; Streamlit stellt den Gutachterarbeitsbereich
bereit. Ein separater LangGraph-Ablauf dient den gekennzeichneten Legacy-Experimenten.
Das Konzept mit Diagrammen zu allen Teilsystemen steht in
[docs/architecture/concept_and_diagrams.md](docs/architecture/concept_and_diagrams.md).

**Standard ist Mock-Inferenz mit synthetischen Daten.** Ein kontrollierter Pilot
kann unabhängig geprüfte öffentliche PDFs und freigegebene lokale Modellartefakte
verwenden. Vertrauliche Arbeiten, Hochschul-SSO, produktiver Mehrbenutzerbetrieb,
externe KI, dokumentbezogene öffentliche Recherche und KI-Punktevergabe sind gesperrt.
Beispielkriterien sind keine offiziellen DHBW-Kataloge.

Einstieg und nächste sinnvolle Ausbauschritte: [aktueller Projektstand](docs/project_status.md).
Alle Fach-, Betriebs- und historischen Nachweisdokumente sind im
[Dokumentationswegweiser](docs/README.md) geordnet. Die dort verlinkten aktuellen
Prüfzahlen ersetzen keine echten Modell-/Expertenmessungen.

## Überblick

| Bereich | Aktueller Stand |
|---|---|
| Oberfläche | Streamlit mit Dokumentansicht, Befundvergleich und Gutachterwerkzeugen |
| Backend | FastAPI mit serverseitigen Zugriffs-, Datenschutz- und Freigabeprüfungen |
| Begutachtung | unabhängige menschliche und KI-Erstbewertung oder `MANUAL_ONLY` |
| Inferenz | In-Process-Mock; lokale Ollama-/vLLM-/Magnitude-Piloten benötigen eigene Freigaben |
| HPC | SLURM-Inferenz-Batches über die App-Oberfläche oder CLI; Jobverfolgung, Log-Tail und Ergebnisanzeige im Browser; Clusterabnahme offen |
| Speicherung | flüchtige Fälle im RAM, begrenzte Aufbewahrung, kein Wiederanlauf nach Neustart |
| Export | deterministischer Gutachtenentwurf als TXT oder Markdown |
| Befundqualität | Quality Gate je Befund, Gegenbelegsuche, blinde Zweitprüfung, optionales lokales NLI (kein Modell installiert) |
| Sicherheit | mehrschichtige Erkennung mit Scan-Abdeckung; Verhinderung durch serverseitige Policy, unabhängig von Classifiern |
| Bewertungsmaßstab | arbeitsunabhängiges Kriterienverständnis, versionierte freigegebene Erwartungen, lesende Ansicht vor der Erstbewertung |
| Faire Enthaltung | ausdrückliche Beurteilbarkeit je Kriterium; nicht anwendbar / nicht ausreichend beurteilbar erzeugt keine negative Bewertung |
| Kalibrierung | getrennte Katalog-/RubiSCoT-/Ankerbedingungen; eingefrorene disjunkte Daten und keine Anker in Kontrollbedingungen |

**Navigation:** [Ablauf](#unterstützter-begutachtungsablauf) ·
[Architektur](#architektur-und-funktionen) ·
[Befundqualität und Sicherheit](#wissenschaftliche-befundqualität-und-mehrschicht-sicherheit) ·
[Versionskonflikte](#versionen-und-bearbeitung) ·
[Schnellstart](#voraussetzungen-und-schnellstart) ·
[Konfiguration](#konfiguration-und-sicherheitsgrenzen) ·
[Aufbewahrung](#daten-und-aufbewahrung) ·
[Validierung](#entwicklung-und-validierung) ·
[Dokumentation](#dokumentationswegweiser-und-historie)

Die Diagramme verwenden Mermaid und werden auf GitHub direkt dargestellt.

## Unterstützter Begutachtungsablauf

1. Über **Neue Begutachtung** Arbeitstyp, Studiengang, Jahrgang, zugelassenes Dokument
   und Bewertungskatalog wählen; Testdatengrenze und Anlage ausdrücklich bestätigen.
2. Dokument und bei Bedarf **Kriterienverständnis und Erwartungen** lesen; dieselbe
   eingefrorene Grundlage wird für die KI verwendet. Fachliche Empfehlungen bleiben
   unverbindlich, Kalibrierungsbeispiele werden hier nicht angezeigt.
   Menschliche Erstbewertung je Pflichtkriterium verfassen oder eine
   lokale JSON-/YAML-/PDF-/DOCX-Importvorschau prüfen und ergänzen. Entwürfe können
   ausdrücklich in der Streamlit-Sitzung gespeichert werden; die Erstfreigabe wird als
   eigener integritätsgeprüfter, flüchtiger Bewertungsstand erhalten. Beurteilbarkeit
   ausdrücklich angeben; gespeicherte Seiten-/Kapitelreferenzen werden wiederhergestellt.
3. Unabhängige KI-Prüfung starten. Sie erhält keine menschliche Erstbewertung; Ergebnisse
   bleiben bis zum Abschluss beider Bewertungen und ausdrücklicher Vergleichsfreigabe verborgen.
4. Mensch-/KI-Einschätzungen neutral vergleichen, Befunde und Originalzitate prüfen,
   Rückfragen und Notizen dokumentieren und pro Kriterium menschlich entscheiden.
5. Deterministischen Gutachtenentwurf prüfen und ausdrücklich abschließen.
   TXT-/Markdown-Export ist lokal; PDF-/DOCX-Gutachtenexport ist nicht angebunden.

Die RESTRICTED-KI-Diskussion bleibt durch die Backendpolicy gesperrt. Eine
dokumentierte menschliche Prüfung ohne Modell ist möglich. Ein Zitat, Metadatentreffer
oder Modellkonsens beweist keine fachliche Richtigkeit.

Alternativ lässt sich bei der Anlage **MANUAL_ONLY** wählen: Erstbewertung,
kriterienspezifische Schlussentscheidungen und Finalisierung ohne Modellaufruf.
Dieser Modus öffnet keine KI-Funktionen. Die API verlangt bei der Anlage
`profile_confirmed: true`; Dokument-/Katalogwechsel und veränderte Erstbewertungen
sperren die weitere Offenlegung. RAM-Snapshots sind keine revisionssichere Archivierung.

Das folgende Diagramm zeigt den regulären Ablauf vereinfacht. Menschliche und
KI-Erstbewertung können unabhängig voneinander laufen. Für den Vergleich müssen
beide vollständig vorliegen und die erforderlichen Sicherheitsprüfungen geklärt sein.

```mermaid
flowchart TB
    Start["Zugelassenes Dokument und Katalog<br/>bestätigen"] --> Mode{"Begutachtungsmodus"}
    Mode -->|AI_ASSISTED| Human["Menschliche Erstbewertung<br/>verfassen und freigeben"]
    Mode -->|AI_ASSISTED| AI["Unabhängige KI-Prüfung<br/>ohne menschliche Bewertung"]
    Human --> Release["Beide Bewertungen vollständig:<br/>Vergleich ausdrücklich freigeben"]
    AI --> Release
    Release --> Compare["Belege prüfen, Einschätzungen vergleichen<br/>und Befunde klären"]
    Compare --> Decide["Menschliche Schlussentscheidung je Kriterium"]
    Mode -->|MANUAL_ONLY| Manual["Menschliche Erstbewertung<br/>ohne Modellaufruf freigeben"]
    Manual --> Decide
    Decide --> Draft["Deterministischen Gutachtenentwurf prüfen"]
    Draft --> Final["Ausdrücklich abschließen und lokal exportieren"]
```

[Einfach erklärt](Erklärungs.md) · [vollständiger Ablauf](docs/frontend/review_workflow.md) ·
[Anlage, API und Pilotvoraussetzungen](docs/setup.md)

## Architektur und Funktionen

```mermaid
flowchart TB
    Browser["Lokaler Browser"] --> UI["Streamlit: Gutachterarbeitsbereich"]
    UI --> API["FastAPI: ACL, Privacy,<br/>Integrität und Freigaben"]
    API --> Assessment["AssessmentWorkflow:<br/>unabhängige Bewertungen"]
    API --> Legacy["Legacy A–D: LangGraph"]
    Assessment --> Checks["Sechs lokale Prüfpfade<br/>und gemeinsames Ergebnis"]
    Assessment --> Gateway["LLMGateway: Modellrouting,<br/>Queue und Budgets"]
    Legacy --> Gateway
    Gateway --> Mock["Standard: In-Process-Mock"]
    Gateway --> Pilot["Optional: freigegebener<br/>Ollama-Pilot"]
    Gateway --> VLLM["Optional: experimenteller<br/>vLLM-PUBLIC-Pilot"]
    Gateway --> Magnitude["Optional: experimenteller<br/>Magnitude-PUBLIC-Pilot"]
    Checks --> Local["Originaltext, Richtlinien und<br/>öffentliche Metadaten-Snapshots"]
    Assessment --> Human["Menschliche Entscheidungen<br/>und Schlussfreigabe"]

    subgraph HPC["HPC-Batchbetrieb: öffentliche / synthetische Testfälle"]
        HPCUI["Oberfläche: HPC-Batch-Seite<br/>oder CLI hpc_run.py infer"]
        HPCUI --> SSH["Lehre-VPN + SSH<br/>Code hochladen"]
        SSH --> SLURM["SLURM: Ressourcen zuweisen<br/>und begrenzten Job starten"]
        SLURM --> Batch["Gemeinsamer Batch-Client<br/>Prompts, Schema und Messungen"]
        Batch --> HO["Ollama<br/>temporär auf 127.0.0.1"]
        Batch --> HV["vLLM 0.34.0<br/>vorinstalliert, lokaler Snapshot"]
        Batch --> HM["Magnitude 0.3.8<br/>vorinstalliert, geprüfte Modellkonfiguration"]
        HO --> Results["results.jsonl + summary.json<br/>Engine beenden, Ergebnisse abholen"]
        HV --> Results
        HM --> Results
    end
    Results --> Reports["Lokal: reports/hpc/Lauf-ID/"]
```

Der HPC-Batchbetrieb ist über **Technik & Verwaltung → HPC Batch** in der Oberfläche
erreichbar oder direkt per CLI (`hpc_run.py infer`). Jobs werden als asynchrone Tasks im
Backend verwaltet; Status, Log-Tail und geparste Ergebnisse (`results.jsonl`,
`summary.json`) sind live im Browser abrufbar. Er ist kein Provider des `LLMGateway`:
Bewertungen im Browser und lokale Embeddings werden nicht automatisch ausgelagert.
Einmalig `hpc_run.py setup` ausführen, um SSH-Key und Benutzername zu hinterlegen;
danach erscheint das Einreichungsformular automatisch.
vLLM und Magnitude benötigen vorab installierte Engines und geprüfte Modellartefakte auf
dem Cluster. Alle drei Dienste laufen nur während des Jobs auf dem Rechenknoten;
die Zulässigkeit dieser temporären Server ist mit dem Clusteradministrator zu klären.
[HPC-Einrichtung, Befehle und Grenzen](docs/infrastructure/hpc.md).

- Pflichtkriterien, kontrollierte semantische Spezialistenplanung, begrenzte
  unabhängige Modellgegenprüfung und dokument-/profilgebundene Provenance.
- Sechs begrenzte parallele Prüfpfade: wissenschaftliche Bewertung, Formalien/Quellen,
  Sprache, Retrieval, Zitierformat und numerische Konsistenz. Optionale Dienste brauchen
  eigene lokale Artefakte und Freigaben; Ausführungserfolg ist keine Qualitätsbestätigung.
- Konservative Reproduzierbarkeitsfragen, kontextgebundene Zahlenhinweise, lokale
  Dublettenvorschläge, versionierte Gutachternotizen und explizite Sitzungszeitmessung.
- Offlineimporte öffentlicher Metadaten einschließlich kontrollierter RIS-/CSL-Exporte,
  versionierter SQLite-/FTS5-Bestände und getrenntem öffentlichem Sync-Prozess.
- Quelleninspektor, Mosbach-Richtlinienvorschau und geschützter Original-PDF-Viewer.
  Ohne bestätigte PDF-Geometrie werden keine visuellen Belegkoordinaten erfunden.
- A–E-Evaluationslabor und Modellbenchmark als CLI. Das UI besitzt keine
  Benchmark-Report-API und zeigt keine erfundenen Messwerte.

### Sechs Prüfpfade mit gemeinsamen Grenzen

Die Prüfungen erhalten Dokument- und Katalogkopien, keine menschliche Erstbewertung.
Standardmäßig laufen höchstens zwei Prüfaufgaben und ein Modellaufruf gleichzeitig;
die sechs Pfade bedeuten daher keine sechs gleichzeitig laufenden Modelle.

```mermaid
flowchart LR
    Input["Dokument, Katalog<br/>und lokale Regeln"] --> Scientific["Wissenschaftliche Bewertung<br/>über LLMGateway"]
    Input --> Academic["Formalien und Quellen"]
    Input --> Language["Sprache"]
    Input --> Retrieval["Retrieval und Fundstellen"]
    Input --> Citation["Zitierformat"]
    Input --> Numerical["Numerische Konsistenz"]
    Scientific --> Bundle["Prüfbündel: Ergebnisse,<br/>Laufstatus und Provenienz"]
    Academic --> Bundle
    Language --> Bundle
    Retrieval --> Bundle
    Citation --> Bundle
    Numerical --> Bundle
    Bundle --> Review["Nach Freigabe: menschliche<br/>Belegprüfung und Entscheidung"]
```

Wissenschaftliche Bewertung und Formalien-/Quellenprüfung sind erforderliche Pfade.
Fehler dort verhindern den erfolgreichen Abschluss der KI-Prüfung. Fehlende oder
fehlgeschlagene optionale Werkzeuge bleiben als Einschränkungen sichtbar.
Erfolgreiche Ausführung und Modellübereinstimmung belegen keine fachliche Richtigkeit.

## Wissenschaftliche Befundqualität und Mehrschicht-Sicherheit

Jeder KI-Befund durchläuft ein **Quality Gate** mit zehn Schritten. Blockierend sind nur
deterministische Fehler: Kriterium nicht im Profil, geänderter Dokumenthash oder ein nicht auffindbares
Originalzitat. Alles andere ist ein Hinweis für die menschliche Entscheidung. Ein bestandenes Gate ist
keine Wahrheitsgarantie, und es gibt keinen Status "freigegeben".

```mermaid
flowchart LR
    Finding["KI-Befund"] --> Det["Zitat, Hash,<br/>Kriterium prüfen"]
    Det --> Ev["Gegenbelegsuche,<br/>optional NLI"]
    Ev --> Blind["Blinde Zweitprüfung<br/>und Gegenprüfer"]
    Blind --> Gate["Quality Gate"]
    Gate -->|BLOCKED| Stop["Nicht übernehmbar"]
    Gate -->|Hinweise| Human["Menschliche Entscheidung"]
```

| Baustein | Wirkung | Stand |
|---|---|---|
| Gegenbelegsuche | sucht Limitationen, Methoden, Tabellen, Anhänge; weist den Suchumfang aus | aktiv |
| Fehlende Evidenz | sechs Zustände; nur ein belegter Widerspruch darf als Fehler formuliert werden | aktiv |
| Blinde Zweitprüfung | zweites Modell sieht nur Kriterium und neutral gesuchte Passagen | aktiv, ein Zusatzaufruf je Hauptbefund |
| NLI (Premise Originaltext, Hypothese KI-Aussage) | zusätzliche Evidenz, unkalibriert, ohne stilles Kürzen | Code vorhanden, **kein Modell installiert** |
| Zahlenprüfung | `Decimal`-Abgleich von Prozentangaben und Kennzahlen | aktiv |
| Fehlerkatalog | 13 Klassen, menschlich zuordenbar, nur lokale Auswertung | aktiv |
| Scan mit Abdeckung | Fensterscan ohne Trunkierung, `NOT_SCANNED` und `PARTIALLY_SCANNED` | aktiv (Regeln); lokale Classifier **nicht installiert** |
| Agentengrenze | Agentenausgaben sind Daten; Injection-Hinweise markieren den Befund | aktiv |
| Server-Policy | Privacy Policy Engine, Tool-Firewall, Information Flow | unabhängig von jeder Erkennung |

Nicht vorhanden: Modellartefakte für NLI und Classifier, OCR, bestätigte Methodenregeln,
gemessene Qualitätsmetriken, BIPIA- und AgentDojo-Läufe. Prompt Injection, Halluzinationen und
fachliche Fehler sind damit nicht ausgeschlossen.
[Konzept mit Diagrammen](docs/architecture/concept_and_diagrams.md) ·
[Quality Gate im Detail](docs/architecture/scientific_quality_gate.md) ·
[Modellkandidaten](docs/evaluation/security_classifier_and_nli_evaluation.md)

### Orientierung im Repository

```text
ThesisHounds/
├── backend/app/
│   ├── api/           FastAPI-Endpunkte und geschützte Antwortverträge
│   │   └── hpc.py     HPC-Job-API (Submit, Status, Ergebnisse, Cancel, Delete)
│   ├── assessments/   Falldaten, Zustände, Revisionen und Gutachtenansichten
│   ├── workflows/     Koordination der unabhängigen Begutachtung
│   ├── agents/        wissenschaftliche Bewertung und lokale Prüfwerkzeuge
│   ├── llm/           Gateway, Modellrouting und Provider
│   ├── security/      Zugriffs-, Datenschutz- und Sicherheitsprüfungen, Scan, Agentengrenze
│   ├── validation/    Zitat-, NLI- und Zahlenprüfungen
│   ├── evaluation/    Metriken, Benchmarks, kontrafaktische Paare, Ablation
│   ├── services/
│   │   └── hpc_job_service.py  Async-Subprocess-Wrapper um hpc_run.py
│   └── research/      lokale Quellenprüfung und öffentliche Metadaten
├── frontend/
│   ├── hpc.py         HPC-Batch-Seite (Formular, Jobkarten, Ergebnisanzeige)
│   └── …              übrige Streamlit-Seiten, API-Client und Ansichtsfragmente
├── config/            Modelle, Kataloge, Ausführungsgrenzen und Policies
├── infrastructure/    Container, lokale Dienste und Prüfskripte
├── tests/             Unit-, Integrations- und Sicherheitsprüfungen
└── docs/              Setup, Architektur, Evaluation und Abnahmen
```

[Architektur](docs/architecture.md) · [Frontend](docs/frontend/architecture.md) ·
[Prüfwerkzeuge](docs/research/reviewer_productivity_tools_2026-11-28.md) ·
[Evaluation](docs/evaluation.md)

## Versionen und Bearbeitung

Entscheidungen und Gutachternotizen werden versioniert. Ein Formular merkt sich die
gelesene Revision über Seitenneuläufe hinweg. Hat ein anderer Tab denselben Stand
inzwischen geändert, weist das Backend den veralteten Speicherversuch zurück.
Der lokale Entwurf bleibt erhalten; die neue Vergleichsbasis wird erst nach
ausdrücklichem Abgleich übernommen.

```mermaid
sequenceDiagram
    participant A as Tab A
    participant B as Tab B
    participant API as FastAPI und Workflow
    A->>API: Entscheidung in Revision 1 lesen
    API-->>A: Revision 1
    B->>API: Dieselbe Entscheidung lesen
    API-->>B: Revision 1
    A->>API: Änderung mit expected_revision = 1
    API-->>A: Gespeichert, Revision 2
    B->>API: Eigener Entwurf mit expected_revision = 1
    API-->>B: HTTP 409, REVIEW_REVISION_CONFLICT
    Note over B: Entwurf bleibt erhalten
    B->>API: Aktuellen Stand lesen
    API-->>B: Revision 2
    Note over B: Fassungen vergleichen und neue Basis bestätigen
    B->>API: Erneuter Speicherversuch mit expected_revision = 2
    API-->>B: Gespeichert, Revision 3
```

Die Darstellung gilt sinngemäß auch für Notizen. Die Revision wird je Kriterium
beziehungsweise Notiz-ID geprüft; Änderungen an anderen Kriterien lösen keinen
Konflikt aus. Die Nummern folgen der jeweiligen gesamten Entscheidungshistorie
oder Notizhistorie und müssen deshalb für ein einzelnes Objekt nicht lückenlos sein.
Für eine erste Version gilt `expected_revision: 0`; bei Änderungen ist die zuletzt
gelesene `revision` erforderlich. Details: [Assessment-API](docs/setup.md#assessment-api).

Dokumenttext, PDF-Vorschau und Befundfilter aktualisieren sich als getrennte
Streamlit-Fragmente. Jeder tatsächliche Abruf durchläuft die Backendprüfungen erneut.
Pilotdateien werden im Hintergrund geladen; die Original-PDF wird pro Abruf einmal
gelesen und genau in der geprüften Fassung ausgeliefert. Nach dem Laden werden Zugriff
und Dokumentbindung erneut geprüft.

## Voraussetzungen und Schnellstart

Für den Containerbetrieb: Docker mit Linux-Containern und Compose mit Unterstützung
für [`!reset` / `!override`](https://docs.docker.com/reference/compose-file/merge/).
Für native Entwicklung zusätzlich **Python 3.12**, Git und
eine eigene virtuelle Umgebung. Docker/CI pinnen Python **3.12.16**; der zuletzt
geprüfte Windows-Interpreter war **3.12.6**. Alle direkten Python-Abhängigkeiten sind
gepinnt; Installation erfolgt aus Hash-Locks.

Der folgende Einstieg baut nur Backend und Frontend und ersetzt Ollama durch den
vorhandenen, deutlich gekennzeichneten CI-Mock. Keine Modellgewichte nötig:

```powershell
# Im Repository-Stamm; vorhandene .env nicht überschreiben:
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item .env.example .env }
docker compose build backend frontend
docker compose -f compose.yaml -f compose.ci.yaml up -d --no-build --pull never --wait --wait-timeout 180
```

Unter Linux/macOS die erste Zeile durch
`test -f .env || cp .env.example .env` ersetzen. Danach dieselben Dockerbefehle.
Oberfläche: **[http://localhost:8501](http://localhost:8501)**.
Beenden: `docker compose -f compose.yaml -f compose.ci.yaml down`.

Die zuvor gestartete Vorschau nutzt das getrennte Projekt
`thesishounds-frontend-preview`. Falls sie noch läuft, verwaltet man sie mit
`docker compose -p thesishounds-frontend-preview -f compose.yaml -f compose.ci.yaml …`.
Nicht gleichzeitig einen zweiten Stack auf denselben Port/Netzbereich starten.

Für den regulären Stack mit echtem, zunächst modelllosem Ollama-Service:
`docker compose build` und anschließend
`docker compose up -d --no-build --pull never --wait --wait-timeout 180`.
Auch dort bleibt `INFERENCE_MODE=mock` der Standard.
Modellbereitstellung, GPU, Offline-/Hochschulbetrieb und native Entwicklung:
[Setup](docs/setup.md). Der optionale vLLM-Pilot ist ein eigener Stack
(`compose.vllm.yaml`) mit separater, geprüfter Konfiguration:
[vLLM](docs/infrastructure/vllm.md). Der optionale Magnitude-Pilot verwendet
`compose.magnitude.yaml`, eine geprüfte einzelne GGUF-Datei und ein eigenes internes
Netz; zunächst als CPU-Profil. Anleitung mit Architekturdiagramm:
[Magnitude](docs/infrastructure/magnitude.md). Reale Engine-/GPU-/Netzwerkabnahmen
stehen aus. Verfügbare Hardware und tatsächliche Modellanforderungen
müssen separat geprüft werden; Registry-Ressourcenwerte sind Schätzungen.

## Konfiguration und Sicherheitsgrenzen

| Datei / Bereich | Aufgabe |
|---|---|
| `config/models.yaml`, `config/agents.yaml` | Modelle, Rollen, Artefaktnachweise und manuelle Zuordnungen |
| `config/model_capabilities.yaml` | derzeit leere empirische Fähigkeitsmatrix |
| `config/execution.yaml` | Agenten-/Modellparallelität, Kontext, Budget, Timeout und Aufbewahrung |
| `config/policies.yaml` | LOCAL_ONLY und feste Provider-/Werkzeuggrenzen |
| `config/assessment_profiles/` | inoffizielle PA1-/PA2-/BA-Beispielkataloge |
| `config/institutions/dhbw/mosbach/` | versionierte Quellen und noch nicht aktivierte institutionelle Kandidaten |
| `config/vllm/serve.yaml` | Laborstartwerte des optionalen vLLM-Servers (nur `compose.vllm.yaml`) |
| `compose*.yaml` | Basisstack, CI-Mock, GPU, Provisioning, GROBID, öffentlicher Sync, Hochschule (startet nicht), vLLM |
| `.env` / `.env.example` | lokale Betriebsparameter; Compose reicht nur ausdrücklich gelistete Werte durch, `INFERENCE_MODE` gehört im Basisstack nicht dazu |
| `frontend/.streamlit/config.toml` | lokales Theme und ausgeschaltete Nutzungstelemetrie |

Standard: zwei parallele Agenten/Prüfaufgaben, **ein Modellaufruf gleichzeitig**,
ein aktiver Lauf, sechs dynamische Agenten, maximal zwei neu geplante Spezialisten,
32 Modellaufrufe und 100000 konservativ reservierte Tokens. Höchstens acht Aufrufe
warten 30 Sekunden auf einen Modellslot. TTL: 3600 Sekunden, maximal 20 aufbewahrte
Datensätze je Runtime-Speicher.

Bewertungen und Entscheidungen sind flüchtig und gehen beim Backendneustart verloren.
Sitzungsentwürfe sind kein dauerhafter Speicher. Dokument-/Snapshot-/Artefaktstores
müssen außerhalb des Repositorys liegen. Nur das Frontend veröffentlicht einen
Loopback-Port; Netze der Verarbeitungsdienste bleiben intern. Produktionsmodi
verweigern den Start. Die gemeinsame Demo-Identität ist keine Hochschulanmeldung.

### Container und erreichbare Schnittstellen

Im Basisstack hat nur das Frontend einen Host-Port. Backend und Ollama sind über
getrennte interne Netze verbunden. Das Diagramm zeigt die Containeranordnung;
im Standard verarbeitet der In-Process-Mock die Modellaufrufe im Backend.
`compose.ci.yaml` ersetzt zusätzlich den Ollama-Container durch einen Testdienst.

```mermaid
flowchart TB
    Browser["Lokaler Browser"] --> Port["127.0.0.1:8501, Standardport"]
    subgraph Containers["Compose-Basisstack"]
        Frontend["Frontend: Streamlit"]
        Backend["Backend: FastAPI, kein Host-Port"]
        Ollama["Ollama: lokaler Modelldienst,<br/>kein Host-Port"]
        Frontend -->|frontend_api, intern| Backend
        Backend -.->|inference, intern| Ollama
    end
    Port --> Frontend
```

`FRONTEND_PORT` kann den veröffentlichten Port ändern. Zusätzliche Dienste und der
vLLM-Pilot haben eigene Composevarianten und Voraussetzungen; die Zeichnung zeigt
keine Freigabe für einen Hochschul- oder Mehrbenutzerbetrieb.

## Daten und Aufbewahrung

Zugelassene Pilotdateien und öffentliche Metadatenbestände werden separat durch den
Operator verwaltet. Eine Begutachtung erzeugt daraus einen flüchtigen Fall im Backend.
Menschliche Erstbewertung und KI-Ergebnis erhalten dokument- und kataloggebundene
Snapshots; Hashes und Versionshistorien ersetzen keine dauerhafte Archivierung.

```mermaid
flowchart TB
    Catalog["Separater Pilotkatalog und öffentliche Metadaten<br/>außerhalb des Repositorys"]
    subgraph RAM["Flüchtiger Backend-Speicher"]
        Case["Fall mit Bewertungen, Snapshots,<br/>Notizen und Entscheidungen"]
        Draft["Deterministischer Gutachtenentwurf"]
        Case --> Draft
    end
    Catalog -->|geprüft laden| Case
    Draft -->|ausdrücklicher Download| Export["Lokale TXT- oder Markdown-Datei"]
    Case -->|expires_at erreicht| Cleanup{"Laufende Verarbeitung beendet?"}
    Cleanup -->|ja| Deleted["Fall aus dem Backend entfernt"]
    Cleanup -->|nein: später erneut prüfen| Cleanup
    Case -->|DELETE oder Backendneustart| Deleted
```

- **Frist:** standardmäßig 3600 Sekunden ab Anlage eines Assessments. Das Statusfeld
  `expires_at` nennt das Aufbewahrungsende; laufende Verarbeitung kann die tatsächliche
  Bereinigung verzögern. Lesen, Bearbeiten und Finalisieren verlängern die Frist nicht.
- **Anzeige:** die Restzeit aktualisiert sich lokal alle 30 Sekunden. In den letzten
  fünf Minuten und nach Ablauf erscheint ein Hinweis; Zeitangaben nutzen Europe/Berlin.
- **Neustart:** Fälle, Bewertungen und Entscheidungen werden nicht wiederhergestellt.
  Auch ein finalisierter Fall bleibt flüchtig.
- **Löschung:** das Entfernen eines Falls löscht nicht den separat verwalteten
  Pilotkatalog und keine bereits heruntergeladenen Exporte.

[Datenhaltung und Human-First-Gates](docs/architecture/human_first_assessment.md) ·
[Aufbewahrungs- und Sicherheitsgrenzen](docs/security.md)

## Entwicklung und Validierung

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.lock
.\.venv\Scripts\python.exe infrastructure/scripts/run_ci.py ci
```

POSIX: `.venv/bin/python` verwenden. Weitere Ziele stehen im
[Makefile](Makefile) und in [CONTRIBUTING](docs/contributing.md).
`run_ci.py ci` umfasst nicht den vollständigen GitHub-Workflow: zusätzliche
Privacy-Benchmarks, npm-Audit, Trivy und Runtime-Smoke werden dort getrennt ausgeführt.
Die kombinierte Coverage-Grenze bleibt **80 %**. Required Check:
**`thesishounds-ci-gate`**, acht Pflichtjobs plus Gate.

Letzter lokaler Lauf vom **02.12.2026** nach Einführung von Quality Gate, blinder Prüfung und
Scan-Abdeckung: **1429 bestanden, 11 fehlgeschlagen, 8 übersprungen**, kombinierte Coverage
**84,86 %**. Alle elf Fehlschläge liegen in `test_provisioning_boundary.py` und scheitern an
`DOCKER_COMPOSE_REQUIRED`, weil auf dem Entwicklungsrechner kein Docker installiert war. Sie wurden
nicht ohne die Änderungen gegengeprüft. Ein Remote-CI-Lauf liegt nicht vor.

Der davor dokumentierte Gesamtlauf vom **29.11.2026** umfasst zusätzlich den
optionalen Magnitude-Piloten mit HTTP-/SSE-, Sicherheits- und Workflowtests:

| Lokale Prüfung | Dokumentiertes Ergebnis |
|---|---|
| Gesamte Testsuite mit `-W error` | **1297 bestanden**, keine Skips und keine Warnungen |
| Kombinierte Zeilen-/Branch-Coverage | **87,39 %**, Mindestgrenze 80 % |
| Laufzeit der Gesamtsuite | 201,14 Sekunden |
| Ruff, Format und Syntax | bestanden |
| `pip check`, Bandit und Artefakt-Datenschutzscan | bestanden |
| Statische Dockerprüfung | alle neun Compose-Varianten bestanden |

Die Werte sind lokale Nachweise mit synthetischen Daten; sie belegen keinen neuen
Remote-CI-Lauf und keine reale Modell-/GPU-/Containerabnahme.
Vollständige Bedingungen und Historie: [Prüfstand](docs/validation.md).

Die lokale Statusmessung mit 1000 synthetischen Seiten sank nach Optimierung der
Unicode-Verarbeitung im Median von 374 auf 176 ms; Details und Messgrenzen:
[Evaluation](docs/evaluation.md#statuslatenz-bei-großen-synthetischen-dokumenten).

<details>
<summary>Frühere Integrations- und Validierungsstände</summary>

Nach dem erweiterten Workflow-Refactoring und der Vervollständigung der
Assessment-Antwortverträge bestanden am 29.11.2026 **1147 Tests ohne Warnungen bei
87,19 % kombinierter Coverage**. Die folgenden Nachweise gehören zu früheren
Integrationsständen; ihre jeweiligen Grenzen bleiben dokumentiert.

Lokaler Testnachweis der vLLM-Integration vom 29.11.2026: **1090 Tests bestanden,
86,51 % kombinierte Coverage**. vLLM 0.34.0 ist optional als expliziter PUBLIC-
Pilot über den bestehenden Gateway integriert; Ollama bleibt Standard. Provider-
Verträge, strukturierte Antworten/Streaming, Manifestintegrität, Queue-/Budget-
grenzen, DNS-Pinning und der vollständige PDF-Pilot sind mit Mocks getestet.
Ruff, Format, Syntax, Bandit, Dependency-Konsistenz, acht statische Composevarianten
und Artifact-Privacy bestanden. Echte GPU-/Netzwerk-/Cache-/Modellqualitätsabnahme
und Hochschulfreigaben fehlen; der Docker-Daemon war nicht erreichbar.

Vorheriger Magnitude-Testnachweis vom 29.11.2026: **1026 Tests bestanden,
86,89 % kombinierte Coverage**. Die Magnitude-Machbarkeitsprüfung ergänzt
Engine-Metadaten, den Model-Center-Status, Prefillmetriken und Sicherheitsregressionen.
Die technische Magnitude-Integration war damals zurückgestellt; Ollama bleibt
vorgesehener Standard. Ruff, Syntaxprüfung, Dependency-Konsistenz, Artifact-Privacy
und sieben statische Composevarianten bestanden. Echte Magnitude-/GPU-/Egress-
oder Qualitätsmessungen liegen nicht vor; der Docker-Daemon war nicht erreichbar.

Vorheriger lokaler Testnachweis vom 28.11.2026: **1005 Tests bestanden,
86,77 % kombinierte Coverage**. Das Human-First-Gate wurde um vollständige
Integritäts-/Versionsbindungen, kontrollierte Importvorschauen, ein menschliches
Entscheidungsledger und einen rein menschlichen Ablauf erweitert. Ruff, Syntaxprüfung,
Bandit, Datenschutzscan und Docker-Konfigurationsprüfung bestanden.
Backend-/Frontend-Build, Container-E2E, Browserprüfung und Imagescans stammen aus
der vorherigen Frontenditeration. Unfixierte Basisimagebefunde und institutionelle
Freigaben bleiben offen; ein erfolgreicher Remote-CI-Lauf ist damit nicht belegt.

</details>

[Prüfstand](docs/validation.md) · [CI und Merge-Schutz](docs/ci-cd.md) ·
[Sicherheit](docs/security.md) · [Produktionsblocker](docs/security/production_readiness.md)

## Dokumentationswegweiser und Historie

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
- [Frontendnachweise und verbleibende Grenzen](docs/frontend/limitations.md)

Historische Iterationen bleiben in den jeweiligen Berichten erhalten:
[Advanced Review: 627 Tests](docs/evaluation/advanced_review_results.md),
[semantische Planung: 699 Tests](docs/evaluation/semantic_planning_results.md),
[Dokumentsicherheit: 737 Tests](docs/evaluation/security_results.md),
[parallele Prüfungen: 878 Tests](docs/evaluation/parallel_review_results.md),
[Gutachterwerkzeuge: 934 Tests](docs/evaluation/reviewer_productivity_results.md).
Nicht vorhandene Remediation-Dateien werden nicht als aktuelle Anleitung verlinkt.
Ein bestätigter offizieller Detailkatalog, reale Modellqualität und institutionelle
Freigaben werden durch diese Entwicklungsnachweise nicht ersetzt.
