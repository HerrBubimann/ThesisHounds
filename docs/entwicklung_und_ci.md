# Entwicklung, Tests und CI/CD-Pipeline

> **Verbindliches Entwickler- und CI/CD-Handbuch** (Stand: **16.12.2026**, abgeglichen mit [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), [`validate_docker.py`](../infrastructure/scripts/validate_docker.py), [`run_ci.py`](../infrastructure/scripts/run_ci.py), [`pyproject.toml`](../pyproject.toml) und [`AGENTS.md`](../AGENTS.md)).
> Aktuelle Messwerte stehen ausschließlich in [Status & Validierung](status_und_validierung.md) · Betrieb & lokale Einrichtung: [Setup & Betrieb](setup_und_betrieb.md) · Sicherheitsmodell & Incident Response: [Sicherheit & Datenschutz](sicherheit_und_datenschutz.md) · Doku-Regeln: [Dokumentationskonzept](dokumentationskonzept.md).

---

## 1. Entwicklungsregeln und Scientific Contracts

### 1.1 Verbindliche Team-Grundsätze

1. **Kein direkter Push auf `main`.** Jede Änderung läuft über einen Pull Request; das vorbereitete Ruleset (`main-protection`) erzwingt dies nach Aktivierung.
2. **Merge nur bei grünem `thesishounds-ci-gate`** und mindestens einer fachlichen Freigabe durch ein anderes Teammitglied. Offene Review-Konversationen müssen vor dem Merge aufgelöst sein.
3. **Nur synthetische Daten oder freigegebene öffentliche Testmaterialien.** Keine echten Abschlussarbeiten, Unternehmensdaten, Gutachten, Prompts mit echten Inhalten, Modellantworten oder personenbezogenen Daten im Repository — auch nicht in Tests, Issues, PRs, Screenshots oder Logs.
4. **Keine Secrets im Repository.** Laufzeitkonfiguration gehört in `.env` (Git-ignoriert), Vorlagen ohne echte Werte in `.env.example`. Ein versehentlich committetes Secret wird sofort widerrufen/rotiert und als Vorfall behandelt.
5. **Keine externen KI-APIs.** Sämtliche LLM-Zugriffe laufen ausschließlich über `LLMGateway` und die lokalen Provider (**Standard-Mock, Ollama, optionaler vLLM-PUBLIC-Pilot, optionaler Magnitude-PUBLIC-Pilot**). In automatisierten Tests werden LLMs immer gemockt.
6. **Qualitätsgrenzen werden nicht abgesenkt**, um eine rote Pipeline grün zu machen. Das betrifft Coverage-Grenze (`80 %`), Scanner-Schwellen, das Skip-Verbot in CI und `continue-on-error`. Begründete Einzelfälle folgen strikt dem Ausnahmeverfahren in Abschnitt 4.3.

### 1.2 Verbindliche Scientific Contracts

Vor jeder Änderung am Begutachtungsablauf sind [`AGENTS.md`](../AGENTS.md), [Status & Validierung](status_und_validierung.md) und ADR-011/012 in [Entscheidungen & Offene Fragen](entscheidungen_und_offene_fragen.md) maßgeblich:

- **Keine parallelen Plattformen:** Ausschließlich `AssessmentWorkflow`, dessen ACL-/Embargo-Gate und `LLMGateway` erweitern — keinen zweiten Assessment-Store, keinen eigenen Modell-Client, kein zusätzliches Agenten-Framework und keine automatische Benotungs-Engine einführen.
- **Human-First & Embargo:** Unabhängige menschliche Erstbewertung, unveränderliche Snapshots, explizite Freigabe, `MANUAL_ONLY`, menschliche Finalentscheidung und `PA1`/`PA2`/`BA`-Trennung erhalten. Menschliche Eingaben gelangen niemals in den unabhängigen KI-Zweig. **Jede Route mit generierten Inhalten muss `released()` aufrufen.**
- **Katalog- & Freigabegrenzen:** Katalog-IDs (4/18/126) und alle 13 `MENSCH`-Fragen bleiben erhalten. `DRAFT`-Methodenprofile, Schwellenwerte, Gewichte und normative Regeln dürfen nicht ohne nachgewiesene Fachfreigabe aktiviert werden. **Sieben-Zustands-Ergebnisse dürfen niemals in alte Ja/Nein-Aggregationen eingespeist werden.**
- **Epistemische Disziplin:** Ein Zitatmatch belegt ausschließlich die Fundstelle (`OBSERVED`), niemals die Interpretation (`INFERRED`). Gegenbelege und Unsicherheit bleiben erhalten; fehlgeschlagene Suche ergibt `UNCLEAR`, Extraktionsverlust `NOT_VERIFIABLE`. Keine KI-Noten.
- **Daten & Migrationen:** Additive SQLite-Migrationen müssen bestehende Tabellenzeilen bewahren, bei Fehlern sauber zurückrollen und fallisoliert bleiben (`(case_id, ...)`-Fremdschlüssel). Niemals Datenbank-Handles in Fall-Records kopieren. Die Live-Laufzeit bleibt flüchtig (`:memory:`); SQLite-Dateitests sind keine Produktivpersistenz-Freigabe.
- **Vollständige Änderungen:** Code, Response-Modelle, gezielte Regressions-/Sicherheitstests und betroffene Dokumentations-Slots gehören in **denselben PR**. Keine Nutzerdaten zurücksetzen, nicht ungefragt pushen, deployen oder veröffentlichen.

---

## 2. Arbeitsablauf, Tests, Code-Stil und Reviews

### 2.1 Branch-, Commit- und PR-Ablauf

```bash
git switch main && git pull
git switch -c feature/<kurzbeschreibung>   # Präfixe: feature/, fix/, docs/, ci/, test/
# entwickeln, Tests und betroffene Doku-Slots im selben Branch aktualisieren
make format                                # Ruff-Autofix und Formatierung
make ci                                    # alle lokal ausführbaren Prüfungen
git push -u origin feature/<kurzbeschreibung>
gh pr create --base main                   # PR-Template ausfüllen
```

Unter Windows ohne `make` dieselben Ziele direkt über [`run_ci.py`](../infrastructure/scripts/run_ci.py) ausführen:

```powershell
.\.venv\Scripts\python.exe -m ruff check --fix .
.\.venv\Scripts\python.exe -m ruff format .
.\.venv\Scripts\python.exe infrastructure/scripts/run_ci.py ci
```

- **Kleine, thematisch geschlossene PRs** mit vollständig ausgefülltem [Pull-Request-Template](../.github/pull_request_template.md). Große Umbauten vorab im Team abstimmen.
- **Commit-Nachrichten im Imperativ**, z. B. `Add evidence validator for absence claims`.
- Ist `main` weitergelaufen, den Branch aktualisieren (`git rebase origin/main` oder „Update branch“); `thesishounds-ci-gate` muss auf dem aktuellen Stand grün sein. Nach neuen Commits verfallen vorherige Approvals.

### 2.2 Teststruktur, Windows-Temp-Regel und Coverage

| Verzeichnis | Inhalt und Abgrenzung |
|---|---|
| `tests/unit/` | Einzelne Komponenten ohne Netzwerk- oder Docker-Abhängigkeit (inkl. CI-Skript-, Workflow- und Doku-Check-Tests). |
| `tests/integration/` | Zusammenspiel: FastAPI, Streamlit-Frontend ↔ Backend, vollständige Workflows, Legacy-Python-Durchläufe A–D, Mock-Ollama über echtes HTTP, Compose-Konfiguration. |
| `tests/security/` | Datenschutz-, Embargo-, IFC-, Tool-, AgentSpec-, Budget- und Egress-Grenzen (`LOCAL_ONLY`, `released()`, DLP, Injection). |
| `tests/fixtures/` | Gemeinsame synthetische Daten, Assessment-Aufbau (`assessments.py`) und Mocks (`WorkflowProvider`, `mock_ollama.py`, vLLM-HTTP-Mock `vllm.py`). |

**Verbindliche Testregeln:**
- Neue Funktionen brauchen Tests; Bugfixes brauchen zuerst einen reproduzierenden Regressionstest; neue Sicherheitsgrenzen gehören nach `tests/security/`.
- Testmodule importieren sich nicht gegenseitig — gemeinsamer Hilfscode gehört nach `tests/fixtures/`.
- Immer `Settings(_env_file=None, ...)` verwenden, damit keine lokale `.env` in Tests einfließt.
- **Windows-Tempverzeichnis-Regel:** Streamlit- und Dokument-Fixtures benötigen unter Windows ein schreibbares OS-Tempverzeichnis außerhalb des Repositorys. Die Quellablage-Sperren gegen Speicherung im Repository dürfen dafür **niemals** aufgeweicht werden.
- **Null übersprungene Tests in CI:** In GitHub Actions lässt jeder übersprungene Test das Gate scheitern. (Hinweis: Unter lokalem Windows bleiben 7 Linux-spezifische Prozessgruppen-/Portbesitz-Tests als Skips markiert; ein lokaler Windows-Lauf ersetzt daher kein grünes Linux-Gate.)
- **Coverage-Ratchet (`fail_under = 80 %` in [`pyproject.toml`](../pyproject.toml)):** Gemessen wird kombinierte Line+Branch-Coverage über `backend/app`, `frontend` und `infrastructure/scripts`. Ausgenommen sind ausschließlich `run_ci.py`, `ci_e2e.py` und `smoke.py` (werden über `docker-build` geprüft). Der Grenzwert wird nur schrittweise erhöht, niemals abgesenkt (historische Ausgangsmessung 26.11.2026: 85,1 % > 70 %-Projektziel; aktuelle Messwerte in [Status & Validierung](status_und_validierung.md)).

### 2.3 Code-Stil, Abhängigkeiten und Review-Checkliste

- **Python & Ruff:** Python `>=3.12,<3.13` (Container pinnen `3.12.16`), Ruff `line-length = 100`, aktive Regelsätze `["E", "F", "I", "UP", "B", "ASYNC"]` ([`pyproject.toml`](../pyproject.toml)).
- **Architekturhygiene:** Keine Fachlogik in API-Routen; Agenten nutzen ausschließlich `LLMGateway`; Fehlermeldungen und Logs enthalten niemals Dokumentinhalte, Prompts oder Modellantworten.
- **Abhängigkeiten & Hash-Locks:** Neue Pakete nur nach Teamabstimmung sowie Lizenz- und Wartungsprüfung. Alle vier universellen Hash-Locks (`backend/requirements.lock`, `frontend/requirements.lock`, `requirements-dev.lock`, `requirements-security.lock`) werden per `uv pip compile --python-version 3.12 --universal --generate-hashes` neu erzeugt (exakter Befehl steht im Kopf jeder Lock-Datei). Sicherheits-Scanner bleiben in einer eigenen venv isoliert.
- **Erhöhte Prüfpflicht:** Änderungen an `config/policies.yaml`, Limits in `config/execution.yaml`, `.github/` oder Compose-Netzen erfordern eine explizite Begründung im PR und besonders sorgfältiges Zweit-Review.

**Review-Checkliste (kein Durchwinken):**
1. Fachliche Korrektheit, Randfälle und ausreichende Tests (inkl. `tests/security/` bei neuen Grenzen).
2. Verständlichkeit, saubere Trennung von API/Fachlogik und aktualisierte Doku-Slots ([Dokumentationskonzept](dokumentationskonzept.md)).
3. Datenschutz: keine echten Arbeiten, keine Inhaltslogs, kein externer Abfluss, `released()` überall gewahrt.
4. Sicherheit: Policies, Tool-Freigaben, Budgets, Timeouts, Hash-Locks.
5. Auswirkungen auf Response-Modelle, Frontend-Verträge und Compose-Varianten.

---

## 3. Vertrauliche Daten und DLP

Es dürfen **niemals** echte wissenschaftliche Arbeiten, Unternehmensinformationen, Gutachten, private Chatverläufe, Embeddings oder vertrauliche Screenshots in Git, GitHub Actions, Issues, PRs, IDE-/Coding-Assistenten oder externe Debugdienste gelangen — auch nicht in privaten Repositories oder zusammengefasster/pseudonymisierter Form. Dokumentablagen liegen immer außerhalb des Repositorys.

- **Pre-Commit & manueller Check:** `.gitignore` schützt weder bereits indexierte noch per `-f` hinzugefügte Dateien. Lokal `pre-commit install` einrichten und vor jedem Commit/Push ausführen:
  ```bash
  python infrastructure/scripts/privacy_dlp.py
  ```
- **CI-DLP & Artefakt-Canary:** Der Pflichtjob `privacy-security` führt `privacy_dlp.py` gegen den gesamten Git-Index aus; vor jedem Artefakt-Upload prüft `privacy_dlp.py artifacts` auf synthetische Leakage-Canaries.
- **Grenzen:** Lokale Hooks sind umgehbar und Pfad-DLP erkennt keine beliebigen Geheimnisse im Quelltext — Review und Secret-Scanning (Gitleaks) bleiben unverzichtbar. Die `.dockerignore`-Allowlist darf nicht aufgeweicht werden.
- **Sicherheitsvorfall:** Bereits eingecheckte vertrauliche Dateien sind ein **Security Incident** und kein normaler `.gitignore`-Nachzug — Vorgehen siehe [Sicherheit & Datenschutz](sicherheit_und_datenschutz.md).

---

## 4. CI/CD-Pipeline (abgeglichen mit `.github/workflows/ci.yml`)

Die Pipeline in [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) verarbeitet ausschließlich Quellcode, gehashte Abhängigkeiten und synthetische Daten (keine echten Arbeiten, keine Secrets, keine externen LLM-Aufrufe, keine GPU). Einziger verbindlicher Status Check für `main` ist **`thesishounds-ci-gate`**.

### 4.1 Auslöser, Concurrency und JUnit-Protokollierung

| Ereignis | Verhalten |
|---|---|
| `pull_request` auf `main` | Volle Pipeline; neue Commits im selben PR brechen veraltete Läufe ab (`cancel-in-progress: true`). |
| `push` auf `main` | Volle Pipeline je Commit; wird nicht abgebrochen. |
| `merge_group` (`checks_requested`) | Volle Pipeline für eine optionale Merge Queue. |
| `workflow_dispatch` | Manueller Start im Tab *Actions*. |

`paths-ignore` wird bewusst **nicht** eingesetzt, damit ein verpflichtender Status Check bei jedem PR meldet und keinen dauerhaften Zustand „Expected – waiting for status“ erzeugt. JUnit-Zusammenfassungen ([`ci_summary.py`](../infrastructure/scripts/ci_summary.py)) protokollieren Basiscommit, Arbeitskopie-Zustand (`CLEAN`/`MODIFIED`/`UNKNOWN`) und höchstens 20 betroffene Testfunktionen — ohne Parameter-IDs, Fehlermeldungen, Tracebacks oder aufgezeichnete Ausgaben.

### 4.2 Alle 8 Pflichtjobs und `thesishounds-ci-gate`

```mermaid
flowchart LR
    Q[code-quality]
    U[unit-tests]
    I[integration-tests]
    S[security]
    P[privacy-security]
    C[coverage]
    DV[docker-validation]
    DB[docker-build]
    G{{thesishounds-ci-gate}}
    U --> C
    I --> C
    S --> C
    DV --> DB
    Q --> G
    U --> G
    I --> G
    S --> G
    P --> G
    C --> G
    DV --> G
    DB --> G
```

| Job (`ubuntu-24.04`) | Exakter Prüfumfang laut `.github/workflows/ci.yml` | Blockiert bei |
|---|---|---|
| **1. `code-quality`** | `ruff check . --output-format=github`, `ruff format --check --diff .`, `python -m compileall -q backend frontend infrastructure tests`, **`python infrastructure/scripts/check_documentation.py`** (alle Git-verwalteten `*.md`-Links & Abschnittsanker). | Jedem Lint-, Format-, Syntax-, Link-, Anker- oder Inventarfehler. |
| **2. `unit-tests`** | `npm ci --prefix infrastructure/citeproc --ignore-scripts --no-audit --no-fund`; `pytest tests/unit --cov` (gemockte Provider); `ci_summary.py junit`; `privacy_dlp.py artifacts`. | Fehlschlag, Fehler, 0 Tests, **Skip** oder Canary-Fund. |
| **3. `integration-tests`** | `pytest tests/integration --cov`: API, Control-API, Streamlit-Frontend ↔ Backend, **Legacy-Python-Durchläufe A–D (direkt in Python ohne LangGraph, ADR-012)**, Konflikte, Timeouts, Abbruch, fehlende Modelle, Compose-Netzisolation, Backend ↔ Mock-Ollama über echtes HTTP ([`mock_ollama.py`](../tests/fixtures/mock_ollama.py)); `ci_summary.py junit`; Canary-Check. | Wie oben. |
| **4. `security`** | Voller Git-Checkout (`fetch-depth: 0`); `pytest tests/security --cov`; isolierte Scanner-venv aus `requirements-security.lock`; **Bandit 1.9.4**; **`pip-audit 2.10.1 --strict --disable-pip --require-hashes`** über alle 4 Locks; **`npm audit`** (`infrastructure/citeproc`, `--package-lock-only --omit=dev --audit-level=low`); **Gitleaks 8.30.1** (SHA-256-geprüft, gesamte Historie, `--redact`); Summaries & Canary-Check. | Jedem Testfehler, Bandit ≥ MEDIUM/MEDIUM, jeder Python-CVE, npm-Advisory ≥ LOW oder jedem Secret. |
| **5. `privacy-security`** | `privacy_dlp.py` (Git-Index); `pytest tests/security` (`junit-privacy.xml`); `ci_summary.py junit`; **5 Offline-Benchmarks** (`app.evaluation.privacy_lab`, `app.evaluation.academic_benchmark`, **`app.evaluation.injection_benchmark`**, **`app.evaluation.lab --all-variations --repeats 1`**, **`app.evaluation.lab --all-ablations --repeats 1`**); Canary-Check. | Verbotenem Pfad im Index, fehlenden/fehlgeschlagenen/übersprungenen Tests oder Benchmark-/Canary-Fehler. |
| **6. `coverage`** | `needs: [unit-tests, integration-tests, security]`, `if: !cancelled()`; kombiniert alle 3 `.coverage`-Dateien, erzeugt XML + HTML + Terminalreport und prüft `fail_under = 80` (`pyproject.toml`); Canary-Check. | Fehlender Suite-Coverage oder Unterschreitung von `80 %`. |
| **7. `docker-validation`** | `docker compose config --quiet` (CPU, GPU, Provisioning, CI-Mock); **[`validate_docker.py`](../infrastructure/scripts/validate_docker.py) prüft statisch alle 9 Varianten** (`cpu`, `gpu`, `provision`, `ci-mock`, `university`, `grobid`, `scientific-sync`, `vllm`, **`magnitude`**); `docker buildx build --check` für `backend/Dockerfile`, `frontend/Dockerfile` und `infrastructure/ollama/Dockerfile`. | Ungültiger Compose-Konfiguration, Regelverstoß oder Dockerfile-Lint-Fehler. |
| **8. `docker-build`** | `needs: [docker-validation]`; `docker compose build --pull`; **Trivy 0.76.2** (SHA-256-geprüft) auf `backend`, `frontend`, `ollama`; **Runtime-Smoke 1** (Standard-Mocks, Non-Root, `/health`, `/api/v1/status`); **Runtime-Smoke 2** ([`compose.ci.yaml`](../compose.ci.yaml) Mock-LLM + [`ci_e2e.py`](../infrastructure/scripts/ci_e2e.py) + `infrastructure/security/scripts/network_acceptance.py`); Cleanup; Summaries & Canary-Check. | Buildfehler, Trivy-Befund über Schwelle, fehlgeschlagenem Smoke-/E2E-/Netz-Check. |
| **9. `thesishounds-ci-gate`** | `needs` auf alle 8 Pflichtjobs, `if: always()`; lädt alle 5 Pflicht-Berichtsartefakte (`unit`, `integration`, `security`, `coverage`, `privacy-security`) und führt `ci_summary.py gate` aus. | Jedem nicht-erfolgreichen Pflichtjob, fehlendem Bericht, 0 Tests, Fehlern oder **übersprungenen Tests**. |

**Härtung & Selbstschutz der Workflow-Datei:** `tests/unit/test_ci_workflow.py` und `tests/unit/test_ci_scripts.py` erzwingen automatisch: Top-Level `permissions: {}`, jeder Job maximal `contents: read`, `persist-credentials: false`, kein `continue-on-error`, kein `pull_request_target`, keine Secrets, alle Dritt-Actions auf Commit-SHAs gepinnt (`checkout@v7.0.1`, `upload-artifact@v7.0.2`, `download-artifact@v8.0.2`), Telemetrie deaktiviert (`STREAMLIT_BROWSER_GATHER_USAGE_STATS=false`, `LANGSMITH_TRACING=false`, `LANGCHAIN_TRACING_V2=false`, `OTEL_SDK_DISABLED=true`) sowie Vollständigkeit von `MANDATORY_JOBS` gegen `needs`.

### 4.3 Sicherheitsschwellen, Ausnahmen und Versionspflege

| Werkzeug | Prüfumfang | Blockierende Schwelle | Nur Bericht |
|---|---|---|---|
| **Bandit 1.9.4** | `backend/app`, `frontend`, `infrastructure/scripts`, `infrastructure/security/scripts` | Severity ≥ MEDIUM **und** Confidence ≥ MEDIUM | Vollbericht inkl. LOW als JSON |
| **`pip-audit 2.10.1`** | Alle 4 Hash-Locks (`--strict --disable-pip --require-hashes`) | **Jede** bekannte Schwachstelle | – |
| **`npm audit`** | Gepinnter optionaler `infrastructure/citeproc`-Teilbaum (`--omit=dev`) | Advisory ab **LOW** | – |
| **Gitleaks 8.30.1** | Gesamte Git-Historie (`--redact`) | **Jedes** erkannte Secret | – |
| **Trivy 0.76.2** | Gebaute Images (OS- & Python-Pakete, `--ignore-unfixed`) | Backend/Frontend: **HIGH + CRITICAL** mit Fix; Ollama (Upstream): **CRITICAL** mit Fix | Alle Schweregrade als JSON |
| **Sicherheitstests** | `tests/security/` | Jeder Fehlschlag oder Skip | – |

*Hinweis zu OS-Paketen (`CVE-2025-6020`):* `backend/Dockerfile` und `frontend/Dockerfile` führen beim Imagebau `apt-get update && apt-get upgrade` durch (und entfernen APT-Listen in derselben Schicht), damit korrigierte Debian-Bookworm-Pakete sofort greifen. Ein Trivy-Fix erfordert stets einen frischen Imagebau (`docker compose build --pull --no-cache backend frontend`), nicht das bloße Wiederholen des Gate-Jobs.

**Ausnahmeverfahren (strikt begrenzt):** Ausnahmen sind nur einzeln, begründet, befristet und per PR-Review zulässig — pauschale Ausnahmen für ganze Schweregrade, Pakete oder Images sind verboten:
- **Trivy:** Eintrag in [`.trivyignore`](../.trivyignore) mit Kommentar (Image, Paket, Begründung, PR) und Ablaufdatum `exp:JJJJ-MM-TT`. *Aktueller Stand: `.trivyignore` enthält **0** CVE-Ausnahmen.*
- **`pip-audit`:** `--ignore-vuln <ID>` im Workflow und in `run_ci.py` mit Kommentar und Ablaufdatum. `pip-audit` prüft das Ablaufdatum nicht selbst. *Aktueller Stand: **1** Ausnahme:* `CVE-2026-137940` (`pillow 13.0.0`, über Streamlit), befristet bis 31.01.2027. Die Lücke betrifft nur `ImageMath`, das weder im Projekt noch in einem anderen installierten Paket verwendet wird; eine korrigierte Version gibt es noch nicht (Stand 23.12.2026).
- **Bandit:** `# nosec BXXX - Begründung` direkt an der Zeile, niemals ohne konkrete Regel-ID. *Aktueller Stand: punktuelle, begründete Infrastruktur-/CI-Marker.*
- **Gitleaks:** Zwei synthetische öffentliche DBLP-IDs in XML-Testfixtures tragen begründete Inline-Marker (`gitleaks:allow`; keine Zugangsdaten, keine globale Ausnahme).

**Gepinnte Versionen aktualisieren:** (1) Changelog & Security Advisories prüfen → (2) Tag-Commit per `git ls-remote https://github.com/<owner>/<action>.git "refs/tags/<tag>^{}"` ermitteln → (3) SHA + `# vX.Y.Z`-Kommentar eintragen → (4) für Gitleaks/Trivy Version und `*_SHA256` aus offizieller `checksums.txt` übernehmen → (5) Python-Locks per `uv pip compile ... --generate-hashes` neu erzeugen.

### 4.4 CI-Artefakte (alle 6 Artefakte, 14 Tage Aufbewahrung)

Alle Artefakte werden **14 Tage** gespeichert (`RETENTION_DAYS: 14`) und nur nach bestandener Canary-Prüfung (`privacy_dlp.py artifacts`) hochgeladen:

| Artefakt | Enthaltene Dateien | Erzeugender Job |
|---|---|---|
| `unit-test-report` | `junit-unit.xml`, `coverage/unit.coverage` | `unit-tests` |
| `integration-test-report` | `junit-integration.xml`, `coverage/integration.coverage` | `integration-tests` |
| `security-scan-report` | `junit-security.xml`, `coverage/security.coverage`, `bandit.json`, `pip-audit.json`, `gitleaks.json` | `security` |
| **`privacy-security-report`** | `junit-privacy.xml`, `injection-benchmark.json` | `privacy-security` |
| `coverage-report` | `coverage.xml`, `coverage/html/` | `coverage` |
| `docker-scan-report` | `trivy-backend.json`, `trivy-frontend.json`, `trivy-ollama.json` | `docker-build` |

### 4.5 GitHub Ruleset für `main` (`main-protection`)

> **Aktivierungsstatus:** Die Konfiguration [`infrastructure/scripts/github_ruleset.json`](../infrastructure/scripts/github_ruleset.json) ist im Repository vorbereitet; **ihre tatsächliche Remote-Aktivierung auf GitHub ist nicht verifiziert**. Die Workflow-Datei allein schützt `main` nicht.

| Schutzziel | Konfiguration in `github_ruleset.json` |
|---|---|
| Zielbranch & kein Admin-Bypass | `target: branch`, `~DEFAULT_BRANCH`, `enforcement: active`, `bypass_actors: []` |
| Kein Löschen, keine Force-Pushes | `deletion`, `non_fast_forward` |
| PR & Review-Pflicht | `pull_request`: `required_approving_review_count: 1`, `require_last_push_approval: true`, `dismiss_stale_reviews_on_push: true`, `required_review_thread_resolution: true` |
| Verbindlicher Status Check aktuell | `required_status_checks`: `strict_required_status_checks_policy: true`, Context `thesishounds-ci-gate`, `integration_id: 15368` (nur GitHub Actions) |

**Einrichtung per GitHub CLI (Repository-Admin; erst nachdem der Workflow einmal auf `main` lief):**
```bash
gh auth login
gh api repos/HerrBubimann/ThesisHounds/rulesets
gh api repos/HerrBubimann/ThesisHounds/branches/main/protection
gh api repos/HerrBubimann/ThesisHounds/rulesets --method POST \
  --input infrastructure/scripts/github_ruleset.json
```

**Manuelle Web-UI-Einrichtung:** *Settings → Rules → Rulesets → New ruleset → New branch ruleset*: Name `main-protection`, Enforcement **Active**, Bypass **leer**, Target **Include default branch**, **Restrict deletions**, **Block force pushes**, **Require a pull request before merging** (1 Approval, *Dismiss stale approvals*, *Require approval of most recent push*, *Require conversation resolution*), **Require status checks to pass** + **Require branches to be up to date** → `thesishounds-ci-gate` (Quelle **GitHub Actions**). Optional unter *General → Pull Requests*: *Automatically delete head branches*.

**Canary-Abnahmetest nach Aktivierung (niemals mergen!):**
Branch `test/merge-protection` erstellen, kurzzeitigen fehlschlagenden Test `tests/unit/test_merge_protection_canary.py` (`assert False`) als Draft-PR öffnen → prüfen, dass `thesishounds-ci-gate` rot ist und Merge blockiert bleibt → Test auf `assert True` ändern → prüfen, dass ohne Zweit-Approval weiter blockiert wird → nach Nachweis PR schließen **ohne Merge** (`gh pr close --delete-branch`) und Ergebnis mit Datum in [Status & Validierung](status_und_validierung.md) festhalten.

### 4.6 Vergleich `run_ci.py ci` vs. Remote GitHub Actions & Fehlerbehebung

Das lokale Hilfsskript [`infrastructure/scripts/run_ci.py`](../infrastructure/scripts/run_ci.py) (`make ci`) deckt die zentralen lokalen Prüfungen ab, **ersetzt aber nicht den vollständigen Remote-CI-Lauf**:

| Prüfschritt | `run_ci.py ci` lokal | Remote GitHub Actions (`ci.yml`) |
|---|---|---|
| Ruff Lint, Format, `compileall`, `check_documentation.py` | **Ja** (`lint` + `format-check`) | **Ja** (`code-quality`) |
| Unit / Integration / Security Tests & Coverage ≥ 80 % | **Ja** (`coverage` — unter Windows 7 Linux-Skips!) | **Ja** (`ubuntu-24.04`, **0 Skips erzwungen**) |
| Bandit & `pip-audit` (isolierte Scanner-venv) | **Ja** (`security`) | **Ja** (`security`) |
| **Gitleaks** | **Optional** (`SKIPPED`, falls Binary nicht im `PATH`) | **Pflicht** (SHA-256-verifiziertes Binary) |
| **`validate_docker.py` (9 Varianten) & BuildKit-Check** | **Optional** (`SKIPPED`, falls Compose/Docker fehlt) | **Pflicht** (`docker-validation`) |
| **Trivy Image-Scan** | **Nein (kein `run_ci.py`-Ziel)** | **Pflicht** (`docker-build`) |
| **Docker Build & Runtime-Smoke (`ci_e2e.py`, `network_acceptance.py`)** | Nur separat via `run_ci.py docker-smoke` (ohne `network_acceptance.py`) | **Pflicht** (`docker-build`) |
| **`privacy-security`-Benchmarks (5×), `privacy_dlp.py` & Canary-Scan** | **Nein** (separat ausführen) | **Pflicht** (`privacy-security` + alle Upload-Jobs) |
| **`npm audit` (`infrastructure/citeproc`)** | **Nein** (separat ausführen) | **Pflicht** (`security`) |
| **Linux-Gate `thesishounds-ci-gate` & Ruleset** | **Nein** | **Pflicht** |

**Schnelle Fehlerbehebung:**

| Symptom | Ursache und Abhilfe |
|---|---|
| `code-quality` rot | Lokal `make format`, dann `make lint` (prüft auch `check_documentation.py`). |
| Test lokal grün, in CI rot | Lokale `.env` gelesen (`Settings(_env_file=None, ...)`) oder Docker-/Pfadabhängigkeit prüfen. |
| „skipped (not allowed in CI)“ | Ursache beheben, statt Skip zu verstecken; CI-Gate lehnt jeden Skip ab. |
| `coverage` rot | Tests für neuen Code ergänzen; `reports/coverage/html/index.html` zeigt ungedeckte Zweige. |
| `pip-audit`-Befund | Paket anheben und Lock neu erzeugen; ohne Fix nur befristete Ausnahme (Abschnitt 4.3). |
| Gitleaks-Befund | Secret sofort **widerrufen/rotieren**, danach aus der Git-Historie entfernen. |
| Trivy-Befund | Basis-Image oder Paket aktualisieren und frisch bauen (`--pull --no-cache`). |
| Gate rot trotz grüner Jobs | Fehlender Bericht oder übersprungener Test — Gate-Summary nennt die genaue Ursache. |
| Check „Expected – waiting“ im PR | Workflow startete nicht (z. B. YAML-Fehler in `ci.yml`) — Tab *Actions* prüfen. |
