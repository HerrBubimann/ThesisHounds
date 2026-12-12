# Tatsächlich ausgeführte Validierung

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
