# Tatsächlich ausgeführte Validierung

## HPC-Modus: Modelldienst auf Abruf — 15.12.2026

Ausgangscommit `0a9a6e2`, Arbeitskopie geändert. Umfang: `run_dev.py --inference hpc`,
`HPCServingSession`, `hpc_run.py serve-*`/`trust`, Jobskript `hpc_vllm_serve.sh`,
Remote-Attestierung im `VLLMProvider`, `LLMGateway.hold()`, Statusanzeige mit Embargo
sowie Konfiguration außerhalb des Repositorys. Freigabegates, Human-First und
Response-Modelle der Bewertungen sind unverändert. Alle Daten sind synthetisch.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Vollständiges pytest mit Coverage (Windows) | **1609 bestanden, 0 Fehlschläge, 16 Skips** (8 bisherige, 8 neue Jobskripttests nur unter Linux), **84,4 %** Coverage |
| Baseline vor der Änderung | 1550 bestanden, 8 Skips |
| Neue Tests | `test_hpc_serve.py` 26 (inklusive Quoting-Regression), `test_hpc_serving_session.py` 13, `test_hpc_vllm_provider.py` 8, `test_hpc_serving_api.py` 2, HPC-Fälle in `test_run_dev.py` und `test_frontend.py` |
| Ruff-Lint / Formatprüfung | bestanden; 452 Dateien formatiert |
| Dokumentationsprüfung | 111 Dateien, 501 lokale Links, 0 Probleme |
| Jobskripttests auf dem Cluster (CPU-Job auf `epyc01`, gefälschte `vllm`/`nvidia-smi`) | **8/8 bestanden** in 18 s; Testverzeichnis danach entfernt |
| Probejob 3117 (GPU-Partition) | SSH über `slurmfront` zu `epyc01` während des eigenen Jobs möglich; A100 80 GB, 0 MiB belegt, Treiber 620.70.10; Job beendet |
| Probejob 3118 | Windows OpenSSH 9.5 leitet `127.0.0.1` per ProxyCommand an einen Unix-Socket auf dem Knoten weiter (synthetischer HTTP-Server); Job beendet |
| `trust` gegen den echten Cluster | Login- und Knotenschlüssel gepinnt; falscher Fingerprint abgewiesen |
| `serve-check --json` | Login OK, Partition `up idle`, Knoten `epyc01` vertraut, Engine und Modell `MISSING` |
| `serve-start` ohne installierte Engine (Job 3120, Limit 5 min) | Job endet sofort mit `FAILED ENGINE_MISSING` und deutschem Grund; kein Job in `squeue`, Sitzungsschlüssel gelöscht |

Gefundene und behobene Fehler: Git-for-Windows-`ssh` lehnt Werte in Anführungszeichen
auf der Kommandozeile ab (`invalid quotes`), deshalb werden Pfade nur noch bei
Leerzeichen gequotet. Fehler aus `serve-*` erschienen als Traceback, weil
`hpc_run.py` als `__main__` eine zweite `HpcError`-Klasse hatte. Beides ist im
echten Clusterlauf erneut geprüft.

### Nachtrag 16.12.2026: echte Inferenz auf `epyc01`

Nach Zustimmung installiert: vLLM 0.34.0 (torch 2.14.0, Python 3.13) und `Qwen/Qwen3-8B`
in Revision `b968826d…`. Die SHA-256 aller sechs LFS-Dateien stimmen mit Hugging Face
überein. Getestet über `hpc_run.py serve-*` und den Tunnel, alle Eingaben synthetisch.
Die vollständige Suite nach der Korrektur: **1610 bestanden, 16 Skips, 84,4 %** Coverage;
Ruff und Dokumentationsprüfung ohne Befund.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Job 3127 | Version, `--uds`, GPU-Speicher und Prüfsummen bestanden; danach `FAILED ENGINE_EXITED`: FlashInfer-Sampler-JIT scheitert an nvcc/CUDA-Headern. Behoben mit `VLLM_USE_FLASHINFER_SAMPLER=0` plus Regressionstests |
| Job 3128 | Einreichung bis `READY` in 1:50 min (Laden 15,27 GiB in 7,1 s; KV-Cache 35 GiB bei Auslastung 0,65) |
| Remote-Attestierung | 12 Dateien, identisch mit dem Manifest des Registry-Entwurfs; Root `~/thesishounds/models/qwen3-8b` im Cluster-Home |
| Authentisierung über den Tunnel | ohne Schlüssel 401, falscher Schlüssel 401 |
| Synthetische Extraktion (JSON, Temperatur 0, ohne Thinking) | 200, `{"anzahl_unternehmen": 3, "anzahl_interviews": 12}` korrekt, 1,2 s bzw. 0,7 s, `float16` |
| 4 parallele Anfragen (`--max-num-seqs 2`) | alle 200; je zwei in 1,4 s und 2,5 s, gesamt 2,6 s |
| Verbindungsabbruch (Tunnel beendet) | lokal sofort `ConnectError` (Backend: 503 und Neuverbindung); Job bleibt `READY`; neuer Tunnel liefert wieder 200 |
| Leerlauf | ohne Nutzungsmarke nach 5 min `STOPPED IDLE_TIMEOUT`; kein Job in `squeue`, Schlüssel- und Socketverzeichnis entfernt |
| Inhaltslogs | `vllm-3128.log` enthält keinen der Prompttexte |

Der Registry-Eintrag `qwen3_hpc` ist seit 16.12.2026 freigegeben (Prüfer und Zeitpunkt
stehen im externen Eintrag) und besteht `vllm_approved()` und `require_pilot_artifacts`.
Externe Konfiguration, `serving.env`, Profil `pa1-hpc-pilot`
und ein synthetisches zweiseitiges Dokument (`PUBLIC_PILOT_REGISTERED`) sind angelegt.

### Nachtrag 17.12.2026: voller App-Pfad mit echtem Job

`run_dev.py --inference hpc`, Bewertung über die lokale API mit synthetischer
Erstbewertung; zur Fehlersuche derselbe Pfad im Prozess (`create_app`, nur interne
Fehlercodes ausgegeben, keine Inhalte).

| Lauf | Tatsächliches Ergebnis |
|---|---|
| Job 3129 (16.12.) und 3145 (17.12.) | `FAILED GPU_MEMORY_INSUFFICIENT`: fremder Ollama-Dienst außerhalb von SLURM belegt 33,8 GB, frei 47 333 MiB, benötigt 53 248 MiB. App zeigt `REVIEW_MODEL_UNAVAILABLE` und den Grund. Joblog nennt die Werte jetzt (neue Testzeile). Budget nicht gesenkt |
| Kontext 8192 | `REVIEW_INVALID_REQUEST`: Gateway reserviert 8364 Input-Tokens (1 pro Byte), real waren es 1007. Abhilfe: Job `--max-model-len 32768`, Registry `context_length: 32768`; Batch-/Container-Profil bleibt 8192 |
| Ausgabe 1024 Tokens | `REVIEW_MODEL_ERROR`: Direkter Nachlauf der mitgeschnittenen Anfrage ergab `finish_reason=length` bei 1024; mit 4096: 3542 Tokens, 83 s, gültiges JSON. Abhilfe: Batch-Budget = `max_output_tokens` × Kriterien, begrenzt durch den Restkontext, mindestens 1024 (hier 6144) |
| Doppelte Kriterien | `INCOMPLETE_MANDATORY_COVERAGE`: 6 Beobachtungen (je Kriterium zwei), auch mit einem Prompthinweis noch einmal live (Fall `33336db6`, Diagnoselauf bestätigt). Abhilfe: Ausgabeschema je Profil mit genau einem Pflichtfeld je Kriterien-ID (`batch_observations_type`, `additionalProperties: false`, inline statt `$ref`: 3954 statt 3984 Bytes, weil die CI-Labormatrix nur 6 Token Reserve hatte). Prompt wieder im ursprünglichen Wortlaut; Abdeckungsprüfung unverändert |
| Job 3144, voller Ablauf | KI-Prüfung `COMPLETED` nach 121 s (Jobstart eingeschlossen, Modellaufruf 17,7 s); Freigabe, Vergleich, Belegabruf, menschliche Entscheidungen, Abschluss, Provenienz und Löschen erfolgreich. Statusanzeige vor Freigabe `HIDDEN`, danach `READY`, attestiert |
| Ergebnisqualität | alle drei KI-Befunde `NOT_ASSESSABLE` mit `MANUAL_REVIEW_REQUIRED`, ohne Seite und Zitat; der Belegabruf meldet keinen Treffer. Fachlich nicht aussagekräftig |
| Jobtest unter Linux | `test_hpc_serve_job.py` auf dem Login-Knoten: 8 von 8 bestanden |
| Mit Schema, im Prozess und über `run_dev` | je 3 Beobachtungen, eine pro Kriterium; `COMPLETED` nach 122 s bzw. 126 s; voller Ablauf bis Abschluss und Löschen erfolgreich |
| Fallansicht | Nach `REVIEW_MODEL_UNAVAILABLE` im Livelauf sah man nur die allgemeine Meldung; jetzt zusätzlich der aktuelle Fehlergrund des Clusterdienstes (6 neue Frontendfälle) |
| Suite | **1625 bestanden, 16 Skips, 84,4 %**; Ruff ohne Befund |

Offen bleiben die Bestätigung der Fingerprints durch den
Administrator, die Klärung der GPU-Mitnutzung und das Verhalten von Qwen3 in
`float16` bei längeren Ausgaben. Bandit ist lokal nicht installiert, ein Linux-CI-Lauf
wurde nicht gestartet.

### Nachtrag 17.12.2026: Review-Korrekturen

Nur lokal mit synthetischen Fakes; kein neuer Clusterlauf.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Neuverbindung | Vorher endete der Wächter nach dem ersten gescheiterten Versuch als `FAILED` und reichte bei beendetem Job einen neuen ein. Jetzt öffnet er nur den Tunnel zum laufenden Job neu (2, 4, 8, 16, 30 s), ohne neuen Job, und meldet zuletzt `HPC_CONNECTION_LOST` mit Ursache. 3 neue Sitzungstests |
| Abbruch beim Start | Vorher blieb der Status nach Workflow-Timeout oder Abbruch auf `QUEUED`/`LOADING` stehen. Jetzt „Start abgebrochen“, der nächste Aufruf übernimmt den Job ohne neue Einreichung. 1 neuer Sitzungstest |
| Stop-Endpunkt | zieht einen wartenden Vorstart zurück (vorher immer 409); während des Embargos immer gleiche Antwort `HPC_SERVING_CONTROL_EMBARGOED`; ohne `process`-Recht 403. 3 neue API-Tests |
| Aufräumen | Clusterjob wird auch freigegeben, wenn das Herunterfahren der Runtime scheitert; `run_dev.py` meldet ein gescheitertes `serve-stop` (VPN weg, Timeout) statt mit Traceback zu enden. 1 API-Test, 3 `run_dev`-Fälle |
| Konfiguration | `HPC_TIME_LIMIT` über 10 h wird schon beim Start abgewiesen; ungenutztes `VLLMProvider.prepare()` entfernt |
| Vollständiges pytest mit Coverage (Windows) | **1636 bestanden, 16 Skips, 84,5 %** (`hpc_serving.py` 80,8 %) |
| Ruff-Lint / Formatprüfung | bestanden |
| Dokumentationsprüfung | 111 Dateien, 506 lokale Links, 0 Probleme |

Nicht geändert: Das Jobskript (`hpc_vllm_serve.sh`) übergibt den Sitzungsschlüssel noch
als Argument von `env -i`, ist also bis zum `exec` kurz in der Prozessliste des Knotens
sichtbar. Der Socket in einem 0700-Verzeichnis schützt den Dienst weiter. Eine Änderung
erfordert einen erneuten Jobskripttest unter Linux.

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
