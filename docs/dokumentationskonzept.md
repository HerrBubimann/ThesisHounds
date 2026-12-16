# Dokumentationskonzept (Anti-Chaos-Governance)

> **Verbindliche Dokumentationsregel ab 16.12.2026** für das gesamte ThesisHounds-Team **und alle KI-Coding-Agenten**.
> Dieses Dokument verhindert dauerhaft, dass erneut parallele Konzepte, widersprüchliche Statusberichte, tote Links oder HTML-Wildwuchs entstehen.
> Einstiegsindex: [`docs/README.md`](README.md) · Agenten-Regeln: [`AGENTS.md`](../AGENTS.md) · Entwicklungsablauf: [Entwicklung & CI](entwicklung_und_ci.md).

---

## 1. Warum das Chaos entstanden ist (Root-Cause-Analyse)

Vor der Konsolidierung vom 16.12.2026 war die Dokumentation auf über 150 (nach erster Bereinigung noch 109) Markdown-Dateien und 7 konkurrierende HTML-Dateien angewachsen. Die Analyse zeigte fünf konkrete strukturelle Ursachen:

1. **Iterations- und Chat-Berichte statt Pflege bestehender Dateien:** Für nahezu jeden Sprint, jedes Audit und jedes Refactoring wurden neue Einzeldateien angelegt (z. B. separate Status-, Gap- und Zwischenberichte). Ältere Stände blieben liegen, während neue Änderungen an anderer Stelle dokumentiert wurden.
2. **Parallele Konzept-Varianten ohne verbindlichen Master:** Neben dem abgestimmten Zielkonzept (Florian v1.3) entstanden konkurrierende Entwürfe (u. a. ein ohne Repo-Zugriff geschriebener 2.0-Blind-Entwurf und ältere 10-Agenten-Skizzen). Dadurch widersprachen sich Dateien bei Verifikation (3 Gates vs. V1–V5), Methodenzahl (13 vs. 11) und Orchestrierung.
3. **HTML-Wildwuchs (7 konkurrierende Dateien):** Pitch-Decks, veraltete Flowcharts, ein defekter Index mit Links auf bereits gelöschte Dateien und zwei konkurrierende Workflow-Atlanten lagen gleichzeitig im Repository.
4. **Vermischung von SOLL, IST, Messbeleg und Freigabe:** Zielvorstellungen, tatsächlicher Code-Stand, veraltete Testzahlen (940 vs. 1.351 vs. 1.551 Tests in verschiedenen Dateien) und offene Stakeholder-Wünsche standen gemischt in denselben Dokumenten — so überlebte z. B. die falsche Aussage eines aktiven LangGraph-Pfads nach dessen Entfernung durch ADR-012.
5. **Ungebremstes Anlegen neuer Dateien durch KI-Agenten:** Ohne feste Dateistruktur und explizite Verbote erzeugten Coding-Assistenten für Analysen, Pläne und Zusammenfassungen immer wieder neue Markdown- und HTML-Dateien im Repository.

---

## 2. Die 6 Eisernen Dokumentationsregeln („Ground-Truth-Gesetz“)

### Regel 1 — Ein Ort, feste Themen-Slots (Fixed-Slot-Architektur)

Alle Projektdokumentation liegt **flach** im Verzeichnis `docs/` in genau **12 kanonischen Slots** (ergänzt um die drei Wurzeldateien [`README.md`](../README.md), [`AGENTS.md`](../AGENTS.md) und [`CHANGELOG.md`](../CHANGELOG.md) sowie maschinenlesbare Live-Konfigurations-/Katalogdateien außerhalb von `docs/`):

| # | Kanonischer Slot (`docs/`) | Einzige verbindliche Zuständigkeit | Ebene |
|---:|---|---|---|
| **1** | [`README.md`](README.md) | Master-Index und Wegweiser über alle 12 Slots | Navigation |
| **2** | [`gesamtkonzept.md`](gesamtkonzept.md) | Verbindliches Zielbild (SOLL, verankert auf Florian v1.3) inkl. IST-vs.-SOLL-Abgleich | **SOLL** |
| **3** | [`gesamtkonzept_workflow.html`](gesamtkonzept_workflow.html) | Einzige interaktive Workflow-Visualisierung (offline- & CSP-konform) | **SOLL** |
| **4** | [`architektur_und_vertraege.md`](architektur_und_vertraege.md) | Implementierte Systemarchitektur, API-/Datenverträge, Embargo, Ledger, Kontext & Methoden | **IST** |
| **5** | [`dhbw_und_katalog.md`](dhbw_und_katalog.md) | DHBW-Mosbach-Quellenstände (SHA-256), Profile und 4/18/126-Prüffragenkatalog | **IST / Fach** |
| **6** | [`sicherheit_und_datenschutz.md`](sicherheit_und_datenschutz.md) | Sicherheitsarchitektur, Bedrohungsmodell, DLP, Rechtsgrundlagen, Incident Response & Produktionssperren | **IST / Grenze** |
| **7** | [`setup_und_betrieb.md`](setup_und_betrieb.md) | Installation, Docker/Compose, lokaler Start, Modell-Provisionierung, Ollama/vLLM/Magnitude/HPC & Uni-Betrieb | **IST / Betrieb** |
| **8** | [`entwicklung_und_ci.md`](entwicklung_und_ci.md) | Entwicklungsregeln, Scientific Contracts, Tests, CI/CD-Pipeline, Schwellen & Merge-Schutz | **IST / Prozess** |
| **9** | [`status_und_validierung.md`](status_und_validierung.md) | Aktueller Lieferstand (IST), Roadmap P0–P4, tatsächlich ausgeführte Testläufe & Traceability | **IST + BELEG** |
| **10** | [`entscheidungen_und_offene_fragen.md`](entscheidungen_und_offene_fragen.md) | Alle Architekturentscheidungen (ADR-001 ff.) sowie alle offenen fachlichen/rechtlichen/technischen Fragen | **ENTSCHEIDUNG** |
| **11** | [`evaluation_und_forschung.md`](evaluation_und_forschung.md) | Evaluationsmethodik, Metriken, Benchmark-/Studienplan, Literatur- & Framework-Vergleich | **IST / Methode** |
| **12** | [`dokumentationskonzept.md`](dokumentationskonzept.md) | Diese Dokumentations-Governance (Anti-Chaos-Regeln, Pflege-Workflow, CI-Absicherung) | **Governance** |

**Strikte Verbote & einzige erlaubte Ausnahme (`docs/berichte/`):**
- Genau **ein** nicht-normativer Arbeitsordner ist erlaubt: [`docs/berichte/`](berichte/README.md) für temporäre Meeting-Notizen, Brainstorming-Auswertungen, einmalige Analysen und Zwischenberichte (Pflicht-Schema `YYYY-MM-DD_kurztitel.md`, 2-Zeilen-Statuskopf, **kein Ground-Truth-Status**, keine HTML-Workflows, keine Unterordner, Aufräumpflicht nach Meilenstein).
- Keine weiteren Unterordner unter `docs/` (kein `docs/architecture/`, `docs/decisions/`, `docs/sprint_XY/`).
- Keine neuen Top-Level-Doku-Ordner im Repository (wie frühere Entwurfsordner).
- In den 12 Ground-Truth-Slots direkt in `docs/`: keine Versions- oder Berichtsnamen wie `*_v2.md`, `*_neu.md`, `*_alt.md`, `*_bericht.md`, `*_analyse.md`, `*_audit.md`.

### Regel 2 — Update statt Neu-Anlage („Modify, Never Proliferate“)

Jede Änderung am System — neues Feature, Bugfix, Architekturentscheidung, Messlauf oder Stakeholder-Antwort — **aktualisiert immer den zuständigen Slot** aus Regel 1.
Ein 13. Dokument in `docs/` ist nur nach **ausdrücklichem Team-Beschluss**, einem neuen ADR-Eintrag in [`entscheidungen_und_offene_fragen.md`](entscheidungen_und_offene_fragen.md) und gleichzeitiger Aktualisierung von [`docs/README.md`](README.md) und dieser Datei zulässig.

### Regel 3 — Strikte 4-Ebenen-Trennung (Keine Vermischung!)

Keine Aussage darf ihren Status verwischen. Jede Information gehört genau in eine der vier Ebenen:

| Ebene | Frage, die sie beantwortet | Verbindlicher Ort | Verbotene Vermischung |
|---|---|---|---|
| **1 · SOLL (Zielbild)** | *Was wollen wir fachlich und architektonisch erreichen?* | [`gesamtkonzept.md`](gesamtkonzept.md) + [`gesamtkonzept_workflow.html`](gesamtkonzept_workflow.html) | Darf niemals als bereits implementiert oder freigegeben formuliert werden. |
| **2 · IST (Code-Realität)** | *Was läuft heute nachweislich im Repository und wo liegen die Grenzen?* | [`status_und_validierung.md`](status_und_validierung.md) (Abschn. 1) + [`architektur_und_vertraege.md`](architektur_und_vertraege.md) | Darf keine Wunschfunktionen ohne Code-Basis enthalten. |
| **3 · BELEG (Validierung)** | *Was wurde wann, womit und mit welchem Ergebnis wirklich geprüft?* | [`status_und_validierung.md`](status_und_validierung.md) (Abschn. 2) | Keine Schätzungen, keine Zielwerte, keine Mocktests als Real-/GPU-/Fachabnahme. |
| **4 · ENTSCHEIDUNG** | *Warum wurde etwas entschieden und welche Freigaben fehlen noch?* | [`entscheidungen_und_offene_fragen.md`](entscheidungen_und_offene_fragen.md) | ADRs werden angehängt (keine Einzeldateien). Tests/Doku erteilen niemals Fachfreigaben. |

### Regel 4 — Ein einziger visueller Workflow (Single-HTML-Regel)

Im gesamten Repository existiert genau **eine** HTML-Datei: [`docs/gesamtkonzept_workflow.html`](gesamtkonzept_workflow.html).
- Sie muss vollständig **offline- und CSP-konform** bleiben (**0 externe Schriftarten, CDNs, Skripte oder Bilder**).
- Pitch-Decks, Folien, Zwischenstände, Prototyp-Mockups oder Experiment-HTMLs gehören **nicht** ins Git-Repository, sondern in externe Team-Ablagen (z. B. Hochschul-Cloud oder Release-Artefakte außerhalb des Code-Branches).

### Regel 5 — Lebenszyklus und Aufräumpflicht

Jeder dokumentierte Inhalt befindet sich eindeutig in einem von drei Zuständen:
- **`ENTWURF`:** Vorschlag oder unbestätigtes Zielbild (klar gekennzeichnet, noch nicht freigegeben).
- **`AKTIV`:** Verbindlicher Konsens (SOLL) oder aktuell im Code vorhandener Stand (IST).
- **`ERSETZT`:** Überholt — bleibt nicht als parallele Datei liegen!

**Aufräumpflicht:** Sobald ein Entwurf umgesetzt oder verworfen wurde, wird das Ergebnis **im selben PR** in den zuständigen Slot eingearbeitet und veralteter Text entfernt (bei historischen Architekturentscheidungen genügt der kurze Statusvermerk `ERSETZT durch ADR-XXX` im ADR-Register). Relevante Meilensteine werden in **2–4 knappen Stichpunkten** in [`CHANGELOG.md`](../CHANGELOG.md) festgehalten. Temporäre Arbeitsnotizen, Audit-Skripte oder Zwischenauszüge gehören niemals in das Git-Verzeichnis.

### Regel 6 — KI-Agenten-Leitplanken (`AGENTS.md`) & Definition of Done

KI-Coding-Assistenten unterliegen denselben harten Grenzen wie Entwickler — und zusätzlich einer expliziten **Dateianlage-Sperre**:
1. **Keine neuen `.md`- oder `.html`-Dateien** im Repository erzeugen, sofern der Nutzer dies nicht ausdrücklich anfordert (selbst bei ausdrücklichem Berichtswunsch: ausschließlich als `docs/berichte/YYYY-MM-DD_kurztitel.md`, niemals als neuer Ground-Truth-Slot oder HTML-Datei).
2. **Vor jeder Doku-Änderung** [`AGENTS.md`](../AGENTS.md) und [`docs/README.md`](README.md) lesen und den exakt zuständigen Slot bestimmen.
3. **Definition of Done („Code + Test + Doku-Slot = 1 PR“):** Jede funktionale, sicherheitsrelevante oder operative Code-Änderung aktualisiert den betroffenen Slot **im selben PR** und trägt tatsächlich ausgeführte Prüfungen in [`status_und_validierung.md`](status_und_validierung.md) ein.
4. **Geschwister-Links ohne Anker-Raten:** Verweise zwischen den 12 Slots verwenden stets relative Dateipfade innerhalb von `docs/` (z. B. `[Sicherheit & Datenschutz](sicherheit_und_datenschutz.md)`) und werden vor Commit lokal mit `check_documentation.py` geprüft.

---

## 3. Konkreter Pflege-Workflow (Entscheidungstabelle & PR-Checkliste)

### 3.1 „Ich habe X geändert → Welche Datei fasse ich an?“

| Art der Änderung | Zwingend zu aktualisierender Slot | Optional zusätzlich |
|---|---|---|
| **Neuer API-Endpunkt, Schema-, Graph-, Embargo- oder Ledger-Vertrag** | [`architektur_und_vertraege.md`](architektur_und_vertraege.md) | [`status_und_validierung.md`](status_und_validierung.md) (IST & Traceability) |
| **Neuer oder geänderter Agent / Verifikationsschritt / Methodenprofil** | [`architektur_und_vertraege.md`](architektur_und_vertraege.md) + [`status_und_validierung.md`](status_und_validierung.md) | [`gesamtkonzept.md`](gesamtkonzept.md) (nur bei Änderung des Zielbilds) |
| **Neuer Testlauf, Coverage-Änderung oder Reproduktion einer CI-Regression** | [`status_und_validierung.md`](status_und_validierung.md) (Abschn. 2) | [`../README.md`](../README.md) (nur wenn Kurzstatus geändert) |
| **Neue Architekturentscheidung (ADR-013 ff.)** | [`entscheidungen_und_offene_fragen.md`](entscheidungen_und_offene_fragen.md) (Abschn. 1 anhängen) | Betroffener Fach-Slot (z. B. Architektur / Betrieb / CI) |
| **Beantwortete Stakeholder-Frage (`OF-*`, `CT-*`, `E1–E6`, Governance #1–#18)** | [`entscheidungen_und_offene_fragen.md`](entscheidungen_und_offene_fragen.md) (Abschn. 2 mit Beschlussnachweis) | [`dhbw_und_katalog.md`](dhbw_und_katalog.md) oder [`sicherheit_und_datenschutz.md`](sicherheit_und_datenschutz.md) |
| **Neue Sicherheitsgrenze, Bedrohung, DLP-Regel oder Produktionsvoraussetzung** | [`sicherheit_und_datenschutz.md`](sicherheit_und_datenschutz.md) | [`status_und_validierung.md`](status_und_validierung.md) (`SEC-*`) |
| **Änderung an Installation, Compose, Env-Vars, Ollama/vLLM/Magnitude/HPC** | [`setup_und_betrieb.md`](setup_und_betrieb.md) | [`entwicklung_und_ci.md`](entwicklung_und_ci.md) (wenn `validate_docker.py` betroffen) |
| **Änderung an `.github/workflows/ci.yml`, Ruff, Scannern, Locks oder Ruleset** | [`entwicklung_und_ci.md`](entwicklung_und_ci.md) | [`status_und_validierung.md`](status_und_validierung.md) |
| **Änderung am 4/18/126-Katalog oder an DHBW-Mosbach-Quellen/Profilen** | [`dhbw_und_katalog.md`](dhbw_und_katalog.md) | [`entscheidungen_und_offene_fragen.md`](entscheidungen_und_offene_fragen.md) |
| **Änderung an Evaluation-Lab, Metriken, Benchmarks oder Literaturstand** | [`evaluation_und_forschung.md`](evaluation_und_forschung.md) | [`status_und_validierung.md`](status_und_validierung.md) (`EVAL-*`) |
| **Abgestimmte Änderung am fachlichen Gesamtkonzept (SOLL)** | [`gesamtkonzept.md`](gesamtkonzept.md) + [`gesamtkonzept_workflow.html`](gesamtkonzept_workflow.html) | [`entscheidungen_und_offene_fragen.md`](entscheidungen_und_offene_fragen.md) |
| **Größerer Meilenstein / Release-fähige Änderung** | Betroffener Fach-Slot + [`../CHANGELOG.md`](../CHANGELOG.md) (2–4 Zeilen) | [`../README.md`](../README.md) |
| **Meeting-Notiz, Brainstorming-Auswertung oder einmaliger Zwischenbericht** | [`docs/berichte/`](berichte/README.md) (`YYYY-MM-DD_kurztitel.md`, nicht normativ) | Relevante Ergebnisse später in den Fach-Slot übernehmen & Bericht bereinigen |

### 3.2 Verbindliche PR-Review-Checkliste für Dokumentation

Autor:innen und Reviewer prüfen in jedem PR (ergänzend zu [`.github/pull_request_template.md`](../.github/pull_request_template.md)):

- [ ] **Kein Wildwuchs:** Wurden keine neuen `.md`- oder `.html`-Dateien außerhalb der 12 kanonischen `docs/`-Slots angelegt (Ausnahme: datierte Arbeitsberichte unter `docs/berichte/YYYY-MM-DD_*.md` mit Statuskopf)?
- [ ] **Link- & Ankerprüfung grün:** Läuft `python infrastructure/scripts/check_documentation.py` mit `0 problems` durch?
- [ ] **IST vs. SOLL sauber getrennt:** Wird kein Entwurf als implementiert und kein Mocktest als reale Modell-, GPU- oder Hochschulabnahme dargestellt?
- [ ] **Ehrliche Messwerte:** Stehen neue Testergebnisse ausschließlich mit Datum, Basiscommit, Befehl und Grenzen in [`status_und_validierung.md`](status_und_validierung.md)?
- [ ] **Datenschutz & DLP:** Enthält keine Dokumentationsdatei echte Arbeiten, Personendaten, interne Unternehmensinformationen oder Palleduhn-Originaltexte (`privacy_dlp.py` grün)?
- [ ] **Aufräumpflicht erfüllt:** Wurden überholte Aussagen, doppelte Absätze und veraltete Verweise im geänderten Slot direkt bereinigt?

---

## 4. Technische Absicherung in CI und empfohlener Ausbaupfad

### 4.1 Heute aktiv im Repository und in der CI

1. **Automatische Link- und Ankerprüfung ([`infrastructure/scripts/check_documentation.py`](../infrastructure/scripts/check_documentation.py)):**
   Läuft bei jedem PR verbindlich im Job `code-quality` (sowie lokal über `make lint` / `run_ci.py lint`). Das Skript inventarisiert alle Git-verwalteten `*.md`-Dateien, prüft jeden relativen Dateilink und jeden `#Abschnittsanker` und schlägt bei fehlendem Git-Inventar fail-closed fehl.
2. **DLP- und Canary-Kontrolle ([`infrastructure/scripts/privacy_dlp.py`](../infrastructure/scripts/privacy_dlp.py)):**
   Verhindert über Pre-Commit-Hook und CI (`privacy-security`), dass vertrauliche Dokumente (z. B. echte PDFs/DOCX-Arbeiten) oder synthetische Leakage-Canaries in Git oder CI-Artefakte gelangen.
3. **Verpflichtendes PR-Template ([`.github/pull_request_template.md`](../.github/pull_request_template.md)):**
   Erinnert Autor:in und Reviewer verbindlich an Doku-Update, `check_documentation.py`, Datenschutz und die Trennung von Mocktests, realer Inferenz und Fachfreigaben.
4. **Agenten-Leitplanken ([`AGENTS.md`](../AGENTS.md)):**
   Verankert die Fixed-Slot-Pflege direkt im Pflichtkontext aller KI-Coding-Agenten.

### 4.2 Empfohlene nächste Härtung (optionaler CI-Guard — Entwurf, noch nicht implementiert)

> **Status: `ENTWURF` (Vorschlag, noch nicht im Code implementiert).**

Um die 12-Slot- und Single-HTML-Regel künftig nicht nur per Review, sondern auch technisch abzusichern, empfiehlt sich eine kleine, gezielte Erweiterung von [`check_documentation.py`](../infrastructure/scripts/check_documentation.py) in einem eigenen PR:

1. **Slot-Allowlist für `docs/`:** Eine explizite Liste der genau 12 erlaubten Ground-Truth-Dateien unter `docs/` (plus `docs/berichte/README.md` und `docs/berichte/YYYY-MM-DD_*.md`, definierte Wurzeldateien und Live-Konfig-READMEs). Jede ungeplante neue `*.md`- oder `*.html`-Datei erzeugt einen CI-Fehler — erst eine bewusste, im PR begründete Anpassung der Allowlist schaltet eine neue Datei frei.
2. **Offline-HTML-Check für `docs/gesamtkonzept_workflow.html`:** Ein statischer Check prüft, dass die einzige HTML-Datei keine externen URLs in `<link>`, `<script>`, `<img>` oder `@import` einbindet (Schutz vor versehentlichen CDN-/Google-Fonts-Referenzen).
