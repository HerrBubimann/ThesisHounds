# ThesisHounds

[![CI](https://github.com/HerrBubimann/ThesisHounds/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HerrBubimann/ThesisHounds/actions/workflows/ci.yml)

Lokale Entwicklungsbasis für die unabhängige, evidenzbasierte Zweitbegutachtung von
Praxis- und Bachelorarbeiten (PA1, PA2, BA) an der DHBW Mosbach. Softwareversion **0.2.0**,
Dokumentations-Ground-Truth **20.12.2026** (konsolidiertes Zielkonzept: **Gesamtkonzept v1.3**).

Standard sind synthetische Dokumente und Mock-Inferenz. Ein gesondert konfigurierter Pilot
kann geprüfte öffentliche PDFs und freigegebene lokale Modellartefakte nutzen. Vertrauliche
Arbeiten und produktiver Hochschulbetrieb bleiben bis zur Erfüllung aller Freigaben gesperrt.

## Einfach erklärt: Was ThesisHounds macht (und was nicht)

ThesisHounds unterstützt Gutachtende dabei, Schwachstellen, Stärken und Belegstellen in einer
wissenschaftlichen Arbeit systematisch zu prüfen — **ohne dass die KI das Urteil vorwegnimmt**:

1. **Mensch zuerst (Human-First & Embargo):** Die Gutachter:in liest die Arbeit und hält zuerst
   eine eigene, unabhängige Erstbewertung fest. Für PA1/PA2/BA kann eine betreiberfreigegebene
   synthetische oder öffentliche PDF hochgeladen werden; Seitenfortschritt und Vorschau werden
   vor der ausdrücklich bestätigten Übernahme geprüft. Die KI erhält niemals menschliche
   Bewertungen, und der Server sperrt alle KI-Ergebnisse (`released()`), bis die Erstbewertung
   eingefroren und der Vergleich ausdrücklich freigegeben wurde.
2. **Beleg statt Behauptung:** Eine übereinstimmende Textstelle beweist nur den Fundort, keine
   fachliche Wahrheit. Gegenbelege, Unsicherheiten und fehlende Extraktionsqualität
   (`NOT_VERIFIABLE` ≠ Mangel) bleiben sichtbar.
3. **Keine KI-Noten, volle Hoheit beim Menschen:** Nur Menschen entscheiden über jeden Befund,
   bearbeiten den Gutachtenentwurf, vergeben Noten und finalisieren. Im Modus `MANUAL_ONLY`
   läuft der gesamte Ablauf komplett ohne KI-Jobs und Modellaufrufe.

Lokale JSON-/YAML-/PDF-/DOCX-Vorschauen und der optionale PDF-/DOCX-Katalogentwurf
automatisieren keine Bewertung. Neues Feedback bleibt im menschlichen Zweig und gelangt
nicht in den KI-Kontext. Neue Fälle aus dem Assistenten verwenden `AI_ASSISTED` ohne
Modusauswahl; `MANUAL_ONLY` bleibt für bestehende Fälle und den API-Vertrag erhalten.
Der Export ist ein deterministischer Entwurf (HTML-Druckansicht, TXT oder Markdown).

## Zielbild (Gesamtkonzept v1.3) vs. aktueller Lieferstand (IST)

```mermaid
flowchart LR
  UI[Streamlit Cockpit] --> API[FastAPI · ACL & Embargo]
  API --> WF[AssessmentWorkflow]
  WF --> Human[Unabhängige menschliche Erstbewertung]
  WF --> SEM[Shared Evidence Model · SQLite RAM]
  SEM --> S12[Lokale Prüfmodule · Zielbild: Schicht 1 & 2]
  S12 --> Gates[Qualitätsfilter · IST: V1–V5 / Zielbild: 3 Gates]
  Gates --> Gate{Serverseitige Freigabe}
  Human --> Gate
  Gate --> Ev[Evidenz & Gegenbelege zuerst]
  Ev --> Dec[Human Decision Ledger & Entwurf]
  WF -->|MANUAL_ONLY| Dec
```

| Bereich | Aktueller Code-Stand (IST · 20.12.2026) | Zielbild (Gesamtkonzept v1.3 SOLL) |
|---|---|---|
| **Workflow & Schutz** | Human-First, unveränderliche Snapshots, `released()`-Embargo, `MANUAL_ONLY`; optionales Prüferfeedback wird eingefroren und bleibt aus dem KI-Kontext ausgeschlossen | Identischer Kern + Betreuer-Preset & vollständige Entitäts-Schutzschicht |
| **Evidenz & Katalog** | Versionierter Evidenzgraph in SQLite `:memory:`, 4/18/126-Katalog (`13 HUMAN_REQUIRED`, `113 BLOCKED_APPROVAL`), 11 `DRAFT`-Methodenprofile; optionaler PDF-/DOCX-Katalogentwurf ohne Modell, mit exakter Zuordnung und unveränderten IDs | Shared Evidence Model + `research_core`, Palleduhn-v0.2.0-Overlay (`!`/Stil/`?`), 13 Methodenprofile |
| **Prüfung & Filter** | Lokale Prüfmodule, 10-Stufen-Quality-Gate, V1–V5-Protokoll, extraktive Synthese (Panel & externe DB aus) | Schicht 1 (126 Fragen + Standardregel) & Schicht 2 (4 Spuren / 9 Agenten) → 3 Gates (Hard / Skeptiker / Synthese) |
| **Cockpit & PDF** | Betreibergebundener PDF-Upload für PA1/PA2/BA mit begrenztem Worker, Seitenfortschritt, Vorschau, Hashbestätigung und Lösch-/TTL-Grenzen; regelbasierter Studiengang-/Jahrgangsvorschlag ohne OCR | Vollständige Dokumentgeometrie, PDF-Box-Sync & visuelle Abnahme |
| **Entscheidung & Export** | Neutral-Evidence-First-Cockpit, opt-in Delta, Hash-Ledger, deterministischer Entwurf (HTML-Druck/PDF, TXT, MD) | Zusätzlich 4 Spezial-Tabs & optionaler KI-Fließtext nach menschlicher Entscheidung |
| **Inferenz & Betrieb** | In-Process-Mock (Default); optionale PUBLIC-Piloten für Ollama, vLLM & Magnitude; flüchtiges `:memory:` | Lokale SCRUM-21-Kandidaten (noch ungemessen/unbestätigt); persistente Hochschul-IT-Abnahme offen |

Vollständiger Abgleich und Grenzen: [Gesamtkonzept v1.3](docs/gesamtkonzept.md) ·
[Interaktiver Workflow](docs/gesamtkonzept_workflow.html) ·
[Status, Validierung & Traceability](docs/status_und_validierung.md).

## Schnellstart

Voraussetzungen: Docker mit Linux-Containern und Compose oder für native Entwicklung
Python 3.12 und Git. Abhängigkeiten werden ausschließlich über Hash-Locks installiert.

```powershell
# Option A: Docker (Mock-LLM)
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item .env.example .env }
docker compose build backend frontend
docker compose -f compose.yaml -f compose.ci.yaml up -d --no-build --pull never --wait --wait-timeout 180
# Oberfläche: http://localhost:8501  |  Beenden: docker compose -f compose.yaml -f compose.ci.yaml down
```

Unter Linux/macOS für die erste Zeile `test -f .env || cp .env.example .env` verwenden.

```powershell
# Option B: Nativ entwickeln & starten (Mock-Modus)
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.lock
.\.venv\Scripts\python.exe infrastructure/scripts/run_dev.py --open
```

Alle lokalen Prüfungen: `.\.venv\Scripts\python.exe infrastructure/scripts/run_ci.py ci`
(POSIX: `.venv/bin/python`). Details zu Setup, Compose-Varianten, Piloten und DHBW-HPC stehen in
[docs/setup_und_betrieb.md](docs/setup_und_betrieb.md); tatsächliche Testnachweise und blockierte
Gates stehen ausschließlich in [docs/status_und_validierung.md](docs/status_und_validierung.md).

## Zentrale Dokumentation (`docs/`)

Jede Frage hat genau **eine** zuständige Ground-Truth-Datei im [Dokumentationsindex](docs/README.md):

| Thema | Zuständige Datei |
|---|---|
| Zentrales **Gesamtkonzept v1.3** & IST/SOLL-Abgleich | [docs/gesamtkonzept.md](docs/gesamtkonzept.md) · [interaktiver Workflow](docs/gesamtkonzept_workflow.html) |
| Technische Architektur, Verträge, Frontend & REST-API | [docs/architektur_und_vertraege.md](docs/architektur_und_vertraege.md) |
| DHBW Mosbach Quellen, Profile & 4/18/126-Katalog | [docs/dhbw_und_katalog.md](docs/dhbw_und_katalog.md) |
| Sicherheit, Datenschutz, Recht, Risiken & Go-Live-Blocker | [docs/sicherheit_und_datenschutz.md](docs/sicherheit_und_datenschutz.md) |
| Setup, Docker (9 Varianten), Model Serving & HPC | [docs/setup_und_betrieb.md](docs/setup_und_betrieb.md) |
| Entwicklungsregeln, CI/CD & GitHub-Ruleset | [docs/entwicklung_und_ci.md](docs/entwicklung_und_ci.md) · [AGENTS.md](AGENTS.md) |
| Aktueller Lieferstand (IST), Validierung & Traceability | [docs/status_und_validierung.md](docs/status_und_validierung.md) |
| Architekturentscheidungen (ADR-001–012) & Offene Fragen | [docs/entscheidungen_und_offene_fragen.md](docs/entscheidungen_und_offene_fragen.md) |
| Evaluation, Studienpläne & Wissenschaftliche Grundlagen | [docs/evaluation_und_forschung.md](docs/evaluation_und_forschung.md) |
| **Dokumentationskonzept (Anti-Chaos-Regeln)** & Historie | [docs/dokumentationskonzept.md](docs/dokumentationskonzept.md) · [CHANGELOG.md](CHANGELOG.md) |
