# Changelog

## 2026-12-22 — Zerlegung in Pakete, Löschfehler behoben

- Behoben: Ein Fall, dessen Löschung sich nicht protokollieren lässt, bleibt erhalten und hält die übrigen nicht mehr auf. Die zeitgesteuerte Löschung läuft danach weiter. Anfragen verhalten sich unverändert (`PI-12`).
- Gate 2b bricht bei normal langen Arbeiten nicht mehr mit 422 ab. Solche Befunde werden jetzt tatsächlich geprüft.
- Neue Tests halten die heutige Modellautorität fest (`PI-01`, `PI-10`, `DOC-R21`).
- Der Diff ist in Security und Bugfixes sowie Bewertung und Budget getrennt. Zehn Bewertungsänderungen und die Budgets warten auf Freigabe.

## 2026-12-22 — Merge-Vorbereitung (nur Dokumentation)

- Diff seit `ffd5c12` eingeordnet, Merge-Blocker benannt. Acht Änderungen der Bewertungslogik brauchen eine fachliche Bestätigung, nicht nur `S2-07`.
- Neu offen: `PI-11` (manueller Weg nach KI-Ausfall) und `PI-12` (Ausfall von `audit.jsonl`). Messplan für `PI-09`.
- Gefundener Fehler, inzwischen behoben: Ein Audit-Schreibfehler beendete die zeitgesteuerte Löschung bis zum Neustart.

## 2026-12-22 — Security-Runde 4 (Audit-Bindung, HPC-Abbruch, `PUT`)

- Freigabe, Entscheidungen, Sicherheitsprüfung, Methodenbestätigung und Abschluss gelten nur mit passendem Ledger-Eintrag. Ein entfernter letzter Eintrag fällt beim nächsten Zugriff auf. Neu ist der Eintrag `AI_RELEASE`.
- Ein beschädigter Fall blockiert die Fallliste nicht mehr und erscheint mit `integrity_error`. Ein nach der Freigabe abgebrochener Fall behält einen lesbaren Status.
- HPC: `CANCELLED` nur bei bestätigtem Ende des Clusterjobs, sonst `CANCEL_UNCONFIRMED`. Neuer Befehl `hpc_run.py cancel <Lauf-ID>`. Ein Ausfall von `squeue` gilt nicht mehr als Jobende.
- „Material speichern“ funktioniert, der API-Client erlaubt `PUT` für genau diese Route.
- Bewertungs-, Zähl-, Übernahme- und Freigaberegeln sind unverändert. `PI-01` bis `PI-10`, `DOC-R21` und die HPC-Variante warten auf Entscheidungen.

## 2026-12-22 — Schicht 2: Relevanz nach Inhalt, Gate 2 nach Wichtigkeit (`relevance-rules.v3`)

- „Neu im Fazit“: Kommt kein Hauptwort einer Fazit-Aussage vorher im Text vor, lautet der Status `neu_im_fazit` statt `nicht_pruefbar`. Der Befund nennt die verglichenen Wörter.
- Relevanz: Überdehnte Hauptaussagen sind `HIGH` und gehen an Gate 2. Kritik der sachlichen Analyse an Nebenstellen ist `MEDIUM`. **Die fachliche Bestätigung dieser Regeln steht aus (`S2-07`).**
- Gate 2 prüft nach Wichtigkeit statt nach Reihenfolge. Nach Ablauf der Zeit bleiben Befunde als ungeprüft sichtbar. Eine Ablehnung der alten Gegenprüfung löst keinen zweiten Aufruf aus.
- Claim-Tracing urteilt bis zu dreimal. Widersprechen sich die Läufe, wird daraus eine offene Frage.
- Profile deklarieren `dhbw_criteria`, 2.3 gilt nicht mehr als „Formales“. Vorgeschlagene Befunde lassen sich im Frontend gesammelt auswählen.
- Budgets: `s2_max_model_calls` 130, `s2_max_tokens` 1070000, `gate2_max_model_calls` 30, `gate2_max_tokens` 250000, neu `s2_stability_runs` 3.
- Offen: Der alte Kriterien-Reviewer läuft weiter (`S2-09`), weil Freigabe und Vergleich an seinen Kriterien hängen.

## 2026-12-22 — Schicht 2 liest vollständig und verfolgt Aussagen zurück (`s2-layer.v2`)

- Claim-Tracing sucht in bis zu drei Runden nach. Das Modell nennt Suchbegriffe, Python sucht und folgt Verweisen auf Tabellen, Abbildungen, Kapitel und Literatureinträge. Die Belegkarte nennt Runden, Suchbegriffe und Fundorte.
- Sachliche Analyse und Roter Faden lesen die ganze Arbeit kapitelweise (`agents/s2/reading.py`) und führen die Notizen danach zusammen. Ungelesene Teile stehen im Bericht.
- Pflichtliteratur prüft ohne lokalen Bestand, ob Kernkonzepte in der Arbeit belegt sind. Aktualität zeigt ohne freigegebene Schwelle ein neutrales Altersprofil. Abrufdaten zählen nicht mehr als Erscheinungsjahr.
- Behoben: Gate 2b bricht bei normal langen Arbeiten nicht mehr ab. Ein mehrseitiges Fazit macht Claims nicht mehr `nicht_pruefbar`, Unterkapitel des Fazits werden mitgelesen. Verlaufsangaben in Prozent gelten nicht mehr als Verteilung.
- Technische Budgets erhöht: `s2_max_model_calls` 110, `s2_max_tokens` 900000, `gate2_max_tokens` 100000. Ein KI-Review dauert dadurch deutlich länger. Reale Modelle sind nicht gemessen.

## 2026-12-22 — Security-Runde 3 (Prüfspuren, Ledger-Reihenfolge, Schicht-1-Übergabe)

- Transparenz ohne Regeländerung: `/s2-results` liefert `gate_changes` (Original, Grundcodes, Modellstand, Fundstellen, auch gestoppte Befunde und Kriterienbefunde), `gate1_rejections` und `bibliography_spans`. Schicht 1 friert Erstantwort, Begründung und Entscheidungszeit ein. Die UI zeigt diese Spuren nach der Freigabe und bezeichnet Texttreffer nur als Fundort.
- Behoben: Lange Modell- oder Regelbegründungen, mehr als 9 Fundstellen oder ganzseitige Messspannen verwerfen nicht mehr die gesamte Schicht 1 (`DOC-R20`). Übergabetexte tragen bei Kürzung einen Vermerk, der Volltext bleibt in `s1_results`.
- Behoben: Erstbewertung, Entscheidung, Feedback, Notiz, Diskussion, Fachentscheidung und Abschluss werden erst nach erfolgreichem Ledger-Eintrag wirksam.
- Behoben: Inline-Bilder lösen die Unvollständigkeitswarnung aus. Die Begründung des optionalen Sicherheitsmodells bleibt bis zur Freigabe gesperrt. Die 423-Meldung nennt den Umfang der Sperre. `panel_enabled` in der Provenienz liest das richtige Feld.
- Injection-Benchmark nutzt den Produktionsscanner `inspect_document`. `ScanSource` weist die Herkunft gescannter Texte aus.
- Offen und nicht aktiviert: PI-01 bis PI-10 (PI-07 entscheidungsreif mit deaktivierten Solltests), HPC-Variante A/B, `DOC-R21`. Bericht `docs/berichte/2026-12-22_security_runde3.md`.

## 2026-12-22 — Prompt-Injection-Review Runde 2 (Verifikation, Entscheidungsvorlagen, Härtungen)

- Frontend: Kapitelüberschriften (Autor:innentext), HPC-Modell/Prompt, Status-Gründe und Modell-ID nur noch als `st.text`; kein Markdown-Download mehr (TXT/HTML bleiben), HTML-Export mit CSP-Meta `default-src 'none'`. Render-Guard prüft jeden Empfänger und im Modul gebundene Variablen.
- Backend: inhaltsfreies `DELETE`-Audit vor dem Löschen einer Begutachtung und beim Ablauf der Aufbewahrung; HPC-Zeit/Speicher nur ASCII-Ziffern. Legacy `/runs/{id}/findings` bleibt bewusste Embargo-Ausnahme (nur servereigenes `synthetic-demo`, Test sichert die Barriere).
- Tests: OpenAPI-Embargo-Sweep über alle GET-Routen einer Begutachtung, HPC-Router-Verhaltenstest je Modus (ersetzt AST-Muster), Spawn-Spy für `require_safe_argv`/Env, Charakterisierung der Quarantäne- und Guardrail-Fehlalarme.
- Doku: Fehlannahmen der Runde 1 korrigiert (Testzahl 51 statt 57, L3 steuert harte Zustände, Quarantäne/`BLOCKED` sperrt auch die menschliche Finalisierung, HPC-Recht `process` wirkungslos), Register `DOC-R15`–`R19`, `SEC-R9`, offene Entscheidungen `PI-07`–`PI-10`. Bericht `docs/berichte/2026-12-22_prompt_injection_review_runde2.md`.

## 2026-12-22 — Prompt-Injection-Review & Härtung (Render-Senken, HPC-Operatorpfad)

- Frontend: Modell- und Dokumenttext (`description`, `certainty_reason`, `passage`, HPC-`response`/`error`) wird nur noch als reiner Text gerendert (`st.text`), nie in Markdown, Expander-Labels oder Meldungen. Ein AST-Regressionstest (`tests/security/test_frontend_render_sinks.py`) sichert das ab.
- HPC-API: Router nur bei `deployment_mode = "local"`, Recht `process` erforderlich, Pattern für `models`/`prompts`/`time_limit`/`mem`, `require_safe_argv` vor dem Start, Subprozess ohne Token-Variablen, `hpc_run.py` mit `allow_abbrev=False` und `fullmatch` (`SEC-R7`).
- Neue Sicherheits-Suite `tests/security/test_prompt_injection_suite.py`: `system`-Rolle nur aus Server-Konstanten (AST), Transport-/Output-Firewall, Verschleierung, Cross-Agent, IFC, Recherche geschlossen, flüchtiger Store, inaktive Importe, HPC.
- Doku: Sicherheits-Slot korrigiert (Zeilenscan statt Fensterscan im Produktpfad, Tool-/Modell-Pin nur im Spezialistenpfad, Diskussions- und Prosa-Übergänge), Register um `DOC-R10`–`R14`, `SEC-R7`/`R8`, `MOS-R9`/`R10` erweitert, offene Freigaben `PI-01`–`PI-06`. Bericht unter `docs/berichte/2026-12-22_prompt_injection_sicherheitsanalyse.md`.

## 2026-12-21 — Schicht 1 im gemeinsamen Qualitätsfilter (Merge `main`, `A4-35`) & Härtungen S2/P4

- `origin/main` (Schicht 1) in den Qualitätsfilter-Branch gemergt; Konflikte als Vereinigung aufgelöst (Routen, Contract-Felder, Konfiguration, Demo-Provider: S1-Gate-2b-Mock vor dem S2-Dummy-Schema).
- Schicht-1-Befunde und Sub-Checks laufen über `s1_findings_to_s3` mit Schicht 2 durch Gate 1–3 (`A4-35`). Die Gate-2-Route bestimmt P2s Executor (`S3RawFinding.s1_gate_route`); `gate2.py` übernimmt das Urteil des P2-Gates statt eines zweiten Modellaufrufs. `standard_rule_bridge.py` v2 hat keine eigene Regel mehr und delegiert an `standard_rule.evaluate`; `/s1-results` zeigt die Regel nach dem gemeinsamen Filter (`standard_rule_source`). `s1_results` ist im `scientific_snapshot_hash` gebunden.
- Schicht 2: Fehler eines Agenten bleiben auf diesen Agenten begrenzt (`AGENT_INTERNAL_ERROR`); nicht wiederfindbare `research_core`-Spannen werden verworfen und gezählt statt die Schicht abzubrechen; die Kriterien der Modulspezifikation werden erzwungen; Pflichtliteratur/Gegenpositionen prüfen Vollständigkeit und Literaturverzeichnis vor dem Modellaufruf; ohne freigegebenes Methodenprofil bleibt `severity` leer; gesperrte Methodik-Spur meldet `POLICY_BLOCKED_CLASSIFICATION`.
- Qualitätsfilter: Regel R7 nur bei `severity_source = METHOD_PROFILE`; `run_s3_quality_filter` nutzt das eigene Gate-2-Budget und dieselben Eingaben wie der Review-Pfad und gibt vor der Freigabe nur Zählwerte zurück; KI-Sätze ohne Befund-ID werden aus dem Fließtext-Entwurf entfernt (menschliche Revisionen werden nur markiert).
- Review-Nacharbeit (B2, W1–W9):
  - Zahlen-Konsistenz/Gate 1: `1.000` wird als Tausender- und als Dezimalzahl gelesen (`numeric_checks.number_readings`); ein Befund entsteht nur, wenn keine Lesart passt. „12 von 1.000 (1,2 %)“ erzeugt keinen Befund mehr; Gate 1 meldet die verwendete Lesart (`operands_read`, `ambiguous_number_format`). Eine Summenmeldung braucht eine ausdrückliche Summenaussage („summieren sich“, „Summe“), ein einzelner Anteil ist keine Verteilung.
  - Der 2b-Gegenbeleg aus Schicht 1 bleibt Gegenbeleg (`counter_quotes`) und wird nie zur Fundstelle des „nein“; das ursprüngliche „nein“ bleibt sichtbar. Gate 1 prüft Gegenzitate für jeden Befundtyp und zeigt sie auch bei unklarer S1-Antwort.
  - `human_adjusted_rule` zählt dieselben Gate-Status wie die gespeicherte Standardregel nach dem gemeinsamen Filter.
  - Ein Schicht-1-Fehler im gemeinsamen Filter setzt nur `s1_status = FAILED`; der Filter läuft ohne Schicht 1 erneut, das Review bleibt `COMPLETED`.
  - `run_s3_quality_filter` ersetzt einen an den AI-Snapshot gebundenen Qualitätsfilter nicht mehr, läuft nicht parallel zum Review und protokolliert jeden Lauf als Ereignis.
  - KI-Sätze mit Noten-, Punkte- oder Tendenzaussage werden aus dem Fließtext-Entwurf entfernt (`has_grade_or_decision`).
  - Eine Tendenz-Einstellung: das Cockpit folgt `S1_SHOW_TENDENCY` (nur lokal zulässig); `ExecutionLimits.show_tendency` entfällt.
  - Planner: eine `APPLIED`-Angabe ohne belegte Handlung wird auf `UNCLEAR` herabgestuft (`unproven_applied_methods`) statt den ganzen Plan zu verwerfen; daraus entsteht kein Spezialist.

## 2026-12-21 — Schicht 2 (4 Spuren / 9 Agenten, AP 0–AP 6, `A3-01`–`A3-37`), S4-Methodenkatalog & Gate 2 im Review-Pfad

- Schicht 2 nach Gesamtkonzept v1.3 Phase 3c als Paket `backend/app/agents/s2/` vollständig umgesetzt (ADR-014, AP 0–AP 6): einheitliche Modulspezifikation (`S2_AGENT_SPECS`), Referenz-Dummy-Agent (`s2.dummy`), Stabilitäts-Aggregator (`aggregate_claim_stability`/`run_stability_check`), typisierte Graph-Kanten (`S2GraphEdge` → `evidence_graph.py::enrich_graph_with_s2`, unveränderlich & `INFERRED`), Claim-Tracing (`work_type`-Caps PA1/PA2=10, BA=15, hybrides Offline-`LocalContextIndex`-Retrieval, Statuspriorität, CT-03), Sachliche Analyse (≤ 5 mit Dublettenschutz gegen Claim-Tracing), Roter Faden (`traegt`/`nebenpfad`/`bruch` nur mit ≥ 2 verifizierten Passagen) · Methoden-Advocatus auf validierter Planner-Diagnose (`APPLIED`-only, Check-`severity`, `profile_statuses`) · Zahlen-Konsistenz (`Decimal` inkl. Entitätszählungen ohne Rundungs-Fehlalarme) & Stärken (Anti-Floskel-Guard `is_flattery_only`, Gate-2-prüfbar) · Literatur-Aktualität (0 Modellaufrufe, 5 deterministische Quellenrollen, Klassikerschutz, `strict_offline_notice`), Pflichtliteratur/Gegenpositionen nur mit lokalem Bestand, sonst `DISABLED` (externe DBs fail-closed 403).
- Vereinheitlichter **S4-Methodenkatalog (`GET /api/v1/assessments/methods`)** auf Basis von **18 `DRAFT`-Methodenprofilen** unter `config/method_profiles/` (alle mit Check-`severity` und Konzept-Metadaten; 1:1 deckungsgleich mit `adaptive_assessment.METHOD_CHECKS`); `frontend/assessment_review.py` bezieht die Methodenliste dynamisch von S4 statt der früheren 9 Hardcodes.
- Integration in den unabhängigen KI-Review: paralleler Lauf (`enable_s2_agents: true`) auf eigener Dokumentkopie und eigenem Budget, Roh-Befunde im 3-Gate-Trichter, Gate 2 im Review-Pfad mit eigenem Budget aktiv, Laufbericht `GET /s2-results` hinter `released()` und im `scientific_snapshot_hash`; Übernahme je Kriterienentscheidung über `include_s2_finding_ids` + Anzeigevorschlag `suggested_criterion` (keine Vorauswahl).
- Synthetische Minimal Pairs (`tests/fixtures/s2_minimal_pairs.py`, `s2-minimal-pairs.v1`) für alle 9 Agenten sowie S2-Audit-Härtungen ergänzt (Frontend-Container-Isolation ohne Backend-Import, End-to-End `POST /finding-feedback` für S2-Befunde, rollenabhängige Aktualität via `dynamic_age_profile`, abkürzungsfeste `Decimal`-Zählprüfung inkl. `1.200`/`n = ...`, tolerante PDF-Verankerung in `enrich_graph_with_s2` & `method._locate`, `APPLIED`/`work_type`-Filter für Methodenprofile, BA-Cap-Prompt & exakte Track-4-Regel-IDs); alle 37 Architekturfragen (`A3-01`–`A3-37`) und `S2-01`–`S2-05` in [docs/entscheidungen_und_offene_fragen.md](docs/entscheidungen_und_offene_fragen.md) dokumentiert. Gemessen (Mock-Modelle, Windows): **33/33** S2-Tests & **70/70** P4-/UI-/Contract-/API-Regressionen bestanden (vorheriger Gesamtlauf: **1.602 bestanden**, 8 Windows-/Node-Skips, 11 vorbestehende `test_provisioning_boundary.py`-Fehlschläge mangels Docker Compose, **85,21 %** Coverage); `ruff`, `ruff format`, `compileall`, `check_documentation.py` und `privacy_dlp.py` grün ([docs/status_und_validierung.md](docs/status_und_validierung.md)).

## 2026-12-21 — P4-Audit-Härtung: Gates, Kolloquium, Decision Ledger & Fließtext

- Gate 1: deterministisches `REGEL`-„nein“ einer Kernfrage läuft immer über Gate 2b, Abwesenheitsbehauptungen werden nie `VERIFIED_HARD`; Mindestumfang für jedes Zitat (`QUOTE_TOO_SHORT`); Quellen-ID-Prüfung nur gegen Literaturverzeichnis-Einträge statt Volltext; gedruckte Seitenlabels werden im Produktionspfad deterministisch abgeleitet (`derive_printed_page_map`).
- Gate 2: unbekannter Hersteller des erzeugenden Modells führt fail-closed zu `GATE2_UNAVAILABLE` statt zu einem Prüfaufruf ohne Herstellerausschluss; in 2a gestoppte S1-Befunde bleiben als unklar sichtbar.
- Gate 3: S2-Dubletten überschreiben Relevanz/Sicherheit eines S1-Befunds nicht mehr (sichtbare Abweichungsflags); keine Schablonen-Kolloquiumsfragen mehr (Richtwert-Hinweis `COLLOQUIUM_BELOW_GUIDELINE`), Claim-Tracing-Fragen nur mit zulässigem Quellbefund, Fairness-Sperre gegen suggestive Fragen.
- Decision Ledger & Bericht: vom Qualitätsfilter verworfene/gestoppte Befunde sind nicht übernehmbar (`funnel_states`); `report.py` übernimmt die im Ledger zugeordneten Schicht-2-Befunde.
- Fließtext: Entwürfe sind an die Ledger-Auswahl gebunden (`ledger_basis_sha256`; veraltete Entwürfe mit verworfenen Befunden werden nicht mehr ausgeliefert), Gutachter-Revisionen werden validiert (`HUMAN_REVISED`), KI-Prosa erhält einen deterministischen Neuinhalts-/Neuwertungs-Guard.
- Legacy-`V1`–`V5`-Ereignisse tragen das über `STAGE_MAPPING_V_TO_GATE` abgeleitete `gate_stage`; gespeicherte schicht-1-v1-Befunde werden beim Import migriert. S2-Claim-Tracing wertet eine wiederholte Forschungsfrage nicht mehr als Beleg. Regressionstests: `tests/unit/test_p4_audit_hardening.py` und erweiterte `tests/integration/test_p4_funnel_and_routes.py`; Gesamtlauf 1.677 bestanden, 0 Fehlschläge, 85,99 % Coverage.

## 2026-12-21 — 3-Gate-Qualitätsfilter, Unified Finding Contract v2 & Post-Ledger-Fließtext (AP 0–AP 6)

- Additiven Unified Finding Contract v2 (`scientific_relevance` strikt getrennt von 5-stufiger `evidence_certainty`, explizite `FindingState`-Zustandsmaschine, V1–V5↔Gate-1–3-Abbildung) sowie S3-/S5-Schnittstellen (`contracts.py`, `finding_interfaces.py`) ergänzt.
- Dreistufigen Qualitätsfilter implementiert: **Gate 1** (`gate1.py`, toleranter Zitatabgleich mit Offset-Mapping, Seiten-/Rechen-/Quellenprüfung, versionierte Relevanz-Regeltabelle `relevance-rules.v2` 100 % Python), **Gate 2** (`gate2.py`, herstellerverschiedenes Skeptiker-Gate 2a/2b über `LLMGateway` inkl. Offline-Gegenbelegsuche via `LocalContextIndex` & ehrlichem `GATE2_UNAVAILABLE`-Fallback), **Standardregel-Brücke** (`standard_rule_bridge.py`, `show_tendency=False`) und **Gate 3** (`gate3.py`, S1/S2-Cross-Finding ohne Überschreiben, CT-03 `2.3-K1/K4/E3`, Block-Karten 1–4, 5–10 faire Kolloquiums-Fragen, optionales 3-Perspektiven-Panel Default AUS).
- Nachgelagerten Post-Ledger-Fließtext-Entwurf (`prose_drafter.py`) sowie 4 Embargo-geschützte API-Routen (`GET /quality-filter`, `GET/POST /prose-draft`, `POST /prose-draft/revisions`) im bestehenden `AssessmentWorkflow` ergänzt; nur übernommene Befunde mit Befund-ID je Satz, Gate-1-Nachprüfung, Noten-/Punkte-Guard und append-only Ledger-Revisionen. `MANUAL_ONLY` blieb unverändert; `report.py` filtert zusätzlich vom Qualitätsfilter verworfene Befunde (siehe ADR-013).
- `ADR-013` sowie alle 34 Architekturfragen (`A4-01`–`A4-34`) in [docs/entscheidungen_und_offene_fragen.md](docs/entscheidungen_und_offene_fragen.md) dokumentiert; `schicht-1`-Adapter (`s1_findings_to_s3`, `to_schicht1_gate_report`) ergänzt und nach dem Merge verdrahtet (siehe Eintrag „Schicht 1 im gemeinsamen Qualitätsfilter“); Audit-Härtungen ergänzt. Gemessen (Mock-Modelle, Windows): 32/32 P4-Tests & 555/555 Security-/P4-/Assessment-Regressionen bestanden (vorheriger Gesamtlauf: 1.567 bestanden, 8 Windows-/Node-Skips, 11 vorbestehende `test_provisioning_boundary.py`-Fehlschläge mangels Docker Compose, 85,42 % Coverage); `ruff`, `compileall`, `check_documentation.py`, `privacy_dlp.py` und Offline-Benchmarks grün ([docs/status_und_validierung.md](docs/status_und_validierung.md)).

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
