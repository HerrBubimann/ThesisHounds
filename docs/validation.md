# Tatsächlich ausgeführte Validierung

## Schicht 1: Katalog 0.3.0, Standardregel, Executor — 17.12.2026

Ausgangscommit `7ec8ba6`, Branch `feature/s1-katalog-standardregel`, Arbeitskopie
geändert (Windows, Python 3.12.16, `.venv`). Umfang: D01–D09, Validator S1–S26,
20 versionierte Handler, Kriterium-Batches, getrennte Teilprüfungen, Textteilbasis
der Fehlerquote, Kandidatenquellen und PA1/PA2/BA-Routen. Nur synthetische Fixtures
und Mock-Provider/-Transporte; keine Netzrecherche oder realen Dokumente.

| Prüfung | Ergebnis |
|---|---|
| `ruff check .` und `ruff format --check .` | grün, 463 Dateien |
| `check_documentation.py` | 113 Dateien, 507 lokale Links, 0 Probleme |
| `privacy_dlp.py` | 0 verbotene Pfade |
| `validate_katalog.py ... --nur-intern` | 23 OK, 2 Warnungen (S6: 4.2 nur 2 sicher anwendbare Kern- und 1 Exzellenzfrage; S15: 1.4-E1 und 3.1-E1 ähnlich), 1 Info, 0 Fehler |
| Bogenabgleich B1 bis B13 | nicht ausgeführt, das Original-PDF liegt nicht im Repository |
| `.venv/Scripts/python.exe -m pytest -p no:cacheprovider --cov --tb=short -q` | 1692 bestanden, 8 übersprungen, ausschließlich die 11 bekannten Provisionierungsfehler; Coverage 86,3 % (80-%-Grenze erreicht), Laufzeit 497,78 s |
| Gezielte Unit-/Sicherheitstests | 135 bestanden: `test_institutional_rules.py`, `test_s1_batches.py`, `test_s1_executor.py`, `test_s1_handlers.py`, `test_s1_catalog_contracts.py`, `test_s1_boundary.py` |
| `test_s1_routes.py` | 7 bestanden einschließlich PA1/PA2/BA, Embargo, Feature-Flag, getrennten Teilprüfungen und tatsächlich zugelassenen Modellaufrufen |

Die zuvor gemeldeten 11 Fehler betreffen `tests/security/test_provisioning_boundary.py`:
`provision.main()` prüft `shutil.which("docker")` vor dem Freigabe-/Volumecheck. Die
Tests mocken `run` und `docker`, aber nicht diese CLI-Erkennung. Hier ist `docker`
nicht im PATH; `.tools/docker-compose.exe` ist vorhanden und kann vom statischen
Compose-Validator verwendet werden, ersetzt aber nicht die Docker-CLI des Provisioners.
Das ist kein Anlass, die Laufzeitsperre zu lockern oder Modelle herunterzuladen.
Der Gesamtcheck ist deshalb weiterhin rot. Die acht bestehenden Skips betreffen
sieben Linux-Prozessgruppen-/Portprüfungen und die optionale Node/citeproc-Laufzeit;
auch sie verhindern ein vollständiges CI-Gate. Die öffentliche Projektion der
Kandidatenquellen wurde nach Start des Gesamtlaufs ergänzt und mit dem gezielten
135-Test-Lauf gesondert bestätigt.
Die ersten S1-Tests scheiterten zusätzlich am gesperrten Windows-Tempverzeichnis;
der erneute Lauf mit erforderlichem Tempzugriff erfolgte ohne Änderung der
Quellablagebeschränkung.

Die Batch-Tests decken fremde/doppelte/fehlende IDs, Timeouts, Kontextbegrenzung,
Handler-Versionen, D08-Abgrenzung und reine Textteilseiten ab. Jeder Handler hat einen
lokalisierten Messfall, einen Abweichungskandidaten und einen Extraktionsausfall.
Fehlende Bildunterschriften werden nicht länger als gesicherter Netto-Umfang behandelt.
Die reale Demo-Routenkette verbraucht das gemeinsame Fallbudget bereits weitgehend;
weitere S1-Versuche werden mit 429 gesperrt und bleiben NOT_VERIFIABLE. Die Tests
prüfen diese Grenze ausdrücklich; Limits und Freigabeanforderungen wurden nicht erhöht.

Grenzen: Ein Mock-Antworter ersetzt das Modell. Es gibt keine Aussage über die Qualität
realer Modellantworten, über LanguageTool-Betrieb (nur Mock-Transport) oder über
Layoutdaten. `pruefaspekt` ist ein maschineller Vorschlag ohne fachliche Prüfung.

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
