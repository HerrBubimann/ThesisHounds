# Implementierungsstatus, Validierung und Traceability

> **Verbindlicher IST- und Nachweis-Slot** (Stand Codeabgleich: **17.12.2026**, Software-Version `0.2.0`, 2.0-Basiscommit `bfa9505c9e4024e336db65117742a72cf3a0bc9c`).
> Die Software ist eine **lokale Entwicklungsbasis**. **Implementiert bedeutet weder institutionell freigegeben noch wissenschaftlich validiert.**
> Zielbild (SOLL): [Gesamtkonzept](gesamtkonzept.md) · [Interaktiver Workflow](gesamtkonzept_workflow.html) · Technische Verträge: [Architektur & Verträge](architektur_und_vertraege.md) · Offene Freigaben: [Entscheidungen & Offene Fragen](entscheidungen_und_offene_fragen.md).

---

## 1. Aktueller Implementierungsstand (IST · Abgleich 17.12.2026)

### 1.1 Gelieferter Stand nach Fach- und Systembereich (15 Bereiche)

| Bereich | Gelieferter Stand (IST, 14.12.2026) | Harte Grenzen & ausstehende Voraussetzungen |
|---|---|---|
| **1. Human-First** | Unabhängige menschliche Erstbewertung, unveränderliche Snapshots (`HUMAN_INITIAL_REVIEW`), explizite serverseitige Freigabe (`AssessmentWorkflow.released()`), `MANUAL_ONLY`-Pfad (0 KI-Jobs/-Aufrufe), `PA1`/`PA2`/`BA`-Auswahl. | Gemeinsame Demo-Identität (`synthetic-demo`, `identity_verified: false`); keine Hochschul-SSO-/Mandantenabnahme. |
| **2. Evidenzgraph** | Versionierte exakte Textspannen, Struktur-/Claim-Kandidaten und gemeinsame Graphversion (`backend/app/assessments/evidence_graph.py:build_graph/enrich_graph`; Anreicherung erzeugt neue Graphversion ohne erneute Extraktion oder Mutation von v1; semantische Kanten bleiben `INFERRED`). | Kein vollständiges semantisches Dokumentverständnis; OCR und visuelle Objektgeometrie sind begrenzt bzw. nicht abgenommen. |
| **3. Befunde** | `UnifiedFinding`-Vertrag (`contracts.py`), erhaltene Gegenbelege, getrennte Relevanz und Evidenzsicherheit, 9-feldriges `VersionManifest`. | Legacy-Kandidaten bleiben als eigene Kompatibilitätsdaten erhalten; keine fachliche Wahrheitsgarantie (`scientific_truth_verified=False`). |
| **4. Katalog (DHBW)** | Unveränderte 4-Blöcke-/18-Kriterien-/126-Fragen-Identität ([Kriterienkatalog](../Prüffragen/thesishounds_kriterienkatalog.yaml)) und `PA1`/`PA2`/`BA`-Zuordnungen in `ScientificCatalog`: **13 `HUMAN_REQUIRED`**, **113 `BLOCKED_APPROVAL`**. | Kein freigegebener automatischer 126-Fragen-Executor, kein Punkte-, Gewichts- oder K.o.-Maßstab; ausführbare Demo nutzt Beispielprofile (`config/assessment_profiles/`). |
| **5. Adaptive Planung** | Bestehender semantischer Planner (`adaptive_assessment.py`), verbindliche Beispielkriterien, begrenzte Zusatzmandate (`max_planned_specialists: 2`) sowie harte Aufruf-, Token- und Zeitbudgets. | **Elf Methodenprofile** in `config/method_profiles/` sind sämtlich `DRAFT` und deaktiviert (`case_study`, `content_analysis`, `design_science`, `experiment`, `expert_interviews`, `machine_learning`, `mixed_methods`, `quantitative_survey`, `software_prototype`, `systematic_review`, `utility_analysis`); keine automatische normative Aktivierung. |
| **6. Verifikation (V1–V5)** | `verification.py:scientific_review`: V1 prüft exakte Anker; V2/V3 nutzen bestehende begrenzte semantische/adversariale Gegenprüfung (`adversarial_verification.py`); V4 gruppiert exakte Dubletten mit vollständiger Provenienz und Konfliktkandidaten; V5 erzeugt rein extraktive Synthese (0 zusätzliche LLM-Aufrufe für Graph/Synthese). | 3-Perspektiven-Panel und garantierte semantische Richtigkeit fehlen; ein Zitatmatch beweist nur die Fundstelle, nicht die Interpretation. |
| **7. Wissenschaftliche Spuren** | Argumentations-/Claim-, Methoden-, Offline-Quellen- und Zahlen-/Balanceprüfungen (`scientific_consistency.py`, `academic_review.py`, `routine_checks.py`). | Alignment, Validität, Beitrag und Reproduzierbarkeit bleiben beleggebundene Kandidaten ohne Expertenvalidierung; dedizierte SOLL-Agenten (Claim-Tracing, Roter Faden, Advocatus-Diaboli, 3 Literatur-Agenten) noch nicht gebaut. |
| **8. SQLite & Persistenz** | Transaktionale additive Migration `001_evidence.sql`, zusammengesetzte `(case_id, ...)`-Fremdschlüssel, unveränderliche Versionen, atomare Claims/Leases/idempotente Jobs und gespiegelter Ledger (`decision_event` weist `UPDATE` ab). | **Runtime läuft flüchtig in `:memory:`** — Backend-Neustart löscht laufende Fälle; Hashes sind kein revisionssicheres Archiv; keine verschlüsselte Gesamtfall-/ACL-/Release-Recovery und keine verteilten Modul-Checkpoints. Nur **ein** Backend-Worker zulässig. |
| **9. Referenzen** | Lokale Bibliotheksverträge (`backend/app/knowledge/reference_library.py`) mit Lizenz-, Freigabe-, Versions-, Scope- und Prüftermin-Metadaten; Offline-Metadatenadapter/SQLite-FTS5. | Kuratierte lizenzierte Originalquellen fehlen; DOI-Existenz beweist keine Citation Integrity; aus Dokumenten abgeleitete externe Recherchen bleiben fail-closed gesperrt. |
| **10. Cockpit & UI (inkl. 10.12 & 14.12)** | Überarbeitete Fallansicht (14.12): Fallkopf mit Fortschrittsleiste und nächstem Schritt, Dokument neben Erstbewertung, Pflichtangabenprüfung vor Freigabe, JSON-Sicherung des Sitzungsentwurfs, Registerkarten nach Freigabe, Originaltext/-PDF und Volltextsuche, Belege/Gegenbelege zuerst, Arbeitsliste mit Kontextverlustgründen und tatsächlicher Spezialistenausführung, Entscheidungsübersicht, Befundauswahl je Kriterium, opt-in Delta-Vergleich (Standard `False`). Härtungen (10.12): zuschaltbare freigegebene Rubrikansicht vor Erstbewertung ohne KI-/Ankerleak, explizite Beurteilbarkeit (`applicable` / `not_applicable` / `not_assessable` mit Begründungspflicht), wiederhergestellte Seiten-/Kapitelreferenzen, Speichergrößen- und Kontextbudget-Fail-Closed-Checks. | Synchronisierte PDF-Markierungsboxen, vollständige Barrierefreiheitsprüfung und visuelle Browserabnahme fehlen. |
| **11. Entscheidungen & Export** | Versionierter menschlicher Decision Ledger mit Optimistic Concurrency (`expected_revision`, HTTP 409), Hashkette, deterministischem TXT-/Markdown-Entwurf (`report.py`), eigenständiger **HTML-Druckansicht (über Browser als PDF druckbar)** und menschlicher Finalisierung. | Kein revisionssicheres Archiv; kein direkter DOCX- oder serverseitiger PDF-Export; **kein KI-Fließtext-Generator in der Laufzeit** (Entwurf 100 % deterministisch). |
| **12. Lokaler Start** | [`infrastructure/scripts/run_dev.py`](../infrastructure/scripts/run_dev.py) startet Backend und Frontend im Mock-Modus auf `127.0.0.1` und beendet beide sauber. | Reines Entwicklungswerkzeug; kein Server- oder Pilotbetrieb. |
| **13. Evaluation** | Getrenntes CLI-Lab (`backend/app/evaluation/lab.py`) für Architekturen A–E, mechanische Ausführungsmetriken, Adjudikationsschnittstellen, eingefrorene Testmanifest-Split-Grenzen sowie nominales/gewichtetes Kappa und nominales Krippendorff-Alpha (`academic_calibration.py`). | Keine repräsentativen deutschsprachigen Expertenlabels; keine gemessenen realen Qualitäts-, Bias- oder Zeitersparnisresultate. |
| **14. Inferenz** | Standard: In-Process-Mock; lokal Ollama; optionale PUBLIC-Piloten für vLLM (`compose.vllm.yaml`), Magnitude (`compose.magnitude.yaml`) und der DHBW-HPC-Modelldienst (`run_dev.py --inference hpc`) über `LLMGateway` → `VLLMProvider` → lokalen Tunnel. | HPC nutzt keinen lokalen oder externen Fallback; Snapshot-Attestierung und explizite Modellfreigabe bleiben erforderlich. Mock-Tests belegen keine reale Modellqualität. Vertrauliche Arbeiten / Sperrvermerk bleiben strikt gesperrt. |
| **15. Dependency-Sicherheit** | Legacy-7-Stufen-Sequenz (`core/orchestrator.py`) läuft direkt in Python; ungenutzter LangGraph-/`orjson 3.13.0`-/LangSmith-/SDK-Abhängigkeitsbaum entfernt (ADR 012, `test_json_dependency_boundary.py`). | Saubere Neuinstallation aus aktuellen Hash-Locks erforderlich; kein generelles Sicherheitszertifikat. |

### 1.2 Explizit deaktivierte oder nicht gelieferte Funktionen

Die folgenden Funktionen sind im aktuellen Code-Stand **bewusst deaktiviert, gesperrt oder nicht implementiert**:

- **Teilfreigabe (`PARTIAL` Release):** deaktiviert — unvollständige KI-Läufe öffnen keinen Vergleich.
- **3-Perspektiven-Panel (Methodik / Praxis / Fach):** deaktiviert (SOLL-Baustein in Gate 3, erfordert Nutzennachweis und Freigabe).
- **Visuelle / multimodale Modelle (Diagramm-Pixel, OCR-Abnahme):** nicht integriert und nicht freigegeben.
- **Externe Literaturdatenbanken (`OpenAlex` / `Crossref`) und Online-Recherche:** fail-closed gesperrt (`egress` default-deny).
- **Separate Graphdatenbank (`Neo4j`) oder externer Message-Broker:** dauerhaft ausgeschlossen (SQLite im Monolithen).
- **Produktiver Mehrbenutzerbetrieb, Mandantenfähigkeit und Hochschul-SSO:** nicht geliefert; nur Einzelprozess mit Demo-Identität.
- **Automatischer 126-Fragen-Executor, Punkte-/Gewichts-/K.o.-Automatik und KI-Noten:** gesperrt (`113 BLOCKED_APPROVAL`, `automatische_aggregation_aktiv: false`). Ein erfolgreicher Root-Job und dispositionierte Fragen bedeuten **keine** wissenschaftlich vollständig ausgeführten 126 Prüfungen.
- **KI-Fließtext-Generator im Export:** nicht implementiert (aktuell deterministischer Entwurf aus menschlichen Entscheidungen).

### 1.3 Prioritäten-Roadmap (P0–P4) und nächste 5 Ausbauprioritäten

| Paket | Gelieferter Stand (IST) | Nächster erforderlicher Schritt |
|---|---|---|
| **P0 Audit** | Verfügbarer Code, Referenzdateien, 4/18/126-Katalogidentität und Baseline geprüft. | Autoritative Hochschuloriginale und Stakeholder-Entscheidungen bereitstellen. |
| **P1 Daten & Sicherheit** | Evidenzgraph, Verträge, Migration `001_evidence.sql`, Integritätsprüfungen und geschützte Projektion. | Verschlüsselte Gesamtfallhaltung, Hochschul-SSO/Identität, Restore und Parserhost abnehmen. |
| **P2 Framework & Orchestrator** | Frage-/Methodenverträge, Root-Job und konservative Verifikation (V1–V5). | Offiziellen 126-Fragen-Executor, Betreuer-Presets und fachlich freigegebene Methodenprofile integrieren. |
| **P3 Cockpit & Referenzen** | Evidenz-zuerst-Ansicht, Decision Ledger, HTML-Druckansicht und lokale Referenzhülle. | Lizenzierte Originale, synchronisierte PDF-Geometrie, Barrierefreiheit und Nutzerabnahme. |
| **P4 Evaluation** | Technischer CLI-Runner, mechanische Metriken und Datensatz-Split-Grenzen. | Unabhängige Expertenreferenzen, Pilotstudie und bestätigte Akzeptanzschwellen. |

**Priorisierter weiterer Ausbau (5 operative Schwerpunkte):**

1. **Offizielle Originale & Fachfreigaben:** Amtliche DHBW-Kataloge, verbindliche Fachfreigaben (`OF-01`–`OF-14`) und jahrgangsgebundene Erwartungen beschaffen; keine Unterschiede zwischen `PA1`, `PA2` und `BA` erfinden.
2. **Kleiner deutschsprachiger Mehrgutachter-Benchmark:** Wenige freigegebene deutschsprachige Arbeiten mit mehreren unabhängigen Gutachtern und streng getrennten Kalibrierungs-/Testsplits aufbauen; 2–3 feste Varianten vergleichen und echte Zusatzbefunde getrennt vom Prüfaufwand messen.
3. **Zielhost-Abnahme eines lokalen Modellpfads:** Einen konkreten lokalen Modellpfad mit geprüften Artefakten auf dem Zielhost real abnehmen (`SCRUM-21`); Kontextkapazität und fachliche Qualität vor Modellvielfalt priorisieren.
4. **Institutionelle Produktionsvoraussetzungen vor echten Daten:** Identität/SSO, dauerhafte verschlüsselte Akte, Aufbewahrungs-/Löschfristen, Backup/Restore und produktive Netz-/Parserisolation fachlich und institutionell abnehmen ([Sicherheit & Datenschutz](sicherheit_und_datenschutz.md)).
5. **Keine vorzeitige Komplexität:** Docling/OCR, Repository-Prüfer und zusätzliche Frameworks erst bei konkret gemessenem Bedarf weiterverfolgen; im aktuellen Stand bleiben sie nicht installiert.

---

## 2. Tatsächlich ausgeführte Prüfnachweise (Validierung)

> **Nachweisregel:** Hier stehen ausschließlich tatsächlich ausgeführte Prüfungen mit Datum, Umfang, Ergebnis, Rohbeleg und Grenzen. Schätzungen, Zielwerte oder nicht ausgeführte Läufe werden niemals als Ergebnis eingetragen. Mock- und lokale Windows-Läufe belegen weder reale Modell-/GPU-Qualität noch ein grünes Linux-GitHub-Actions-Gate.

### HPC-Steuerungs-Reviewkorrekturen (18.12.2026)

Am Ausgangscommit `8d45287` meldete GitHub Actions einen Ruff-Formatierungsfehler in
`hpc_serving.py` und einen fehlgeschlagenen Integrationstest: Der neue Test legte im
`local_pilot`-Modus eine `BA`-Begutachtung mit `synthetic-demo` an. Das bestehende
Pilot-Gate weist diese Kombination korrekt mit HTTP 403 zurück; der Test verwendet nun
das registrierte synthetische `PA1`-Pilotdokument. `thesishounds-ci-gate` fasste diese
beiden Jobfehler zusammen.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| `tests/integration/test_hpc_serving_api.py` (synthetische HPC-Fakes) | **Bestanden** — 8 Tests; enthält den Regressionstest `cancel → serving_stop`. Kein Live-Cluster- oder GPU-Nachweis. |
| Ruff für die beiden geänderten Python-Dateien (`check` und `format --check --diff`) | **Bestanden** — keine Lint- oder Formatierungsfehler. |
| `privacy_dlp.py` und `git diff --check` | **Bestanden** — 0 verbotene indexierte Pfade und keine Whitespace-Fehler. |
| Vollständige GitHub-Actions-Prüfung auf dem reparierten Commit | **Ausstehend** — der dokumentierte Lauf betrifft den Ausgangscommit; ein Ergebnis für den reparierten Commit liegt hier nicht vor. |

### HPC-Modellaufruf auf Abruf (17. Dezember 2026)

Alle Tests verwendeten synthetische Fixtures oder synthetische Pilotdokumente. Der Live-Pfad wurde mit `run_dev.py --inference hpc` und einem synthetischen PUBLIC-Pilot durchlaufen; der volle Ablauf bis zum Abschluss und Löschen war erfolgreich. Der HPC-Jobtest mit gefälschtem `vllm`/`nvidia-smi` bestand auf Linux **8/8**. Im Windows-Lauf bestanden **1.636 Tests**, **16** nur für Linux vorgesehene Tests waren übersprungen; Coverage **84,5 %**. Ruff sowie die Dokumentationsprüfung (111 Dateien, 506 lokale Links) bestanden.

| Prüfung | Tatsächliches Ergebnis und Grenze |
|---|---|
| Voller App-Pfad, Job 3144 | KI-Prüfung abgeschlossen; Freigabe, Vergleich, Belegabruf, menschliche Entscheidungen, Abschluss, Provenienz und Löschen erfolgreich. |
| Modellbefunde | Alle drei Befunde waren `NOT_ASSESSABLE` mit `MANUAL_REVIEW_REQUIRED`; kein Seiten-/Zitatbeleg. Das Ergebnis ist fachlich nicht aussagekräftig und belegt keine Modellqualität. |
| Ressourcen / Folgeversuche | Jobs 3129 und 3145 scheiterten bei zu geringem freiem GPU-Speicher wegen eines fremden, außerhalb von SLURM laufenden Ollama-Dienstes. Der Schutzgrenzwert wurde nicht gesenkt; die App zeigte `REVIEW_MODEL_UNAVAILABLE` mit Ursache. |
| Prozesslisten-Exposition | Das Jobskript übergibt den Sitzungsschlüssel vorübergehend als `env -i`-Argument; er kann bis zum `exec` in der Prozessliste des Knotens sichtbar sein. Ein korrigiertes Jobskript braucht einen erneuten Linux-Jobskripttest. |
| Offene Live-Gates | Administratorbestätigung der Host-Fingerprints, Klärung der GPU-Mitnutzung und Verhalten von Qwen3 `float16` bei längeren Ausgaben offen. Bandit war lokal nicht installiert; ein Linux-CI-Lauf wurde nicht gestartet. |

### 2.0 Aktueller Validierungslauf — Ground-Truth-Dokumentationskonsolidierung (16.12.2026)

- **Branch / Ausgangspunkt:** `docs/ground-truth-consolidation` abgezweigt von `main` (`0a9a6e2`) · **Umgebung:** Windows, System-Python `3.12.10` (keine `.venv` mit `pytest`/`ruff` in diesem lokalen Checkout vorhanden).
- **Geänderter Umfang:** 119 getrackte Dokumentationsdateien (`111 .md`, `7 .html`, `1` statisches Manifest) über 15 Verzeichnisse inventarisiert; 112 überholte/redundante Dateien entfernt; 12 kanonische Ground-Truth-Dateien flach unter `docs/` (konsolidiertes **Gesamtkonzept v1.3**) erstellt; 7 bestehende Kern-/Config-Dateien aktualisiert; 9 rein dokumentarische Pfadhinweise in 6 Code-/Konfigurationsdateien (`.github/workflows/ci.yml`, `frontend/pages.py`, `infrastructure/scripts/hpc_run.py`, `Makefile`, `.env.example`, `pyproject.toml`) angepasst. **Keine Anwendungs- oder Sicherheitslogik geändert.**

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| `python infrastructure/scripts/check_documentation.py` | **bestanden** — `17 files, 278 local links, 0 problems` (Exit-Code `0`) |
| `python infrastructure/scripts/privacy_dlp.py` | **bestanden** — `0 prohibited indexed paths` (Exit-Code `0`) |
| `python -m compileall -q backend frontend infrastructure tests` | **bestanden** — Exit-Code `0` (Syntax aller Python-Pakete gültig) |
| Offline-HTML- & JS-Prüfung (`docs/gesamtkonzept_workflow.html`) | **bestanden** — `node --check` Exit `0`, 37/37 `NODES` gerendert, 0 externe URLs, strikte Offline-CSP aktiv |
| Manuelle Ruff-Zeilenlängen- & AST-Prüfung (`pages.py`, `hpc_run.py`) | **bestanden** — alle geänderten Zeilen ≤ 100 Zeichen, gültiger Python-3.12-AST |
| `ruff check .` / `ruff format --check .` | **blockiert (lokal nicht ausführbar)** — `.venv` / Modul `ruff` im lokalen Checkout nicht installiert |
| `pytest -p no:cacheprovider --cov` | **blockiert (lokal nicht ausführbar)** — `.venv` / Modul `pytest` im lokalen Checkout nicht installiert (letzter vollständiger Software-Testlauf vom 14.12.2026 siehe 2.1; Code-Logik unverändert, vollständiger CI-Lauf über PR/GitHub Actions erforderlich) |

### 2.1 Letzter vollständig gemessener Software-Lauf — Frontendüberarbeitung & lokaler Startbefehl (14.12.2026)

- **Ausgangscommit:** `a4d55e1` (Arbeitskopie geändert) · **Umgebung:** Windows, Python `3.12.6`, Git im Prozess-`PATH`, erforderlicher Zugriff auf OS-Temp-Verzeichnis.
- **Geänderter Umfang:** Seitenköpfe, Fortschrittsleiste und nächster Schritt in der Fallansicht, Dokument neben Erstbewertung, Pflichtangabenprüfung vor Freigabe, JSON-Sicherung des Sitzungsentwurfs, Registerkarten nach Freigabe, Entscheidungsübersicht, Befundauswahl je gewähltem Kriterium, HTML-Druckansicht des Entwurfs, Dokumentsuche über alle Seiten sowie [`infrastructure/scripts/run_dev.py`](../infrastructure/scripts/run_dev.py). Backend, Freigabegates, Importregeln und Response-Modelle blieben unverändert. Eine Import-Erweiterung um teilweise gültige Formularwerte wurde bewusst verworfen (bestehender Vertrag sieht für ungültige Zeilen keine Widgetwerte vor).
- **Neue Tests:** `test_frontend_rework.py`, `tests/unit/test_frontend_viewmodels.py`, `tests/unit/test_run_dev.py`. Geänderte Testerwartungen: Dashboard-Überschrift „Dashboard“ statt „ThesisHounds“ (Testbetrieb weiterhin geprüft), Suchfeld „Im Dokument suchen“, Diskussionstest über Feld-Beschriftung statt Index.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Frontendbezogene Tests vor der Änderung (Baseline) | **141 bestanden** |
| `ruff check .` / `ruff format --check .` | **bestanden** (443 Dateien bereits formatiert) |
| Bandit (`frontend/` und `run_dev.py`, Schwere ≥ MEDIUM, Konfidenz ≥ MEDIUM) | **0 Befunde** |
| Vollständiges `pytest --cov` (mit Git im Prozess-`PATH`) | **1.551 bestanden, 0 Fehlschläge, 7 bestehende Linux-Skips**, **85,58 %** kombinierte Line+Branch-Coverage (Grenze 80 % unverändert); Rohreport `reports/result-frontend-rework.xml` |
| Erster Gesamtlauf ohne Git im `PATH` | 1.550 bestanden, 1 fehlgeschlagen (`test_hpc_run.py::test_collect_files_respects_gitignore_and_secrets` ruft `git init` auf); einzeln mit Git im `PATH` bestanden |
| `check_documentation.py` (mit Git im Prozess-`PATH`) | **109 Dateien, 467 lokale Links geprüft, 0 Probleme** |
| Realer Starttest `infrastructure/scripts/run_dev.py` | Backend `/health` und Streamlit `/_stcore/health` erreichbar; nach Stopp keine Listener auf Ports `8000`/`8501` |

### 2.2 Vorhergehende gemessene Läufe (13.–14.12.2026 — Historie)

| Datum & Umfang | Basiscommit / Umgebung | Test- & Coverage-Ergebnis | Weitere ausgeführte Prüfungen & Rohartefakte |
|---|---|---|---|
| **14.12.2026** — CI-Regression: Planungsabschluss (`PLANNING_INCOMPLETE` / `MODEL_CONTEXT_LIMIT` / `NOT_EXECUTED_NO_CONTEXT`, 0 Modellaufrufe bei zu kleinem Modellfenster; korrigierte Test-Assertions) | Gemeldeter CI-Commit `d4ee04186e122a704599c8f744235f79e9ca87e5` (identisch mit lokalem Commit `4092d7f33dea430c4b913e313d4cbef855cd3d17`, `git diff` leer); Windows, Python `3.12.6`, OS-Tempzugriff | Gezielt **36 bestanden** (`reports/junit-planning-regression.xml`, vorher 1 fehlgeschlagen). Voll-`pytest`: **1.532 bestanden, 0 Fehler/Fehlschläge, 7 bestehende Linux-Skips**, **85,50 %** Coverage (Integration: **233 bestanden, 6 Linux-Skips**, gesamt 239). | Ruff Lint/Format PASS (438 Dateien); `check_documentation.py` 109 Dateien / 467 Links / 0 Probleme; JUnit-Gateprüfung auf Windows-Report erwarteter **Exit 1** wegen 7 Linux-Skips (6 Prozessgruppen/Skripte, 1 Portbesitz; keine Ausnahme). Rohreport: `reports/result-planning-status.xml`. |
| **14.12.2026** — Ablauf, Frontend & CI (kompakte JSON-Prompts in `AISecondReviewer._observe` erhalten 157 Kontextbytes, 7.349 + 768 ≤ 8.192 Token; `lab.py`-Imports; tatsächliche Spezialistenausführung; typisierte Arbeitsliste; `tests/fixtures/assessments.py`) | Arbeitskopie `MODIFIED` + isolierte Archivkopie CI-Mergestand `0a0cd620ac4e66b8d078b678f1d4f40976117606` (CI-Run `49043435526` / Job `151048235303`); Windows, Python `3.12.6`, Ruff `0.17.6` | Voll-`pytest`: **1.358 bestanden, 0 Fehler/Fehlschläge/Skips**, **87,58 %** Coverage (`reports/result-review-flow.xml`, `MODIFIED`; Zwischenstand nach Promptfix: 1.351). Isolierter CI-Mergestand: `test_semantic_planning.py` 3 failed/17 passed → **20 passed**; volle Unit-Suite **794 bestanden, 1 Linux-Skip**. | Ruff check & format PASS (384 Dateien); `lab --help` PASS; `compileall` PASS; Bandit (≥ MEDIUM/MEDIUM) **0 Befunde** (nach OS-Tempzugriff wegen Stevedore-Cache); synthetischer Quellen-/Formalienbenchmark **6 Quellen- + 4 Formalienfälle bestanden, 0 externe Anfragen**; 39 geänderte Markdown-Links geprüft (0 fehlende Ziele). |
| **13.12.2026** — Evidenzfundament 2.0 & ADR-012-Dependency-Bereinigung (Entfernung von LangGraph + `orjson 3.13.0` mit 4 unbehobenen Advisories `PYSEC-2026-4403..4406`, LangSmith/SDK) | Basiscommit `bfa9505c9e4024e336db65117742a72cf3a0bc9c` (`feature/bewertungs-framework`); Baseline **1.297 bestanden**; Windows, Python `3.12.6`, OS-Tempzugriff | Voll-`pytest`: **1.351 bestanden, 0 Fehler/Fehlschläge/Skips**, **87,53 %** kombinierte Coverage (Grenze 80 %). | Ruff/Format/`compileall` PASS; Bandit **0 Befunde**; **striktes `pip-audit`** über alle 4 Hash-Locks **0 bekannte Schwachstellen**; Git-Index-DLP 0 verbotene Pfade; **`validate_docker.py` alle 9 Varianten bestanden** (statisch ohne Daemon); synthetischer Benchmark **6 Quellen- + 4 Formalienfälle bestanden, 0 externe Anfragen**; SQLite-Migrations-/Rollback-/FK-/Lease-/Ledger-Tests bestanden; Offline-HTML/JS- & DOM-Testdouble-Checks bestanden (6 Ansichten, Drilldown, Filter, Technikdetails, Pfeiltasten, Präsentation, 0 externe Ressourcen). Rohartefakte (Git-ignoriert): `reports/{baseline-2.0.xml, result-2.0.xml, coverage-2.0.xml, bandit-2.0.json, audit-2.0.json, docker-static-2.0.log, academic-benchmark-2.0.json, doc-links-2.0.json, changes-2.0.json}`. |

*Hinweis zu weiteren historischen Referenzpunkten (keine aktuellen Messungen):*
- **13.12.2026 (Doku-Bereinigung):** 58 überholte Zwischenberichte entfernt, kein Anwendungscode geändert; die 1.351 Tests wurden dafür nicht erneut beansprucht ([`CHANGELOG.md`](../CHANGELOG.md)).
- **10.12.2026 (Brainstorming-Abgleich, erster Integrationsstand):** 1.462 bestanden, 0 fehlgeschlagen, 7 Linux-Skips, 85,26 % Coverage (überholt durch 13./14.12.2026).
- **28.11.2026 / 26.11.2026 (CI-Coverage-Ratchet):** 940 Tests / 87,05 % (28.11.) bzw. Ausgangsmessung 85,1 % (26.11.; Zielwert 70 % überschritten → `fail_under = 80` in [`pyproject.toml`](../pyproject.toml)).

### 2.3 Reproduzierbare Hauptbefehle

Unter Windows PowerShell (unter Linux `.venv/bin/python`; Git im `PATH` für DLP/Doku/HPC-Tests, Docker-CLI für Compose-Check, schreibbares OS-Tempverzeichnis außerhalb des Repos):

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --cov --cov-report=term:skip-covered --junitxml=reports/result.xml
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m compileall -q backend frontend infrastructure tests
.\.venv\Scripts\python.exe infrastructure/scripts/check_documentation.py
.\.venv\Scripts\python.exe -m bandit -c pyproject.toml -r backend/app frontend infrastructure/scripts infrastructure/security/scripts --severity-level medium --confidence-level medium
.\.venv\Scripts\python.exe -m pip_audit --strict --disable-pip --require-hashes --progress-spinner off -r backend/requirements.lock -r frontend/requirements.lock -r requirements-dev.lock -r requirements-security.lock
.\.venv\Scripts\python.exe infrastructure/scripts/validate_docker.py
$env:PYTHONPATH = "backend"; .\.venv\Scripts\python.exe -m app.evaluation.academic_benchmark
```

### 2.4 Blockierte und nicht verifizierte Gates

Die folgenden Prüfungen sind durch die oben dokumentierten Läufe **ausdrücklich NICHT abgedeckt oder aktuell blockiert**:

1. **Remote GitHub Actions Linux-Gate (`thesishounds-ci-gate`) & Branch-Protection-Ruleset:** Lokale Windows-Läufe überspringen 7 Linux-spezifische Tests (Prozessgruppen/Skripte/Portbesitz); das unveränderte JUnit-Gate weist Skips ab. Ein grünes Remote-Linux-Gate sowie die tatsächliche Aktivierung von `main-protection` auf GitHub sind lokal nicht nachgewiesen.
2. **Docker-Image-Build, Trivy-Scan, Runtime-Smoke & Gitleaks lokal:** Trivy ist kein Ziel von `run_ci.py`, Gitleaks läuft lokal nur bei vorhandenem Binary, und Docker-Daemon-Build/Container-Smoke (inkl. `network_acceptance.py`) waren bei fehlender Docker-Daemon-Pipe nicht neu abnehmbar.
3. **Reale lokale LLM-Inferenz & Zielhost-/GPU-Abnahme:** Echte Ollama-, vLLM- oder Magnitude-Modellgewichte, VRAM-/RAM-Auslastung, Durchsatz, Cache-/Speicherremanenz, parallele Last (`SCRUM-21`) und produktive Netzisolation wurden nicht auf Zielhardware gemessen.
4. **Visuelle Browser-, Tastatur- und Barrierefreiheitsabnahme:** Streamlit-AppTests ersetzen keine echte Browserprüfung; in den lokalen Prüfläufen war kein funktionsfähiger Browser-Host verfügbar (`os error 2` / abgelaufene Sitzung).
5. **Wissenschaftliche Experten-Evaluation:** Unabhängige deutschsprachige Referenzgutachten, Inter-Rater-Reliabilität, Komplementaritäts-, Bias- und Zeitersparnisstudien stehen aus ([Evaluation & Forschung](evaluation_und_forschung.md)).
6. **Hochschul-, Datenschutz- und IT-Produktionsabnahme:** SSO/Identitätsmanagement, verschlüsselte Gesamtfall-Persistenz, Aufbewahrungs-/Löschfristen, DSFA/KI-Rechtseinordnung und Unternehmensfreigaben sind sämtlich offen ([Entscheidungen & Offene Fragen](entscheidungen_und_offene_fragen.md)).

---

## 3. Anforderungs- und Mindesttest-Traceability

### 3.1 ThesisHounds-2.0-Anforderungen (1–23) mit Zielbild-Zuordnung

Statuscodes: **`I`** = Softwarevertrag implementiert · **`P`** = teilweise implementiert · **`F`** = fachliche/organisatorische Freigabe offen · **`O`** = optional.
Symbole ohne Paketpräfix liegen unter `backend/app/assessments/`. Keine Zeile behauptet Stakeholder-Freigabe oder wissenschaftliche Validität.

| # | Anforderung | Tatsächliche Implementierung / Wiederverwendung (IST) | Status & verbleibende Lücke | Testnachweis | Zielkomponente Gesamtkonzept v1.3 (SOLL) |
|---:|---|---|---|---|---|
| **1** | Evidence Graph | `evidence_graph.py:build_graph/enrich_graph` | **I** Textgraph; **P** semantische/Layout-Vollständigkeit | `test_thesishounds2_contracts.py` | Phase 2.4 `Shared Evidence Model` |
| **2** | Gemeinsame Evidenz | Bestehende Extraktion + `LocalContextIndex`; Graph an unabhängigen Reviewer übergeben | **I** gemeinsame Version & Claim-Wiederverwendung (keine doppelte Modellextraktion) | Contracts, Scientific-Workflow | Phase 2 (`prep_model` → S1 ‖ S2) |
| **3** | Finding-Vertrag | `contracts.py:UnifiedFinding`, `verification.py`-Projektion | **I**; Legacy-Rohbefunde bleiben getrennt erhalten | Contracts, Workflow | `Unified Finding Contract` (Gates 1–3) |
| **4** | Orchestrator | Bestehender Reviewer/Planner/`ExecutionEngine`; `evidence_store.py`-Jobs | **P** Root-Integration & Library-Leases/DAG; vollständige Fall-Recovery offen | Store `ORCH-03`/`04` | Pure-Python-Steuerung in `AssessmentWorkflow` (ADR 012) |
| **5** | DHBW-Framework | Original-YAML + `catalog.py:ScientificCatalog` | **I** 4/18/126-Identität & Disposition; **F** offizieller Executor & Schwellen | `CAT-01` | Schicht 1 (`s1_catalog` + `s1_rule_engine`) |
| **6** | 7 Antwortzustände | `contracts.py:Answer/QuestionResult`, konservative Legacy-Abbildung | **I** Vertrag; keine stille alte Ja/Nein-Aggregation | `CAT-02`, `DATA-01` | Verfeinerung Schicht 1 (`s1_ki`, `nicht_prüfbar ≠ nein`) |
| **7** | 3 Dimensionen | `QuestionResult.dimension`, Methodik-Check-Dimensionen | **I** Metadaten & Validierung; **F** Regeln je Prüffrage | Contract-Tests | Schicht 1 (`Existenz · Qualität · Konsistenz`) |
| **8** | Methodenframework | `methods.py`, `config/method_profiles/` | **I** 11 `DRAFT`-Profile & Aktivierungsgate; **F** normative Nutzung | `ORCH-01`/`02` | Spur 2 `Repo-Methodik-Planner` (SOLL: 13 Profile + Advocatus-Diaboli) |
| **9** | Vier Spuren | Bestehende wissenschaftliche Prompts/Konsistenz, Zitation & Zahlenprüfung | **P** beleggebundene Kandidaten; Expertenvalidierung fehlt | Scientific-Reasoning-/-Evidence-Tests | Schicht 2 (4 Spuren / 9 Agenten) |
| **10** | Research Alignment | Bestehende Beziehungs-/Claim-Prüfungen, gemeinsamer Graph | **P** Kandidaten, kein fachlicher Wahrheitsbeweis | Scientific-Reasoning-Tests | Spur 1 (`Roter Faden` + `Claim-Tracing` + `research_core`) |
| **11** | Reproduzierbarkeit | Bestehender methodengebundener Bericht, Entwurfsprofile | **P** dokumentierte Prüffragen, keine Code-Ausführung | Reviewer-Intelligence-Tests | Spur 2 (`Methoden-Advocatus-Diaboli` & Methodenchecks) |
| **12** | Citation Integrity | Offline-Zitationsprüfungen; `knowledge/reference_library.py` | **P** Originalpassagen-Vertrag; **F** lizenzierte Originale/semantische Prüfung | Reference- & Offline-Source-Tests | Spur 4 Literatur (Offline-Kern; Volltext-CI bewusst Out-of-Scope) |
| **13** | Beitrag (Contribution) | Claim-Typen/-Prompts & Beitragsfragen | **P** begrenzte Interpretation, kein globaler Neuheitsanspruch | Scientific-Reasoning-Tests | Spur 1 (`Claim-Tracing`: Claim-Typ `Beitrag` & `Sachliche Analyse`) |
| **14** | Validität | Methodische Bedenken & Entwurfs-Methodenchecks | **P** Prüffragen; **F** fachliche Anwendbarkeit | Methods-/Scientific-Tests | Spur 2 (`Repo-Methodik-Planner` + `Advocatus-Diaboli`) |
| **15** | Cross-Finding | `verification.py` exakte Dubletten/Provenienz/Konfliktkandidaten | **I** exakte Gruppierung; **P** semantische Ursachen | `VER-02`/`03` | Gate 3 (`Synthese-Gate` Cross-Finding inkl. CT-03) |
| **16** | Verifikationsstufen (V1–V5) | `verification.py:scientific_review` | **I** konservative V1–V5; V2/V3 nutzen bestehende Gegenprüfung; **O** Panel | `VER-01`–`VER-05` | 3 Gates (V1→Gate 1, V2/V3→Gate 2a/2b, V4/V5→Gate 3) |
| **17** | Referenzbibliothek | `knowledge/reference_library.py`, bestehende Quellen-/Freigabetypen | **I** lokale Rechte-/Freigabehülle; **F** kuratierter Korpus | References `SEC-06` | Bewusst minimal (keine volle Reference Library in v1.3) |
| **18** | Cockpit | Explorer/PDF, wissenschaftliches Panel, opt-in Delta, 14.12-Rework | **I** Text/Gegenbeleg/Coverage; **P** synchronisierte PDF-Boxen/Barrierefreiheit | Workflow- & Frontend-Tests | Phase 6a `Gutachter-Cockpit` (Evidenz vor Tendenz) |
| **19** | Human Ledger | Bestehender Ledger/Revisionen, Live-Validierung & SQL-Spiegel | **I** flüchtige Versionierung/Historie; **F** archivfähige Identität/Speicherung | `UI-02`/`03`, Store-Tests | Phase 6b `Human Decision Ledger` (`cp_ledger`) |
| **20** | Evaluation | Bestehendes A–E-Lab/Metriken, Datensatz-Governance & Graphprojektion | **I** technischer Runner; **F** reale Referenzen, Studien, Akzeptanzschwellen | `EVAL-01`/`02`, Advanced Evaluation | Einzige Evaluation Engine (keine 2. Engine) |
| **21** | Sicherheit | Bestehendes ACL/Embargo/IFC + wissenschaftliche Integritätsgrenze | **I** synthetische Software; **F** produktive Identität/Verschlüsselung/Host | Vollständige Security-Suite | Phase 2.2 Schutzschicht (G10) + Phase 5 Embargo-Tor (G11) |
| **22** | Ressourcen & Neustart | Aufruf-/Token-/Zeit-/Semaphor-Kontrollen; Job-Lease-Bibliothek | **P** begrenzter Library-Retry; vollständige Live-Fall-Recovery blockiert | Execution-/Gateway-/Store-Tests | Flüchtige Fallbindung & Budget-/Timeout-Schutz |
| **23** | Tests | pytest Unit/Integration/Security/AppTest/Mock-HTTP-E2E + 2.0-Suite | **I** automatisierte Regressionen; Docker/GPU/Realhost separat | Abschnitt 2 oben | CI-Qualitätsgate `thesishounds-ci-gate` |
| **ADR 012** | Dependency-Grenze | `core/orchestrator.py` feste 7-Stufen-Python-Sequenz ohne LangGraph/`orjson` | **I** sauberer Abhängigkeitsbaum nach Audit (`PYSEC-2026-4403..4406`) | `test_json_dependency_boundary.py`, `pip-audit` | Technische Verbindlichkeit über v1.3-LangGraph-Notiz hinaus |

### 3.2 Mindest-Verifikationsmatrix (`SEC-01` bis `EVAL-02` — alle 28 IDs)

Testpfade liegen unter `tests/unit/`, `tests/integration/` und `tests/security/`; 2.0-Module tragen das Präfix `test_thesishounds2_*`. Eine abgedeckte Matrix-ID beschreibt Software-Testumfang, keinen Ersatz für OS-/Netz-, Fach- oder Hochschulabnahme.

| ID | Ausführbare Abdeckung & dokumentierte Grenze |
|---|---|
| **SEC-01** | `test_human_first_policy.py:test_complete_embargo_route_sweep` + Test der wissenschaftlichen Embargogrenze (`released()`). |
| **SEC-02** | Store-Cross-Case-/FK- und wissenschaftliche ACL-Tests sowie bestehende Evidence-Explorer-Isolation. |
| **SEC-03** | Ungültige/mutierte Human-First-Snapshots sowie neue Mutations-Ablehnungstests für Wissenschaftsprojektion und SQL-Ledger. |
| **SEC-04** | Parallele Freigabe- und Revisionstests + atomare Store-Claim-/Ledger-Tests; Multi-Worker-Fall-Recovery nicht unterstützt. |
| **SEC-05** | Bestehende Injection-Kontrollen, PDF-Preflight und Security-Workflow-Tests; vollständige visuelle/OCR-Hostabnahme offen. |
| **SEC-06** | Ablehnung nicht freigegebener lokaler Referenzen + bestehende Egress- und Academic-Privacy-Tests. |
| **SEC-07** | `MANUAL_ONLY`-End-to-End mit 0 Graph-/Job-/Modellaufrufen und bestehender Finalisierungssweep. |
| **SEC-08** | Neustart weist alte Fall-ID ab; Dateijob-Recovery separat getestet, vollständige Fall-Recovery nicht geliefert. |
| **DATA-01** | Additiver Migrationstest (Erhalt alter Tabellen & Rollback bei Fehler) + konservative Legacy-Antwortabbildung; Live-Store bleibt flüchtig. |
| **DATA-02** | Graph-Anker-, Versions- und Referenzvalidierung; ungültiges Zitat bleibt reiner Audit-Hinweis. |
| **DATA-03** | Unvollständige Extraktion liefert `NOT_VERIFIABLE` + bestehende Komplexe-Objekte-Tests. |
| **DATA-04** | Graph-Dokumentversionskonflikt und Ablehnung geänderter Snapshots; neue Revision erzeugt neuen Fall statt stiller Job-Mutation. |
| **CAT-01** | `PA1`/`PA2`/`BA` 4/18/126-Identitätstests und Prüfung aller 13 `HUMAN_REQUIRED`-Fragen. |
| **CAT-02** | Parametrisierte 7-Zustands-Vertragstests für Evidenz-, Abwesenheits- und `NOT_APPLICABLE`-Regeln. |
| **ORCH-01** | `DRAFT`-Profil- und Mention-vs.-Applied-Tests sowie bestehende semantische Planungstests. |
| **ORCH-02** | Synthetischer Freigabe-Test für ML-/Interview-Deduplizierung gemeinsamer Checks; ausgelieferte Profile bleiben `DRAFT`. |
| **ORCH-03** | Zwei-Verbindungen-Test für atomares Claiming, Lease-Ablauf, veralteten Worker und idempotenten Abschluss. |
| **ORCH-04** | Begrenzte Retries, Deadlines, Abhängigkeitsfehler und `PARTIAL`-Abdeckung; Live-Teilfreigabe bleibt deaktiviert. |
| **VER-01** | Exaktes Zitat beweist keine verifizierte Interpretation + bestehende adversariale Dissens-Tests. |
| **VER-02** | Gegenbelege bleiben bei angefochtenen Befunden (`CHALLENGED`) und Konflikten vollständig erhalten. |
| **VER-03** | Exakte Dublettengruppen bewahren alle Herkunftsmodule (Provenienz). |
| **VER-04** | Ausgabe mit geringer Sicherheit wird als `OPEN_QUESTION` geführt, nie als bewiesener Tatsachenfehler. |
| **VER-05** | Extraktive Synthese referenziert ausschließlich bestehende Befunde aus verifizierten Stufen. |
| **UI-01** | Geschützte wissenschaftliche Projektion erscheint vor opt-in Delta-Vergleich (Checkbox standardmäßig `False`); keine Vorauswahl für KI-Übernahme. |
| **UI-02** | Konkurrierende Revisionstests in UI/API (`expected_revision`, HTTP 409) + SQL-Hash-/Revisionstest. |
| **UI-03** | `MANUAL_ONLY`-End-to-End sowie bestehende deterministische Entwurfs- und Finalisierungstests. |
| **EVAL-01** | Synthetische akademische/adversariale Minimalfixtures und exakte Matching-Benchmarks; kein Realmodell-Genauigkeitsanspruch. |
| **EVAL-02** | Ablehnung von Tuning auf eingefrorenen Testsplits, Split-Leakage, Label-Mutation und manifestgebundene Lab-Prüfungen. |

### 3.3 Verdichteter Abgleich Professoren-Brainstorming (62 IDs: K / L / F / P / E / W)

Primärquelle: lokal geprüfte `ThesisHounds_Brainstorming.docx` (SHA-256 `50c706e70e1991008d9497ec9946c24b9b6520550c7165f20bd96349ef07adca`, 6 Kapitel + Workflow-Diagramm S. 9; nicht im Repository). Sämtliche Inhalte sind Diskussionsvorschläge (`P`), getrennt von ausdrücklichen Arbeitsaufträgen (`U`), wissenschaftlichen Empfehlungen (`W`), Architekturentscheidungen (`A`) und noch freizugebenden offiziellen Quellen (`O`).

| Endstatus (Stand Abgleich 10.12.2026) | Anzahl | Abgedeckte IDs (gesamt 62) | Tatsächlicher Nachweis & verbleibende Grenze |
|---|---:|---|---|
| **`IMPLEMENTED_AND_TESTED`** *(Softwarevertrag)* | **12** | `K07`, `K09`, `K10`, `P-D`, `P-E`, `E08`, `E10`, `W01`, `W02`, `W04`, `W06`, `W07` | Human-First-Embargo, unveränderliche Snapshots, Befundentscheidungen, deterministischer Entwurf, Untrusted-Input-/IFC-Isolation und Finalisierung im Softwarevertrag getestet; keine produktive Identitäts-/Archivabnahme. |
| **`MOCK_ONLY`** | **4** | `K04`, `L02`, `L05`, `W03` | Pflichtcoverage, Rollen, Gegenprüfung und unabhängige KI über kontrollierte Mocks geprüft; reale Modellgüte offen. |
| **`PARTIALLY_IMPLEMENTED`** | **36** | `K01`, `K03`, `K05`, `K08`, `L01`, `L03`, `L04`, `L06`, `L08`, `L10`–`L14`, `F01`–`F03`, `F05`, `F07`, `F08`, `F10`, `P-A`–`P-C`, `E01`–`E07`, `E09`, `E11`–`E13`, `W05` | Technische Bausteine und gezielte Regressionen vorhanden; offizielle Katalog-/Fachfreigaben, echte Inferenz, Expertenreferenzen oder Kandidaten-Abnahmen offen. Methoden aus RubiSCoT/AutoRubric/ReviewGrounder wurden **ohne Fremdpaket-Installation** adaptiert. |
| **`IMPLEMENTED_NOT_VERIFIED`** *(Analyse/Doku)* | **6** | `K02`, `K06`, `L07`, `L09`, `F11`, `W08` | Originalquellen- und Framework-Entscheidungsanalyse dokumentiert ([Evaluation & Forschung](evaluation_und_forschung.md)); keine eigene empirische Replikation. |
| **`BLOCKED_BY_EXTERNAL_REQUIREMENTS`** | **3** | `K11`, `F04`, `F06` | `K11`: Prüfungsrecht/Datenschutz/Sperrvermerk/Hostfreigabe; `F04`: ReviewBench-Lizenz & deutsche Referenzen; `F06`: OpenReviewer-Lizenz, gepinnte Gewichte, Hardware & Deutschbenchmark. |
| **`NOT_APPLICABLE`** | **1** | `F09` | Externer Claude-Skill „Thesis Review“ bewusst verworfen und nicht installiert (Datenschutz-/Lizenzgründe). |

**Wesentliche aus diesem Abgleich umgesetzte Softwareverträge (seit 10.12.2026 im Code):**

- `backend/app/assessments/rubric_understanding.py` + `api/assessments.py`: Arbeitsunabhängige Kriterieninterpretation, berechtigungsgebundene Fachfreigabe (`approve_rubric`; Demo-Identität erhält HTTP 403), persistente versionierte `PUBLIC`-Kontexte mit Hash-/Katalog-/Studiengang-/Jahrgangsbindung; `APPROVED`-Katalog ohne freigegebenen Fachkontext gesperrt (`K08`, `L04`, `L06`, `P-A`, `W01`).
- `backend/app/assessments/ai_review.py` (Prompt `v4`), `assessment_workflow.py`, `integrity.py`, `provenance.py`: Bindet freigegebenen Kontext je Kriterium in den Beobachtungspfad und friert ihn in Integritätsprüfung und Provenienz ein (`P-B`).
- `backend/app/assessments/scientific_consistency.py`, `schemas.py`, `document_intelligence.py`: Explizite `Problemstellung` und `Durchführung` mit Originalspannen (`L03`, `L12`, `L13`, `P-C`).
- `backend/app/evaluation/academic_calibration.py`, `lab.py`, `metrics.py`: Freigegebene qualitative Anker mit Beispiel-/Quellhashes, eingefrorene disjunkte Splits, getrennte Methodikbedingungen (ohne Umdeutung von A–E), Mehrfach-Adjudikation, nominales/gewichtetes Kappa, nominales Krippendorff-Alpha, begrenzte Bootstrap-Konfidenzintervalle und getrennte Komplementaritätslabels (`K01`, `K03`, `L08`, `L10`, `F10`, `E02`–`E05`, `E12`). Getestet in `test_rubric_understanding.py`, `test_academic_calibration.py` und `test_academic_context.py`.
- *Hinweis auf fehlende historische Ausgangsartefakte:* Die ursprüngliche Projekt-PowerPoint und fünf Audittexte vom 27.11.2026 lagen im Repository nicht vor; ältere `OFF-`/`G-`-Zuordnungen gelten nicht als verifizierte Originalanforderungen.
