# Changelog

## 2026-12-21 — Schicht 1: Review-Nacharbeit (Fehlerisolation, Gate 2a für alle Modell-„ja“, LanguageTool)
- `_s1_run` isoliert jede unerwartete Ausnahme (`except Exception`): Ein Fehler in Schicht 1 setzt nur `s1_status=FAILED`, der unabhängige Schicht-2-Review bleibt `COMPLETED`.
- Gate 2a prüft jetzt jede erfüllte Modellantwort, auch bei Kernfragen: Ein gefundenes Zitat belegt nur den Ort. Ohne bestandenes Gate 2a (oder ohne Gate-Modell) zählt ein Kern-„ja“ in der Standardregel als unklar. Mehr Gate-Aufrufe, Budget `s1_gate_max_model_calls` bleibt vorläufig bis `SCRUM-21`.
- LanguageTool (`check_pages`): Timeout je Seite (15 s) statt global, höchstens 4 Seiten parallel. Ein Teilausfall behält die geprüften Seiten (`complete=false`), nur bei Dienstausfall oder keiner geprüften Seite `UNAVAILABLE_REQUIRES_HUMAN`.

## 2026-12-19 — Schicht 1: Restlücken (S1 ∥ S2, Schicht-1-Erfassung in der Erstbewertung, Hilfen zu `MENSCH`-Fragen)
- Schicht 1 läuft parallel zu Schicht 2 (`assessment_workflow.py`: `_s1_run` als eigener Task auf einer Dokumentkopie mit eigenen Budgets, `_store_s1` erst nach erfolgreicher Schicht 2; Fehler der Schicht 2 bricht Schicht 1 ab und speichert nichts).
- Erstbewertung: additive optionale Felder `question_answers` (13 `MENSCH`-Fragen) und `catalog_criteria` (18 DHBW-Kriterien, Tendenz oder „nicht relevant“ nur bei erlaubtem G5), katalogvalidiert (`ScientificCatalog.validate_human_inputs`, 422 `HUMAN_CATALOG_INPUT_INVALID`); `/human-questions` liefert zusätzlich `criteria`; Frontend-Erfassung per Opt-in im Erstbewertungsformular.
- Nach Freigabe: `S1ResultsResponse.human_adjusted_rule` (Standardregel neu gezählt mit G5 und `4.4-M1`, 0 Modellaufrufe) und `scope_deviation`; das gespeicherte unabhängige Ergebnis und sein Digest bleiben unverändert.
- `UnifiedFinding.versions.catalog` der Schicht 1 enthält Version und Katalogdigest. Schalter `S1_SHOW_TENDENCY` (`OF-10`) Default aus, außerhalb von `deployment_mode=local` beim Start abgelehnt.
- Hilfen zu `MENSCH`-Fragen (`human_aids.py`, `PUT /human-aids/inputs`, `GET /human-aids` nur nach Freigabe): Begriffsabdeckung der Aufgabenstellung (`1.2-M1`), Bildfläche auf der Erklärungsseite (`4.1-M1`, kein Echtheitsnachweis), Zustimmungstext (`4.4-M1`), Fundorte aus Plagiatsbericht (`4.5-M1`, nur Ort). Nie Antwort, nie Regel- oder KI-Eingang.

## 2026-12-18 — Schicht 1: M0–M5 Abschluss (`W1`–`W15`, Deltas `D11`–`D15`, LanguageTool-Kategorien & Doku)
- M0-Workstream-Entscheidungen (`W1`, `W2`, `W3`, `W6`, `W8`, `W15`, `SCRUM-66`) in `docs/entscheidungen_und_offene_fragen.md` dokumentiert.
- Katalog `0.3.1-entwurf`: Palleduhn-Deltas um `D11`–`D15` ergänzt (`1.1`, `2.2`, `2.6`, `4.2` sowie `Stil`-Hinweis `D15` auf `4.3-E3` mit Modul `s1.palleduhn_stil`, Relevanz `LOW` und Ausschluss aus Gate 2 und Standardregel), `R4` entsprechend präzisiert, `pruefung: text` für die vier textgeprüften Preset-Optionen nachgezogen und veralteten Hinweis bei `textteil_definition` bereinigt.
- LanguageTool `4.3` (`language_tool.py`, `s1_executor.py`): `check_pages` zählt nur Rechtschreib-, Grammatik- und Zeichensetzungskategorien (`TYPOS`, `GRAMMAR`, `PUNCTUATION`, `CASING`, `COMPOUNDING`, `CONFUSED_WORDS`) und überspringt Inline-Code und Formeln; `GatewayTermFilter` umfasst explizit auch Eigennamen und Code-Bezeichner. `docs/dhbw_und_katalog.md` um die M3-`NOT_VERIFIABLE`-Übersichtstabelle und den M5-Kalibrierungshinweis (`fehler_je_seite_grenze`, `OF-11`/`OF-14`) ergänzt.

## 2026-12-18 — Schicht 1: `research_core`-Extraktion (Phase 2.3) & Cockpit-Integration
- Zentrale Phase-2.3-`research_core`-Extraktion (`backend/app/assessments/s1_research_core.py`): 1 begrenzter LLM-Call über Einleitung + Front-Matter-Abstract (Fallback: erste Seiten, dynamisch auf `model.context_length` begrenzt) mit sofortiger Python-Offset-Verifikation via `find_quote`, Abwurf unverifizierter Zitate und expliziter `MODEL_INTERPRETATION`-Provenienz (`semantic_truth_verified: false`), eingespeist in die S1-Kriterienbatches und additiv in `S1ResultsResponse` (`research_core`); `DemoProvider` liefert im Mock-Modus ehrlich leer.
- Frontend-Cockpit (`frontend/s1_view.py`, `frontend/assessment_review.py`): zuschaltbare statische Checkliste der 13 `MENSCH`-Fragen vor Freigabe (`/human-questions`, 0 KI-Inhalt), sichtbares `supervisor_preset` in Fallstatus und Fallkopf sowie Post-Release-Tab `Schicht 1 (Katalog)` (Opt-in auf `/s1-results`, vor Freigabe und in `MANUAL_ONLY` gesperrt, Zählungen ohne Tendenzen/Punkte, `research_core`, gefilterte Befunde, Preset-Abweichungen und Sub-Checks).
- Feste Domain-Fehlercodes `S1_EXECUTOR_DISABLED` (403) und `S1_RESULTS_UNAVAILABLE` (409) in `APIErrorCode`, `PUBLIC_ERROR_STATUSES` und `DOMAIN_ERROR_MESSAGES` ergänzt.

## 2026-12-18 — Schicht 1: Kontextbudget, Handler-Fixes, Presets & `pypdf`-Layoutmetriken
- Dynamische Kontextbudgetierung in `GatewayAnswerer` und `GatewayGate` gegen `model.context_length` (verhindert HTTP-422-Kontextüberläufe auf 8192-Token-Modellen), Parameter-Interpolation in Fragetexten, reproduzierbare Absatz-Stichprobe (`stichprobe_absaetze`), bereinigte Gate-2a-NLI-Hypothese, Gate-2b-Suchbereichsgruppierung mit Keyword-Ranking sowie `scope_deviation` und `2.5`-K.o.-Schutz in der Standardregel.
- Konkrete Handler- und Parser-Fixes (Ich/Wir ohne Fehlalarme bei „Meinung“/„unseriös“ plus mehrzeilige Zitate, Abkürzungs-Ausnahmeliste, Deckblatt-E-Mail-Zuordnung, Quellenklassifikation, `3.1-E1`-Obergrenze, `4.2-E1`-Lückenprüfung, narrative Zitate, numerische Bereiche, PDF-Zeilenumbrüche im Literaturverzeichnis) sowie 7 neue Handler (38 gesamt: `1.2-K1`, `1.4-E1`, `2.3-E2`, `4.1-K3`, `4.1-E1`, `4.1-E2`, `4.2-K2`) und 5 weitere Preset-/Sub-Checks.
- Additive `pypdf`-Layout-Inspektion (`pypdf-layout.v1` in `pdf_security.py`, 0 neue Abhängigkeiten) für gedruckte Seitenzahlen, Schriftart/-größe, Zeilenabstand, Ränder und Bildrahmen; ohne PDF-Layoutdaten bleibt alles ehrlich `LAYOUT_DATA_UNAVAILABLE`. Die 13 `MENSCH`-Fragen bleiben gemäß `AGENTS.md`/G7 unverändert menschlich.

## 2026-12-18 — Schicht 1: Gate 2, Standardregel und Preset-Auswahl
- Gate 2a/2b in Schicht 1 (`s1_gate.py`): zweites Modell eines anderen Herstellers (`agents.s1_gate_model`, Default `mistral`) mit eigenem Budget; 2a prüft blind Zitat gegen Aussage (plus NLI-Flags), 2b sucht Gegenbelege im Rest der Arbeit. Gate 2 bestätigt oder stuft herab; ohne Gate-Modell oder bei Fehler bleibt die Antwort `PENDING`. Nur Modellantworten werden geroutet.
- `/s1-results` enthält die Standardregel nach Gate 2 (nur Zählungen, Tendenz verborgen, keine Punkte), den Gate-Bericht und den gemessenen Budgetverbrauch für `SCRUM-21`.
- Trivialliteratur: Monographien gehen mit in den Klassifikationsaufruf und dürfen nur als `NEGATIVLISTE` markiert werden. Betreuer-Preset im Wizard wählbar.

## 2026-12-18 — Schicht 1: Nacharbeit Review PR #15 und SCRUM-20
- Begründetes `NOT_FULFILLED` mit Suchbereich, Grund und Regelversion (Handler über `violated`, KI-„nein“ mit Beleg oder vollständig gesendetem Suchbereich); Zitate zählen nur aus dem Suchbereich der Frage (Gate 1, Normalisierung, Mindestlänge, max. drei Sätze). Gate-Routing 2a/2b nach Konzept v1.3; Relevanz `relevance-rules.v2`, erfüllte Kernfragen sind keine Stärke.
- Textauswahl über erkannte Kapitel und `research_core` mit fairer Aufteilung je Frage. Schicht 1 läuft im unabhängigen KI-Lauf mit eigenem Budget und optionalem `agents.s1_model`; `/s1-results` liest nur das gespeicherte Ergebnis. `supervisor_preset` kommt aus dem Fall und steht in der Provenienz.
- Gescheiterte Aufrufe sind `NOT_RUN` (`MODEL_UNAVAILABLE`/`BUDGET_EXHAUSTED`) statt `REVIEWED`. 11 neue Handler (u. a. Quellenanteile, Stichprobe, Ich/Wir-Form, Abkürzungen, Abbildungsquellen, Seitenangaben), insgesamt 31. Palleduhn-Zitierform `[Autor (Jahr), S. x]` und Mehrfachzitate (`research/citation_mentions.py`). K.o. ohne Messwert ist „nicht messbar“; Blockmarkierung verrät bei ausgeblendeter Tendenz nichts.
- Katalog `0.3.1-entwurf`: SCRUM-20-Deckblattfelder, Negativliste, alle 9 „?“-Optionen, Deltas `D01`–`D10` mit Kapitelverweisen, Prüfaspekte fachlich zugeordnet, Ich/Wir-Frage `4.3-E2` angepasst. Vorprüfung der `MENSCH`-Fragen und `ENABLE_S1_HUMAN_PRECHECK` entfernt.

## 2026-12-17 — Schicht 1: Katalog 0.3.0, Standardregel und Executor
- Katalog `0.3.0-entwurf`: `pruefaspekt` je Frage, Gründe für „nicht prüfbar“, versionierte Relevanzregeln, Presets und leere Palleduhn-Deltas. Frage-IDs und 4/18/126 unverändert.
- `validate_katalog.py`: Checks S22 bis S25 und Modus `--nur-intern`, in CI und `run_ci.py lint`.
- Standardregel-Bibliothek ohne I/O (nur nach Gate, keine Punkte), REGEL-Handler, 113-Fragen-Executor und LanguageTool-Fehlerquote hinter `ENABLE_S1_EXECUTOR` (Default aus). Routen `/s1-results` (nach Freigabe) und `/human-questions`. Additive Contract-Felder. 4.3-E2 ist jetzt KI+REGEL (W3, Verteilung 20/19/74/13). Die 13 MENSCH-Fragen bleiben menschlich; optional (`ENABLE_S1_HUMAN_PRECHECK`, Default aus) liefert die KI dazu nur Fundstellen-Hinweise ohne Urteil.

## 2026-12-16 — Ground-Truth-Dokumentation konsolidiert (Gesamtkonzept v1.3)

- Sämtliche 119 getrackten Dokumentationsdateien (`111 .md`, `7 .html`, `1` statisches Manifest `framework_source_manifest.json`) über 15 Verzeichnisse inventarisiert, gegen Code und alle bestehenden Konzeptvarianten abgeglichen und verlustfrei in **12 kanonische Ground-Truth-Dateien** flach unter `docs/` (plus 6 betrieblich nötige Root-/Config-Dateien sowie das nicht-normative Ventil `docs/berichte/`) komprimiert.
- Einheitliches **Gesamtkonzept v1.3** als gemeinsamen konzeptionellen und visuellen Anker (`docs/gesamtkonzept.md` + offline-/CSP-gehärtete `docs/gesamtkonzept_workflow.html`) etabliert; 112 überholte/redundante Dateien entfernt (darunter 6 konkurrierende HTML-Dateien, `ThesisHounds_2_Implementation/`, `docs/architecture/agent_concept/`, `Erklärungs.md`, `docs/project_status.md`, `docs/research/framework_source_manifest.json` sowie alle 10 alten `docs/`-Unterordner).
- Verbindliches Anti-Chaos-Dokumentationskonzept ([docs/dokumentationskonzept.md](docs/dokumentationskonzept.md)) eingeführt und `AGENTS.md`, `README.md`, PR-Template sowie 9 rein dokumentarische Pfadhinweise in 6 Code-/Konfigurationsdateien (`.github/workflows/ci.yml`, `frontend/pages.py`, `infrastructure/scripts/hpc_run.py`, `Makefile`, `.env.example`, `pyproject.toml`) auf die 12 kanonischen Slots aktualisiert.
- Anwendungs- und Sicherheitslogik unverändert. Ausgeführte Prüfungen: `check_documentation.py` (17 Markdown-Dateien, 278 lokale Links, 0 Probleme), `privacy_dlp.py` (0 Befunde), `compileall` (Exit 0) sowie Offline-HTML-/JS-Syntax-Check; `pytest` und `ruff` waren mangels lokaler `.venv` blockiert und laufen über CI (Details in [docs/status_und_validierung.md](docs/status_und_validierung.md)).

## 2026-12-14 — Frontend-Überarbeitung, lokaler Dev-Launcher & Planning-Fix

- Begutachtungs-Cockpit überarbeitet (Fallkopf mit Fortschritt, Originaldokument neben der Erstbewertung, Pflichtangabenprüfung vor Freigabe, Registerkarten nach Freigabe, eigenständige HTML-Druckansicht für Browser-PDF).
- Lokalen Entwicklungsstarter `infrastructure/scripts/run_dev.py` (Backend + Frontend im Mock-Modus) ergänzt und CI-Regression beim Planungs-Abschlussstatus behoben.
- Validierungslauf dokumentiert: 1.551 Tests bestanden, 85,58 % Coverage ([docs/status_und_validierung.md](docs/status_und_validierung.md)).

## 2026-12-13 — Erste Dokumentationsbereinigung

- 58 überholte Zwischenberichte, doppelte Abläufe und erledigte Meta-Aufträge entfernt.
- API-Referenz zentralisiert, Katalogfragen ausschließlich im YAML definiert und relative Links per `check_documentation.py` geprüft.

## 2026-12-12 — ThesisHounds 2.0 foundation & ADR-012

- Added versioned scientific graph, seven-state question and unified finding contracts, V1–V5 audit projection and extractive synthesis to the existing independent review workflow. Exact duplicate grouping retains provenance.
- Added additive SQLite migration 001, atomic leased/idempotent jobs and ledger mirroring. Runtime stays in-memory; file persistence is not production-enabled.
- Preserved all catalog IDs and human-only questions; draft coverage is explicit. Added eleven disabled method profiles and local reference/dataset safeguards.
- Added embargo-protected scientific-evidence API and evidence-first UI with optional category differences. No new AI grading, online research or deployment.
- Removed the unused fixed-sequence LangGraph wrapper and its orjson/LangSmith/SDK dependency closure after the dependency audit (`PYSEC-2026-4403..4406`); legacy seven-stage workflow now runs directly in Python (`ADR-012`).
- See [Status & Validierung](docs/status_und_validierung.md) and [Entscheidungen](docs/entscheidungen_und_offene_fragen.md).
