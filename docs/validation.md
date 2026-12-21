# Tatsächlich ausgeführte Validierung

## Prüferfeedback und optionaler Katalogimport (SCRUM-61) — 17.12.2026

Basis: Branch `PDF` (`7c44237`, offener PR #12) unter Linux, Python 3.12, Abhängigkeiten
aus `requirements-dev.lock`. Vergleichslauf vor der Änderung auf demselben Rechner:
1614 bestanden, 1 Skip, 84,21 % Coverage.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Gesamtlauf mit Coverage | **1650 bestanden, 0 Fehlschläge, 1 bestehender Skip** (optionale Node-/citeproc-Laufzeit), **85,94 %** Coverage; 550,9 s |
| Neue Module | `catalog_import.py` 90,2 %, `catalog_draft_workflow.py` 87,1 %, `frontend/catalog_import.py` 87,1 % |
| Ruff-Lint / Formatprüfung | bestanden; 464 Python-Dateien formatiert |
| Dokumentationsprüfung | 111 Dateien, 502 lokale Links, 0 Probleme |

Neue Regressionen: `tests/unit/test_catalog_import.py`,
`tests/integration/test_reviewer_feedback.py`, `tests/integration/test_reviewer_feedback_ui.py`,
`tests/security/test_catalog_import_boundaries.py`. Sie decken Freitext ohne Import,
Einfrieren mit dem Snapshot, synthetische PDF-/DOCX-Kataloge, Markierungen, Erhalt von
Katalog-IDs und Mensch-Fragen, fehlerhafte Dateien sowie die Trennung von Prüferfeedback
und Katalogentwurf vom unabhängigen KI-Zweig (Mock-Provider-Kontext) ab.

Grenzen: Alle Eingaben sind synthetisch. Ein reales, ausgefülltes Gutachtenformular wurde
nur lokal und außerhalb des Repositorys geprüft und nicht eingecheckt. Dessen Original-PDF
wird von der bestehenden strikten PDF-Vorprüfung abgelehnt (beschädigte Querverweistabelle
bzw. mehr als 200 Layoutindikatoren); diese Grenze wurde nicht abgeschwächt. Der Parser
erkannte am extrahierten Text alle 4 Abschnitte und 18 Kriterien mit bestehenden IDs.
Keine Browserabnahme, keine reale Modellinferenz.

Nachtrag 20.12.2026: Zellen oder Zeilen, die nur ein Ankreuzzeichen enthalten (z. B. `X`,
`☒`), werden als ausgefüllte Fallwerte ignoriert und gezählt; zuvor konnte ein Kreuz in
einer DOCX-Tabelle ohne Kopfzeile an die Kriterienbeschreibung angehängt werden.
Regression: `test_ticked_form_cells_in_docx_tables_are_ignored_case_values`. Lauf unter
Windows 11, Python 3.12.10: 1649 bestanden, 10 Skips, 23 Fehlschläge; dieselben 23
Fehlschläge treten auf der Basis `9d189a4` ohne SCRUM-61 auf (Docker-/Linux-Annahmen in
`test_magnitude_pilot.py`, `test_vllm_pilot.py`, `test_provisioning_boundary.py`).
`catalog_import.py` 92,9 % Coverage; Ruff bestanden.

## Studiengang- und Jahrgangserkennung im PDF-Import — 17.12.2026

Neues Modul `backend/app/assessments/study_detection.py`, eingehängt in
`PDFImportWorkflow.process_pdf`; Ergebnis in `PDFImportResponse.study_detection`
und in `preview_sha256`. Synthetische Deckblatt-PDFs über `tests/fixtures/pdf_import.py`
(`cover_pdf`). Frontend, Übernahmevertrag und Backend-Zustände unverändert.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Gesamtlauf mit Coverage (Linux, Python 3.12) | **1643 bestanden, 0 Fehlschläge, 1 Skip** (lokaler Node/citeproc fehlt), **85,90 %**; 532 s |
| Neue Tests | `tests/unit/test_study_detection.py` 21, `tests/integration/test_pdf_study_detection.py` 8; `study_detection.py` 98,2 % |
| Ruff-Lint / Formatprüfung | bestanden |
| Dokumentationsprüfung | 111 Dateien, 502 lokale Links, 0 Probleme |

Abgedeckt: eindeutige Angaben, fehlende Angaben, Abgabejahr ≠ Jahrgang,
widersprüchliche Jahreszahlen, Jahrgang nach Abgabe, unbekannter Studiengang,
nicht unterstützter Jahrgang, Kurscode allein (`MEDIUM`), Fließtextseiten ignoriert,
textloses Titelblatt, Injektionssatz, Abweichung zur Formularauswahl,
Profilvorschlag nur bei genau einem freigegebenen Profil, Bindung an
`preview_sha256` und keine Dokumentinhalte im Log. Nicht geprüft: echte
DHBW-Deckblätter, Browseroberfläche, Windows, GitHub-CI.

## Lesbarkeit der technischen Seitenleiste — 15.12.2026

Die allgemeine weiße Expanderfläche in `frontend/design.py` überschrieb den
dunklen Hintergrund der Seitenleiste, während deren Beschriftungen hell blieben.
Die weiße Fläche gilt jetzt nur im Hauptbereich. Seitenleisten-Expander und
Navigationsschaltflächen besitzen eigene Normal-, Hover- und Auswahlfarben.
Der lokale Launcher aktiviert außerdem Frontend-Dateipolling und den
30-MB-Uploadrahmen; der Import prüft weiterhin exakt 30.000.000 Bytes.
Backendverträge, Freigaben und Fallhaltung wurden nicht geändert.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Gesamtlauf mit Coverage und Git im Prozess-PATH | **1608 bestanden, 0 Fehlschläge, 7 bestehende Linux-Skips unter Windows**, **85,79 %** Coverage; `reports/result-sidebar-contrast.xml`; 373,97 s |
| Statische Reproduktion gegen `HEAD:frontend/design.py` und korrigiertes CSS | Rechnerischer Textkontrast des Seitenleisten-Expanders **1,05:1 → 14,31:1**; ursprüngliches CSS unterschreitet die Testgrenze 4,5:1 |
| Ruff-Lint / Formatprüfung | bestanden; 456 Python-Dateien formatiert |
| Dokumentationsprüfung | 111 Dateien, 502 lokale Links, 0 Probleme |
| Lokale Vorschau | Eigener Launcher nach Prüfung auf **0 angelegte Begutachtungen** neu gestartet; Backend- und Streamlit-Healthcheck jeweils HTTP 200 |

`tests/unit/test_sidebar_design.py` prüft den CSS-Geltungsbereich und den
rechnerischen Kontrast einschließlich normaler, hervorgehobener und ausgewählter
Navigation. Das ist keine Prüfung berechneter Browserstile. Bestehende
Navigations-AppTests und Launcher-Tests ergänzen diese statische Regression.
Die versuchte Browserprüfung blieb blockiert: Browser-Host nicht verfügbar,
nativer Computer-Use-Kanal ebenfalls nicht verfügbar. Kein Screenshot nach der
Korrektur, keine visuelle oder umfassende WCAG-Abnahme und keine Remote-/Linux-CI.

## Anlegen ohne Modusauswahl — 15.12.2026

Auf Nutzerwunsch wurde das Radiofeld für KI-gestützte/rein menschliche
Begutachtung aus `frontend/pages.py` entfernt. Neue Fälle aus dem Assistenten
verwenden fest `AI_ASSISTED`. Alte manuelle Formularentwürfe verlieren ihre
finale Bestätigung, bevor sie im Standardablauf neu angelegt werden können.
Bereits angelegte `MANUAL_ONLY`-Fälle sowie der Backend-/API-Vertrag bleiben
unverändert. Kein Backendneustart, keine Migration und keine zusätzliche
Abhängigkeit. Menschliche Erstbewertung, unveränderliche Snapshots und explizite
KI-Freigabe gelten weiter; das Anlegen startet keine Modellaufrufe.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Gesamtlauf mit Coverage und Git im Prozess-PATH | **1603 bestanden, 0 Fehlschläge, 7 bestehende Linux-Skips unter Windows**, **85,79 %** Coverage; `reports/result-wizard-standard-mode.xml`; 364,77 s |
| Gezielte Anlege-, Navigation-, PDF-UI- und Begutachtungs-AppTests | **17 bestanden**; einschließlich fehlender Modusauswahl, festem Modus bei echter Neuanlage/PDF-Übernahme, erneuter Bestätigung alter manueller Entwürfe und unverändertem manuellem Bestandsfall |
| Ruff-Lint / Formatprüfung | bestanden; 455 Python-Dateien formatiert |
| Dokumentationsprüfung | 111 Dateien, 502 lokale Links, 0 Probleme |

Betroffene Regressionen: `tests/integration/test_wizard_navigation.py` und
`test_pdf_import_frontend.py`. Bestehende manuelle Backend- und Human-First-Tests
werden weiterhin ausgeführt. Nur synthetische Fixtures und gemockte Modelle;
eine visuelle Browserabnahme oder Remote-/Linux-CI wurde nicht durchgeführt.

## Anklickbare Anlegeschritte — 15.12.2026

Die fünf Punkte im Anlegeassistenten sind native Streamlit-Schaltflächen.
Vorwärtsnavigation benötigt vollständig erledigte Vorgänger; Rücksprünge
bewahren den Sitzungsentwurf einschließlich Datei, Katalog, Datenschutz und Modus.
Geänderte Kontext-/Dokumentangaben sperren die nachfolgenden Schritte erneut;
der Moduswechsel entfernt eine zuvor erteilte finale Anlegebestätigung.
Änderungen betreffen `frontend/pages.py`, `frontend/design.py` und den neuen
reinen Formularhelfer `frontend/wizard.py`; Backend, Antwortmodelle,
Bewertungs-/Freigabegates und Datenbankschema sind unverändert.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Gesamtlauf mit Coverage und Git im Prozess-PATH | **1603 bestanden, 0 Fehlschläge, 7 bestehende Linux-Skips unter Windows**, **85,79 %** Coverage; `reports/result-wizard-navigation.xml`; 353,46 s |
| Neue AppTest-Regressionen mit realer API | **4 bestanden**: Vorgängerpflichten ohne Fallanlage, Rücksprünge/Arbeitstypwechsel, erhaltene PDF bis zum echten Worker-Import, Moduswechsel mit erneuter Bestätigung |
| Bestehende Anlege-, PDF-UI- und Begutachtungs-AppTests | **13 bestanden** |
| Ruff-Lint / Formatprüfung | bestanden; 455 Python-Dateien formatiert |
| Dokumentationsprüfung | 111 Dateien, 502 lokale Links, 0 Probleme |

Testdatei: `tests/integration/test_wizard_navigation.py`. Keine zusätzlichen
Abhängigkeiten, kein zweiter Assessmentstore und kein Backendneustart erforderlich.
Nur synthetische Fixtures; PDF-Dateiauswahl im AppTest injiziert, tatsächliche
Bytes/Worker beim Import ausgeführt. Eine neue visuelle Browser- oder umfassende
Tastatur-/Screenreaderabnahme wird daraus nicht abgeleitet. Remote-/Linux-CI
wurde nicht gestartet.

## PDF-Dateigröße 30 MB — 15.12.2026

Auf ausdrücklichen Nutzerwunsch wurde das Dateigrößenlimit einer Arbeit von
8 auf **30 MB (30.000.000 Bytes)** erhöht. Die gemeinsame Backendkonstante
`services/pdf_limits.py` gilt für Settings, Base64-Anfragerahmen, Parser/Worker,
Offline-Betreiberfreigabe, Originalregistrierung und Originalabruf. Der
Frontendclient erlaubt 30 MB nur für binäre Original-PDF-Antworten; JSON- und
Modellantworten behalten ihre bisherigen 8-MB-Grenzen. Der Dateiwähler zeigt
30 MB und blockiert Dateien oberhalb der exakten Bytegrenze vor dem Kopieren
in den Anlegeentwurf. CPU-/RAM-, Objekt-, Seiten-, Text- und Chunkgrenzen bleiben
unverändert, ebenso ACL, Testdatenfreigabe, Embargo und flüchtige Fallhaltung.

Die synthetische Grenzdatei enthält einen gültigen PDF-Text und passives
Kommentar-Padding vor `startxref`; sie ersetzt keine repräsentative Layout- oder
Lastprüfung. Die Tests verarbeiten echte Bytes über API, begrenzten Worker,
bestätigte Übernahme und binären Frontendclient. Genau 30 MB werden akzeptiert;
30 MB plus ein Byte werden vor Betreiberabfrage/Parserstart mit 413 abgewiesen,
auch Betreiber-CLI und binärer Antwortclient lehnen Übergröße ab. Die weiterhin
geltende JSON-Antwortgrenze wird separat geprüft.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Gesamtlauf mit Coverage und Git im Prozess-PATH | **1599 bestanden, 0 Fehlschläge, 7 bestehende Linux-Skips unter Windows**, **85,77 %** Coverage; `reports/result-pdf-30mb.xml`; 369,25 s |
| Gezielte Import-, Frontend-, Pilot-, Parser- und Transportsuite | **94 bestanden**; einschließlich echter 30-MB-Grenzdatei und Ablehnung oberhalb des Limits |
| Ergänzte Dateiwähler-/Binärclient-Grenzprüfungen separat | **2 bestanden**; ebenfalls im obigen Gesamtlauf enthalten |
| Ruff-Lint / Formatprüfung | bestanden; 453 Python-Dateien formatiert |
| Dokumentationsprüfung | 111 Dateien, 502 lokale Links, 0 Probleme |
| Lokale Anwendung nach Neustart | Backend und Frontend jeweils HTTP 200; aktives OpenAPI-Importschema 40.008.192 Base64-Zeichen inklusive 8-KiB-Rahmen; vorher keine angelegten Begutachtungen |

Zusätzlich wurden die binäre Übergrößenablehnung und die Vorschaltprüfung im
Streamlit-Dateiwähler ergänzt. Der nachfolgende Gesamtnachweis umfasst diese
Regressionen. Historische Zahlen und die damalige 8-MB-Grenze im ursprünglichen
Importbericht unten beziehen sich auf dessen Prüfstand.

## PDF-Import in den Begutachtungsworkflow — 15.12.2026

Basiscommit `0a9a6e225d89383c32c2536db69ce3d715458a4d`, geänderte Arbeitskopie,
Windows/Python 3.12.6. Nur erzeugte synthetische PDFs; keine Netzwerkrecherche,
realen Arbeiten, externen Modelle oder neuen Abhängigkeiten.

Implementiert: Dateiauswahl/Drag-and-drop im bestehenden Anlegeassistenten,
PA1/PA2/BA mit Studiengang/Jahrgang/Katalog, genaue Dateigröße, asynchrone
Validierung und seitenweise Extraktion im vorhandenen begrenzten PDF-Worker,
reale Seitenzähler, Kapitel-/Unterkapitelkandidaten, vollständige Absatz-/Chunk-
Aufbereitung mit Originaloffsets, Text-/Originalvorschau und ausdrücklich
hashgebundene Übernahme. Abbruch, bis zu drei Versuche, idempotenter Upload und
Übernahme sowie Aufräumen über ACL/TTL/Delete/Shutdown gehören zum selben Workflow.

Die SHA-256-Betreiberfreigabe verwendet den vorhandenen `PilotApproval`-Vertrag
und die ergänzte Offline-CLI `--approve-upload-only`; ein Clienthäkchen ist keine
Freigabe. Rohbytes, Texte und Abschnitte bleiben im RAM. Bei Übernahme erhält
der vorhandene Fall die Originalbytes, ohne zweite dauerhafte Kopie. Kein neuer
Assessmentstore, Modelltransport, Grading-Executor, Broker oder Datenbankserver.
**Keine Datenbankmigration** erforderlich; SQLite bleibt `:memory:`. Das additive
Dokumentfeld `structure_version` erhält für bestehende Dokumente den bisherigen
Standard v1; neue Uploads verwenden v2 für Überschriften ohne Leerzeilen. Menschliche
Erstbewertung, unveränderliche Snapshots, MANUAL_ONLY und `released()` bleiben erhalten.

Der erste Gesamtlauf zeigte eine bestehende Evaluationserwartung, deren
Kontextauswahl durch die neue globale Überschriftenzerlegung verändert wurde.
Die Korrektur versioniert diese Zerlegung für Uploads; die unveränderte
Evaluationsregression besteht anschließend. Der zweite Fehler betraf fehlendes
Git im PATH. Die vorhandene Git-Version aus GitHub Desktop wurde ausschließlich
für die Prüfprozesse in deren PATH aufgenommen. Windows-Tempfixtures benötigen
Ausführungsrechte außerhalb der Sandbox; die Quellablagegrenzen wurden nicht gelockert.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Gesamtlauf mit Coverage und Git im Prozess-PATH | **1595 bestanden, 0 Fehlschläge, 7 bestehende Linux-Skips unter Windows**, **85,62 %** Coverage; `reports/result-pdf-import-final.xml`; Laufzeit 370,82 s |
| Abschließende gezielte Import-/UI-/Security-/Evaluationssuite | **42 bestanden**; einschließlich echter Parserprozesse, 200-Seiten-BA, exakter Chunks, Scan/Teilverlust, Passwort/aktive Inhalte, ungültiger/defekter Dateien, Größen-/Seitenlimits, Abbruch/Timeout/Retry, ACL/Hashkonflikten, konkurrierender Übernahme/Löschung, CLI-Freigabe, Lebenszyklus und Human-First; zusätzlich eindeutige Trennung von Metadaten- und Originallöschung nach Übernahme |
| Ruff-Lint / Formatprüfung | bestanden; 452 Python-Dateien formatiert |
| Dokumentationsprüfung mit Git-Inventar | **111 Dateien, 502 lokale Links, 0 Probleme** |
| DLP des bestehenden Git-Index | 0 verbotene indexierte Pfade; ungestagte Inhalte werden dadurch nicht vollständig inhaltlich zertifiziert |

Die gezielte 42er-Suite enthält zusätzlich eine nach Start des Gesamtlaufs
ergänzte UI-Regression zur eindeutigen Metadatenlöschung nach Übernahme. Diese
Regression ist nicht im JUnit-Gesamtbericht enthalten; die abschließende
UI-Beschriftung wurde durch die gezielte Suite geprüft. Keine Testschwellen,
bestehenden Erwartungen oder Skipregeln wurden zur Freigabe abgesenkt.

AppTests verwenden echte API-/Worker-Pfade und injizieren nur die synthetische
Dateiauswahl; Modelle bleiben wie vorgeschrieben gemockt. Eine neue tatsächliche
Browser-/Canvas-/Tastatur-/Barrierefreiheitsabnahme und Linux-/Remote-CI wurden
nicht durchgeführt. Ein zusätzlich gestarteter Bandit-Lauf wurde ohne Ergebnis
abgebrochen; daraus wird kein Sicherheitsnachweis abgeleitet.

Die [Akzeptanzmatrix](architecture/implementation_status.md#pdf-import-akzeptanzumfang)
ordnet alle neun Kriterien dem tatsächlich gelieferten Umfang zu. Vollständigkeit
bedeutet hier Textimport innerhalb der vorhandenen Grenzen (maximal 8 MB,
200 Seiten, 2 MB UTF-8-Text, 4096 Abschnitte), keine vollständige semantische oder
visuelle Prüfung. Nicht implementiert/freigegeben: OCR, verifizierte visuelle
Extraktion und automatische PDF-Belegboxen, persistente Fall-/Job-Recovery,
private Arbeiten und produktiver Hochschulbetrieb. Unvollständige Dokumente
können nicht übernommen werden; diese Sperre benötigt für eine Änderung eine
fachliche Teilfreigaberegel. Fehler führen niemals zur stillen Übernahme eines
gekürzten Präfixes. Originaltext/Seitenreferenzen bleiben für die flüchtige
Falllebensdauer verbunden. Kein Push, Deployment oder Publizieren durchgeführt.
Der Windows-Uvicorn-Reloadmodus ist wegen seines Selector-Eventloops kein
abgenommener PDF-Importbetrieb; regulär ohne `--reload` starten (siehe [Setup](setup.md#pdf-upload-für-freigegebene-testdateien)).
Der Windows-Lauf ersetzt den verpflichtenden Linux-CI-Lauf nicht; ein Remote-CI-
oder Produktionsgate wird hier nicht als bestanden behauptet.

Geänderte und neue Dateien dieses Features:

| Bereich | Dateien |
|---|---|
| Neu: Backend und Frontend | `backend/app/assessments/pdf_import.py`, `frontend/pdf_import.py` |
| Neu: Testinfrastruktur | `tests/fixtures/pdf_import.py`, `tests/unit/test_pdf_import.py`, `tests/integration/test_pdf_import.py`, `tests/integration/test_pdf_import_frontend.py`, `tests/security/test_pdf_import_boundaries.py` |
| Geändert: Backend | `backend/app/api/assessments.py`, `backend/app/assessments/record.py`, `backend/app/config.py`, `backend/app/llm/errors.py`, `backend/app/main.py`, `backend/app/security/request_limits.py`, `backend/app/services/context_management.py`, `backend/app/services/document_intelligence.py`, `backend/app/services/document_store.py`, `backend/app/services/pdf_security.py`, `backend/app/services/pdf_worker.py`, `backend/app/workflows/assessment_workflow.py` |
| Geändert: Oberfläche und Konfiguration | `frontend/api_client.py`, `frontend/evidence.py`, `frontend/pages.py`, `frontend/viewmodels.py`, `.env.example`, `tests/fixtures/pilot.py` (explizite WinAnsi-Schriftkodierung für erzeugten deutschen Testtext) |
| Geändert: Dokumentation | `README.md`, `Erklärungs.md`, `docs/README.md`, `docs/architecture.md`, `docs/architecture/implementation_status.md`, `docs/ci-cd.md`, `docs/frontend/api_integration.md`, `docs/frontend/review_workflow.md`, `docs/frontend/testing.md`, `docs/requirements/traceability.md`, `docs/security.md`, `docs/security/data_retention.md`, `docs/security/pdf_security.md`, `docs/setup.md`, `docs/stakeholders/open_questions.md`, `docs/validation.md` |

## Frontendüberarbeitung und lokaler Startbefehl — 14.12.2026

Ausgangscommit `a4d55e1`, Arbeitskopie geändert. Umfang: Seitenköpfe,
Fortschrittsleiste und nächster Schritt in der Fallansicht, Dokument neben der
Erstbewertung, Pflichtangabenprüfung vor Freigabe, JSON-Sicherung des
Sitzungsentwurfs, Registerkarten nach Freigabe, Entscheidungsübersicht,
Befundauswahl je gewähltem Kriterium (vorher innerhalb des Formulars nicht
aktualisiert), HTML-Druckansicht des Entwurfs, Dokumentsuche über alle Seiten
und `infrastructure/scripts/run_dev.py`. Backend, Freigabegates, Importregeln und
Response-Modelle sind unverändert. Eine Erweiterung des Imports um teilweise gültige
Formularwerte wurde verworfen, weil der bestehende Test und das Response-Modell
für ungültige Zeilen bewusst keine Widgetwerte vorsehen.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Frontendbezogene Tests vor der Änderung (Baseline) | **141 bestanden** |
| Ruff-Lint / Formatprüfung | bestanden; 443 Dateien bereits formatiert |
| Bandit für `frontend/` und `run_dev.py`, Schwere/Konfidenz mindestens mittel | 0 Befunde |
| Vollständiges pytest mit Coverage, Git im Prozess-PATH | **1551 bestanden, 0 Fehlschläge, 7 bestehende Linux-Skips**, **85.58 %** Coverage; Report `reports/result-frontend-rework.xml` |
| Erster Gesamtlauf ohne Git im PATH | 1550 bestanden, 1 fehlgeschlagen (`test_hpc_run.py::test_collect_files_respects_gitignore_and_secrets` ruft `git init` auf); einzeln mit Git im PATH bestanden |
| Dokumentationsprüfung mit Git im Prozess-PATH | 109 Dateien und 467 lokale Links geprüft, 0 Probleme |
| Startbefehl `run_dev.py` real gestartet | Backend `/health` und Streamlit `/_stcore/health` erreichbar; nach dem Stoppen keine Listener auf 8000/8501 |

Geänderte Testerwartungen: Die Hauptüberschrift des Dashboards ist jetzt „Dashboard“
statt „ThesisHounds“ (Testbetrieb bleibt als Hinweis geprüft), das Dokumentsuchfeld
heißt „Im Dokument suchen“, und der Diskussionstest wählt das Fragefeld über seine
Beschriftung statt über den Index. Neue Tests: `test_frontend_rework.py`,
`tests/unit/test_frontend_viewmodels.py`, `tests/unit/test_run_dev.py`.
AppTests sind keine Browserabnahme; eine visuelle Sicht-, Tastatur- oder
Barrierefreiheitsprüfung im Browser wurde nicht durchgeführt. Ein Linux-CI-Lauf
wurde nicht gestartet.

## CI-Regression: Planungsabschluss — 14.12.2026

Gemeldeter CI-Commit: `d4ee04186e122a704599c8f744235f79e9ca87e5`.
Der lokale Ausgangscommit `4092d7f33dea430c4b913e313d4cbef855cd3d17` besitzt
denselben Dateistand (`git diff` leer). Der gemeldete Integrationstest wurde
lokal vor der Änderung mit demselben fehlschlagenden Statusassert reproduziert.

Der angewandte semantische Methodenfall erstellt einen Spezialistenauftrag,
dessen Kontext nicht ins registrierte Modellfenster passt. Der bestehende Runner
meldet korrekt `PLANNING_INCOMPLETE`; der Test erwartete dagegen durchgehend
`ANALYSIS_INCOMPLETE` und eine abgeschlossene Zusatzprüfung. Die korrigierten
Assertions verlangen für genau diesen Fall einen angelegten Auftrag, null
Modellaufrufe, `MODEL_CONTEXT_LIMIT`, `NOT_EXECUTED_NO_CONTEXT` und null
abgeschlossene Spezialisten. Die übrigen Fälle behalten ihre konkreten
Erwartungen. Keine unvollständige Zeile wird in erfolgreiche Wiederholungsgruppen
aufgenommen; Modelle, Budgets, Runner und Gate wurden nicht verändert.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Betroffener Integrationstest vor Korrektur | 1 fehlgeschlagen |
| Planungsintegration, Planungsunit-Tests und Evaluation-Lab-Unit-Tests nach Korrektur | **36 bestanden**, Report `reports/junit-planning-regression.xml` |
| Ruff-Lint / Formatprüfung | bestanden; 438 Dateien bereits formatiert |
| Vollständiges pytest mit Coverage und JUnit-Report | **1532 bestanden, 0 Fehler/Fehlschläge, 7 bestehende Linux-Skips**, **85.50 %** Coverage; Grenze 80 % unverändert |
| Integrationstests im vollständigen JUnit-Report | **233 bestanden, 0 Fehler/Fehlschläge, 6 bestehende Linux-Skips**, insgesamt 239 |
| Dokumentationsprüfung mit Git im Prozess-PATH | 109 Dateien und 467 lokale Links geprüft, 0 Probleme |
| JUnit-Gateprüfung des Windows-Gesamtreports | erwarteter Exit 1 wegen der 7 bestehenden Linux-Skips; keine Ausnahme eingeführt |

Hauptbefehl: `.venv/Scripts/python.exe -m pytest -p no:cacheprovider --cov
--cov-report=term:skip-covered --junitxml=reports/result-planning-status.xml`.
Der Lauf erfolgte unter Windows/Python 3.12.6 mit erforderlichem OS-Tempzugriff.
Sechs übersprungene Tests betreffen Linux-Prozessgruppen/ausführbare Skripte und
einer Linux-Portbesitz. Die vorhandenen Skips und die Gateablehnung bei Skips
bleiben bestehen. Ein neuer Linux-CI-Lauf wurde nicht gestartet; ein grünes
Remote-Gate ist dadurch nicht nachgewiesen.

## Ablauf, Frontend und CI — 14.12.2026

Umfang: paketrelative interne Imports und getrennte Drittanbieter-Imports in
`backend/app/evaluation/lab.py` sowie kompakte JSON-Prompts in
`AISecondReviewer._observe`. Der Spezialisten-Regressionstest verlangt zusätzlich
einen tatsächlichen Modellaufruf und ausgewählte Originalbelege. Lokal unter
Windows mit Python 3.12.6 und Ruff 0.17.6 geprüft; kein erneuter
GitHub-Actions-Lauf behauptet.

Zusätzlich überarbeitet: tatsächliche Spezialistenausführung, Gründe für
Kontextverluste, typisierte freigegebene Arbeitsliste, nächste Handlungsschritte,
Befundfilter und direkte Beleg-/Gegenbelegansicht. JUnit-Zusammenfassungen nennen
den getesteten Basiscommit, den Zustand der Arbeitskopie und betroffene
Testfunktionen ohne Parameter oder Fehlerinhalt. Das Lab trennt mechanische
Ausführungsdaten von fachlichen Qualitätswerten und schließt nicht ausgeführte
Prüfungen aus erfolgreichen Wiederholungsmetriken aus.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| `python -m ruff check . --output-format=github --no-cache` | bestanden |
| `python -m ruff format --check .` | 384 Dateien bereits formatiert |
| `python -m pytest -p no:cacheprovider --cov --cov-report=term:skip-covered --junitxml=reports/result-review-flow.xml` | **1358 bestanden**, 0 Fehler/Fehlschläge/Skips, **87.58 %** Coverage; Grenze 80 % unverändert |
| Lab-Imports mit LF und expliziter Ruff-Klassifikation von `app` als First-/Third-Party | beide bestanden |
| `PYTHONPATH=backend python -m app.evaluation.lab --help` | bestanden |
| Semantische Planung im isolierten CI-Mergestand `0a0cd620ac4e66b8d078b678f1d4f40976117606` mit damaliger Promptkorrektur | vor Korrektur **3 fehlgeschlagen, 17 bestanden**; danach **20 bestanden** |
| Gesamte Unit-Suite dieses CI-Mergestands mit damaliger Promptkorrektur | **794 bestanden, 0 Fehler/Fehlschläge, 1 Linux-spezifischer Skip** unter Windows |
| Alle Unit-Tests plus betroffene Pilot-/Wissenschaftstests des aktuellen Arbeitsstands | **652 bestanden** |
| Bandit, Schwere und Konfidenz mindestens mittel | bestanden, 0 Befunde; keine neue Ausnahme |
| `compileall` für Backend, Frontend, Infrastruktur und Tests | bestanden |
| Synthetischer Quellen-/Formalienbenchmark | 6 Quellenfälle und 4 Formalienfälle bestanden, 0 externe Anfragen |
| Relative Dateilinks in geänderten Markdown-Dateien | 39 geprüft, 0 fehlende Ziele; keine vollständige Ankerprüfung |
| Browser-Sichtprüfung | blockiert: Browser-Host nicht verfügbar; nativer Windows-Zugriff auch nach Retry/Reset ohne Pipe (`os error 2`) |

Die neuen Regressionen prüfen insbesondere fehlende Suchtreffer gegenüber
Byte-/Modelllimits und Extraktionslücken, keine abgeschlossene Spezialistenprüfung
ohne Modellaufruf, nicht angelegte Zusatzaufträge, ACL/Embargo der Arbeitsliste,
aktuelle menschliche Entscheidungen ohne neue Modellaufrufe und lesende
Frontendfilter. Bestehende kurze Korpusfixtures werden bei fehlendem Kontext
jetzt ausdrücklich als unvollständig erwartet; es wurden keine Treffer erfunden
und keine Test-/Budgetgrenzen abgesenkt. Der gemeinsame Assessment-Testaufbau
liegt in `tests/fixtures/assessments.py`.

Zwischenläufe wurden für eine weitere Statuskorrektur und nach gefundenen
Alt-Erwartungen abgebrochen. Der erste Bandit-Start hing vor der Quellprüfung an
der Windows-Tempdatei des Stevedore-Caches; mit erforderlichem OS-Tempzugriff
bestand der unveränderte vollständige Scan. Die lokale Mock-Oberfläche und das
Backend wurden für den Sichtprüfungsversuch auf Loopback gestartet und danach
beendet. Keine bestandene Browser- oder Barrierefreiheitsabnahme wird behauptet.

Die [CI-Unit-Logs](https://github.com/HerrBubimann/ThesisHounds/actions/runs/49043435526/job/151048235303)
zeigen drei Ausfälle in `test_semantic_planning.py`: Spezialistenaufruf, engeres
Laufzeitlimit und Retry-/Gesamtbudget. Der CI-Mergestand enthält zusätzliche
Rubrikkontexte und 795 Unit-Tests; der damalige Ausgangscheckout enthielt 639 Unit-Tests.
Die CI-Fehler wurden deshalb in einer isolierten Archivkopie dieses Commits
reproduziert, ohne den Arbeitsstand oder die vorhandenen Änderungen zu ersetzen.

Optionale JSON-Leerzeichen verdrängten dort den Originalbeleg aus dem bestehenden
8192-Tokenfenster. Mit kompakter Serialisierung bleiben 157 Kontextbytes erhalten;
7349 geschätzte Eingabetokens plus 768 reservierte Ausgabetokens passen weiterhin
unter dieselbe Grenze. Keine Modell-, Token-, Timeout- oder Gategrenze wurde erhöht.
Nach der damaligen Promptkorrektur bestanden zunächst alle 1351 Tests.
Nach der anschließenden Ablauf-/Frontendüberarbeitung bestanden im Abschlusslauf
alle **1358 Tests**. Der aktuelle Rohbeleg ist `reports/result-review-flow.xml`;
der JUnit-Checker bestätigt diesen vollständigen Lauf mit Basiscommit und
Kennzeichnung `MODIFIED`. Fachliche Qualitätswerte wurden nicht aus Softwaretests
oder Modellkonsens abgeleitet; unabhängige Expertenreferenzen fehlen weiterhin.

Die erste vollständige Prüfung der Archivkopie fand zusätzlich Git nicht im PATH;
der Wiederholungslauf nutzte die vorhandene GitHub-Desktop-Git-Binärdatei. Der
bestehende Linux-Portbesitztest bleibt unter Windows übersprungen. Der unveränderte
JUnit-Gatebefehl weist diesen Skip weiterhin ab; ein grünes Linux-Gate für den
korrigierten CI-Mergestand ist damit lokal nicht nachgewiesen.

Der erste Sandbox-Testlauf wurde nach Temp-Zugriffsfehlern abgebrochen. Ein
gezielter Wiederholungslauf bestätigte `PermissionError` bei synthetischen
Streamlit-Fixtures im Windows-Tempverzeichnis. Der vollständige erfolgreiche
Lauf erhielt den erforderlichen Zugriff auf diese OS-Temp-Fixtures.

## Evidenzfundament 2.0 — Abschlussprüfung 13.12.2026

Ausgangscommit: `bfa9505c9e4024e336db65117742a72cf3a0bc9c`, Branch
`feature/bewertungs-framework`. Baseline tatsächlich ausgeführt: **1297 bestanden**.
Der erste Sandbox-Lauf scheiterte an Windows-Tempberechtigungen; der erfolgreiche
Baseline-/Abschlusslauf erhielt den erforderlichen Zugriff auf seine Temp-Fixtures.
Keine anfänglichen Änderungen an später editierten Dateien festgestellt (inklusive
CRLF/BOM-Abgleich); keine Nutzerdaten gelöscht, kein Commit, Push oder Deployment.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Vollständiges pytest mit Branch-Coverage | **1351 bestanden**, 0 Fehler/Fehlschläge/Skips; **87.53 %** kombinierte Coverage, Grenze 80 % unverändert |
| Ruff / Format / compileall | bestanden |
| Bandit, Schwere und Konfidenz mindestens mittel | 0 Befunde; keine neue Ausnahme |
| Striktes pip-audit aller vier Hash-Locks | 0 bekannte Schwachstellen nach Dependency-Bereinigung |
| Git-Index-DLP | 0 verbotene indexierte Pfade; kein Nachweis beliebiger Inhaltsgeheimnisse |
| Docker-/Compose-Validator | alle 9 Varianten bestanden; kein Daemon nötig |
| Synthetischer Quellen-/Formalienbenchmark | 6 Quellenfälle und 4 Formalienfälle bestanden, 0 externe Anfragen |
| Markdown-Dateilinks | Dateilinks im damaligen Änderungsumfang geprüft |
| HTML/JavaScript | eindeutige IDs, erwartete Controls, keine externen Ressourcen; Node-Syntaxprüfung bestanden |
| HTML-Funktionslogik im DOM-Testdouble | sechs Ansichten, Drilldown, Optionalfilter, Technikdetails, Pfeiltasten und Präsentation bestanden |
| Browser-Sichtprüfung | blockiert: Browser-Host nicht verfügbar; nativer Fallback mit abgelaufener Sitzung |
| Docker-Image/Container/GPU | nicht neu abgenommen; Docker-Daemon-Pipe nicht verfügbar; keine reale Inferenz behauptet |

Die Dependency-Prüfung fand zunächst vier advisories im bestehenden orjson 3.13.0.
LangGraph war nur eine feste lokale Legacy-Sequenz. Derselbe Ablauf läuft jetzt
direkt in Python; ungenutzte Framework-/SDK-/Telemetry-Abhängigkeiten wurden aus
den Locks entfernt. Beibehaltene Versionen und Wheel-Hashes sind unverändert.
Ein neuer Prozess testet den Start mit nicht verfügbaren Alt-Abhängigkeiten.
Alte virtuelle Umgebungen können ungenutzte Pakete behalten; saubere Installation
aus dem neuen Hash-Lock. [ADR 012](decisions/012-remove-unused-langgraph-json-dependencies.md).

Reproduzierbare Hauptbefehle (Windows; `.venv/bin/python` unter Linux):

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --cov --cov-report=xml:reports/coverage-2.0.xml --junitxml=reports/result-2.0.xml
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m compileall -q backend frontend infrastructure tests
.\.venv\Scripts\python.exe -m bandit -c pyproject.toml -r backend/app frontend infrastructure/scripts infrastructure/security/scripts --severity-level medium --confidence-level medium
.\.venv\Scripts\python.exe -m pip_audit --strict --disable-pip --require-hashes --progress-spinner off -r backend/requirements.lock -r frontend/requirements.lock -r requirements-dev.lock -r requirements-security.lock
.\.venv\Scripts\python.exe infrastructure/scripts/validate_docker.py
```

Für Compose ist die Docker-CLI, für DLP Git im PATH nötig. Die lokale Prüfung nutzte
die vorhandenen Docker-/GitHub-Desktop-Binärdateien ohne System-PATH-Änderung.
Benchmark: `PYTHONPATH=backend python -m app.evaluation.academic_benchmark`.
Rohartefakte: `reports/baseline-2.0.xml`, `result-2.0.xml`, `coverage-2.0.xml`,
`bandit-2.0.json`, `audit-2.0.json`, `docker-static-2.0.log`,
`academic-benchmark-2.0.json`, `doc-links-2.0.json`, `changes-2.0.json`.
Diese lokalen synthetischen Berichte sind Git-ignoriert und kein Remote-CI-Nachweis.

Die SQLite-Migration wurde mit Alt-Tabelle, Wiederöffnung, Rollback, Fall-FKs,
Lease-Reclaim, veraltetem Worker, Idempotenz und Ledger-Konflikt geprüft. Der laufende
Fall bleibt dennoch flüchtig. 113 nicht freigegebene Entwurfsfragen, elf Methodenprofile,
Teilfreigabe, private Produktion und optionale Erweiterungen sind nicht freigegeben.
Softwaretests belegen keine wissenschaftliche Genauigkeit oder Zeitersparnis.
[Lieferstand](architecture/implementation_status.md) ·
[Traceability](requirements/traceability.md).

## Pflege dieses Nachweises

Die Dokumentationsbereinigung vom 13.12.2026 änderte Markdown-Dateien und Verweise,
keinen Anwendungsquellcode. Die oben genannten 1.351 Tests wurden dafür nicht als
erneut ausgeführt ausgegeben. Frühere Zwischenstände und wiederholte Ergebnisberichte
wurden entfernt; sie sind keine zusätzlichen aktuellen Abnahmen.
Neue Läufe ersetzen den letzten Prüfstand mit Datum, Umfang, Grenzen und Rohbelegen.
