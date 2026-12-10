# Architektur und Entscheidungen

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](project_status.md) · [Aktuelle Prüfnachweise](validation.md).
> Der Assessment-Workflow bleibt der Hauptpfad. Die Kriterienvorbereitung nutzt dieselbe Katalogbindung und kein weiteres Gateway oder Orchestrierungssystem.
<!-- /documentation-review -->

Stand: 29.11.2026. Der primäre Bedienpfad ist der unabhängige Assessment-Workflow.
Der LangGraph-Orchestrator unter `/api/v1/runs` bleibt ein getrennter Legacy-
Experimentpfad. Beide nutzen dasselbe Gateway und dieselben Datenschutzgrenzen.

## Unabhängige Begutachtung und Frontend

`backend/app/workflows/assessment_workflow.py` verwaltet menschliche Erstbewertung,
unabhängige KI-Bewertung, Embargo, Vergleich, versionierte Entscheidungen und
deterministischen Abschluss. Die aktive Schutzklasse kann durch menschliche Inhalte
auf RESTRICTED steigen. Listen-/Statusprojektionen enthalten keine verdeckten Befunde.

Die reine Statusprojektion (`assessments/status.py`) und die deterministische
Gutachtenerstellung (`assessments/report.py`) sind vom Workflow getrennt.
`assessments/record.py` enthält die flüchtigen Falldaten;
`assessments/integrity.py` prüft die aktuelle Bindung und führt die verkettete
Entscheidungshistorie. Vergleich, Gutachterarbeitsbereich, Belege und Provenienz
werden durch `comparison_view.py`, `workspace_view.py`, `evidence_view.py` und
`provenance_view.py` im selben Paket aufbereitet. Diese Ansichten erhalten erst
nach den serverseitigen Freigabeprüfungen Zugriff auf den Fall.
`assessments/state.py` definiert typisierte Phasen und erlaubte KI-Zustandsübergänge;
der Workflow erzwingt Autorisierung, Integritätsprüfung und Offenlegung. Alle
JSON-Endpunkte der Begutachtungs-API haben Pydantic-Antwortverträge in
`assessments/responses.py`, `review_responses.py` und `catalog_responses.py`.
Variable Prüfresultate bleiben in benannten Ergebnisfeldern; ungeprüfte
YAML-Importwerte bleiben ausschließlich in der menschlichen Importvorschau
erhalten. Optionale, nicht gesetzte Antwortfelder werden dort nicht ergänzt.
Die Original-PDF ist als binäre Antwort dokumentiert.
Bei Fehlern enthält der Status ausschließlich einen
festen Fehlercode und eine zufällige Referenz-ID aus `assessments/diagnostics.py`.
Dieselbe Referenz steht im flüchtigen Audit des Falls; Exception-Texte und
Tracebacks werden nicht übernommen. Das Frontend zeigt die zugeordnete Ursache
und die Referenz an.

Beim Abschluss wird der Bericht einmal erzeugt. Der Freigabenachweis hasht genau
den zurückgegebenen Text. Dokument-/Kataloghashes werden innerhalb einer synchronen
Integritätsprüfung wiederverwendet; spätere Anfragen prüfen die aktuellen Inhalte
erneut. Es gibt keinen anfrageübergreifenden Cache für Integritätsfreigaben.

Die Sperrvermerkprüfung bestimmt Unicode-Formatzeichen einmal je unterschiedlichem
Zeichen und entfernt sie anschließend gemeinsam. Jede Anfrage prüft weiterhin den
aktuellen Text. Dokumentexporte normalisieren auch ungeprüft kopierte Schutzklassen;
unbekannte Werte werden zu RESTRICTED. Damit erzeugen als Strings gesetzte
Klassifizierungen keine Pydantic-Serialisierungswarnungen.

`agents/academic_review.py` führt sechs begrenzte Geschwisteraufgaben aus:
wissenschaftlicher Review, Formalien/Quellen, Sprache, Retrieval, Zitierformat und
Zahlenprüfung. Gemeinsame Hashes binden sie an Dokument und Profil. Pflichtfehler
brechen die Gruppe ab; optionale Lücken bleiben im gemeinsamen Ergebnis sichtbar.
`AISecondReviewer` verwendet Kontextindex, Pflicht-Coverage, semantische
Zusatzplanung und begrenzte Gegenprüfung über die vorhandene Factory/Registry.

Lokale Metadatenimporte und versionierte SQLite-/FTS5-Snapshots ersetzen keine
Online-Recherche. Optionale lokale Encoder, LanguageTool und CSL benötigen eigene
Konfiguration/Artefaktnachweise. Reproduzierbarkeitsfragen, numerische Kandidaten,
Dublettengruppen und private Gutachternotizen sind keine automatischen Qualitätsurteile.

Streamlit besitzt Dashboard, Anlageassistent, Fallliste, Quellen-/Richtlinienseiten
und getrennte technische Zentren. Der Arbeitsbereich kombiniert Kriterien, Dokument
und neutrale Mensch-/KI-Befunde in Tabs oder Spalten. Original-PDFs werden nur aus
registrierten PUBLIC-Dateien erneut geprüft bereitgestellt. Synthetische Textfixtures
haben kein Original-PDF. TXT-/Markdown-Gutachtenexport ist vorhanden; PDF/DOCX nicht.

Details: [Frontend](frontend/architecture.md), [Reviewablauf](frontend/review_workflow.md),
[Prüfpfade](research/parallel_scientific_checks.md),
[Gutachterwerkzeuge](research/reviewer_productivity_tools_2026-11-28.md).

## Gemeinsame Infrastruktur und Legacy-Komponenten

Der Basis-Stack enthält FastAPI, Streamlit und einen Ollama-Service; `compose.ci.yaml`
ersetzt den letzten durch einen Mock. Optionale GROBID-/Sync-/Provisioningdateien
haben getrennte Aufgaben. Standardinferenz ist ein In-Process-Mock; ein geprüfter
lokaler Pilot nutzt Ollama. Optional kann ein experimenteller PUBLIC-Pilot über
`LOCAL_INFERENCE_PROVIDER=vllm` und den eigenständigen Stack `compose.vllm.yaml`
denselben Gateway mit genau einem vLLM-Server nutzen (Architektur A, eine GPU,
keine automatische Engineumschaltung). Magnitude nutzt optional denselben Gateway
als einzelner residenter PUBLIC-Pilot über `compose.magnitude.yaml`, zunächst ohne
GPU-Geräte. Reale Engine-/Netzwerkabnahmen bleiben offen
([ADR 010](decisions/010-magnitude-public-pilot.md),
[ADR 009](decisions/009-optional-vllm-serving.md)). Das Backend bleibt ein einzelner
Prozess. `LLMService` ist eine kompatible Gatewayfassade ohne separaten Inferenzpfad.

| Pfad unter `backend/app/` | Verantwortung |
| --- | --- |
| `llm/providers/base.py` | Provider-Protokoll: Completion, Structured Output, Health, Modell-/Capability-Discovery, Ressourcen |
| `llm/providers/demo.py` | In-Process-Mock des Standardbetriebs, keine Netzwerkinferenz |
| `llm/providers/ollama.py` | Ollama-HTTP-Adapter, Timeouts, Fehlerbereinigung, Modellprüfung, Tokenmetadaten |
| `llm/providers/vllm.py` | Optionaler vLLM-Adapter (OpenAI-kompatibles Chat-/Schema-/SSE-Protokoll), Versions-/Alias-/Snapshotbindung, resident ohne Entladen |
| `llm/providers/magnitude.py` | Optionaler Magnitude-Adapter, exakte Modell-ID und lokale GGUF-Prüfung, JSON/SSE, kein Entladen oder Cloudproxy |
| `llm/artifacts.py` | Lokale SHA-256-Prüfung vollständiger Safetensors-Snapshots und schneller Fingerprint-Recheck, kein Download |
| `llm/model_registry.py` | Validierte YAML-Modellkonfiguration, Rollenfreigaben, Engine-/Familienmetadaten und vLLM-`serving_artifact` |
| `llm/model_router.py` | Policy-zuerst-Routing, an `(provider, model_name)` gebundene Discovery, `MANUAL_DEFAULT` ohne geprüfte Messdaten |
| `llm/gateway.py` | Policy je Aufruf, Kontext-/Tokenreservierung, gemeinsames Inferenzsemaphore mit begrenzter Warteschlange, strukturierte Antwortvalidierung |
| `core/configuration.py` | Validierung und Abgleich der vier Konfigurationsdateien |
| `core/task_planner.py` | Planprüfung, erlaubte Supervisoren, Mindestbesetzung, azyklische Abhängigkeiten |
| `core/orchestrator.py` | Master Orchestrator und fester LangGraph mit sieben Schritten |
| `core/execution_engine.py` | Agentensemaphore, Zustandsübergänge, Zeitlimits und begrenzte Wiederholungen |
| `core/runtime.py` | Hintergrundläufe, Abbruch, Aufbewahrung, Freigabe und lokale Ressourcenmessung |
| `agents/agent_factory.py` | Prüfung von Modellvorschlägen und Instanziierung erlaubter Agenten |
| `agents/agent_registry.py` | Agentenstatus, Beziehungen, Laufzeit, Modellaufrufe und Bereinigung |
| `validation/` | Belegprüfung, unabhängige Modellreviews und Konfliktmarkierung |
| `security/` | Zentrale Daten-/Provider-Policy und feste Werkzeug-Allowlist |
| `services/document_store.py` | Temporäre synthetische Dokumente und kontrollierte Registrierung/Integritätsprüfung öffentlicher Pilot-PDFs |
| `monitoring/resources.py` | Lokale OS-/Prozessmetriken ohne Exporter |
| `schemas/domain.py` | Gemeinsame Pydantic-Verträge für Planung, AgentSpecs, Läufe, Befunde und Reviews |
| `api/control.py` | Legacy-Control-, Modell-/Capability- und Ressourcen-Endpunkte |
| `api/assessments.py` | Geschützte Assessment-, Dokument-, Beleg- und Entscheidungs-Endpunkte |
| `research/`, `knowledge/` | Lokale Metadaten, Import-/Snapshotgrenzen und versionierte Mosbach-Kandidaten |

Die drei Supervisoren sind konfigurierte Instanzen derselben Ausführungsinfrastruktur. Eine AgentSpec ist eine beschränkte Beschreibung, kein ausführbarer Code. Deshalb gibt es keine leeren `base_agent.py`-, Supervisor- oder Subagenten-Unterklassen. Der echte LangGraph befindet sich beim Orchestrator statt in einem zusätzlichen leeren Workflow-Paket.

## Kontrollierter Legacy-Durchlauf A–D

```mermaid
flowchart LR
    Plan[Plan erstellen und DAG prüfen] --> Delegate[Supervisoren / AgentSpecs]
    Delegate --> Analyze[Subagenten innerhalb Limits ausführen]
    Analyze --> Evidence[Belege deterministisch prüfen]
    Evidence --> Review[Review durch anderen Hersteller]
    Review --> Conflict[Konflikte / begrenztes drittes Review]
    Conflict --> Synthesis[Syntheseentwurf]
    Synthesis --> Human[Menschliche Prüfung über API / UI]
```

Das LLM kann ausschließlich strukturierte Plan- und AgentSpec-Daten liefern. Es kann keine Graphkanten, Konfiguration, Berechtigungen, Netzwerkziele oder Budgets ändern. Der Master wählt konfigurierbare Supervisoren; standardmäßig müssen Content und Methodology im Plan enthalten sein. Formal ist zusätzlich verfügbar. Supervisor-Tasks können Abhängigkeiten enthalten; zyklische oder unbekannte Abhängigkeiten werden abgewiesen. Erstellung und tatsächliche Analyse folgen der geprüften Reihenfolge. Ergebnisse abhängiger Tasks werden in diesem MVP nicht automatisch als Kontext an Nachfolger übergeben.

Im Modus D schlägt jeder Supervisor konkrete AgentSpecs vor. Die Factory prüft Schema, bekannte Modell-ID, freigegebene Rolle, Supervisor-Zuordnung, Kategorie, Werkzeuge, Laufzeit und Delegationstiefe. IDs erhalten serverseitig ein Run-Präfix; doppelte IDs werden abgewiesen. Auch bereits konstruierte Pydantic-Instanzen werden erneut validiert.

Ein vollständiger Agentenvorschlag wird vor der Registrierung geprüft. Ungültige Spezifikationen, doppelte IDs oder überschrittene Kontingente verwerfen die gesamte Gruppe, ohne Teilagenten zu registrieren oder deren IDs zu belegen. Die AgentRegistry prüft und registriert die Gruppe ohne Unterbrechung auf dem einzelnen Runtime-Eventloop. Ihre gemeinsame Restbudgetberechnung berücksichtigt sämtliche bereits registrierten Spezialisten desselben Runs, einschließlich beendeter Agenten; andere Runs haben eigene Kontingente. Der Delegationsprompt nutzt dieselbe Berechnung wie die Registrierung.

Orchestrator ist Ebene 0, Supervisoren Ebene 1, spezialisierte Subagenten Ebene 2. Subagenten besitzen keine weitere Delegationsberechtigung. `document.read` bezeichnet ausschließlich den bereits zum Lauf gehörenden Dokumentkontext. Es gibt keine freie Dateipfadauflösung und keinen modellgesteuerten Tool-Dispatcher. Eingabe-/Ausgabeschema sind feste IDs `document.v1` und `findings.v1`, keine beliebig ausführbaren Schemas.

## Ausführung, Budgets und Abbruch

Die YAML-Dateien werden beim Backend-Start geladen. Standardwerte: höchstens drei Supervisoren, sechs spezialisierte Agenten, zwei gleichzeitig ausführende Agenten, ein aktiver Run, ein gleichzeitiger Modellaufruf. Die drei Supervisorrollen und zwei Hierarchieebenen bilden die Sicherheitsobergrenze dieser Version. Innerhalb der validierten Grenzen lassen sich Limits konfigurieren; größere Parallelitäts-/Subagentenzahlen erfordern eine bewusste Anpassung der Standardwerte und ausreichende Ressourcen.

Das Gateway besitzt ein gemeinsames Semaphore für sämtliche Agenten und den Einzelchat. Bei `sequential_model_loading: true` wird exakt ein Inferenzaufruf zugelassen und Ollama erhält `keep_alive: 0`. Bei `false` werden höchstens `max_parallel_model_calls` zugelassen und ein Modell darf fünf Minuten geladen bleiben. Zusätzlich begrenzen Ollamas `OLLAMA_NUM_PARALLEL` und `OLLAMA_MAX_LOADED_MODELS` die tatsächliche Last. Das ist kein VRAM-Scheduler mit Speicherprognose; Ressourcenschätzungen der Registry sind Planungswerte. Vor dem Semaphore dürfen höchstens `max_queued_model_calls` Aufrufe (Standard 8) bis zu `model_queue_timeout_seconds` (Standard 30 s) warten; volle oder abgelaufene Warteschlangen scheitern mit HTTP 429 vor weiterem Budgetverbrauch. Der vLLM-Pilot verlangt `sequential_model_loading: false`, weil vLLM das Modell resident hält ([Ressourcenmanagement](infrastructure/resource_management.md)).

Jeder Analyseaufruf reserviert vor Inferenz ein Aufrufkontingent sowie ein konservatives Tokenkontingent. Die Eingabeschätzung zählt die UTF-8-Bytes der JSON-serialisierten Nachrichten einschließlich Rollen, Escape-Zeichen und Ausgabeschema und reserviert dafür jeweils ein Token. Hinzu kommen 512 Tokens für das Chat-Template, 32 Tokens je Nachricht sowie das Ausgabelimit. Das ist ausdrücklich eine konservative Reservierung, keine gemessene Tokenzahl oder modellgenaue Tokenisierung. Eine pauschale Division durch durchschnittliche Zeichen oder Bytes je Token wird nicht verwendet, weil sie etwa bei Unicode, Code oder kurzen Fragmenten unterschätzen kann. Auch diese Template-Puffer sind keine garantierte Obergrenze für beliebige Modelle; für exakte Vorabzählung wäre der geprüfte Tokenizer samt Chat-Template des jeweiligen Modells nötig. Die Schätzung kann Anfragen früher ablehnen, als die tatsächliche Tokenzahl es erfordern würde. Kontextgrenzen gelten vor dem Aufruf.

Auch ein Versuch, der bereits an der Modellverfügbarkeitsprüfung scheitert, zählt zum Budget. Reservierungen werden nach Fehlern oder geringerem Verbrauch nicht zurückgegeben. Provider-Tokenzahlen werden separat erfasst; fehlende Zahlen werden ausdrücklich als unvollständig markiert. Übersteigt der gemeldete Eingabe- oder Ausgabeverbrauch die jeweilige Reservierung, belastet das Gateway das gemeinsame Budget mit der Differenz. Wird dadurch das Gesamtbudget überschritten, wird die Antwort mit HTTP 429 abgewiesen; weitere Aufrufe bleiben gesperrt. Die bereits erfolgte Inferenz lässt sich dadurch nicht rückgängig machen.

Tokenlimits müssen echte Ganzzahlen sein: Eingabegrenze mindestens null, Ausgabegrenze mindestens eins. Negative Werte, Boolesche Werte, Brüche und Zeichenketten werden vor Inferenz und Budgetänderung mit HTTP 422 abgewiesen. Das verhindert insbesondere eine Verringerung des gemeinsamen Tokenbudgets durch negative Reservierungen. Gleichzeitig wartende Aufrufe reservieren erst nach Erhalt des Modellsemaphors. Der Abbruch eines wartenden Aufrufs verbraucht kein Budget; bei bereits begonnener Inferenz bleiben Reservierung und ein als unbekannt markierter Verbrauch erhalten. Das Semaphore wird in beiden Fällen wieder freigegeben.

Wiederholungen erfolgen nur für Schema-/Upstreamfehler und Timeouts, höchstens `min(AgentSpec.max_iterations, max_iterations, max_retries + 1)` Mal. Jede Wiederholung verbraucht Budget. Modell-, Policy- und Budgetfehler erzeugen keine unbegrenzte Schleife. Ein globales Zeitlimit umfasst den gesamten Lauf; Agenten erhalten zusätzlich eigene Zeitlimits. TaskGroups brechen bei einem fehlgeschlagenen Analysezweig die Geschwister ab; Teilergebnisse bleiben sichtbar.

Abbruch beendet wartende/aktive Backend-Tasks und HTTP-Anfragen. Eine sofortige Beendigung bereits laufender nativer Inferenz innerhalb Ollamas wird damit nicht garantiert. Nach Abbruch werden keine weiteren Workflow-Modellaufrufe gestartet. Vor Worker-Start abgebrochene Läufe sind ebenfalls erfasst.

## Reviews, Evidenz und finale Ausgabe

Ein Review muss von einem anderen konfigurierten Hersteller stammen als der ursprüngliche Befund. Die Auswahl versucht freigegebene unabhängige lokale Modelle; sie wechselt niemals zu einem externen Provider. Wenn niemand verfügbar ist, bleibt `review_status=MISSING` mit einer Warnung sichtbar. Ein Review bewertet Nachvollziehbarkeit, Beleg, fachliche Berechtigung, fehlenden Kontext und mögliche Halluzination; das bleibt eine Modellmeinung.

Ein Textbeleg erhält `VALIDATED`, wenn das wörtliche Zitat auf der angegebenen synthetischen Seite vorkommt. Das bewertet ausschließlich die Existenz des Zitats. Fehlende oder erfundene Zitate werden `REJECTED`. Bei Abwesenheitsbehauptungen wird vollständiger Dokumentkontext verlangt; auch dann bleibt semantische Abwesenheit `NOT_CHECKED`, statt sie mechanisch als bewiesen auszugeben.

Konflikte umfassen negative/unsichere Reviews und konservative Kandidaten mit entgegengesetzter Bewertung auf derselben Seite/Kategorie. Dies ist keine vollständige semantische Widerspruchserkennung. Ein begrenztes drittes Herstellerreview darf zusätzlichen Kontext liefern, entfernt die Konfliktmarkierung jedoch nicht. Beide Befunde und alle Modellmeinungen bleiben erhalten. Nach menschlichem Bearbeiten werden ursprünglicher Befund und überholte Reviews aufbewahrt, während aktuelle Modell-/Evidenzfreigaben zurückgesetzt werden.

Nach der Synthese wartet der Run auf menschliche Prüfung. Erst nach einer Entscheidung über jeden Befund wird eine finale Zusammenstellung aus den akzeptierten Befunden erzeugt. Der LLM-Syntheseentwurf fließt nie automatisch in die finale Ausgabe ein. Menschen können auch einen maschinell ungeklärten Befund explizit akzeptieren; der Prüfstatus bleibt in der Zusammenstellung sichtbar. Eine rechtssichere Identifikation des freigebenden Menschen ist noch nicht implementiert.

## Zustand und Monitoring

DEVELOPMENT benutzt eine gemeinsame synthetische Demo-Identität. ACL-Prüfungen
sind implementiert, aber keine Hochschul-SSO-/Mandantentrennung. Assessment- und
Legacy-Speicher sind getrennt und flüchtig. Öffentlich kuratierte Referenzkataloge
und Modellgewichte haben einen separaten Lebenszyklus.

Läufe, Befunde, Agenten und Entscheidungen liegen im Arbeitsspeicher eines Backend-Prozesses. LangGraph nutzt keine Cloud, keinen Checkpointer und keine externe Zustandspersistenz. Prozessneustart verliert den Laufzustand. Keine mehreren Uvicorn-Worker oder Replikate verwenden. Standardmäßig werden abgeschlossene Ausführungen nach einer Stunde entfernt, auch wenn menschliche Freigabe noch aussteht; bei neuen Läufen kann die Grenze von 20 aufbewahrten Läufen ältere abgeschlossene Ausführungen verdrängen.

Temporäre Run-Dokumentdateien liegen im Backend-tmpfs bzw. nativ unter `tempfile.gettempdir()/thesishounds-demo/documents`, sofern nicht ein anderer zulässiger Store konfiguriert ist. Stores innerhalb des Quellrepositorys werden abgewiesen. Zusätzlich können Operatoren unabhängig geprüfte PUBLIC-PDFs außerhalb des Repositorys registrieren; es gibt keinen freien privaten Upload. Die Bereinigung entfernt die zum Run gehörende Datei, Agenten und Befunde; beim geordneten Shutdown werden Dokumentdateien entfernt. Ein hart beendeter nativer Prozess kann synthetische Restdateien hinterlassen.

OS-CPU/RAM, Backend-RSS und während der Ausführung verfügbare Ollama-Modell-VRAM-Werte werden lokal abgetastet. Pro Run bleiben höchstens 128 Messpunkte sowie beobachtete Spitzenwerte erhalten. Stufenwechsel ergänzen Messpunkte. Kurze Spitzen können zwischen Messpunkten liegen. OS-Werte sind nicht nach Container oder Analyse isoliert; `/api/ps` meldet Modell-VRAM, keine vollständige GPU-Auslastung oder Gesamtkapazität. Prometheus/Grafana können später die Metrics-Schnittstelle ergänzen, sind keine zusätzlichen Services dieser Version.

Offizielle Schnittstellen: [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [Ollama Chat und Structured Output](https://docs.ollama.com/api/chat), [Ollama laufende Modelle](https://docs.ollama.com/api/ps).
