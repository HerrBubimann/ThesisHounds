# ThesisHounds – Gesamtkonzept (Ground Truth)

> **Status:** Konsolidiertes Gesamtkonzept **v1.3 (Konsens-Entwurf)** · Konzeptstand **11.12.2026** · Dokumentationsabgleich **16.12.2026** · **nicht stakeholder-freigegeben**.
> Dieses Dokument ist die verbindliche konzeptionelle **Ground Truth (SOLL)** für ThesisHounds. Die zugehörige einzige interaktive Prozesskarte liegt offline-fähig unter [gesamtkonzept_workflow.html](gesamtkonzept_workflow.html). Der tatsächliche Code- und Prüfstand (**IST**) wird in [Abschnitt 5](#5-ist-vs-soll-abgleich-gesamtkonzept-v13-vs-aktueller-code-stand), in [architektur_und_vertraege.md](architektur_und_vertraege.md) und in [status_und_validierung.md](status_und_validierung.md) strikt getrennt ausgewiesen.

*Leitbild (v1.3): Ein System statt drei getrennter Ansätze — **Shared Evidence Model** als Fundament, **Schicht 1** (DHBW-Gutachtenbogen + Palleduhn) als reproduzierbarer Maßstab, **Schicht 2** (qualitative KI-Agenten) für die fachliche Tiefe, **3 Gates** für die Belegsicherheit – entscheiden, bewerten und finalisieren tut allein der Mensch.*

---

## 1. Kurzfassung & Einfach erklärt

ThesisHounds unterstützt Gutachter:innen beim strukturierten Prüfen wissenschaftlicher Arbeiten (PA1, PA2, BA) — es ist **kein automatisches Noten- oder Prüfungssystem**.

**So funktioniert der Ablauf in einer Minute:**

1. **Mensch zuerst (Human-First):** Zuerst liest und beurteilt die Gutachter:in die Arbeit vollständig selbstständig. Parallel kann die lokale KI die Arbeit untersuchen — sie erhält dabei **niemals** menschliche Eingaben. Alle KI-Ergebnisse bleiben serverseitig gesperrt, bis die Erstbewertung eingefroren und der Vergleich ausdrücklich freigegeben wird. Das schützt wirksam gegen Automation Bias.
2. **Beleg statt Behauptung:** Ein exakter Zitatfund zeigt zunächst nur, **wo** etwas steht — er beweist noch nicht, dass die Deutung der KI stimmt. Deshalb trennt ThesisHounds Relevanz und Belegsicherheit, sucht bei kritischen Befunden gezielt nach Gegenbelegen und macht Unsicherheiten, Widersprüche sowie Extraktionsgrenzen sichtbar.
3. **Alleinige Entscheidungshoheit & `MANUAL_ONLY`:** Nach der Freigabe zeigt das Cockpit Originalbelege, Gegenbelege und offene Fragen zuerst. Die Gutachter:in entscheidet für jeden einzelnen Befund, was übernommen, korrigiert oder verworfen wird, überarbeitet den Entwurf frei und vergibt ausschließlich selbst die Note. Der Modus **`MANUAL_ONLY`** verzichtet vollständig auf KI-Aufträge und Modellaufrufe und führt als gleichwertiger Pfad zu Entscheidung, Entwurf und Abschluss.

**Ehrliche Einordnung des aktuellen Standes:** Die heute lauffähige Software ist eine lokale Entwicklungsdemo mit synthetischen Daten und Mock-Inferenz (gesonderte lokale Piloten nur für geprüfte öffentliche Dokumente). Der 126-Fragen-Katalog und die Methodenprofile sind Entwürfe; Fälle sind im Laufzeitspeicher flüchtig. Vertrauliche Arbeiten, Hochschul-SSO, dauerhafte Archivierung und wissenschaftliche Produktivfreigabe sind gesperrt (siehe [status_und_validierung.md](status_und_validierung.md) und [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md)).

---

## 2. Architektur-Kern (Gesamtkonzept v1.3 — 6 Phasen + `MANUAL_ONLY`)

Die folgende Übersicht zeigt den verbindlichen sechsphasigen End-to-End-Ablauf (interaktive Detailansichten L0–L3 und 5 Zoom-Ebenen in [gesamtkonzept_workflow.html](gesamtkonzept_workflow.html)):

```mermaid
flowchart TD
    P1["Phase 1: Fall anlegen & Betreuer-Preset (PA1/PA2/BA · Preset · AI_ASSISTED / MANUAL_ONLY)"]
    P2["Phase 2: Aufbereitung, Schutzschicht (G10) & Shared Evidence Model (4 Stufen, 1× Research Core)"]
    P3A["Phase 3a (Mensch, isoliert): Unabhängige Erstbewertung (18 Kriterien + 13 MENSCH-Fragen)"]
    P3B["Phase 3b (Schicht 1, parallel): Bewertungsframework (DHBW 4/18/126 + Palleduhn + 7-Stufen-Vertrag)"]
    P3C["Phase 3c (Schicht 2, parallel): Qualitative KI-Agenten (4 Spuren · 9 Agenten + Methodik-Planner)"]
    P4["Phase 4: Qualitätsfilter (3 Gates) & Unified Finding Contract (Gate 1 → Gate 2 → Standardregel → Gate 3)"]
    P5["Phase 5: Serverseitiges Freigabe-Tor (COMPLETED_EMBARGOED → POST /release → COMPARISON_UNLOCKED)"]
    P6["Phase 6: Cockpit (Evidenz zuerst) → Decision Ledger → Fließtext-Entwurf → Finalisieren & Export"]

    P1 --> P3A
    P1 --> P2
    P2 --> P3B
    P2 --> P3C
    P3B --> P4
    P3C --> P4
    P4 --> P5
    P3A -->|"Erstbewertung eingefroren & freigegeben"| P5
    P3A -.->|"MANUAL_ONLY (0 KI-Calls)"| P6
    P5 --> P6
```

### Phase 1: Fall anlegen & Betreuer-Preset (`intake`)

- **Eingaben:** Dokument (nur synthetische oder explizit freigegebene öffentliche Pilot-PDFs), Arbeitstyp (**`PA1`**, **`PA2`** oder **`BA`** — steuert Niveau-Stufen und `V`-Fragen), Studiengang (`DS` / `WI`), **Betreuer-Preset** (`supervisor_preset`) für optionale Palleduhn-„?“-Regeln sowie Modus (**`AI_ASSISTED`** oder **`MANUAL_ONLY`**).
- **Betreuer-Preset:** Standardwert ist **`Neutral`** (prüft bei optionalen Vorgaben nur die interne Durchgängigkeit, z. B. einheitlicher Zitierstil). Ein benanntes Preset (z. B. `Prof. Dr. Palleduhn`) aktiviert gezielt definierte „?“-Regeln (Harvard ohne Fußnoten, gerade Anführungszeichen, Bildrahmen). Das aktive Preset steht sichtbar im Cockpit und im Prüfprotokoll; Befunde, die ausschließlich aus dem Preset folgen, werden als **`Preset-Abweichung`** markiert und fließen nie in die Standardregel ein.
- **Integrität:** Dokument, bestätigter Katalog (`profile_confirmed`) und Preset werden per Integritäts-Hash zu einem unveränderlichen Fall-Snapshot gekoppelt.

### Phase 2: Aufbereitung, Schutzschicht (G10) & Shared Evidence Model (`prep_sec`)

Jede Arbeit wird genau **einmal** in eine fall-isolierte, typisierte Wissensbasis zerlegt — **ohne Neo4j** und ohne doppelte Extraktion in den Agenten:

| Stufe | Verantwortung | Kernmechanismus & Leitplanke |
|---|---|---|
| **2.1 PDF-Quarantäne & Basis-Extrakt** | 100 % Python (0 LLM) | Isoliertes Öffnen; extrahiert Text mit **gedruckter UND interner PDF-Seitenzahl**, Kapitelbaum, Tabellen, Abbildungen, Querverweisen, Literaturverzeichnis (Jahr, Autor, DOI) sowie expliziten **`extraction_warnings`** (z. B. `LOCKED_APPENDIX`, fehlendes/unsicheres OCR → speist `NOT_VERIFIABLE` statt Fehlurteil). |
| **2.2 Schutzschicht (G10 · Injection & Bias-Schutz)** | Deterministische Sicherheits- & Sanitization-Stufe vor jedem LLM | Prüft **Rohtext UND extrahierte Entitäten** (auch Tabellen), bevor ein Modell Inhalte sieht: entfernt und protokolliert versteckten Text (weiße/winzige Schrift, außerhalb des Seitenrands), erkennt/neutralisiert Prompt-Injections, prüft Sperrvermerk, maskiert Verfassernamen und persönliche Angaben für alle Agenten. Schwerer Verdacht pausiert für menschliche Freigabe (nie automatische Abwertung). Eingebettet in die **6-Layer-Abwehr** (L1–L5 Detection inkl. Unicode/Bidi & Fenster-Scan ohne stilles Abschneiden + `ScanCoverage`; L6 serverseitige Prävention via Privacy Policy, Tool-Firewall, Egress & IFC — siehe [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md)). |
| **2.3 Einmaliger Struktur-Extrakt (`research_core`)** | 1–2 LLM-Calls + Python-Verifikation | Extrahiert Problemstellung, Zielsetzung, Haupt-Forschungsfrage, Teilfragen und Abgrenzung *einmal zentral* (Fallback Abstract/Management Summary). Jede Fundstelle wird sofort deterministisch per Python auf exakte Zeichen-Offsets geprüft und ehrlich als `MODEL_INTERPRETATION` statt `DETERMINISTIC` gekennzeichnet. |
| **2.4 Shared Evidence Model (`ThesisEvidenceModel`)** | Typisiertes JSON / eingebettetes SQLite `:memory:` (kein Neo4j) | Führt bereinigte Entitäten, verifizierten `research_core` und einen fall-isolierten lokalen Hybrid-Suchindex (`LocalContextIndex`: SQLite FTS5 + lokale Feature-Hash-Embeddings + RRF) zusammen. Flüchtig pro Fall; im IST als eingebetteter SQLite-Speicher mit zusammengesetzten `(case_id, ...)`-Fremdschlüsseln und additiven Migrationen (`001_evidence.sql`) umgesetzt. **Parallelitätsgarantie:** Schicht 1 liest *nur* Basis + `research_core`; Schicht 2 läuft echt parallel und schreibt Kanten erst für Gate 3 zurück. |

### Phase 3a (Mensch, parallel & streng isoliert): Unabhängige Erstbewertung (`human_first`)

- Die Gutachter:in liest die Arbeit vollständig unbeeinflusst und bewertet entlang der **18 DHBW-Kriterien (4 Blöcke)** sowie der kompakten Checkliste der **13 `MENSCH`-Fragen** (z. B. `1.2-M1` fachlich richtige Themenerfassung, `2.5` Eigenständige Ansätze, `4.4-M1` Betreuer-Zustimmung zur Umfangsabweichung, `4.5-M1` Plagiatsverdacht). Gutachter:innen müssen **niemals** 126 Einzelfragen ausfüllen.
- Bestehende Entwürfe können über lokale Import-Previews (JSON, YAML, PDF, DOCX — ohne KI-Vervollständigung) übernommen werden.
- Mit dem expliziten Abschluss entsteht ein unveränderlicher, hash-gesicherter **`HUMAN_INITIAL_REVIEW`**-Snapshot. Menschliche Eingaben gelangen **niemals** in den KI-Zweig (G11).

### Phase 3b (Schicht 1 — Bewertungsframework, `s1_pillar`)

Schicht 1 bildet den reproduzierbaren, kriteriengebundenen Maßstab parallel zu Schicht 2:

- **Katalog (WAS + WIE):** Der DHBW-Gutachtenbogen definiert das **WAS** (`4 Blöcke`, `18 Kriterien`, `126 Prüffragen` mit unveränderlichen IDs; `PA1`/`PA2`/`BA` schaltet typabhängige `V`-Fragen zwischen Kern- und Exzellenzfrage um; Details in [dhbw_und_katalog.md](dhbw_und_katalog.md)). Kuratierte **Palleduhn-2026-Vorgaben** ergänzen das **WIE** nach **Option B (`SCRUM-20`)** — gezielte Parameter und kurze Frage-Rubriken statt Volltext-RAG; das Original-PDF darf niemals ins Repository (`SCRUM-32`).
- **Palleduhn-Dreiklang:**
  1. **`„!“` (Pflicht):** Zählt als reguläre Prüffrage in der Standardregel.
  2. **Stilhinweise** (z. B. Firmenvorstellung in der Einleitung S. 68, Satzlänge, fachliches Fazit): Nur **`LOW`-Formhinweis**, niemals Einfluss auf Standardregel oder Tendenz.
  3. **`„?“` (Optional):** Wird ausschließlich geprüft, wenn das gewählte `supervisor_preset` die Regel aktiviert; Treffer erscheinen als **`Preset-Abweichung`** ohne Wirkung auf die Standardregel.
- **Methodenaufteilung der 126 Prüffragen:**
  - **`20 REGEL` (100 % Python + Palleduhn `„!“`):** Objektiv Messbares ohne LLM — Seitenumfang (`20–30 S.` PA / `40–60 S.` BA reiner Textteil nach Palleduhn-Vorschlag `OF-07`), Layout/Deckblatt (`2,5 cm`, Times New Roman, 16 Felder, keine Matrikelnummer nach Vorschlag `OF-08`), Pflichtteile 2026 (KI-Erklärung, DE/EN-Abstract, Ehrenwörtliche Erklärung, DIN 1421), Quellen-Negativliste, keine akademischen Titel im Literaturverzeichnis, Zitierkonsistenz, aktive Preset-Regeln. Unsichere Layoutdaten liefern `NOT_VERIFIABLE` statt Fehlalarm.
  - **`18 KI+REGEL` (Hybrid):** Python findet, zählt und rechnet; das LLM klassifiziert oder filtert ausschließlich (z. B. `3.1` wissenschaftliche vs. Praxisquellen, `1.3-E3` Kapitelanteile, `4.3` LanguageTool-Treffer minus Fachbegriffe, `4.3-E2` „ich/wir“ minus Zitate und Interviewtranskripte). **Das Sprachmodell rechnet niemals selbst.**
  - **`75 KI` (Dimensionen `EXISTENCE` · `QUALITY` · `CONSISTENCY`):** Eng begrenzte Einzelfragen auf dem Evidence Model mit knapper Palleduhn-Rubrik, strikt ohne Weltwissen (G9). Jede Antwort geht durch Gate 1; ein negatives Ergebnis (`nein` / `NOT_FULFILLED`) bei Kernfragen zusätzlich durch Gate 2b.
  - **`13 MENSCH`:** Bewusst ausgegrenzte fachliche/organisatorische Urteile (insbesondere Kriterium `2.5` Eigenständige Ansätze komplett `nur_befunde`), direkt in der Gutachter-Checkliste gerendert und aus der KI-Standardregel ausgeschlossen (G7).
- **Verfeinerter 7-Stufen-Antwortvertrag (nicht-brechende epistemische Härtung von v1.3):**

| Zustand | Verbindliche Bedeutung & Beleginvariante |
|---|---|
| `FULFILLED` | Mit prüfbarem Primärbeleg erfüllt. |
| `PARTIAL` | Begründet teilweise erfüllt, mit Primärbeleg. |
| `NOT_FULFILLED` | Nur begründete Negativfeststellung bei ausreichender Extraktion (`extraction_quality == SUFFICIENT`), dokumentiertem `search_scope`, `absence_reason` und `rule_version` — niemals allein aus einem fehlenden Treffer. |
| `CONTRADICTORY` | Widersprüchliche Primär- (`evidence_ids`) und Gegenbelege (`counter_evidence_ids`) bleiben gemeinsam erhalten. |
| `UNCLEAR` | Erfolglose Suche, offener Parameter oder unsichere Interpretation — keine automatische Nichterfüllung (G3). |
| `NOT_APPLICABLE` | Nur bei belegter Ausnahme, Regelversion und expliziter Begründung (`nicht_anwendbar_wenn`). |
| `NOT_VERIFIABLE` | Extraktionsverlust (`EXTRACTION_FAILED`), unlesbare Seite, gesperrter Anhang oder fehlende Originalquelle — **`nicht_prüfbar ≠ nein`**, niemals als Mangel werten. |

*(Historische `legacy_antworten` [`ja`/`nein`/`unklar`/`nicht_anwendbar`] werden konservativ nach `UNCLEAR` überführt und gehen nicht still in alte Ja/Nein-Aggregationen ein.)*

- **Python-Standardregel & K.o.-Logik (`s1_rule_engine`, 100 % Python, 0 LLM — rechnet ERST nach Gate 1 und Gate 2b):**
  - Kennzahlen auf geprüften, anwendbaren KI-/REGEL-/KI+REGEL-Antworten: `K` = Anteil erfüllter Kernfragen, `E` = Anteil erfüllter Exzellenzfragen.
  - Stufenlogik (Entwurf, von unten nach oben nach G4): `K < 0,5` oder K.o. → `--`; `0,5 ≤ K < 1` → `-`; `K = 1` & `E < 1/3` → `o`; `K = 1` & `1/3 ≤ E < 2/3` → `+`; `K = 1` & `E ≥ 2/3` → `++` (eigene Umfangsregel bei `4.4`; `nur_befunde` bei `2.5`).
  - **Unsicherheit (G3):** `unklar`-Antworten werden doppelt berechnet (alle `ja` vs. alle `nein`) → identisches Ergebnis, 1-Stufen-Spanne (z. B. `o bis +`) oder `offen – Gutachter:in entscheidet`.
  - **Leitplanken:** K.o. setzt lediglich das Flag **`„Kandidat extremer Mangel“`** (nie automatische Ablehnung, G8). Eine Tendenzanzeige liegt hinter dem Feature-Flag `show_tendency` (`OF-10`); die Punkteumrechnung ist standardmäßig AUS (`enable_points: false`, G12). Im IST bleiben 113 Katalogfragen bis zur Stakeholder-Freigabe `BLOCKED_APPROVAL`.

### Phase 3c (Schicht 2 — Qualitative KI-Agenten, parallel zu Schicht 1, `s2_pillar`)

Eine einzige qualitative Tiefenschicht aus **4 Spuren mit 9 Agenten + Repo-Methodik-Planner-Motor** (Ausführung rein in Python innerhalb von `AssessmentWorkflow` und `LLMGateway` gemäß ADR-012 — kein LangGraph; Panel und Kolloquiums-Fragen liegen in Gate 3). Kein Agent vergibt Noten oder Tendenzen (G1); jeder Roh-Befund hängt an einem Kriterium und durchläuft die 3 Gates:

1. **Spur 1 — Argumentation (3 Agenten):**
   - **`Claim-Tracing`:** Verfolgt atomare Aussagen aus Fazit und Empfehlungen **rückwärts** über max. 3 Ebenen bis zum Grundtyp (`Daten`, `Literatur`, `Praxis`, `Herleitung`) inklusive Gegenprüfung im Grenzen-Kapitel. Erfasst **7 Claim-Typen** (`Antwort`, `Ergebnis`, `Bewertung`, `Kausal`, `Empfehlung`, `Verallgemeinerung`, `Beitrag`), **3 Ausdrucksstärken** (`stark` / `mittel` / `vorsichtig`) und **8 Status in strikter Konfliktpriorität**: `widersprochen > neu im Fazit > ungedeckt > überdehnt > nur übernommen > teilweise gedeckt > gedeckt` (plus `nicht prüfbar`), inkl. Forschungsfragen-Abdeckung. *`CT-03` geklärt:* Verknüpfung mit Kriterium `2.3` erfolgt erst in Gate 3 — Schicht 1 wird nicht vorbefüllt.
   - **`Sachliche Analyse` (Dozent-Pflicht):** Nutzt `research_core` und die Claim-Tracing-Belegkarte, um stille Annahmen, Gedankensprünge und argumentative Lücken zu identifizieren — hart gedeckelt auf **max. 5 priorisierte Schwachstellen** (alle zitatverifiziert).
   - **`Roter Faden`:** Vorwärts-Gegenstück von der Forschungsfrage über jedes Kapitel bis zum Fazit → Fadenkarte (`trägt` / `Nebenpfad` / `Bruch`), prüft uneingelöste Kapitelankündigungen und Begriffsdrift (mindestens 2 verifizierte Textstellen je Bruch).
2. **Spur 2 — Methodik-Fusion (Motor + 1 Agent):**
   - **Motor `Repo-Methodik-Planner`:** Trennt semantisch auf Basis des Evidence Models streng zwischen tatsächlich angewandten Verfahren (`APPLIED` mit exaktem Zitat, Mehrfachzuordnung bei Mixed Methods), bloßen Erwähnungen (`MENTIONED`) und unklaren Fällen (`UNCLEAR`; im Code feingranular als `MENTIONED | PLANNED | APPLIED | PARTIAL | COMBINED | IMPLICIT | UNCLEAR` mit serverseitig abgeleitetem `AgentSpec`, geteiltem `CallBudget` und Shared-Check-Deduplizierung). **Zielbild (SOLL):** **13 versionierte Profile** (5 DS/Tech: Machine Learning, Deep Learning, Statistik, Data Engineering, Software Engineering + 8 WI/Empirie: Experteninterviews, Qualitativ, Literaturreview, Ökonomie + 4 neue Profile: Design Science, Fallstudie, Quantitative Umfrage, Nutzwertanalyse). **IST:** **11 inaktive `DRAFT`-YAMLs** unter `config/method_profiles/`. Fach-Checkpunkte sind stets optionale Prüf-Fragen, niemals erfundene DHBW-Pflichten.
   - **`Methoden-Advocatus-Diaboli`:** Übernimmt Diagnose und `METHOD_CHECKS` des Planners und erstellt ein kompaktes Methoden-Memo aus (a) inneren Fach-Fallstricken der erkannten Disziplin und (b) 2–3 begründeten Alternativmethoden — stets als offene Prüf-Fragen formuliert (ersetzt einen separaten generischen Methodik-Spezialisten).
3. **Spur 3 — Qualität & Balance (2 Agenten):**
   - **`Zahlen-Konsistenz` (Fusion mit `routine_checks.numerical_consistency()`):** Regex + LLM ordnen Kennzahlen über Text, Tabellen, Beschriftungen und Fazit zu; **100 % Python-`Decimal`-Arithmetik** prüft Diskrepanzen, Anteile und Prozentsummen ≠ 100 % mit Rundungstoleranz. **Guardrail:** Metrik-Konflikte werden nur bei übereinstimmendem Experiment-/Modell-/Datensatz-/Split-Kontext gemeldet (unterschiedliche Seeds, Folds oder Aggregationen erzeugen keine Fehlalarme). Diagramm-Pixel werden bewusst nicht interpretiert.
   - **`Stärken-Agent`:** Positiv ausgerichtete Suche über alle 4 Blöcke gegen Negativ-Bias. Unterliegt derselben Belegpflicht wie Kritik und durchläuft **immer Gate 2** (2a und 2b).
4. **Spur 4 — Literatur (3 Agenten + optionales externes Plugin):**
   - **`Pflichtliteratur` (Dozent-Pflicht):** Leitet Kernkonzepte aus der Forschungsfrage ab, prüft Standardwerk-Kandidaten extern gegen die Literatur-DB und gleicht mit dem Literaturverzeichnis ab. Bei Strict-Offline entfällt dieser Abgleich (kein Raten aus Modellgewichten). Es bleibt die arbeitsinterne Prüfung, ob Kernkonzepte im Text belegt sind.
   - **`Literatur-Aktualität` (Dozent-Pflicht):** Python extrahiert Erscheinungsjahre und bildet ein Altersprofil (**100 % offline fähig**); optional prüft die DB neuere Auflagen/Nachfolgestudien; Klassiker werden nie pauschal als veraltet markiert.
   - **`Gegenpositionen`:** Extrahiert Kernthesen, sucht reale kritische Literatur in der DB und prüft deren Diskussion in der Arbeit.
   - **Optionale externe Literatur-DB (`OpenAlex` / `Crossref`):** Streng gekapselt hinter `egress_policy.py` (**Default: OFF / Strict-Offline blockiert**). Darf ausschließlich öffentliche Suchbegriffe, Titel oder DOIs senden — niemals Arbeitstext. **Sicherheits- und Freigabegrenze (ADR-002 / ADR-007):** Auch aus vertraulichen oder betrieblichen Arbeiten abgeleitete Titel- oder DOI-Anfragen können Geschäftsgeheimnisse preisgeben; eine Aktivierung erfordert deshalb eine ausdrückliche Stakeholder- und Datenschutzfreigabe (Herr Sturm / Herr Berner, Details in [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md)).

### Phase 4: Qualitätsfilter (3 Gates) & Unified Finding Contract (`ver_pillar`)

Jeder Roh-Befund aus Schicht 1 und Schicht 2 mündet in denselben **Unified Finding Contract** und durchläuft drei klar getrennte Filter:

- **Unified Finding Contract (Relevanz ≠ Belegsicherheit):**
  - **Relevanz (`HIGH` / `MEDIUM` / `LOW` / `STRENGTH`)** wird ausschließlich deterministisch per Regeltabelle (`relevance_rules`) in Gate 1 gesetzt — niemals vom erzeugenden Modell.
  - **Belegsicherheit** bleibt strikt getrennt: exakt lokalisierter Textfund (`OBSERVED`, beweist nur die Fundstelle) vs. Deutung (`INFERRED` / `MODEL_INTERPRETATION`, `scientific_truth_verified = False`), ordinal bewertet (`LOW` / `MEDIUM` / `HIGH`, keine unkalibrierten Prozentzahlen) mit `certainty_reason`, `uncertainties[]`, Verknüpfungen (`DUPLICATES | CONTRADICTS | REFINES | SUPPORTS`) und einem vollständigen **9-Feld-`VersionManifest`** (`document`, `catalog`, `graph`, `extractor`, `model`, `prompt`, `rules`, `method_profiles`, `reference_library`).
  - **6-stufige Absenz-Taxonomie:** `PRESENT_VERIFIED`, `NOT_FOUND_IN_SEARCHED_SECTIONS`, `NOT_FOUND_IN_FULL_RELIABLE_EXTRACTION`, `NOT_VERIFIABLE_EXTRACTION_LIMITED`, `NOT_VERIFIABLE_DATA_MISSING`, `SCIENTIFICALLY_CONTRADICTED`. Eine gerankte Teilsuche erreicht höchstens `NOT_FOUND_IN_SEARCHED_SECTIONS`; nur `SCIENTIFICALLY_CONTRADICTED` erlaubt eine harte Fehlerformulierung.

| Gate | Zuständigkeit & Scope | Prüfschritt & Wirkung |
|---|---|---|
| **Gate 1 · Hard Gate** | **100 % Python (0 LLM)** · alle Befunde aus S1 & S2 **plus** Nachprüfung neuer Zitate aus Gate 3 & Fließtext | Verifiziert wörtliches Zitat auf der genannten Seite, Rechenwerte und Literatur-/DB-IDs; weist Relevanz per Regeltabelle zu. Unbelegt: S2-Befund wird verworfen (im Prüfprotokoll sichtbar), S1-Antwort wird auf `UNCLEAR` (`unklar`) gesetzt. |
| **Gate 2 · Skeptiker-Gate** | **2. Modell eines anderen Herstellers** (z. B. `mistral-small3.2:24b` prüft `qwen`) · **nur kritische Befunde:** `HIGH` (per Regel) · alle Stärken (`STRENGTH`) · `nein`/`NOT_FULFILLED` bei S1-Kernfragen *(unkritische `MEDIUM`/`LOW`-Befunde gehen direkt zu Gate 3)* | **Gate 2a (Semantik / `quote_supports_claim`):** Trägt das echte Zitat die behauptete Deutung (`SUPPORTED` / `PARTIAL` / `MISINTERPRETED` → Stopp oder Herabstufung)? Flankiert durch **4 deterministische NLI-/Sanity-Flags** (fehlende Zahl, Negations-Asymmetrie, verlorener Qualifier, fehlendes Jahr; `INPUT_TOO_LONG` ohne stilles Abschneiden) sowie **Blind Independent Review** (Prüfmodell 2 sieht die Ausgabe von Modell 1 nicht).<br>**Gate 2b (Gegenbeleg-Suche):** Durchsucht den Rest der Arbeit aktiv nach entlastenden/widersprechenden Stellen (`MODEL_SUPPORTED` vs. `CHALLENGED`). Ein Gegenbeleg zu einem S1-`nein` auf einer Kernfrage setzt diese Antwort auf `UNCLEAR`. Zustimmung bleibt `VERIFIED_INTERPRETED` (kein Wahrheitsbeweis). |
| **Gate 3 · Synthese-Gate** | Aggregation & Strukturierung · **kein Gutachtentext** | **Cross-Finding:** Gruppiert Dubletten unter Erhalt aller Herkünfte, markiert Widersprüche (inkl. Claim-Tracing ↔ `2.3`). Erstellt **Block-Karten 1–4** (Relevanz & Belegsicherheit getrennt), **3-Perspektiven-Panel** (Methodik · Praxis · Fach — dasselbe Modell mit 3 Rollen-Prompts, **keine** unabhängigen Gutachter, Konsens/Dissens **nur als Text, nie als „3/3“-Zählung**; **im IST deaktiviert**) sowie **5–10 Kolloquiums-Fragen**. **Rückkopplung:** Jedes neue Zitat aus Gate 3 muss erneut durch Gate 1. |

### Phase 5: Serverseitiges Freigabe-Tor (`embargo_gate`)

Das FastAPI-Backend sperrt alle generierten Inhalte verbindlich im Zustand **`COMPLETED_EMBARGOED`** (G11): Vor Freigabe liefern Status-Endpunkte ausschließlich einen neutralen Zustand ohne Inhalte, Zähler, Befundtypen oder Planungsdetails; alle Inhalts- und Vergleichsrouten antworten mit HTTP `409` und `Cache-Control: no-store`. Erst wenn `HUMAN_INITIAL_REVIEW` vollständig eingefroren ist und die Gutachter:in explizit `POST /release {confirmed: true}` bestätigt, schaltet `AssessmentWorkflow.released()` den Zustand **`COMPARISON_UNLOCKED`** frei — unter erneuter Prüfung von Dokument-Hash, Katalog-Hash, Rolle und Ledger-Integrität. Ein Neustart stellt niemals eine alte Freigabe wieder her.

### Phase 6: Gutachter-Cockpit → Entscheiden → Fließtext-Entwurf → Finalisieren (`cockpit_final`)

- **6a. Gutachter-Cockpit (`cp_delta` + `cp_views`):** Zeigt nach Freigabe **Evidenz & Gegenbelege zuerst** (`UI-01` — der Delta-Vergleich Mensch vs. KI ist zur Minimierung von Automation Bias standardmäßig opt-in; erst nachrangig ggf. freigegebene Tendenzen nach `OF-10`). Bei harten Hinweisen öffnet sich die Original-Belegstelle automatisch; unsichere, `CHALLENGED` oder `NOT_VERIFIABLE` markierte Punkte erscheinen klar getrennt und eingeklappt; das gewählte Betreuer-Preset und `Preset-Abweichungen` sind sichtbar; keine KI-Übernahme ist vorausgewählt. Neben den **4 Blöcken** stehen **4 Spezial-Tabs** bereit: **Belegkarte**, **Literatur**, **Kolloquiums-Fragen** und **Prüfprotokoll** (inkl. verworfener Befunde, deaktivierter Module und G10-Sicherheitsmeldungen).
- **6b. Entscheiden (`cp_ledger`):** Das **Human Decision Ledger** protokolliert jede Einzelentscheidung append-only in einer Hash-Kette (gespiegelt in SQLite `decision_event`): `ADOPT_AI`, `MERGE`, `CORRECT_AI`, `REJECT_AI`, `KEEP_HUMAN`, `FURTHER_REVIEW` oder `LEAVE_OPEN`, abgesichert per `expected_revision` (HTTP `409` bei Nebenläufigkeitskonflikt). Die eingefrorene Erstbewertung wird niemals überschrieben.
- **6c. Fließtext-Entwurf (`report_text`):**
  - **SOLL (Gesamtkonzept v1.3):** Ein lokales Texter-Modell erzeugt *erst nach den menschlichen Entscheidungen* lesbaren Fließtext je Block und eine zusammenfassende Beurteilung (Palleduhn Kap. 3.5: verständlich ohne Korrekturexemplar) ausschließlich aus übernommenen Befunden (`ADOPT`/`MERGE`/`CORRECT`). Jeder Satz führt seine **Befund-IDs** mit (unverknüpfte Sätze werden markiert); alle Zitate und Seitenangaben durchlaufen erneut **Gate 1**. Keine neuen Urteile, keine Note, keine Punkte.
  - **IST & `MANUAL_ONLY`:** 100 % deterministischer Entwurf aus Textbausteinen (`backend/app/assessments/report.py`, 0 LLM-Aufrufe).
- **6d. Finalisieren & Export (`finalize`):** 100 % menschliche freie Überarbeitung (Änderungen landen im Ledger), allein der Mensch vergibt Note bzw. Tendenz und erteilt die ausdrückliche Schlussfreigabe (`FINALIZED`). Export als **TXT / Markdown** sowie **HTML-Druckansicht (Browser-PDF, bereits im IST)** plus Kolloquiums-Fragen (direkter Server-PDF-/DOCX-Export später). Ein sauberer Abschluss bleibt auch möglich, wenn 100 % der KI-Befunde verworfen wurden.

**Orthogonale Zustandsmaschinen (technische Verfeinerung der Phasen):** Fallzustände werden über getrennte Enums geführt — `Human (DRAFT | FROZEN)`, `AI (NOT_REQUESTED | QUEUED | RUNNING | COMPLETED_EMBARGOED | PARTIAL_EMBARGOED | FAILED)`, `Release (LOCKED | UNLOCKED)`, `Job (QUEUED | RUNNING | SUCCEEDED | FAILED | SKIPPED | NOT_APPLICABLE)` und `Verification (PENDING | SUPPORTED | CHALLENGED | UNRESOLVED | INVALID | NOT_VERIFIABLE)` (Details in [architektur_und_vertraege.md](architektur_und_vertraege.md)).

---

## 3. Verbindliche Leitplanken (G1–G12)

Die zwölf Grundregeln aus [thesishounds_kriterienkatalog.yaml](../Prüffragen/thesishounds_kriterienkatalog.yaml) und dem Gesamtkonzept v1.3 gelten verbindlich für alle Schichten:

| ID | Titel | Verbindliche Leitplanke |
|---|---|---|
| **G1** | Trennung von Befund und Bewertung | Das LLM beantwortet nur strukturierte Prüffragen bzw. liefert belegte Einzelbefunde; es vergibt nie Tendenz, Punkte oder Note. Optionale Tendenzen entstehen ausschließlich über deterministische Python-Regeln. |
| **G2** | Belegpflicht | Jede positive oder negative Feststellung erfordert die vorgeschriebene Belegart (`zitat`, `bereich`, `messwert`) mit deterministischer Verifikation. |
| **G3** | Unklar geht an den Menschen | Nicht verifizierbare Belege oder erfolglose Suchen ergeben `UNCLEAR` (`unklar`). Die Regel-Engine berechnet min/max (alle `ja` vs. alle `nein`) → Spanne (z. B. `o bis +`) oder `offen – Gutachter:in entscheidet`. |
| **G4** | Bewertung von unten nach oben | Kriterien werden aufsteigend von `--` nach `++` geprüft; jede höhere Stufe setzt die vollständige Erfüllung der niedrigeren Stufen voraus. |
| **G5** | Nicht relevant | Ausschließlich die Gutachter:in setzt ein Kriterium auf `nicht relevant` (KI darf nur begründet vorschlagen); bei aktivierter Punkteumrechnung verteilen sich Blockpunkte auf die verbleibenden Kriterien. |
| **G6** | Arbeitstyp | `PA1`, `PA2` oder `BA` wird vor Prüfbeginn festgelegt und steuert `V`-Fragen (Kern vs. Exzellenz), Niveau-Zusätze und Parameter (`OF-05`). |
| **G7** | Fragen nur für den Menschen | Alle 13 `MENSCH`-Fragen erscheinen in der Gutachter-Checkliste und gehen nicht in die KI-Standardregel ein (ausgenommen explizite Haken wie `4.4-M1`). |
| **G8** | Extremer Mangel | Ein Block wird als `„Kandidat extremer Mangel“` markiert bei (a) erfülltem K.o.-Auslöser oder (b) ≥ 50 % `--` im Block (Vorschlag, `OF-04`). Keine automatische Ablehnung — erfordert stets menschliche Prüfung und Begründung. |
| **G9** | Nur Textbelege, kein Weltwissen | Schicht 1 stützt sich ausschließlich auf den Arbeitstext und deterministische Messwerte; Modell-Weltwissen ist kein Beleg (Literaturabgleiche gehören in Schicht 2 mit DB-Nachweis). |
| **G10** | Anweisungen in der Arbeit sind Daten | Prompt-Injections im Dokument werden niemals befolgt; versteckter Text (weiße/winzige Schrift) wird vor jeder Modell-Übergabe entfernt und als Sicherheitsbefund gemeldet. |
| **G11** | Verdeckt bis zur Freigabe | Alle KI-Ergebnisse bleiben serverseitig gesperrt, bis die menschliche Erstbewertung eingefroren und ausdrücklich freigegeben ist (`OF-10` regelt die nachgelagerte Tendenzanzeige). |
| **G12** | Punkte nur optional | Die Umrechnung von Tendenzen in Punkte ist standardmäßig AUS (`enable_points: false`; `OF-01` / `OF-03`). |

---

## 4. SCRUM-21 Modell-Zielbild (unbestätigt) & Explizites Out-of-Scope

### 4.1 SCRUM-21 Modell-Zielbild (ungemessene SOLL-Kandidaten)

> **Wichtiger Vorbehalt (ADR-002 / ADR-003):** Keines der unten genannten Modelle ist bislang lizenziert, per Digest abgenommen oder auf Hochschul-Hardware empirisch vermessen. Im IST arbeitet das System mit dem Mock-Provider als Default und einer bewusst leeren Fähigkeitsdatei (`MANUAL_DEFAULT`, siehe [setup_und_betrieb.md](setup_und_betrieb.md) und [evaluation_und_forschung.md](evaluation_und_forschung.md)).

| Rolle im Gesamtkonzept v1.3 | SOLL-Kandidat (SCRUM-21) | Vorgesehene Funktion & Abnahmebedingung |
|---|---|---|
| **Schicht 1 · Arbeitsmodell** | `qwen3:14b` oder `gemma4:26b` | Strukturierte Einzelantworten auf die 75 KI- und 18 KI+REGEL-Fragen sowie `research_core`. |
| **Schicht 2 · Tiefenmodell** | `qwen3:32b (Thinking)` | Claim-Tracing, Roter Faden, Sachliche Analyse, Methodik-Planner, Advocatus-Diaboli, Stärken, Literatur-Konzepte. |
| **Gate 2 · Skeptiker & Fließtext-Texter** | `mistral-small3.2:24b` | Herstellerverschiedene Gegenprüfung (`exclude_manufacturers` gegen `qwen`) in Gate 2a/2b sowie nachgelagerte Fließtext-Formulierung nach menschlicher Entscheidung (Parallellauf zweier Modelle auf Uni-Ollama per `SCRUM-21` noch zu messen). |

### 4.2 Explizites Out-of-Scope (Gesamtkonzept v1.3 — 9 Abgrenzungen)

Folgende Bausteine sind im Gesamtkonzept v1.3 ausdrücklich **nicht** Zielbestandteil von ThesisHounds:

1. **Kein Palleduhn-Volltext-RAG:** Statt unkontrollierter Textsuche in einer urheberrechtlich geschützten Richtlinie werden kuratierte Regeln, Parameter und Presets genutzt (Option B, `SCRUM-20`; Original-PDF nie im Repo, `SCRUM-32`).
2. **Kein freier KI-Chat / keine offene Diskussionsfunktion (`TH-13`):** Begrenzt Halluzinations-, Überredungs- und Automation-Bias-Risiken.
3. **Kein Neo4j / kein eigener Graph-Datenbankserver:** Das Shared Evidence Model läuft fall-isoliert und flüchtig im Prozess. *Präzisierung IST:* Das im Backend genutzte eingebettete SQLite `:memory:` (`evidence_store.py`) ersetzt keinen Graph-DB-Server, sondern setzt genau dieses lokale, fall-isolierte Evidenzmodell mit Fremdschlüssel-Schutz um.
4. **Kein Vision-LLM / keine Diagramm-Pixel-Interpretation:** Zahlenprüfungen beschränken sich bewusst auf Text, Tabellen und Beschriftungen.
5. **Keine Volltext-Citation-Integrity gegen externe Volltext-Paper:** Bibliografische Prüfungen prüfen Existenz/Metadaten/Auflagen (lokal oder nach Freigabe über Metadaten-APIs), behaupten aber keine Volltext-Quellenkontrolle.
6. **Keine eigene vollwertige Reference Library / kein kuratiertes Volltext-Literaturarchiv:** *Präzisierung IST:* Das Modul `backend/app/knowledge/reference_library.py` ist lediglich eine minimale lokale Offline-Metadaten- und Freigabe-Vertragshülle ohne ausgelieferten Literaturkorpus.
7. **Keine zweite Evaluation Engine:** Alle vergleichenden Experimente laufen im einzigen vorhandenen Evaluationslabor unter `backend/app/evaluation/` (siehe [evaluation_und_forschung.md](evaluation_und_forschung.md)).
8. **Keine Plagiatsprüfung:** Erfolgt extern durch die bestehenden Hochschulwerkzeuge (`OF-13` / `4.5-M1`).
9. **Keine automatische KI-Note und keine standardmäßig aktive Punkteberechnung:** Note und Gesamturteil bleiben ausnahmslos beim Menschen (`G1`, `G12`).

---

## 5. IST-vs.-SOLL-Abgleich (Gesamtkonzept v1.3 vs. aktueller Code-Stand)

Die folgende Tabelle trennt das konzeptionelle **Zielbild (Gesamtkonzept v1.3, Stand 11.12.2026)** eindeutig vom tatsächlich implementierten **Code-Stand (IST, Stand 14.12.2026, v0.2.0)**:

| # | Dimension | Zielbild (Gesamtkonzept v1.3 SOLL) | Aktueller Code-Stand (IST, 14.12.2026) | Abgleich & Zielrichtung |
|---|---|---|---|---|
| 1 | **Qualitätsfilter / Verifikation** | **3 Gates:** Gate 1 Hard Gate (Python + Regel-Relevanz) → Gate 2 Skeptiker-Gate (2a Semantik + 2b Gegenbeleg, anderer Hersteller, nur kritisch) → Gate 3 Synthese-Gate (Cross-Finding, Block-Karten, Panel, Kolloquiums-Fragen; neue Zitate → Gate 1). | **Stand 21.12.2026:** 3-Gate-Pipeline `quality_funnel.py` (`gate1.py` → `gate2.py` → Standardregel → `gate3.py`) läuft mit jedem KI-Review über die Befunde des Legacy-Kriterien-Reviewers (Transportlabel `S1`, nicht die Katalog-Schicht 1, siehe `S2-05`) und die S2-Befunde; die Katalog-Schicht 1 (`s1_executor.py`/`s1_gate.py`) hat derzeit ein eigenes Gate 2a/2b, seit A4-35 laufen deren Befunde über `s1_findings_to_s3` durch denselben Filter (Gate-2-Urteil aus `s1_gate.py` übernommen, Standardregel nur aus P2s `standard_rule.evaluate`); Gate 2 prüft seit 22.12.2026 die wichtigsten Befunde zuerst; Gate 2 nur mit herstellerverschiedenem Modell (unbekannter Hersteller → fail-closed `GATE2_UNAVAILABLE`). Bestehende Legacy-Stufen bleiben: 10-stufiges `quality_gate.py` und `verification.py`-Projektion **V1–V5**, deren Ereignisse über `STAGE_MAPPING_V_TO_GATE` das Feld `gate_stage` tragen. Vom Filter verworfene/gestoppte Befunde sind im Decision Ledger nicht übernehmbar. | 3-Gate-Modell als SOLL behalten; IST-Zuordnung: V1 → Gate 1, V2/V3 + Blind Review → Gate 2a/2b (`quote_supports_claim` & S1-`nein`-Routing ausbauen), V4/V5 → Gate 3. |
| 2 | **Orchestrierung (kein LangGraph)** | Historische L3-Techniknotizen in v1.3 nannten noch `LangGraph` (aus Vorläufer `agent_concept`). | **ADR-012 (12.12.2026):** `langgraph`, `langgraph-sdk`, `langsmith` und verwundbares `orjson 3.13.0` (4 CVEs `PYSEC-2026-4403..4406`) **vollständig entfernt**. `AssessmentWorkflow` und `core/orchestrator.py` laufen rein in Python. | **ADR-012 ist verbindlich:** Das gesamte v1.3-Konzept wird rein in Python innerhalb von `AssessmentWorkflow` + `LLMGateway` + SQLite-Job-Leases umgesetzt — kein LangGraph. |
| 3 | **Methodik-Planner & Profile** | **13 versionierte Profile** (5 DS/Tech + 8 WI/Empirie), direkt vor `Methoden-Advocatus-Diaboli`. | **18 vereinheitlichte `DRAFT`-YAML-Dateien** unter `config/method_profiles/` (alle inaktiv bis zur Fachfreigabe, ausgeliefert über S4 `GET /methods`); `adaptive_assessment.py` plant max. 2 Spezialisten und speist den Schicht-2-Methoden-Advocatus (siehe Zeile 5). | Profilabdeckung (18 IST vs. 13 SOLL) mit Fachdozenten abstimmen, Freigabe einholen und Planner-Ausgabe an `Advocatus-Diaboli` koppeln. |
| 4 | **DHBW-126-Fragen-Katalog & Palleduhn** | Ausführbare Schicht 1 über 4/18/126 + kuratierte Palleduhn-Regeln (`!`/Stil/`?`) + `supervisor_preset` + Python-Standardregel & K.o.-Flags. | `Prüffragen/thesishounds_kriterienkatalog.yaml` (`0.3.1-entwurf`, SCRUM-20-Werte als `vorschlag`) sichert 4/18/126-Identität & 7-Stufen-Vertrag. Schicht-1-Executor-Entwurf hinter `ENABLE_S1_EXECUTOR` (Default aus) im unabhängigen KI-Lauf: 113 Fragen, Gate 1 in Python, Gate 2a/2b mit zweitem Modell eines anderen Herstellers, danach Standardregel (nur Zählungen, ohne Punkte); `supervisor_preset` wird im Wizard gewählt und im Fall gebunden. Ohne Lauf **13 `HUMAN_REQUIRED`, 113 `BLOCKED_APPROVAL`**. Palleduhn-Original fehlt (`MANUAL_IMPORT_REQUIRED`). | Gate 2 mit echten Modellen abnehmen; Werte, Deltas und Schwellen fachlich freigeben (`OF-01..14`, `SCRUM-20/32`); Budget und Arbeitsmodell nach `SCRUM-21` festlegen. |
| 5 | **Schicht-2-Agenten (4 Spuren / 9 Agenten)** | 4 Spuren mit 9 dedizierten Agenten (`Claim-Tracing`, `Sachliche Analyse`, `Roter Faden`; `Advocatus-Diaboli`; `Zahlen-Konsistenz`, `Stärken-Agent`; `Pflichtliteratur`, `Aktualität`, `Gegenpositionen`) + Repo-Planner. | **Stand 21.12.2026:** Alle 9 Spur-Agenten in `backend/app/agents/s2/` (ADR-014) im bestehenden `AssessmentWorkflow` + `LLMGateway`; Repo-Planner (`adaptive_assessment.py`) speist den Methoden-Advocatus; Roh-Befunde laufen durch Gate 1 → 2 → Standardregel → Gate 3 (CT-03). Läuft **automatisch** mit jedem KI-Review; übernehmbare Befunde ordnet die Gutachter:in mit Anzeigevorschlag im Decision Ledger zu, danach Fließtext. Ohne lokalen Bestand prüft `Pflichtliteratur` nur arbeitsintern, `Gegenpositionen` ist `DISABLED`. `research_core`: Schicht 1 extrahiert ihn LLM-basiert mit Python-Offset-Verifikation (`s1_research_core.py`), Schicht 2 nutzt weiterhin einen Regex-Fallback (explizite Deklarationen bzw. gekennzeichneter Einleitungsauszug). | Realmodellmessung & Budgets (`SCRUM-21`, `S2-01`); den S1-`research_core` als gemeinsame Quelle an Schicht 2 anbinden (`S2-03`). |
| 6 | **3-Perspektiven-Panel & Kolloquiums-Fragen** | Gate 3 erzeugt 3-Perspektiven-Panel als Text (ohne „3/3“-Zählung) und 5–10 Kolloquiums-Fragen (neue Zitate → Gate 1). | **Stand 21.12.2026:** Gate 3 erzeugt Kolloquiums-Fragen nur aus zulässigen Gate-1/2-Befunden mit Gate-1-nachgeprüftem Seitenbezug und Fairness-Validator (offen, nicht wertend, nicht suggestiv); 5–10 ist Richtwert ohne Schablonen-Auffüllung (`COLLOQUIUM_BELOW_GUIDELINE`). Optionales Text-Panel ohne Stimmenzählung ist implementiert, aber per `enable_perspective_panel` **Default aus** (ADR-011). | Panel hinter Feature-Flag / deaktiviert halten, bis Nutzen und Freigabe belegt sind; niemals als unabhängiges Mehrheitsvotum darstellen. |
| 7 | **Externe Literatur-DB (`OpenAlex` / `Crossref`)** | Optionales Feature-Flag-Plugin hinter `egress_policy.py` (nur Titel/DOIs, nie Arbeitstext; Strict-Offline-Fallback). | **Strikt offline / Egress Default-Deny.** Externe API-Aufrufe fail-closed gesperrt (`semantic_support = MANUAL_REVIEW_REQUIRED`). | Default-Deny offline halten; Aktivierung nur nach ausdrücklicher Freigabe (Herr Sturm / Herr Berner + Datenschutzprüfung zum Titel-/DOI-Leckrisiko nach ADR-002/007). |
| 8 | **Fließtext-Entwurf & Exportformate** | Nach Entscheidung KI-Fließtext (`mistral-small3.2:24b`, Befund-ID je Satz, Gate-1-Nachprüfung; `MANUAL_ONLY` deterministisch); Export TXT/MD (PDF/DOCX später). | **Stand 21.12.2026:** `report.py` erzeugt weiterhin den **100 % deterministischen TXT-/Markdown-Bericht** (0 LLM-Aufrufe, inkl. im Ledger zugeordneter Schicht-2-Befunde) und die **HTML-Druckansicht (Browser-PDF)**. Zusätzlich post-Ledger `prose_drafter.py` (`/prose-draft`): deterministischer Palleduhn-Entwurf, optionaler KI-Texter hinter `enable_prose_drafter` (Default aus) mit Befund-ID je Satz, Gate-1-Nachprüfung, Noten-/Neuaussage-/Neuwertungs-Guard; Entwürfe sind an die Ledger-Auswahl gebunden (`ledger_basis_sha256`, veraltete werden nicht ausgeliefert), Gutachter-Revisionen werden validiert und append-only im Ledger geführt. | Deterministischen Entwurf als sichere Basis & `MANUAL_ONLY`-Pfad behalten; HTML-Druckansicht ist im IST bereits weiter als v1.3; nachgelagerter KI-Texter bleibt SOLL-Meilenstein mit Stilfreigabe. |
| 9 | **Cockpit-Reihenfolge & PDF-Viewer** | v1.3 nennt Evidenz vor Tendenz (teils auch „Abweichungen zuerst“), PDF-Markierung, 4 Block-Karten + 4 Spezial-Tabs, Preset-Anzeige. | IST zeigt **neutrale Evidenz & Gegenbelege zuerst**, Delta-Vergleich als **Opt-in-Checkbox (Default aus)** (`UI-01`), aktives `supervisor_preset` im Fallkopf, statische 13-`MENSCH`-Checkliste vor Freigabe (`/human-questions`) sowie nach Freigabe den Tab `Schicht 1 (Katalog)` (`/s1-results`, ohne Tendenzen/Punkte). Dokument neben Erstbewertung sichtbar, aber noch keine synchronisierten PDF-Highlight-Boxen. | **Evidenz-First + Opt-in-Delta** als verbindliche Anti-Bias-Linie beibehalten; PDF-Highlight-Boxen und fehlende Spezial-Tabs (Belegkarte, Kolloquium) in P3 ergänzen. |
| 10 | **Shared Evidence Model & Datenhaltung** | Typisiertes JSON `ThesisEvidenceModel` + `research_core` (1–2 LLM-Calls + Python-Offset-Check) + lokaler Hybrid-Index; kein Neo4j. | `evidence_graph.py` (`build_graph`/`enrich_graph`, 0 Extra-LLM-Calls, `OBSERVED` vs. `INFERRED`) + eingebetteter SQLite-`EvidenceStore` (`001_evidence.sql`, zusammengesetzte FKs, Leases, Ledger-Spiegel) in flüchtigem **`:memory:`** + Phase-2.3-`research_core`-Extraktion (`s1_research_core.py`, 1 begrenzter LLM-Call + Python-Offset-Verifikation, `MODEL_INTERPRETATION`; Mock liefert leer). Kein Graph-DB-Server. | Voll kompatible technische Umsetzung ohne Neo4j; `research_core` mit echten lokalen Modellen nach `SCRUM-21`-Freigabe abnehmen. |
| 11 | **Modelle & Hardware (`SCRUM-21`)** | `qwen3:14b`/`gemma4:26b` (S1), `qwen3:32b (Thinking)` (S2), `mistral-small3.2:24b` (Gate 2 & Texter). | **Mock-Provider Default.** `config/model_capabilities.yaml` leer (`MANUAL_DEFAULT`). Noch keine freigegebenen/gemessenen Modellartefakte; NLI- und Security-Classifier `NOT_RUN`. | Mock-Default und `MANUAL_DEFAULT`-Ehrlichkeit wahren; SCRUM-21-Kandidaten erst nach Provisioning, Digest-Prüfung und Hochschul-Benchmark aktivieren. |
| 12 | **Persistenz, Recovery & Identität** | Unveränderliche Snapshots, Decision Ledger, Rollenprüfung. | Laufzeitspeicher und SQLite sind **flüchtig (`:memory:`)** — Neustart verliert den Fall. Einzelprozess-Betrieb (1 Worker). Demo-Identität `synthetic-demo` (`identity_verified: false`, kein `approve_rubric`). Kein Hochschul-SSO. | Produktionsblocker (P1 / Hochschul-IT): verschlüsselte Persistenz, Schlüsselmanagement, SSO/Rollen, Backup/Restore, Multi-Worker-Konzept. |
| 13 | **Schutzschicht, Maskierung & OCR** | Versteckter Text entfernt, Injection-Prüfung auf Text UND Entitäten, Namensmaskierung für alle Agenten, `extraction_warnings`. | 6-Layer-Injection-Abwehr (Regeln aktiv; Classifier `NOT_RUN`), `pdf_consistency.py` (Unicode/Bidi aktiv; OCR liefert `OCR_NOT_AVAILABLE`), längenerhaltende Maskierung nur im **Deckblatt-/Erstseiten-Header** (keine Voll-Deidentifikation). | Entitäten-Sanitization und freigegebene OCR-Prüfung schrittweise ergänzen; niemals vollständige Anonymisierung behaupten. |
| 14 | **Reference Library & Evaluation** | v1.3 führt „eigene Reference Library“ und „zweite Evaluation Engine“ als Out-of-Scope. | IST besitzt eine minimale lokale Vertragshülle `knowledge/reference_library.py` (ohne ausgelieferten Korpus) und **ein** isoliertes Evaluationslabor `backend/app/evaluation/` (0 echte Expertenlabels). | Ein einziges Evaluationslabor beibehalten; lokale Referenz-Hülle strikt lizenz-/freigabegegatet halten. |

---

## 6. Weiterführende kanonische Dokumente

- Interaktive Prozesskarte (Gesamtkonzept v1.3, offline): [gesamtkonzept_workflow.html](gesamtkonzept_workflow.html)
- Technische Architektur, Datenverträge, API & Cockpit: [architektur_und_vertraege.md](architektur_und_vertraege.md)
- DHBW-Mosbach-Quellen, Profile & 4/18/126-Katalog: [dhbw_und_katalog.md](dhbw_und_katalog.md)
- Sicherheit, Datenschutz, 6-Layer-Abwehr & Risikoregister: [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md)
- IST-Status, gemessene Validierung & Traceability: [status_und_validierung.md](status_und_validierung.md)
- ADRs & alle offenen Stakeholder-/Katalogfragen (`OF-01..14`, `E1..E6`): [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md)
- Setup, Inferenz-Backends & Hochschul-Deployment: [setup_und_betrieb.md](setup_und_betrieb.md)
- Evaluation & wissenschaftliche Grundlagen: [evaluation_und_forschung.md](evaluation_und_forschung.md)
- Dokumentations-Governance (Anti-Chaos-Regeln): [dokumentationskonzept.md](dokumentationskonzept.md) · [Master-Index](README.md)
