# Architekturentscheidungen und offene Fragen

> **Verbindliches Entscheidungs- und Freigaberegister** (Stand: **16.12.2026**).
> Teil 1 bewahrt alle datierten Architekturentscheidungen (**ADR-001 bis ADR-012**) mit ihren Begründungen, Ersetzungsbeziehungen und Alternativen.
> Teil 2 bündelt sämtliche offenen fachlichen, rechtlichen, organisatorischen und technischen Freigaben. **Keine der in Teil 2 gelisteten Freigaben wurde erteilt.**
> Aktueller Lieferstand: [Status & Validierung](status_und_validierung.md) · Zielbild: [Gesamtkonzept](gesamtkonzept.md) · DHBW-Quellen: [DHBW & Katalog](dhbw_und_katalog.md) · Betriebssperren: [Sicherheit & Datenschutz](sicherheit_und_datenschutz.md).

---

## 1. Architekturentscheidungen (ADR-001 bis ADR-012)

### 1.1 Übersicht und Geltungsstatus

| ADR | Datum | Thema | Aktueller Geltungsstatus |
|---|---|---|---|
| **ADR-001** | 2026-11-26 *(Erg. 11-28, 12-13)* | Getrennte unabhängige Begutachtung (`/assessments`) | **Human-First-Grenze AKTIV**; LangGraph-Implementierungsdetail **ERSETZT durch ADR-012**; Produktivfreigabe offen. |
| **ADR-002** | 2026-11-26 *(Erg. 11-28)* | Lokale/Hochschul-Inferenz, geschlossene Recherche & Notenhoheit | **AKTIV** (Sicherheitsgrundsatz); Hochschulbetrieb erfordert IT-/Rechtsfreigabe. |
| **ADR-003** | 2026-11-26 | Datenschutz-zuerst-Routing mit explizitem `MANUAL_DEFAULT` | **AKTIV** (Capability-Registry leer → `MANUAL_DEFAULT`). |
| **ADR-004** | 2026-11-26 *(Erg. 11-28)* | Pflicht-Coverage, begrenzte Ergänzungen & adversariale Gegenprüfung | **AKTIV; erweitert durch ADR-011** (wissenschaftliche Verträge & V1–V5). |
| **ADR-005** | 2026-11-26 *(Erg. 11-28)* | Exakte Quellspannen & Offline-Verifikation vor neuen Parsern | **AKTIV; erweitert durch ADR-011**. |
| **ADR-006** | 2026-11-26 *(Erg. 11-28)* | Vergleichbare synthetische A–E-Experimente & explizite Null-Qualitätsmetriken | **AKTIV**; Mock-CI ist kein wissenschaftlicher Qualitätsbeleg. |
| **ADR-007** | 2026-11-27 | Quellengebundene Mosbach-Kandidaten & lokale Offline-Bibliografie | **AKTIV**; Fachfreigaben weiterhin offen. |
| **ADR-008** | 2026-11-29 | Ursprüngliche Engine-Auswahl (Ollama Standard, Magnitude zurückgestellt) | **TEILWEISE ERSETZT durch ADR-010** (Zurückstellung der Magnitude-Integration aufgehoben; Ollama-Standard & Herstellerdiversitätsregel gelten fort; vLLM ergänzt durch ADR-009). |
| **ADR-009** | 2026-11-29 | Optionaler vLLM-PUBLIC-Pilot im bestehenden `LLMGateway` | **AKTIV** (experimentelle Softwareintegration); reale GPU-/Netz-/Hochschulabnahme offen. |
| **ADR-010** | 2026-11-29 | Optionaler Magnitude-PUBLIC-Pilot im bestehenden `LLMGateway` | **AKTIV** (technische Integration; ersetzt Zurückstellung aus ADR-008); Zielhost-/Hochschulabnahme offen. |
| **ADR-011** | 2026-12-12 | Versionierte SQLite-Evidenz & wissenschaftliche Verträge im bestehenden Workflow | **AKTIV** (synthetischer `DEVELOPMENT`-Umfang); Produktivpersistenz & Fachfreigaben offen. |
| **ADR-012** | 2026-12-12 | Entfernung ungenutzter LangGraph-/orjson-Abhängigkeiten; feste Python-Sequenz | **AKTIV** (aktuelle Implementierung; **ersetzt LangGraph-Detail aus ADR-001**). |

---

### 1.2 Datierte Architekturentscheidungen im Detail

#### ADR-001: Unabhängige Begutachtung als getrennter begrenzter Workflow
- **Datum & Status:** 26.11.2026 *(Umsetzungs-Follow-up 28.11.2026, Update 13.12.2026)* · Akzeptiert für synthetischen MVP; Produktionsautorisierung offen; LangGraph-Detail durch **ADR-012** ersetzt.
- **Kontext:** Der ursprüngliche Legacy-Pfad unter `/runs` bildet reine KI-Experimente A–D ab und kann eine verdeckte menschliche Erstbewertung nicht sicher kapseln, ohne bestehende Experimentverträge zu beschädigen.
- **Entscheidung:** Einführung von `/assessments` mit eigenem servergeführtem Store und expliziten Zustandsübergängen unter Wiederverwendung von Model Registry, `LLMGateway`, Policy- und Nebenläufigkeitsgrenzen. Menschliche Erstbewertungen gelangen niemals in `AISecondReviewer`. Jedes Pflichtkriterium wird deterministisch verarbeitet (kein Überspringen durch das Modell); `NOT_ASSESSABLE` dokumentiert einen abgeschlossenen Versuch ohne Sachurteil; jeder Kriterienfehler bricht den KI-Zweig ohne Teilveröffentlichung ab. Menschliche Freigabe friert die Erstbewertung ein; erst explizites `release` öffnet den Vergleich. Diskussionen mutieren keine Ursprungsbewertungen; Entscheidungsrevisionen sind append-only; die finale Synthese ist deterministisch ohne KI-Zusatzkritik. Einzelprozess-, Einzelgutachter-, flüchtiger RAM-Store (Verfall nach Retention/Neustart). *(Follow-up 28.11.2026: Integration von Factory/Registry/ExecutionEngine, semantischer Spezialistenplanung, begrenzter adversarialer Gegenprüfung und registrierten PUBLIC-Pilot-PDFs unter strengen Gates.)*
- **Folgen & Alternativen:** Kein zweites Orchestrierungsframework und keine zweite Agentenfabrik. Grobe Vergleichslabels beweisen keine semantische Übereinstimmung — Originalbelege, Begründung und Unsicherheit stehen nebeneinander. Hinweis zum Zielkonzept ([Gesamtkonzept](gesamtkonzept.md)): Ein optionaler nachgelagerter KI-Fließtext-Entwurf nach menschlicher Entscheidung erfordert eine gesonderte ADR-Fortschreibung vor Umsetzung.

#### ADR-002: Explizite Hochschul-Inferenz, geschlossene Recherche und Notenhoheit
- **Datum & Status:** 26.11.2026 *(Follow-up 28.11.2026)* · Akzeptiert für MVP; Hochschulbetrieb erfordert IT-/Rechtsfreigabe.
- **Kontext:** Datenschutz für vertrauliche Arbeiten und Prüfungsrecht schließen unkontrollierte Cloud-Fallbacks, ungesicherte Fremdmodelle, freie Online-Recherche und automatische Benotung aus.
- **Entscheidung:** Lokales HTTP bleibt Standard. Hochschul-HTTPS-Endpunkte erfordern eine exakte, betreibergepflegte Host-Allowlist, reguläre Zertifikatsprüfung, optionales eigenes CA-Zertifikat und serverseitiges Bearer-Token; Redirects und Umgebungs-Proxys bleiben aus; ein eigener Compose-Stack nutzt ein extern administriertes Hochschulnetz (Egress/VPN durch Hochschul-IT). Keine Cloud-Provider, kein automatischer Fallback, `OLLAMA_NO_CLOUD=1`. Neue HuggingFace-Einträge erfordern dokumentierte Herkunft, Artefakt-Hash, gepinnte Revision, Lizenz, technische Kompatibilität und Sicherheitsreview (kein Remote-Code, kein Download-Endpunkt). Öffentliche Online-Recherche und KI-Benotung (`ENABLE_PUBLIC_RESEARCH`, `ENABLE_AI_SCORING`) sind **fail-closed** (Aktivierung per Umgebungsvariable lässt den Start fehlschlagen). Ein künftiger Dienst `RES-1` muss als getrennter Service ohne Dokument-Mounts gebaut werden. *(Follow-up 28.11.2026: Offline-Metadatenadapter, versioniertes SQLite/FTS5, rechtegeprüfte RIS/CSL-Exporte und getrennter Fixed-Dataset-Sync ergänzt; PUBLIC-Pilot aktiv, `UNIVERSITY_SECURE` weiter gesperrt.)*
- **Folgen & Alternativen:** Heuristische PII-Entfernung beweist keine sicheren Suchanfragen. Cloud-Optionen (z. B. Azure) bleiben ungenehmigte spätere Prüfkandidaten; Noten-/Scoring-Automatik bleibt bis zur offiziellen Katalog-/Skalenfreigabe ausgeschlossen.

#### ADR-003: Datenschutz-zuerst-Routing mit explizitem manuellem Fallback
- **Datum & Status:** 26.11.2026 · Akzeptiert für synthetischen Engineering-MVP.
- **Kontext:** Modellfamiliennamen und Entwicklerpräferenzen belegen keine wissenschaftliche Begutachtungsqualität und dürfen weder Datenschutz noch Hardwaregrenzen aushebeln.
- **Entscheidung:** Erweiterung des bestehenden `LLMGateway` um einen deterministischen Router. Zuerst filtern Policy, Rolle, Verfügbarkeit, optionale Ressourcenlimits und Reviewer-Ausschluss (`exclude_manufacturers`). Danach dürfen ausschließlich begutachtete, nicht-gemockte empirische Evidenzdatensätze (`CapabilityRecord`), gebunden an den exakten beobachteten Artefakt-Digest und die Aufgabe, Modelle ranken. Ohne geeignete Evidenz bleibt die Betreiberzuweisung unverändert mit Protokollierung `MANUAL_DEFAULT`. Niemals Qualitätsscores aus bloßem JSON-Schema-Erfolg ableiten.
- **Folgen & Alternativen:** Transparente, prüfbare Modellauswahl ohne erfundene Ranglisten; die absichtlich leere `config/model_capabilities.yaml` macht das Fehlen realer Messwerte sichtbar.

#### ADR-004: Pflicht-Coverage, begrenzte Ergänzungen und adversariale Gegenprüfung
- **Datum & Status:** 26.11.2026 *(Follow-up 28.11.2026)* · **AKTIV; erweitert durch ADR-011**.
- **Kontext:** Freie Planer können Pflichtkriterien übersehen; bestätigende Zweitmodelle können unbegründete Kritik wiederholen.
- **Entscheidung:** Serverseitige Pflichtkriterien-Schleife und strukturelle Coverage-Prüfung bleiben unveränderlich. Thematische Ergänzungen entstehen nur über die bestehende abgesicherte Factory/Registry und bleiben getrennt markiert. In Modus E versucht ein unabhängiges Modell eines anderen Herstellers aktiv, jeden Befund zu widerlegen (maximal 2 Versuche innerhalb derselben Budgets) mit anschließender wörtlicher Beleg-Nachprüfung. *(Follow-up 28.11.2026: Standardplanung in D/E nutzt begrenzte semantische Vorschläge mit `APPLIED`-Methodenbelegen; Regex-Templates bleiben explizite Vergleichs-Baseline.)*
- **Folgen & Alternativen:** Ursprungsbefunde und Dissens bleiben stets sichtbar; `MODEL_SUPPORTED` ist ein Modellurteil, kein Beweis; spätere Bestätigung löscht keinen früheren Einwand. Zusätzliche Aufrufe kosten Ressourcen und können korrelierte Fehler enthalten.

#### ADR-005: Exakte Quellspannen und Offline-Verifikation vor komplexeren Parsern
- **Datum & Status:** 26.11.2026 *(Follow-up 28.11.2026)* · **AKTIV; erweitert durch ADR-011**.
- **Kontext:** Seitenzahlen und Zitate können halluziniert werden; Abwesenheitsbehauptungen brauchen Suchkontext; bibliografische Metadaten beweisen keine inhaltliche Stützung.
- **Entscheidung:** Eine gemeinsame deterministische Evidenzfunktion, exakte lokale Textspannen und konservative Abschnittsmetadaten. Quellennavigation ausschließlich hinter bestehendem ACL- und Embargo-Gate. Lokale Snapshot-basierte DOI-/Versions-/Retraction-/Zitatprüfungen mit explizitem Prüfscope; Alter einer Quelle impliziert niemals Irrelevanz. *(Follow-up 28.11.2026: Registrierter PUBLIC-PDF-Worker und geschützter Originalviewer ergänzt; exakte Textoffsets bleiben von unbestätigter PDF-Geometrie getrennt.)*
- **Folgen & Alternativen:** Docling, PyMuPDF und privates OCR bleiben ungenehmigte Prüfkandidaten. Keine externe Suchanfrage darf aus vertraulichen Inhalten abgeleitet werden.

#### ADR-006: Einheitliche A–E-Experimenteingaben und explizit fehlende Menschenreferenzen
- **Datum & Status:** 26.11.2026 *(Follow-up 28.11.2026)* · **AKTIV**.
- **Kontext:** Legacy-Modi A–D variierten mehrere Faktoren gleichzeitig; LLM-Urteile sind keine Gold-Labels.
- **Entscheidung:** Ausführung von A–E auf derselben Kriterienprüflogik mit festem synthetischem Fixture, einheitlichem Katalog und gemeinsamen Sicherheits-/Zitatprüfungen. Vollständige Provenienz (Input-, Prompt-, Konfigurations- und Modell-Digest); strikte Trennung von Wiederholungen und Einfaktor-Ablationen. Qualitätsmetriken erfordern explizit menschlich adjudizierte Zuordnungen gebunden an Dokument-/Kataloghashes — fehlen sie, bleiben Metriken explizit `null`. JSON-/CSV-Export nur tatsächlicher lokaler Messungen. *(Follow-up 28.11.2026: CLI-Lab akzeptiert zusätzlich registrierte PUBLIC-Pilot-PDFs mit exakten Hashes; Probes v3 ergänzen begrenztes paralleles Dispatch und Stream-Fragment-Timing, kein exaktes TTFT.)*
- **Folgen & Alternativen:** CI belegt Orchestrierung und Sicherheit mit Mocks, niemals wissenschaftliche Güte.

#### ADR-007: Quellengebundene Mosbach-Regeln und lokale Bibliografie
- **Datum & Status:** 27.11.2026 · **AKTIV** (synthetische Entwicklungsbasis; keine Produktionsfreigabe).
- **Kontext:** Öffentliche DS/KI-Unterlagen der DHBW Mosbach sind jahrgangsspezifisch und widersprechen teilweise der Fakultätsrichtlinie; DOI-Listen aus Unternehmensarbeiten können selbst vertraulich sein.
- **Entscheidung:** Exakte Bindung an Standort, Studiengang, Jahrgang, Arbeitstyp und Prüfungsrechtsrahmen mit klarer Quellenhierarchie und expliziter menschlicher Konfliktauflösung; kein universeller DHBW-Katalog. Importierte Regeln bleiben Kandidaten, getrennt von hashgebundenen Freigabebelegen; andere Standorte dienen nur zur Orientierung; fehlende Gewichte bleiben `null`. Das öffentliche Gutachtenformular wird nicht mit dem fehlenden Palleduhn-Original gleichgesetzt. Literaturprüfung nutzt kleine, unabhängig geprüfte öffentliche Offline-Bestände ohne HTTP-Research-Client; GROBID bleibt optional ohne privaten Dokumenteingang; sämtliche Ergebnisse unterliegen dem Embargo.
- **Folgen & Alternativen:** Reproduzierbare, datensparsame Prüfung mit sichtbarer Unvollständigkeit; keine Promotion-API am Entwicklungsserver.

#### ADR-008: Ursprüngliche Engine-Auswahl (Ollama beibehalten, Magnitude zurückstellen)
- **Datum & Status:** 29.11.2026 · **TEILWEISE ERSETZT durch ADR-010** (Zurückstellung der technischen Magnitude-Integration aufgehoben; Grundsätze gelten fort).
- **Kontext:** Ollama ist als lokaler Standard für die DHBW Mosbach vorgesehen. Eine reine Quellcodeprüfung von Magnitude belegte JSON-Schema-Unterstützung und Cache-Partitionierung, ersetzte aber keine Zielhost-, Remanenz-, Netz- oder Qualitätsprüfung.
- **Entscheidung (fortgeltende Grundsätze):** Ollama bleibt vorgesehener Standard. Metadaten trennen Hersteller, Artefakt und konfigurierte Engine; fehlende Engine-Versionen/Messwerte werden nie erfunden; ein Engine-Wechsel ersetzt **keine** unabhängige Hersteller-Gegenprüfung; Sicherheitsregressionen verhindern implizite Aktivierung. *(Historisch ersetzt: Der ursprüngliche Verzicht auf Adapter/Compose-Datei für Magnitude wurde durch ADR-010 abgelöst.)*
- **Folgen & Alternativen:** Verworfen wurden sowohl der automatische Ersatz Ollamas als auch ein generischer OpenAI-Client ohne geprüfte Zielgrenzen.

#### ADR-009: Optionaler vLLM-PUBLIC-Pilot im bestehenden Gateway
- **Datum & Status:** 29.11.2026 · Akzeptiert für experimentelle Softwareintegration; reale GPU-/Netz-/Hochschulabnahme offen.
- **Kontext:** `vLLM 0.34.0` bietet ein gepinntes offizielles Image und einen dokumentierten Chat-/Schema-/Streaming-Vertrag für spätere GPU-Evaluierung.
- **Entscheidung:** Optionaler `VLLMProvider` im bestehenden `LLMGateway` (`INFERENCE_MODE=local_pilot`, `LOCAL_INFERENCE_PROVIDER=vllm`); Ollama bleibt Standard. P0-Scope: ein lokaler FP16-Safetensors-Snapshot, ein Server, eine einzelne NVIDIA-GPU, Architektur A, ausschließlich `PUBLIC`. Vollständige Datei-/Tokenizer-/Template-Manifeste, schreibgeschützte Mounts, HTTP-/DNS-Pins, Bearer-Token (≥ 16 Zeichen), internes Netz, deaktivierte Downloads/Telemetrie, **Prefix Caching dauerhaft AUS plus per-Request-Salt**. Discovery und Evidenz binden an Provider, Alias, Manifest und Engine-Version; ohne Fachbelege bleibt `MANUAL_DEFAULT`.
- **Folgen & Alternativen:** Multi-GPU, Quantisierung und Batching-Architekturen bleiben zurückgestellt. Mock-HTTP-Tests belegen keine GPU-Inferenz oder Speicherremanenz.

#### ADR-010: Magnitude als optionalen PUBLIC-Pilot anbinden
- **Datum & Status:** 29.11.2026 · Akzeptiert für technische Integration (**ersetzt Zurückstellung aus ADR-008**); Zielhost-/Hochschulabnahme offen.
- **Kontext:** Auf ausdrücklichen Umsetzungswunsch wurde die lokale Chat-/JSON-Schema-/SSE-Anbindung von `Magnitude 0.3.8` vertraglich testbar integriert, getrennt von realer Hostabnahme.
- **Entscheidung:** Optionaler Magnitude-Adapter und `compose.magnitude.yaml` ausschließlich über `LLMGateway` (`INFERENCE_MODE=local_pilot`, `LOCAL_INFERENCE_PROVIDER=magnitude`), strikt `PUBLIC`, eine geprüfte einzelne GGUF-Datei, drei begrenzte lokale Pfade, ein residentes Modell, Architektur A, **maximal 1 gleichzeitiger Modellaufruf**, **CPU-only (keine GPU-Geräte)**, gepinnter offizieller Image-Digest, vorab erzeugte saubere Seed-Konfiguration, schreibgeschützte Mounts sowie flüchtiger State/Logs (`tmpfs`).
- **Folgen & Alternativen:** Lokale Artefaktintegrität ersetzt keine Fernattestierung geladener Gewichte; fehlende API-Werte werden nicht erfunden; Zielhost-Security-Abnahme bleibt zwingende Voraussetzung vor realem Einsatz.

#### ADR-011: Versionierte Evidenz und wissenschaftliche Verträge im bestehenden Workflow
- **Datum & Status:** 12.12.2026 · Akzeptiert ausschließlich für den synthetischen `DEVELOPMENT`-Umfang.
- **Kontext:** Der bestehende RAM-Workflow prüfte Beispielkriterien, während der 126-Fragen-Katalog ein nicht freigegebener Entwurf war. Ein paralleler Workflow oder eine stille Abbildung grober Urteile auf 126 Fragen hätte Autorität und Evidenz erfunden.
- **Entscheidung:** Einsatz der Python-Standardbibliothek SQLite (im Live-Workflow flüchtig `:memory:`, dateibasiert nur in Migrations-/Lease-Tests) mit additiver, transaktionaler Migration `001_evidence.sql`, zusammengesetzten Fall-/Graph-Fremdschlüsseln, typisierten Graphversionen, exakten Spannen, atomaren Leases/idempotenten Jobs und gespiegeltem Ledger. Keine Graphdatenbank und kein Broker. Bestehende Claim-Ausgaben reichern eine neue Graphversion ohne erneute Extraktion oder Mutation von v1 an; semantische Kanten bleiben `INFERRED`. Konservative V1–V5-Verifikation (0 zusätzliche LLM-Aufrufe für Graph/Synthese; kein Panel). Sieben Antwortzustände strikt getrennt von Legacy-Ja/Nein. Alle 126 Entwurfsfragen explizit als `HUMAN_REQUIRED` (13) oder `BLOCKED_APPROVAL` (113) dispositioniert; 11 Methodenprofile bleiben inaktiv `DRAFT`. Keine Noten, normativen Quoten oder automatischen K.o.-Urteile. Wissenschaftliche Projektion unter demselben `released()`-Gate; Evidenz vor opt-in Delta.
- **Folgen & Alternativen:** Produktive Persistenz erfordert verschlüsselte Ablage, Schlüsselverwaltung, authentifizierte Eigentümer, Aufbewahrungs-/Backup-Freigaben und vollständige Fall-Recovery.

#### ADR-012: Entfernung des ungenutzten Graph-Frameworks (`langgraph` / `orjson`)
- **Datum & Status:** 12.12.2026 · **AKTIV; ersetzt das LangGraph-Implementierungsdetail aus ADR-001**.
- **Kontext:** Das Dependency-Audit meldete vier unbehobene Schwachstellen in `orjson 3.13.0` (`PYSEC-2026-4403`, `4404`, `4405`, `4406`; [Trail-of-Bits-Veröffentlichung vom 10.12.2026](https://blog.trailofbits.com/2026/12/10/unpatched-critical-vulnerabilities-in-orjson/)). `orjson` kam ausschließlich transitiv über `langgraph-sdk`/`langsmith` ins Projekt; einziger Anwendungsimport war `core/orchestrator.py` für eine feste, unbedingte 7-Stufen-Sequenz ohne Persistenz, bedingte Kanten oder Callbacks (`AssessmentWorkflow` nutzte LangGraph nie).
- **Entscheidung:** Ausführung derselben sieben asynchronen Operationen direkt in Python in Einfügereihenfolge mit identischem Zustands-Dict. Entfernung von `langgraph`, `langgraph-sdk`, `langsmith` und `orjson` aus allen Hash-Locks bei unveränderten Versionen und Wheel-Hashes der übrigen Pakete. Absicherung durch einen Frischprozess-Negativimporttest (`test_json_dependency_boundary.py`) und striktes `pip-audit`.
- **Folgen & Alternativen:** Verworfen wurden ein eigener JSON-Shim/Fork (unnötige Wartungsgrenze), das Unterdrücken der Advisories (lässt Schwachstelle aktiv) und reines Deaktivieren von Tracing (entfernt Paket nicht). Alte virtuelle Umgebungen sauber aus den aktuellen Hash-Locks neu aufbauen.

---

## 2. Offene fachliche, rechtliche und technische Entscheidungen

> **Grundsatz:** **Keine der nachfolgenden Freigaben wurde erteilt.** Genannte Rollen sind vorgeschlagene Zuständigkeiten; eine UI-Bestätigung ersetzt weder einen institutionellen Beschluss noch eine Rechtsprüfung.

### 2.1 Teil A — Master-Entscheidungsregister Stakeholder, Governance & IT (18 Entscheidungen)

| # | Entscheidung / benötigter Nachweis | Vorgeschlagene Zuständigkeit | Sicheres Standardverhalten / Blocker bis zur Klärung |
|---:|---|---|---|
| **1** | Autoritativer DHBW-Gutachtenbogen (2020 vs. 2023), `PA1`/`PA2`/`BA`-Niveaus und Kriterienfassung | Prüfungsamt, Studiengang, Fachgutachter | 126-Fragen-Katalog (`113 BLOCKED_APPROVAL`) und institutionelle Profile bleiben Entwürfe. |
| **2** | Gewichte, Quellen-/Umfangsregeln, Schwellen, K.o.-Definitionen und `MENSCH`-Scope (insb. 2.5 Eigenständigkeit) | Fach-/Regelverantwortliche | Keine automatische Aggregation, KI-Note oder Eigenständigkeitsfeststellung. |
| **3** | Geltende StuPrO-/Übergangsregel für DS23/24/25 sowie WI-/Palleduhn-Original | Prüfungsamt, Studiengang, Dokumentinhaber | Keine Gleichsetzung mit anderen Standorten oder öffentlich ähnlich benannten Formularen. |
| **4** | Jahrgangsgebundene Format-, Seitenzählungs-, Abstract- und Zitiervorgaben bei widersprüchlichen Quellen | Studiengang, Fakultät, Fachgutachter | Quellenkonflikte bleiben sichtbar; keine normative automatische Auswahl. |
| **5** | Freigabe der ML-/Interviewprofile und der 9 weiteren Methodenentwürfe (11 im Repo; 13 im v1.3-Zielbild) | Benannte Methodikexperten | Alle Methodenprofile bleiben `DRAFT`; keine universellen Mindeststichproben. |
| **6** | Umgang mit Teilresultaten, Freeze-Korrekturen, Gutachtenformat und Widersprüchen | Prüfungsverantwortliche | Teilfreigabe deaktiviert; ursprüngliche Snapshots bleiben unveränderlich. |
| **7** | Verantwortlicher, Verarbeitungszweck, Rechtsgrundlage, Informations-/Betroffenenrechte und Prüfungsprozess | Hochschule, Datenschutz, Rechtsstelle | Private Verarbeitung und Produktion bleiben **gesperrt**. |
| **8** | KI-rechtliche Einordnung (EU AI Act) und Erforderlichkeit einer DSFA | Verantwortlicher, Rechtsstelle, Datenschutz | Software trifft keine rechtliche Einstufung und beansprucht keine Ausnahme. |
| **9** | Unternehmensautorisierung, NDA/Sperrvermerk, Personenkreis und Zugriffs-/Prüfrechte | Hochschule, Partnerunternehmen, Datenschutz | Fehlender Sperrvermerk oder Pseudonymisierung gilt nicht als Erlaubnis. |
| **10** | SSO, Gutachterzuweisung, Mandanten, Ausnahmezugriff und Administratorrollen | Hochschul-IT, Identitätsbetrieb, Prüfungsamt | Gemeinsame Demo-Identität ist keine produktive Authentifizierung. |
| **11** | Inferenz-/Parserhost, DNS/TLS/Netze, GPU/RAM/Quoten, Kontext-/Cache-Isolation | Hochschul-IT, Informationssicherheit | Keine Freigabe aus Mock-, Schema- oder Compose-Prüfungen ableiten. |
| **12** | Verschlüsselung, Schlüsselverwaltung, vollständige Fall-/ACL-/Release-Recovery | Hochschul-IT, Informationssicherheit | Runtime bleibt flüchtig (`:memory:`); SQLite-Dateitests sind keine Gutachtenakte. |
| **13** | Archiv-/Löschfristen, Logs, Backups, Restore und Vorfallkontakte | Prüfungsamt, Archiv, Datenschutz, IT | Technische TTL ist keine institutionelle Aufbewahrungsregel. |
| **14** | Modelllizenzen, Herausgeber/Revision, Artefakthashes und reale Sicherheits-/Qualitätsmessungen | Modellverantwortliche, IT, Fachgutachter | Lokale Piloten nur mit vollständigen fallbezogenen Einzelbelegen zulässig. |
| **15** | Referenzkurator, Metadaten-/Abstract-/Volltextrechte, Gültigkeit und Prüftermine | Bibliothek/Kurator, Fachgutachter, Datenschutz | Keine erfundenen Quellen und keine externe Recherche aus privaten Arbeiten. |
| **16** | Zulässige externe Metadatenabfragen und getrennte interne Wissensbestände | Dateninhaber, Datenschutz, IT | Egress default-deny; höchste Schutzklasse propagiert immer. |
| **17** | Referenzarbeiten, unabhängige Expertenlabels, Studiendesign/Power, Bias und Akzeptanzgrenzen | Evaluation, Fachgutachter, Ethik/Datenschutz | Keine wissenschaftliche Freigabe und keine bestätigte Zeitersparnis. |
| **18** | Optionaler Panel-, Multimodal- oder Cloud-Bedarf | Fachverantwortliche, IT, Datenschutz | Deaktiviert; Nutzen und zusätzliche Schutzgrenzen zuerst belegen. |

### 2.2 Teil B — Katalog-Entscheidungen (`OF-01` bis `OF-14`)

Direkte Übernahme aus [`Prüffragen/thesishounds_kriterienkatalog.yaml`](../Prüffragen/thesishounds_kriterienkatalog.yaml) (sämtlich **OFFEN**; zuständig: Stakeholder Herr Sturm / Herr Berner / Studiengang):

| ID | Offene Fragestellung | Aktuelles Standardverhalten / Team-Vorschlag |
|---|---|---|
| **OF-01** | Sollen Tendenzen überhaupt in Punkte umgerechnet werden? Falls ja: linearer Faktor (`++` 100 %, `+` 75 %, `o` 50 %, `-` 25 %, `--` 0 %) oder höheres `o` über PA1-Bestehensgrenze? | Punkteumrechnung standardmäßig **AUS** (`punkte.aktiv: false`, Regel G12). |
| **OF-02** | Sind Kriterien innerhalb eines Blocks gleich gewichtet oder fest gewichtet? Dürfen Gutachter:innen Gewichte begründet ändern? | Vorschlag: Gleichverteilung je Block auf relevante Kriterien; Gewichte im Code bleiben unbestätigt (`null`). |
| **OF-03** | Ist die Note eine rechnerische Summe aus den Blöcken oder ein begründetes Gesamturteil, bei dem Punkte nur ein Vorschlag sind? | Keine automatische Note; Punkte (wenn je aktiviert) immer nur neben menschlichem Urteil. |
| **OF-04** | Was gilt je Block als „extremer Mangel“ (K.o.)? Reichen vorgeschlagene K.o.-Auslöser und Halb-Regel (G8 b)? Führt ein einzelnes `--` stets oder nur „in der Regel“ zur Ablehnung? | Nur Hinweis „Kandidat extremer Mangel“ mit menschlicher Prüfpflicht; niemals automatische Ablehnung. |
| **OF-05** | Stimmen die Niveau-Unterschiede zwischen `PA1`, `PA2` und `BA` (welche `V`-Fragen je Arbeitstyp Kern- oder Exzellenzfragen sind)? | Vorschlag im YAML; keine aktive Ausführung vor Bestätigung. |
| **OF-06** | Wie viele wissenschaftliche Quellen sind je Arbeitstyp mindestens zu erwarten (`min_anzahl_wiss_quellen`)? | Wert `{PA1: null, PA2: null, BA: null}`; Prüffrage `3.1-K1` liefert bis dahin `NOT_VERIFIABLE` (`OPEN_PARAMETER`). |
| **OF-07** | Was zählt zum Seitenumfang in Kriterium 4.4 (`textteil_definition` — mit/ohne Abbildungen, Verzeichnisse, Anhang)? | Wert `null`; Palleduhn-Vorschlag im Gesamtkonzept v1.3 (reiner Text ohne Abbildungen) unbestätigt (`E2`). |
| **OF-08** | Welche Deckblatt-Pflichtangaben und Formatvorgaben (Ränder, Schriftgröße, Zeilenabstand) gelten je Studiengangsrichtlinie? | Aus `SCRUM-20` als `vorschlag` eingetragen: 14 Deckblattfelder (+ optional Sperrvermerk, keine Matrikelnummer) und `formatvorgaben` (2,5 cm, Times New Roman, 11–12 Pt., 1,4–1,5); fachliche Bestätigung offen (`E2`). Bei lokal extrahierten PDFs liefert `pypdf` (`pypdf-layout.v1`) Schrift-, Rand-, Zeilenabstands- und Seitenzahl-Indikatoren für `4.1-K3`/`E1`/`E2` und `4.2-K2`; ohne PDF-Layoutdaten (Text-Fixtures/Scans) bleiben diese ehrlich `NOT_VERIFIABLE` (`LAYOUT_DATA_UNAVAILABLE`). |
| **OF-09** | Bleibt Kriterium 2.5 (Eigenständigkeit) vollständig beim Menschen (`nur_befunde`) — ebenso wie die übrigen `MENSCH`-Fragen? | Alle 13 `MENSCH`-Fragen und Kriterium 2.5 bleiben strikt menschlich. |
| **OF-10** | Zeigt die KI nach Freigabe nur Befunde, Belege und Formulierungshilfen oder zusätzlich einen Tendenzvorschlag je Kriterium? | `tendenzvorschlag_anzeigen: null` (Empfehlung: Standard AUS; Evidenz & Gegenbelege stets zuerst). |
| **OF-11** | Dürfen bereits bewertete Arbeiten (anonymisiert, mit Einwilligung) als Ankersatz für Kalibrierung und Mensch-Mensch-Reliabilität dienen? Wer bewertet ein zweites Mal? | Keine echten Arbeiten im Repo; Kalibrierung bleibt bis Freigabe und Rechtsklärung blockiert. |
| **OF-12** | Welche Fassung des DHBW-Gutachtenbogens ist maßgeblich: **18.11.2020** oder **09.01.2023** (mit halben Punkten)? | Katalogentwurf basiert auf 18.11.2020; öffentliches 2023-Formular bleibt unbestätigter Kandidat ([DHBW & Katalog](dhbw_und_katalog.md)). |
| **OF-13** | Bestätigt, dass die Plagiatsprüfung extern über das Hochschulwerkzeug erfolgt (`4.5-M1`)? | ThesisHounds leistet lokal keine Plagiatsprüfung. |
| **OF-14** | Werden vorgeschlagene numerische Schwellenwerte (`status: vorschlag`, z. B. `aktualitaet_jahre=5`, `max_anteil_hauptkapitel=0.5`, `fehler_je_seite_grenze=1.0`) vorab bestätigt oder erst im Pilot kalibriert? | Parameter bleiben `vorschlag` ohne normative Aktivierung. |

### 2.3 Teil C — Konzept-, Claim-Tracing- und Palleduhn-Offene Punkte (Gesamtkonzept v1.3)

#### Claim-Tracing-Entscheidungen (`CT-01` bis `CT-06`)

| ID | Fragestellung | Status & Einordnung (Gesamtkonzept v1.3) |
|---|---|---|
| **CT-01** | Höchstzahl atomarer Claims je Arbeitstyp? | **OFFEN** — Vorschlag: `PA1`/`PA2` max. 10, `BA` max. 15. |
| **CT-02** | Nur Fazit & Handlungsempfehlungen als Startpunkt oder auch Ergebniskapitel? | **OFFEN** — Vorschlag: zunächst Fazit und Handlungsempfehlungen. |
| **CT-03** | Soll Claim-Tracing die Schicht-1-Prüffragen `2.3-K1`, `2.3-K4` und `2.3-E3` vorbefüllen? | **KONZEPTIONELL GELÖST IN v1.3** — **keine** Vorbefüllung von Schicht 1; stattdessen Verknüpfung der Belegkarte mit 2.3 erst in **Gate 3**, damit Schicht 1 und Schicht 2 echt parallel und unabhängig laufen. |
| **CT-04** | Wie viele Prüf-/Stabilitätsläufe sind bei realer Laufzeit tragfähig? | **OFFEN** — Zielkonzept ersetzt starre 3×-Schleifen durch Gate 1 + Gate 2 (Skeptiker); reale Laufzeitmessung auf Uni-Ollama steht aus. |
| **CT-05** | Modellaufteilung (kleineres Extraktions- vs. größeres Tiefenmodell)? | **OFFEN** — gekoppelt an Zielhost-Modellmessung (`SCRUM-21`). |
| **CT-06** | Anzeige unsicherer / `CHALLENGED`-Befunde im Cockpit? | **OFFEN (Team-Vorschlag in v1.3)** — eingeklappt und klar als unsicher markiert anzeigen. |

#### Palleduhn-, Preset- und Zielkonzept-Punkte (`E1`–`E6`, `SCRUM-20/21/32` & weitere v1.3-Offenpunkte)

| ID / Bereich | Thema | Status & Blocker |
|---|---|---|
| **E1–E6 (Palleduhn-Paket)** | Entscheidungspaket zur Palleduhn-Integration in Katalog `v0.2.0`: u. a. **`E2`** (Bestätigung der Palleduhn-Vorschläge zu `OF-07`/`OF-08`), **`E3`** (wer wählt das `supervisor_preset`, wenn Gutachter:in ≠ Betreuer:in?), **`E4`** (Palleduhn-Deltas für Schicht-1-KI-Fragen) sowie allgemeine Palleduhn-Regelabgrenzung (`!` Pflicht, Stil = `LOW`-Formhinweis, `?` nur per Preset). | **OFFEN (fachliche Freigabe)** — Technik vorhanden, Werte nicht freigegeben: `supervisor_preset` wird bei Fallanlage gewählt, im Snapshot gebunden und von Schicht 1 ausgewertet (Deltas `D01`–`D15`, `preset_only`/Stil = `LOW`, nie Regeleingang; siehe `SCRUM-20`). Default bleibt `Neutral`; `E3` (Wer wählt das Preset?) ist unentschieden. |
| **SCRUM-20** | Kuratiertes Palleduhn-Overlay (Option B ohne Volltext-RAG) + `supervisor_preset` im Fall. | **TEILWEISE EINGEPFLEGT, FREIGABE OFFEN** — Katalog `0.3.1-entwurf`: Deckblattfelder, Negativliste, alle 9 „?“-Optionen und Kapitelverweise `D01`–`D10` als `vorschlag` (eigene Formulierung); `supervisor_preset` wird bei Fallanlage gewählt und im Snapshot gebunden. Preset-Auswahl im Wizard (Schritt 5) umgesetzt; Trivialliteratur: das Modell darf Monographien nur zusätzlich als `NEGATIVLISTE` markieren. Offen: fachliche Freigabe der Werte. |
| **SCRUM-21** | Parallele Messung und Abnahme von zwei Modellen auf Uni-Ollama; unbestätigte Zielkandidaten: `qwen3:14b`/`gemma4:26b` (Schicht 1), `qwen3:32b (Thinking)` (Schicht 2), `mistral-small3.2:24b` (Gate 2 & Texter). | **OFFEN** — keine realen Messwerte, Lizenzen oder Artefaktdigests freigegeben; Routing bleibt `MANUAL_DEFAULT`. Schicht 1 hat ein eigenes Arbeitsmodell-Feld `agents.s1_model` (Fallback `synthesis_model`), ein Gate-2-Modell `agents.s1_gate_model` und vorläufige eigene Budgets (`s1_max_model_calls: 24`, `s1_max_tokens: 350000`, Gate 2: `12` / `200000`; Schätzung 1 Token je UTF-8-Byte). `/s1-results` meldet den gemessenen Verbrauch (`used_model_calls`, `reserved_tokens`) als Datengrundlage; Modelle und Budgets sind nach der Messung festzulegen. |
| **SCRUM-32** | Verbindliche Urheberrechts-/Ablagegrenze: Das Palleduhn-Original-PDF darf **niemals** ins Repository committet werden (`MANUAL_IMPORT_REQUIRED`). | **VERBINDLICHE SPERRE** — dauerhaft einzuhalten. |
| **Externe Literatur-DB (`OpenAlex`/`Crossref`)** | Optionaler Feature-Flag-Pfad hinter `egress_policy.py` für Spur 4 (nur öffentliche Titel/DOIs/Suchbegriffe, nie Arbeitstext; bei Strict-Offline sauber deaktiviert). | **GESPERRT** — erfordert ausdrückliche Freigabe durch **Herrn Sturm / Herrn Berner** sowie Datenschutzprüfung (Risiko abgeleiteter vertraulicher Queries aus Firmenarbeiten, vgl. ADR-002/007). |
| **4 neue WI-Methodenprofile** | Fachliche Abstimmung von `Design Science`, `Fallstudie`, `Quantitative Umfrage` und `Nutzwertanalyse` (sowie Abgleich 11 IST- vs. 13 SOLL-Profile) mit WI-Dozenten. | **OFFEN** — alle Methodenprofile im Repo sind `DRAFT`. |
| **Gate 2a/2b für Schicht 1** | Gate 2 ist in Schicht 1 eingebaut (`assessments/s1_gate.py`, `s1-gate2.v3`): 2a prüft blind, ob das Zitat einer erfüllten Exzellenzfrage die Aussage trägt (flankiert von bereinigten NLI-Flags aus `validation/nli.py`); 2b gruppiert nach Suchbereich, rankt tiefere Kapitelabschnitte per Schlüsselwort-Abgleich gegen `model.context_length` und sucht Gegenbelege im Rest der Arbeit. Nur Modellantworten werden geroutet, Regelmessungen nicht. Prüfmodell `agents.s1_gate_model` (Default `mistral`, anderer Hersteller als `qwen`, sonst bleibt Gate 2 `PENDING`). | **OFFEN** — Abnahme mit echten Modellen (`SCRUM-21`, Zielkandidat `mistral-small3.2:24b`); Abstimmung mit dem Gate-Paket der Phase 4, damit keine zweite Gate-Implementierung entsteht. |
| **`relevance_rules` & Fließtext-Stil** | Abstimmung der deterministischen Relevanz-Regeltabelle (`relevance-rules.v2`: Exzellenz-Befunde `MEDIUM`, erfüllte Kernfragen keine Stärke) im Team sowie Abstimmung des Formulierungsstils für den geplanten nachgelagerten KI-Fließtext-Entwurf (Palleduhn Kap. 3.5). | **OFFEN** — Laufzeit-Export bleibt bis dahin 100 % deterministisch. |

#### Schicht-1- / M0-Workstream-Entscheidungen (`W1`, `W2`, `W3`, `W6`, `W8`, `W15`, `SCRUM-66`)

Diese sechs Schnittstellen- und Katalogentscheidungen aus dem Schicht-1-Briefing (`SCRUM-66`, Meilenstein M0) sind im Code als Team-Vorschlag auf `schicht-1` (PR #15) abgebildet und warten auf formale Abnahme durch P1/P4/P5 bzw. das Gesamtteam:

| ID | Fragestellung (Briefing Abschn. 6 & 9) | Umgesetzter Vorschlag (`schicht-1`) & Status |
|---|---|---|
| **W1** | 7 Antwortzustände im Code (`Answer`) vs. 5 Werte für Standardregel/Cockpit? | **UMGESETZT ALS VORSCHLAG (PR-Abnahme offen):** Code behält alle 7 Zustände (`FULFILLED`, `PARTIAL`, `NOT_FULFILLED`, `CONTRADICTORY`, `UNCLEAR`, `NOT_APPLICABLE`, `NOT_VERIFIABLE`); deterministische Projektion `SEVEN_TO_FIVE` (`s1_inputs.py`) bildet `PARTIAL`/`CONTRADICTORY` konservativ auf `unklar` ab, `NOT_VERIFIABLE` bleibt strikt `nicht_pruefbar ≠ nein`. |
| **W2** | Palleduhn-„!“-Prüfungen als Unterprüfungen (`SubCheck` / `pruefaspekt`) oder als neue Katalogfragen? | **UMGESETZT ALS VORSCHLAG (PR-Abnahme offen):** Als hinweisende Unterprüfungen (`s1_subchecks.py`) an bestehenden Frage-IDs verankert und über `palleduhn_deltas` (`D01`–`D15`) dokumentiert; die 4/18/126-Katalogidentität bleibt unverändert stabil. |
| **W3** | Prüffrage `4.3-E2` (Ich-/Wir-Verbot) von `KI` auf `KI+REGEL` umstellen? | **UMGESETZT ALS VORSCHLAG (PR-Abnahme offen):** `4.3-E2` im Katalog (`0.3.1-entwurf`) und `catalog.py` auf `KI+REGEL` umgestellt (Methodenverteilung `20 / 19 / 74 / 13`, gesamt 126; Zitat-, Erklärungs- und Vorwort-Ausschluss deterministisch in `s1_text_handlers.py`). |
| **W6** | Umgang mit fehlenden Layoutdaten (Schrift, Ränder, gedruckte Seitenzahl, Bildrahmen)? | **UMGESETZT ALS VORSCHLAG (PR-Abnahme offen):** Additive `pypdf`-Layoutmetriken (`pypdf-layout.v1` in `pdf_security.py`) für lokal extrahierte PDFs; ohne Layoutdaten (Text-Fixtures/Scans) liefern `4.1-K3`, `4.1-E1`, `4.1-E2`, `4.2-K2` und `bildrahmen` ehrlich `NOT_VERIFIABLE` (`LAYOUT_DATA_UNAVAILABLE`). |
| **W8** | Additive Feldnamen am `UnifiedFinding` für Schicht 1 (`question_id`, `is_core_question`, `preset_only`)? | **UMGESETZT ALS VORSCHLAG (PR-Abnahme offen):** Rückwärtskompatibel mit Defaults in `contracts.py` ergänzt (`preset_only=True` erzwingt `relevance == "LOW"` per Validator); P4 ergänzt `quote_supports_claim` im Gate-Bericht (`s1_inputs.py`). |
| **W15** | Wer hebt das 6-Kriterien-Limit der Beispielprofile / Orchestrierung auf (18 DHBW-Kriterien)? | **TEILWEISE UMGESETZT, ZUSTÄNDIGKEIT OFFEN:** Das 6-Kriterien-Limit der Profil-/Orchestrierungsgrenze (`HumanReviewSubmission.criteria`, Beispielprofile, KI-Zweitbewertung) bleibt unverändert. Zusätzlich erfasst die Erstbewertung optional die 13 `MENSCH`-Antworten (`question_answers`) und je DHBW-Kriterium Tendenz bzw. „nicht relevant“ (`catalog_criteria`, 18 Kriterien, G5 nur bei `2.4`/`3.2`), katalogvalidiert und im unveränderlichen Snapshot. Schicht 1 verarbeitet alle 18 Kriterien / 113 Fragen ohne Deckel. Offen: wer das Profil-Limit selbst aufhebt. |
| **OF-10-Technik** | Schalter für den Tendenzvorschlag nach Freigabe. | **TECHNIK VORHANDEN, STANDARD AUS:** `S1_SHOW_TENDENCY` (Default `false`) wird beim Start außerhalb von `deployment_mode=local` abgelehnt (`S1_TENDENCY_NOT_APPROVED_OF_10`). Die Freigabe von `OF-10` selbst bleibt offen. |
| **Hilfen zu `MENSCH`-Fragen (Aufgabe 2)** | Deterministische Hinweise für `1.2-M1` (Begriffsabdeckung Aufgabenstellung), `4.1-M1` (Bildfläche auf der Erklärungsseite), `4.4-M1` (Zustimmungstext) und `4.5-M1` (Fundorte aus Plagiatsbericht). | **TECHNIK VORHANDEN, FACHLICHE ABNAHME OFFEN:** Nur nach Freigabe, 0 Modellaufrufe, nie Antwort oder Regeleingang. Nicht gebaut, weil freigabepflichtig: externe Literatur-DB für `3.1-M1`, Volltext-Quellenabgleich für `3.3-M1`, Vision-Modell für Unterschriften. |

*Historischer Hinweis:* Eine lokale Bestandsaufnahme älterer Einzelkennungen lag im Git-ignorierten Bericht `reports/open-identifiers-2.0.json`; maßgeblich ist ab sofort ausschließlich diese Datei.

#### M0 – Was soll Schicht 1 für Gutachter:innen leisten?

**Arbeitsauftrag vom 20.12.2026** · Quelle sind die Antworten der auftraggebenden Person auf die drei Rückfragen zum Review von PR #15 (`a16b777`). Die Vorgaben gelten für die Demo und die nächste Arbeitsphase. Die fachlichen und institutionellen Freigaben nach Abschnitt 2.4 bleiben offen.

- **Demo am 25.01. – umfassende unabhängige Zweitprüfung ohne KI-Note.** Am synthetischen Beispiel zuerst die unabhängige menschliche Erstbewertung und die verdeckte Prüfung zeigen. Nach dem Einfrieren und der ausdrücklichen Freigabe einen messbaren S1-Befund und eine inhaltliche S2-Prüfung mit Fundstelle, Gegenbeleg und Unsicherheit vergleichen. Sichtbar machen, welche Fragen offen oder ausschließlich menschlich sind. Die Gutachterin oder der Gutachter entscheidet über Übernahme und abschließendes Urteil. Die Anzeige von Tendenzen und Punkten bleibt gesperrt.
- **Lange Kapitel und positive Kernfragen – bestehende Gate-Regeln beibehalten.** Vor einer Änderung im freigegebenen Pilot die Suchabdeckung und Fehler untersuchen. Anschließend mit P4 über mögliche Änderungen entscheiden. Bis dahin keine zusätzliche Prüfung positiver Kernfragen und keine neue Zusammenführung von Teilantworten.
- **Pilot nicht freigegeben.** Keine Pilotarbeiten anlegen und keinen Pilot- oder HPC-Messlauf starten. Der [Versuchsplan](evaluation_und_forschung.md#24-pilot-für-schicht-1) bleibt Entwurf. Die technischen Regressionstests mit bestehenden synthetischen Daten ersetzen die unabhängige fachliche Prüfung nicht.

**Weiter offen.** Die Empfehlungen in der letzten Spalte sind Diskussionsbeiträge. Für jede unbeantwortete Frage bleibt die davon abhängige Änderung blockiert.

| Frage an das Team | Optionen und Folgen für die Prüfung | Empfehlung und Grund |
|---|---|---|
| Welche S1-Fragen ergänzen S2 bei Methodik, Argumentation und Literatur (2.2, 2.3, 3.1, CT-03, E4)? | Beide Prüfwege erhalten und Doppelungen sichten oder S1 auf Messbares begrenzen und inhaltliche Prüfungen S2 zuordnen. Dabei könnten eigenständige Treffer verloren gehen. | Mit P3 zuerst die unabhängig gefundenen Mängel vergleichen. Erst danach über einzelne Fragen entscheiden. Gemäß CT-03 keine Vorbefüllung aus S2. |
| Welcher Maßstab gilt für PA1, PA2 und BA (OF-12, OF-04 bis OF-08, OF-14)? | Ein einheitlicher Maßstab vereinfacht den Vergleich. Differenzierte Anforderungen können den Arbeitstyp besser abbilden, brauchen aber eine belegte Grundlage. | Zuerst die Bogenfassung bestätigen. Danach je Regel Quelle, Arbeitstyp und Geltung festhalten. Unbestätigte Schwellen getrennt untersuchen, damit sie kein menschliches Urteil vorwegnehmen. |
| Welche Palleduhn-Regeln zählen, wer wählt das Preset (SCRUM-20, E2–E4, W2, W3)? | Eine verbindliche Pflichtprüfung kann das Ergebnis ändern. Ein Unterhinweis lenkt nur die Aufmerksamkeit. Bei abweichender Betreuung und Begutachtung kann die Preset-Wahl zu unterschiedlichen Anforderungen führen. | Für jede „!“-Regel die Wirkung klären, insbesondere für 4.3-E2. Stil als Hinweis behandeln und „?“ nur bei dokumentierter Auswahl berücksichtigen. Ohne geklärte Zuständigkeit Neutral beibehalten. |
| Wer verantwortet W15 und welche Eingabe entfällt (OF-09, OF-13)? | Profil mit bis zu sechs Kriterien plus optionaler DHBW-Bogen kann doppelte Eingaben erzeugen. Ein gemeinsamer Bogen mit 18 Kriterien erfordert Anpassungen an Profilen und Zweitprüfung. | Eine verantwortliche Person benennen. Einen Durchgang mit integriertem MENSCH-Teil und optionalen Zusatzunterlagen besprechen. Die Eingabezeit entscheidet mit über den Nutzen. |
| Was muss in 30 Sekunden nachvollziehbar sein (P5, W1, W8, OF-01 bis OF-03, OF-10)? | Eine vollständige Liste zeigt alle Details, eine priorisierte Übersicht erleichtert die Orientierung. Tendenzen können den Blick auf Belege beeinflussen. | Überblick und Nachprüfung eines Einzelbefunds getrennt testen. Mit Beleg, Gegenbeleg und Unsicherheit beginnen. Tendenzen und Punkte bis zur jeweiligen Entscheidung ausgeschaltet lassen. |

**Offene Fragen zur Vorbereitung und Auswertung eines späteren Piloten**

| Frage | Optionen und Folgen | Empfehlung und Grund |
|---|---|---|
| Wann ist ein Suchbereich vollständig geprüft (SCRUM-21)? | Ein begrenzter Ausschnitt spart Laufzeit, lässt aber mehr Fragen offen. Vollständige abschnittsweise Prüfung kostet zusätzliche Aufrufe. Gezielte Suche kann Fundstellen liefern, aber keine Vollständigkeit belegen. | Den heutigen Anteil offener Ergebnisse nach Kapitellänge messen. Mit der Fachseite klären, wann eine begründete Nichterfüllung vorliegt. Erfolglose Suche bleibt `UNCLEAR`, Extraktionsverlust `NOT_VERIFIABLE`. |
| Welche positiven Kernantworten soll Gate 2a prüfen (P4, W8)? | Nur Exzellenzfragen zu prüfen spart Aufrufe. Alle Kernantworten zusätzlich zu prüfen erhöht die Laufzeit. Eine Stichprobe kann zeigen, wie häufig Zitate die Aussage tatsächlich tragen. | Zunächst eine vorab bestimmte Stichprobe von Menschen prüfen lassen. So wird sichtbar, ob die zusätzliche Modellprüfung einen relevanten Fehler adressiert. |
| Wer übernimmt die bestehenden Bausteine (SCRUM-66, W6, W8)? | Übernahme, Zusammenführung oder Ersatz betreffen Research Core und Layout (P1), inhaltliche Überschneidungen (mit P3 klären), Gate 2 (P4) und Cockpit (P5). Doppelte Wege können widersprüchliche Befunde erzeugen. | Je Baustein Zuständigkeit und gemeinsame Schnittstelle bestätigen lassen. Bis dahin für isolierte Tests Mocks verwenden und keine zweite Umsetzung ergänzen. |
| Wie viel Wartezeit ist akzeptabel (SCRUM-21, CT-05)? | Gleichzeitige Modellaufrufe können auf einer GPU zusätzliche Modellwechsel verursachen. Gestaffelte Aufrufe können Wartezeiten verlagern. | Vorab mit Gutachter:innen ein Zeitbudget vereinbaren. Beide Varianten auf demselben Zielhost vergleichen, sofern für den Versuch freigegeben. Die Schichten bleiben fachlich unabhängig. |
| Wer bewertet welche Fälle und klärt Dissens (OF-11, OF-14)? | Alle 126 Fragen erhöhen den Aufwand. Eine vorab festgelegte Auswahl erlaubt einen kleineren Versuch mit begrenzter Aussagekraft. | Zwei unabhängig Prüfende und eine Zuständigkeit für strittige Fälle benennen. Den [Pilotentwurf](evaluation_und_forschung.md#24-pilot-für-schicht-1) einschließlich Erfolgskriterien vor dem Lauf bestätigen. |

**Noch fehlender Wortlaut:** Für W4, W5, W7, W9–W14 sowie E1, E5 und E6 die jeweilige Originalfrage und Quelle aus dem Briefing nachtragen lassen. Die Sammelbezeichnungen reichen für eine Einzelabnahme nicht aus.

**Beschluss je Frage dokumentieren:** Kennung oder Frage · Antwort und Begründung · Datum · verantwortliche Person · Fundstelle und Version · Geltungsbereich und Auflagen gemäß Abschnitt 2.4. Bei Vertagung festhalten, wer die offene Frage erneut vorlegt. Je bestätigter Entscheidung oder Arbeitspaket einen eigenen kleinen PR mit Beschlussverweis und menschlicher Prüfung vorsehen. Mehrdeutige Review-Hinweise vor einer Umsetzung fachlich klären.

### 2.4 Teil D — Verbindliche Nachweisregeln für Freigaben

1. **Zuständigkeit statt Klick:** Vorgeschlagene Rollen sind keine erteilte Freigabe. Eine Checkbox oder Bestätigung in der UI ersetzt niemals einen institutionellen Beschluss, eine Prüfungsamtsentscheidung oder eine Rechtsprüfung.
2. **Pflichtinhalte jedes Beschlussnachweises:** Jede fachliche, rechtliche oder betriebliche Freigabe benötigt schriftlich und nachvollziehbar:
   - **Datum**,
   - **benannte verantwortliche Autorität**,
   - **genaue Quelle und Version** (bzw. Artefakt-Hash),
   - **Geltungsbereich** (Standort, Studiengang, Jahrgang, Arbeitstyp, Datenklasse),
   - **dokumentierte Einwände oder Auflagen**.
3. **Trennung von Kandidat und Freigabe:** Importierte Regel-, Katalog-, Methoden- oder Quellenkandidaten bleiben technisch und organisatorisch getrennt von den zugehörigen hashgebundenen Freigabebelegen.
4. **Keine implizite Aktivierung:** Weder bestandene Softwaretests noch Änderungen an Dokumentation, YAML-Entwürfen oder Konfigurationsbeispielen aktivieren ein `DRAFT`-Profil, einen Katalog-Executor, eine externe Schnittstelle oder eine Produktionsfreigabe ([Entwicklung & CI](entwicklung_und_ci.md) · [Dokumentationskonzept](dokumentationskonzept.md)).
