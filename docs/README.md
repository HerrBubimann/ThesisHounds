# ThesisHounds · Zentrale Dokumentation (Ground Truth)

Stand: **20.12.2026** · Softwareversion **0.2.0**

Alle verbindliche Projektdokumentation liegt zentral und flach in genau **12 kanonischen Dateien**
unter `docs/`. Als einziges nicht-normatives Ventil für Meeting-Notizen, Analysen und
Zwischenberichte existiert zusätzlich [`docs/berichte/`](berichte/README.md) — dort liegen
**keine** verbindlichen Konzepte oder Freigaben.

**Zentraler konzeptioneller Anker** ist das **einheitliche Gesamtkonzept (v1.3)**
([gesamtkonzept.md](gesamtkonzept.md) · [interaktiver Workflow](gesamtkonzept_workflow.html)).
Zielbild (SOLL), tatsächlich laufender Code (IST), ausgeführte Prüfnachweise (BELEG) sowie
Architekturentscheidungen und offene Freigaben werden strikt getrennt geführt.

## Die 12 kanonischen Ground-Truth-Slots

| # | Datei | Ebene | Zuständigkeit (Single Source of Truth) |
|---|---|---|---|
| 1 | [README.md](README.md) | Index | Einstiegspunkt und Navigationskarte aller 12 Slots |
| 2 | [gesamtkonzept.md](gesamtkonzept.md) | **SOLL** | Konsolidiertes **Gesamtkonzept v1.3** (6 Phasen, Shared Evidence Model, Schicht 1 & 2, 3 Gates, Cockpit, G1–G12, Out-of-Scope) + verbindlicher IST-vs.-SOLL-Abgleich |
| 3 | [gesamtkonzept_workflow.html](gesamtkonzept_workflow.html) | **SOLL (Visuell)** | Einziger interaktiver Multi-Level-Workflow (Gesamtkonzept v1.3, offline- & CSP-gehärtet, L0–L3, 5 Zoom-Ansichten, DS/WI-Beispiele, Präsentationsmodus) |
| 4 | [architektur_und_vertraege.md](architektur_und_vertraege.md) | **IST / Technik** | Laufzeitarchitektur (`AssessmentWorkflow`, SQLite-`EvidenceStore`, Human-First, `released()`-Embargo, Ledger, Provenienz, Kontext, Rubric, Quality Gate / V1–V5, Planung), Streamlit-Frontend & alle 65 REST-Endpunkte |
| 5 | [dhbw_und_katalog.md](dhbw_und_katalog.md) | **Fach / DHBW** | 7-Stufen-Quellenhierarchie DHBW Mosbach, SHA-256-Provenienz (26.11.2026), Quellenkonflikte, Operator-Importgrenzen & Prüffragen-Katalog (`4 / 18 / 126`, `Prüffragen/thesishounds_kriterienkatalog.yaml`) |
| 6 | [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md) | **Sicherheit / Recht** | Datenklassifikation (`PUBLIC`–`RESTRICTED`), RAM/`:memory:`-Retention, Sperrvermerk, DSGVO/DSFA/TOMs/EU-AI-Act, Defense in Depth (PDF, G10 6-Layer, ACL, Egress/Literatur-DB, Cache, Supply Chain), Threat Model, Risikoregister (`DOC`/`SEC`/`MOS`/`OPS`), Engine-Reviews, Incident Response & 9 Go-Live-Blocker |
| 7 | [setup_und_betrieb.md](setup_und_betrieb.md) | **Betrieb / Infra** | Erstinstallation, Hash-Locks, `run_dev.py`, alle 9 Compose-Varianten, Inferenz-Backends (Mock, Ollama, vLLM, Magnitude), Model Routing & Provisioning, GPU/Hardware (IST vs. SCRUM-21), Uni-Deployment & DHBW HPC-Batch (`hpc_run.py`) |
| 8 | [entwicklung_und_ci.md](entwicklung_und_ci.md) | **Dev / CI** | Verbindliche Entwicklungsregeln, Scientific Contracts, PR-/Test-/Code-Standards, DLP/Pre-Commit, CI/CD-Pipeline (8 Jobs + `thesishounds-ci-gate`), Ausnahmen & `github_ruleset.json` |
| 9 | [status_und_validierung.md](status_und_validierung.md) | **IST & BELEG** | Implementierungsstand (Codeabgleich 14.12.2026, ergänzt bis 20.12.2026; P0–P4, Grenzen), tatsächlich ausgeführte Test-/Validierungsläufe (Daten, Befehle, Coverage, blockierte Gates) & Anforderungs-/Mindesttest-Traceability (`SEC-01`–`EVAL-02`) |
| 10 | [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md) | **Entscheidungen** | Vollständiges ADR-Register (`ADR-001` bis `ADR-012`) sowie konsolidierte offene Stakeholder-, Katalog- (`OF-01`–`OF-14`), Claim-Tracing- (`CT-01`–`CT-06`) & Palleduhn-Fragen (`E1`–`E6`, `SCRUM-20/21/32`) |
| 11 | [evaluation_und_forschung.md](evaluation_und_forschung.md) | **Evaluation / Forschung** | A–E-Evaluationslabor, 5-Namensraum-Disambiguierung, Metriken & ehrlicher `NOT_MEASURED`-Status, Studienpläne, Automation Bias, lokale Zitationsprüfung, RubiSCoT, Framework-Vergleich & Master-Bibliographie |
| 12 | [dokumentationskonzept.md](dokumentationskonzept.md) | **Governance** | Verbindliches Anti-Chaos-Dokumentationskonzept: 6 Eiserne Regeln, Änderungs-Routing („Was ändert welche Datei?“), PR-/CI-Prüfungen & Leitplanken für Team und KI-Agenten |

## Arbeitsberichte & Notizen (nicht normativ)

- [`docs/berichte/`](berichte/README.md) — einziger erlaubter Ablageort für temporäre Berichte,
  Meeting-Notizen und Analysen (`YYYY-MM-DD_kurztitel.md`, kein Ground-Truth-Status, keine HTMLs,
  Aufräumpflicht nach Meilenstein).

## Dateien außerhalb von `docs/`

Nur betrieblich oder strukturell zwingende Einstiegs- und Live-Dateien liegen außerhalb von `docs/`:

- [README.md](../README.md) — kompakter Repository-Einstieg, Kurzüberblick und Schnellstart
- [AGENTS.md](../AGENTS.md) — verbindliche Leitplanken für KI-Coding-Agenten
- [CHANGELOG.md](../CHANGELOG.md) — knappe chronologische Änderungshistorie
- [.github/pull_request_template.md](../.github/pull_request_template.md) — verpflichtende PR-Checkliste
- [Prüffragen/thesishounds_kriterienkatalog.yaml](../Prüffragen/thesishounds_kriterienkatalog.yaml) & [Prüffragen/validate_katalog.py](../Prüffragen/validate_katalog.py) — aktive Katalogdaten & Validierungswerkzeug (keine Prosa-Doku)
- [academic_context/README.md](../config/institutions/dhbw/mosbach/academic_context/README.md) & [wirtschaftsinformatik/README.md](../config/institutions/dhbw/mosbach/wirtschaftsinformatik/README.md) — kurze Verzeichnis-Guardrails im aktiven Konfigurationspfad

## Pflegegrundsatz (Kurzfassung)

**Aktualisieren statt neu anlegen.** Jede Änderung pflegt den zuständigen Slot oben und läuft
über `python infrastructure/scripts/check_documentation.py`. Keine neuen `.md`- oder `.html`-Dateien
ohne Team-Beschluss + ADR. Verbindliche Regeln und Checklisten stehen in
[dokumentationskonzept.md](dokumentationskonzept.md).
