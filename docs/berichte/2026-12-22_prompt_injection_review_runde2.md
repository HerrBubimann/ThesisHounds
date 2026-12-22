> **Zweck:** Zweite, kritischere Review-Runde zur Prompt-Injection- und Bewertungsintegrität: Verifikation der Runde 1, Entscheidungsvorlagen `PI-01`–`PI-10`, Invarianten, Testlücken und priorisierte nächste Schritte.
> **Status:** `OFFEN` — technische Sofortmaßnahmen eingearbeitet in [sicherheit_und_datenschutz.md](../sicherheit_und_datenschutz.md) (§3.1–§3.3, `DOC-R15`–`DOC-R19`, `SEC-R9`), [architektur_und_vertraege.md](../architektur_und_vertraege.md), [entscheidungen_und_offene_fragen.md](../entscheidungen_und_offene_fragen.md) §2.7 (`PI-07`–`PI-10`), Messlauf [status_und_validierung.md](../status_und_validierung.md) §2.0i.

# Prompt-Injection-Review Runde 2 (22.12.2026)

Nicht normativ. Basis: [Runde 1](2026-12-22_prompt_injection_sicherheitsanalyse.md), Code-Stand `feature/qualitaetsfilter-gates-fliesstext` (HEAD `11b1d4f` + uncommittete Härtungen), nur synthetische Daten. **T** = technische Änderung ohne fachliche Wirkung · **T+E** = technisch, aber mit Ergebniswirkung (ändert Modelleingaben, Befundmengen oder Sichtbares → Benchmark und Freigabe empfohlen) · **F** = fachliche Entscheidung (Freigabe Pflicht).

**Vorgehen:** Zehn Rollen. Neun davon arbeiteten unabhängig und nur lesend mit `datei:zeile`-Belegen: Security Architect, Red Team, Blue Team, Bewertung/Scoring, PDF/Dokument, Retrieval/RAG, AppSec, Human Factors, Test/Verifikation. Danach folgte die Challenge-Phase: Der Adversarial Reviewer entschied Widersprüche am Code und kalibrierte die Stufen, das Red Team griff die Blue-Maßnahmen an. Mehrere Aussagen wurden mit synthetischen Sonden gemessen (z. B. 19 PDF-Fälle, 30.000 HPC-Fuzz-Eingaben, Guardrail-Korpus, Retrieval-Flut).

## 1. Neue Befunde seit Runde 1

| ID | Befund | Stufe | Voraussetzung → Auswirkung | Barriere | Lösung | Test |
|---|---|---|---|---|---|---|
| `DOC-R15` | **Detektor-Fehlalarme sperren die menschliche Finalisierung.** „Andere Arbeiten zeigen …“, „Wir verwendeten GPT-4o …“ → `QUARANTINED` → `finalize` 423, auch `MANUAL_ONLY`. Override nur bei `PUBLIC` ohne Sperrvermerk und ohne `BLOCKED` (`assessment_workflow.py:1984, 2047-2051`) | **HIGH** | keine (gewöhnlicher Fachtext) → Praxisarbeit mit Sperrvermerk im Werkzeug nicht finalisierbar | Status sichtbar | **F** `PI-07` | Charakterisierung `test_benign_research_wording_currently_triggers_quarantine` |
| `DOC-R16` | **Gate 2a `MISINTERPRETED` entfernt S2-Kernbefunde unsichtbar** (`gate2.py:549-614`). Sie stehen nur in `rejected_entries` von `/quality-filter`, die das Frontend nie abruft | **HIGH** | Relativierung im ±400-Zeichen-Fenster → Kritik verschwindet aus der Reviewer-Sicht | API-Audit | **T** Filterprotokoll anzeigen; **F** Wiedereinreihen (`PI-10`) | offen (P1) |
| R1-präzisiert | **S1-Kern-„nein“ → `UNCLEAR` per bloßem Ort-Treffer** (`s1_gate.py:466-483`): Modell-„ja“ + `find_quote` genügt, die Relevanz des Gegenzitats prüft niemand. `absence_reason` wird gelöscht, K.o. „bestätigt“ → „möglich“. Im UI weder Original noch Gegenzitat-Text | **HIGH** | platzierter Satz außerhalb des Suchbereichs | Status „Gate 2b (REJECTED)“ (mehrdeutig) | **T** Transparenz; **F** `PI-01` | offen (P1) |
| H-15 | Gate 2 prüft die **eigene Skeptiker-Prosa** mit `detect_injection` (`gate2.py:527, 733, 840`): „No other passage in the document …“ → `CROSS_ANALYSIS_ACCESS` → S2-Kritik `CHALLENGED` | MEDIUM | übliche Formulierung, gezielt mit Themenwörtern | Provenienz `injection_signal` | **F** Signal nur auf Dokumentspannen (`PI-01` V4) | offen |
| `DOC-R17` | **Überschriftenerkennung ohne Zeilen-/Längengrenze** (`document_intelligence.py:8-16, 95-118`): Absätze mit „Analyse …“, „Ergebnisse …“ werden Kapitel; „Literatur …“ macht alle Folgeblöcke zu `BIBLIOGRAPHY` und nimmt sie aus dem S2-Kontext. Planner sieht bei 20 Pseudo-Kapiteln nur 542 von 2.210 B echten Kontext | MEDIUM | auch ohne Angreifer | Determinismus | **T+E** `PI-09` | offen (P2) |
| `DOC-R18` | **Bild/Form-XObject/Shading sperrt die Übernahme** (`pdf_security.py:161-162` → `PDF_INCOMPLETE_ADOPTION_BLOCKED`); jeder Indikator inkl. `EXTERNAL_LINK` sperrt die Vorschau dauerhaft; HIDDEN_TEXT-Detektor mit Lücken (CMYK/`sc`-Weiß, Hintergrundfarbe, Überdeckung, `Tm`/`Tz`-Kleinschrift, OCG, SMask, `ToUnicode`) und Clip-Fehlalarmen bis zum 200er-Abbruch | MEDIUM (Verfügbarkeit) | jede reale Arbeit mit Abbildung | fail-closed | **F** `PI-08`, `PI-03` | offen |
| D-1 | Versteckter Text erreicht auch **deterministische Regel-Handler** (`s1_doc_handlers.py:130-165` → `VERIFIED_HARD`, `gate_passed=True` ohne Modell) | MEDIUM | PDF-Kenntnisse | Indikator nur bei erkannter Technik | **T** Markierung, **F** `PI-02` | offen |
| `SEC-R9` | **Backend ohne Host-/Origin-Bindung, jede Anfrage = Demo-Identität mit allen Rechten**; erreichbar für lokale Prozesse bzw. DNS-Rebinding | LOW | Operator-Browser auf präparierter Seite, Port/UUID bekannt | `127.0.0.1`, JSON-Preflight | **T** TrustedHost, Start-Token | offen |
| `DOC-R19` | **Benchmark ≠ Produktpfad**: Gesamttext bzw. `scan_pages` statt Zeilenscan, tautologischer `authorize_tool_call`-Test; Integritätsangriffe ungemessen | MEDIUM (Doku-Wahrheit) | – | – | **T** Benchmark über `inspect_document` + S1/Gate 2 | offen |
| H-12/HF | Legacy-Control-Center zeigt KI-Befunde zu `synthetic-demo` vor der Erstbewertung → kontaminiert Nutzerstudien | MEDIUM (Studien) | Studie mit derselben Fixture | – | **T** sperren/ausblenden | offen |
| RAG-3 | Gate-2b-Queries: Topic füllt die 20-Token-Kappung, nur 3/6 Kontrastwörter bleiben → RRF-Scheinkonsens; ein Absatz dreifach → dreifach gewählt; Schlusskapitel fallen zuerst weg | MEDIUM | – | – | **T+E** `PI-09` | offen |
| R7-präzisiert | „intern“ trifft auch „Annals of **Internal** Medicine“, Autor „Intern“ → DOI-/Retraction-Abgleich entfällt ohne Angreifer | MEDIUM | – | Label „lokal nicht überprüfbar“ | **T+E** `PI-05` | offen |
| N-03 | `/document-security` gibt bei aktivem (Default AUS) semantischem Klassifikator dessen Modellbegründung vor `released()` aus | LOW | Klassifikator an; Erstbewertung ist dann schon eingefroren | Default AUS | **T** nur Code vor Release | offen |
| H-01 | **Kapitelüberschrift (Autor:innentext) in Markdown-Caption** (`frontend/evidence.py`) | LOW–MEDIUM | nummerierte Zeile mit Bild-/Link-Syntax → Beacon | – | **T** | **umgesetzt** |

## 2. Fehlannahmen der ersten Analyse

| Aussage Runde 1 | Urteil | Korrektur |
|---|---|---|
| „L3 bleibt ein Hinweisgeber; Sicherheit hängt an L6“ | **teilweise falsch** | L6 trägt die *Verhinderung*, aber L3 steuert harte Zustände (Quarantäne, `BLOCKED`, Planner, Gate-2-Status). Doku korrigiert |
| „Indikator-Flut → `BLOCKED` betrifft nur die KI, `MANUAL_ONLY` bleibt“ (akzeptiertes Restrisiko) | **falsch** | Finalisierung gesperrt → kein Restrisiko, sondern `PI-07` |
| „HPC: Router nur lokal **und Recht `process`**“ | **Scheinkontrolle** | `DEMO_PRINCIPAL` hat `process` und gilt für jede Anfrage, auch im Pilot (erzwingt `local`). Der Test prüfte nur einen künstlichen Principal |
| „Subprozess ohne Inferenz-Tokens“ | **überzeichnet** | Denylist: `SSH_AUTH_SOCK`, `AWS_ACCESS_KEY_ID`, `DATABASE_URL` mit Passwort, `PYTHONPATH` u. a. passieren (Operator-Umgebung, LOW) |
| R1 „Gate 2 stuft per Signal/2b-UNCERTAIN S1-nein herab“ | **Pfad falsch, Risiko richtig** | Diese Zweige erreichen S1 nur über `run_s3_quality_filter` (keine Route). Produktiv wirkt `s1_gate._gate_2b` (Ort-Treffer) und für S2 das Selbstsignal und der 2a-Stopp |
| „Modell-/Rollen-Pin greift für Legacy/adaptive Spezialisten“ | **teilweise** | `adaptive_assessment.py:337` ruft ohne `current_agent` |
| Testzahl „54“/„57“ | **falsch** | 48 + 3 = 51 (jetzt 56 + 4 = 60) |
| Render-Guard sichert „nie Markdown“ | **zu schwach** | Nur Empfänger `st`, 10 Feldnamen, keine Variablen. 26/28 synthetische Umgehungen unerkannt, real jedoch nur 1 offene Senke (H-01) + 6 Low-Risk-Stellen |
| Router-AST-Test | **nicht diskriminierend** | Invertierte Bedingung bestand den Test. Ersetzt durch einen OpenAPI-Verhaltenstest |
| R7 MEDIUM, R4 MEDIUM | **unterschätzt** | Beide wirken auch ohne Angreifer (Fachjournal-Namen, Überschriften) |
| DNS-Rebinding (Runde 1: Annahme) | **überschätzt als MEDIUM** | LOW (Bindung `127.0.0.1`, Port/UUIDs, Browser-PNA) |

## 3. Bestätigte Schutzmaßnahmen (am Code verifiziert)

| Kontrolle | Abdeckung |
|---|---|
| Kein Modell-Tool: Provider-Payload ohne `tools`; einziger Dispatch `gateway.py:270`; Output-Firewall auf Schlüssel | FULL (HPC-Cluster ist separater Transport) |
| `system`-Rolle nur aus Konstanten (23 Stellen, alle 10 `ctx.ask`-Aufrufer manuell geprüft) | FULL heute, Guard lückenhaft |
| Erstbewertung vor KI erzwungen und eingefroren (`submit_human` 409, `released()` verlangt Human- und AI-Snapshot + Freigabe) | FULL |
| Alle Inhaltsrouten erreichen `released()`; neuer OpenAPI-Sweep über 22 GET-Routen | FULL bis auf N-03 (Default aus); Legacy `/runs/*` als dokumentierte Ausnahme (nur `synthetic-demo`) |
| Egress Backend (gepinnter Transport, interne Netze, Recherche geschlossen) | FULL serverseitig, Browser ohne CSP |
| Policy, Principal-Check, Budget, `validate_model_messages` | FULL |
| Label + `output_type` an 18/18 Produktaufrufen | per Konvention (nicht erzwungen) |
| HPC-argv (Pattern, `allow_abbrev=False`, `require_safe_argv`, `shlex.quote`) | FULL (30.000-Fuzz: 0 Verletzungen) |
| Kein fallübergreifendes Gedächtnis (`:memory:`, alle SELECT mit `case_id`) | FULL |

## 4. Top 5 verbleibende Risiken

1. **S1-/S2-Kritik wird durch Gate 2 unsichtbar abgeschwächt oder entfernt** (R1-präzisiert + `DOC-R16` + H-15) — HIGH. Hebel: Transparenz (T) sofort, Semantik (F) `PI-01`/`PI-10`.
2. **Detektor-Fehlalarme sperren die menschliche Finalisierung** (`DOC-R15`) — HIGH. Hebel: `PI-07` (F).
3. **Unsichtbarer Text als Beleg bei gesperrter Originalvorschau** (`DOC-R11`, D-1, `DOC-R18`) — MEDIUM. Hebel: Seitenhinweis (T), Raster (`PI-03`), Wirkung (`PI-02`).
4. **Retrieval-/Strukturverzerrung ohne Angreifer** (`DOC-R17`, `DOC-R12`, RAG-3) — MEDIUM. Hebel: `PI-09` (T+E-Paket mit Benchmark).
5. **Guardrail als Abschalthebel** (11/13 normale Fachsätze treffen, z. B. „F1-Score von 0,92“) — MEDIUM. Hebel: Diagnose-Code (T), satzweise (F) `PI-04`.

## 5. Entscheidungsvorlage `PI-01` — Gate-2-Herabstufung

| # | Inhalt |
|---|---|
| 1 Zustand | S1: Modell-„ja“ + Ort-Treffer → `UNCLEAR` (`s1_gate.py:466-483`), Ausfall/Budget → `PENDING` = UNCLEAR. S2: 2a `MISINTERPRETED` → entfernt; 2a `PARTIAL`, Selbstsignal oder Gegenzitat → `CHALLENGED`. `original_answer`/`effective_answer` existieren (`finding_interfaces.py:211-212`), nur in `/quality-filter`; kein Grund-Code, kein Event für den Antwortwechsel |
| 2 Problem | Nicht die Herabstufung an sich (A4-16 gewollt), sondern **Intransparenz** und **Ort statt Inhalt** |
| 3 Security | MEDIUM–HIGH: platzierter Satz kippt K.o. „bestätigt“ → „möglich“. Hedging stoppt S2-Kritik unsichtbar. Eigene Skeptiker-Prosa löst das Signal aus |
| 4 Fachlich | Kernmängel verschwinden aus „Kritik/HIGH“ |
| 5 Fehlalarm | Status quo: berechtigte Verlagerung korrekt UNCLEAR; Selbstsignal falsch-positiv |
| 6 Varianten | **V1** Transparenz: Original → effektiv, Liste aller Grund-Codes (`COUNTER_LOCATED`, `PARTIAL_2A`, `SECURITY_SIGNAL[Quelle]`, `SKEPTIC_UNSUPPORTED`, `VERIFIER_UNAVAILABLE`), Gegenzitat-Text mit Label „Fundort, Aussage ungeprüft“, gestoppte S2-Befunde als Filterprotokoll · **V2** LLM-Relevanzprüfung des Gegenzitats · **V3** Zwischenstatus mit menschlicher Pflichtentscheidung (ohne Sammelquittung) · **V4** Sicherheitssignale ohne Statuswirkung, nur auf Dokumentspannen · **V5** symmetrische Skepsis (2b auch für Kern-„ja“) |
| 7 Vor/Nachteile | V1: keine Zählwirkung, schnell, löst Gaming nicht. V2: gegen gepflanzte, relevant formulierte Passagen **Scheinsicherheit**, nur Qualitätsfilter. V3: leitbildkonform, Ermüdungsrisiko bei Fehlalarmen. V4: Sicherheitsreaktion begünstigt Autor:in nicht mehr. V5: hebt die Asymmetrie auf, kostet Budget |
| 8 Bestand | Fälle volatil; V1 additiv (`s1_results_sha256` und P2-Wire-Vertrag unverändert, `scientific_snapshot_hash` neuer Läufe ändert sich, ist ohnehin zeitstempelabhängig); V3–V5 ändern Zählungen neuer Läufe |
| 9 UX | Feste Zeile je Karte: „Modellantwort: Nein → nach Gate 2b: Unklar · Gegenstelle S. x (Text)“ aus Server-Enums; S2-Liste „vom Filter gestoppt“ |
| 10 Reproduzierbarkeit | temp 0/seed 42; Budgetreihenfolge (2a vor 2b) wirkt → Budgetstand je Frage protokollieren |
| 11 Audit | `reason_codes` additiv im `VerificationEvent`, Event `S1_ANSWER_EFFECTIVE_CHANGED`; **append-only** statt Überschreiben von `QuestionResult.answer`/`absence_reason` |
| 12 Empfehlung | **V1 jetzt (T)**; **V4 + V3 (F)**; V5 prüfen (F); V2 nur als Qualitätsfilter |
| 13 Begründung | Human-First verlangt sichtbares Original und Grund; Ort-Treffer ist laut AGENTS.md kein Inhaltsbeleg; LLM nie als Grenze |
| 14 Tests | Property P3 (jede Kombination 2a/2b × Signal × Zitat: Original bleibt, `effective≠original` ⇒ Grund + Event); irrelevantes Gegenzitat → Original im Reviewer-Payload; Zählinvarianz mit/ohne neue Felder; benigne Skeptiker-Prosa → kein Signal (nach V4) |
| 15 Doku | `sicherheit…` `DOC-R10`/`R16`, `architektur…` Response-Felder, `entscheidungen…` A4-16/`PI-01`, `status…` |

**Architekturprinzip:** ORIGINAL VERDICT + SECONDARY INTERPRETATION + FINAL DECISION + CHANGE REASON ist zu ~50 % vorhanden (`original_answer`, `quote_support_verdict`/`counter_evidence`, `effective_answer`/`gate_passed`, Freitext-`reason`). Es fehlen Grund-Codes, das Original in `QuestionResult`/UI, das Event für den Antwortwechsel und append-only-Speicherung (der EvidenceStore sperrt nur `UPDATE`, `DELETE` ist erlaubt; `record.quality_filter` ist im RAM mutierbar). **Empfehlung: append-only (T)**, das Überschreiben von `answer`/`absence_reason` durch abgeleitete Felder ersetzen.

## 6. Entscheidungsvorlage `PI-02` — Wirkung von `HIDDEN_TEXT`

| # | Inhalt |
|---|---|
| 1 Zustand | Indikator nur auf Dokumentebene (`page`, `quote[:600]`, keine Offsets), Status `SUSPICIOUS` pausiert die KI nicht. Versteckter Text bleibt in `pages` → Modelle, Gate 1/2, Regel-Handler, Leseransicht „Verifizierter extrahierter Text“ |
| 2 Problem | Textebene ≠ Sichtbares, Mensch kann nicht gegenprüfen (Vorschau gesperrt) |
| 3 Security | Selbstbescheinigung, Gegenbeleg gegen Kern-„nein“, an Menschen gerichtete Injektion in der Erstbewertung (H-13) |
| 4 Fachlich | falsche Belege, nicht nachvollziehbare Prosa |
| 5 Fehlalarm | Clip/Weiß ohne Hintergrund/OCR-Layer; eine Statuswirkung auf WEAK-Indikatoren würde Kritik per Seitenclip unterdrücken |
| 6 Varianten | V0 Status quo · **V1** Seitenhinweis zur Lesezeit (kein Versionssprung, `secure-pdf-preflight.v1` bleibt) · **V1b** Span-Offsets per Visitor-Cursor beim Import (19/19 Sondenseiten deckungsgleich), Flag nur, wenn **alle** Vorkommen überdeckt sind · V2 STRONG-Overlap → `NOT_VERIFIABLE` · V3 STRONG → `MANUAL_REVIEW_REQUIRED` vor KI-Start · V4 Text entfernen (verworfen: zerstört Offsets) |
| 7 Vor/Nachteile | V1 billig, aber nur Seitengranularität. V1b präzise, braucht Preflight v2 und Neuregistrierung. **`str.find`-Abgleich verworfen**: eine versteckte Kopie einer sichtbaren Kritikstelle würde den *echten* Beleg markieren (Verleumdungswerkzeug), Whitespace-Drift ergibt falsch negative Treffer |
| 8 Bestand | V1 keine; V1b Neuregistrierung der Pilot-PDFs |
| 9 UX | neutral: „Fundstelle auf einer Seite mit nicht sichtbar gerendertem Text – Original prüfen“; `NOT_CHECKED` sichtbar als „Sichtbarkeit nicht geprüft“, nie als „sauber“; STRONG nie mit WEAK bündeln |
| 10/11 | deterministisch, an Parser-/Inspektionsversion gebunden; inhaltsfreie Flagcodes |
| 12 Empfehlung | **V1 jetzt (T, Wording mit Fachseite)**, V1b mit `PI-03`; V2 nur STRONG + alle Vorkommen nach Fehlalarmmessung (**F**) |
| 13 Begründung | Unsicherheit sichtbar machen, ohne neuen Unterdrückungshebel |
| 14 Tests | Tr3-Beleg → Flag, Zählung gleich; Gegenbeleg symmetrisch; Seitenclip → nur WEAK; versteckte Kopie einer sichtbaren Stelle markiert die sichtbare **nicht**; Offset-Konkatenations-Invariante |
| 15 Doku | `sicherheit…` §3.1 (Lücken jetzt dokumentiert), `DOC-R11`, `architektur…` EvidenceRef |

**Provenienzmodell (statt eines `verified`-Booleans):** Heute wirkt ein einziges `S1GateStatus.gate_passed: bool` auf die Zählung, und das UI zeigt „Originalzitat bestätigt“ in Grün. Minimal und additiv, ohne Zählwirkung: `text_located` (= `match_mode`, jetzt), `layout_flag` (STRONG/WEAK/`NOT_CHECKED`, jetzt Seite, später Span), `visual_status` (nur mit Raster), `semantic_support` (existiert: `quote_support_verdict`), `human_confirmation` (nur Mensch). Ein 8-Dimensionen-Modell (OCR-Glyphen, externe Verifikation …) ist erst mit Raster/OCR sinnvoll. **Invariante:** Ein Beleg wird nie stärker angezeigt als seine schwächste befüllte Dimension.

## 7. Entscheidungsvorlage `PI-03` — Originalvorschau-Technik

| # | Inhalt |
|---|---|
| 1 Zustand | `streamlit-pdf` 2.1.0 mit pdf.js 5.4.296 (nach CVE-2024-4367) im Prüferbrowser; jedes Indikator-PDF gesperrt; kein Raster/OCR; im Lock nur `pypdf` 7.2.0 |
| 2 Problem | Vorschau fehlt genau bei verdächtigen Dateien; Links sperren fast jede Arbeit |
| 3 Security | pdf.js parst im Browser, klickbare `/URI`; Server-Renderer = nativer C/C++-Parser (neue Angriffsfläche) |
| 4 Fachlich | Prüfung gegen die Textebene erfolgt blind |
| 5 Fehlalarm | Raster-Vergleich bei nicht eingebetteten Fonts/Transparenz unsicher → `RASTER_UNCERTAIN` |
| 6 Varianten | A pdf.js mit artspezifischer Sperre · **B pypdfium2** (Apache-2.0/BSD) im bestehenden Worker-Muster → PNG, `st.image` · C PyMuPDF (AGPL) · D poppler (GPL) · E Ghostscript (AGPL) · F Tesseract nur auf Beleg-Crops |
| 7 Vor/Nachteile | A billig, Browserrisiko bleibt. B: Browser parst kein PDF; Tinten-Check je Span deckt Hintergrundfarbe, Überdeckung, OCG, SMask, Clip und `Tz` generisch ab (Detektor-Wettrüsten entfällt); Lizenz unkritisch; CPU/RAM-Kosten. C–E lizenzrechtlich ungünstig. F nur für `ToUnicode` nötig, fehleranfällig |
| 8 Bestand | additiv (`visual_status`); `pypdf` bleibt kanonisch, Offsets/Digests unverändert |
| 9 UX | Seitenbild mit Span-Rahmen, „sichtbar/nicht sichtbar im Raster“ |
| 10 Reproduzierbarkeit | Version, DPI, Pixel-Cap pinnen; PNG-SHA-256 je Seite |
| 11 Audit | nur Hashes/Parameter/Ergebniscodes, keine Bilder persistieren |
| 12 Empfehlung | **B** als T mit **Security-/Lizenzabnahme durch IT** (Subprozess wie `pdf_worker.constrain()`, kein Netz, Seiten-/Pixel-/Zeitlimit, hash-gepinnte Wheels); danach Vorschausperre für HIDDEN_TEXT aufheben, für aktive Inhalte behalten (**F**) |
| 13 Begründung | verlagert das Parserrisiko in die vorhandene Sandbox, schließt Layoutlücken generisch |
| 14 Tests | Sondenfälle → `NOT_VISIBLE_IN_RASTER`; sichtbarer Text unter Seitenclip → VISIBLE; Pixelbombe/Timeout → Reject; Worker ohne Netz/Env; Lizenzcheck |
| 15 Doku | `sicherheit…` §3.1, Abhängigkeitsliste, `DOC-R5`/`R11`/`R18` |

## 8. Entscheidungsvorlage `PI-04` — Noten-/Bewertungs-Guardrails

| # | Inhalt |
|---|---|
| 1 Zustand | Regex (`assessment_language.py:5-28`) über die **gesamte** S2-Ausgabe (`s2/common.py:377, 553`) → `ValueError` → Agent `FAILED`/`MODEL_OUTPUT_INVALID` (`s2/runner.py:146-152`); Prosa ist bereits satzweise mit Platzhalter |
| 2 Problem | ein Treffer kostet den ganzen Agenten; der Grund ist nicht unterscheidbar |
| 3 Security | MEDIUM: selektives Abschalten durch Noten-/Punktewörter neben kritischen Stellen |
| 4 Fachlich | Abdeckungsverlust bei Data-Science-Arbeiten ohne Angriff |
| 5 Fehlalarm | gemessen 11/13: „F1-Score von 0,92“, „Likert-Skala mit 5 Punkten“, „nicht bestanden“ (Lasttest), „Note 2,3 im Pilotkurs“ … Falsch negativ: „glatte Eins“, „summa cum laude“, Zero-Width in „Note“ |
| 6 Varianten | **V1** eigener Diagnose-Code `S2_GUARDRAIL_GRADE_LANGUAGE` (Status bleibt `FAILED`) · **V2** satzweise Redaktion mit Platzhalter + Befund-ID, Originalsatz für Prüfer:in abrufbar · **V3** Regex-Präzisierung mit Kontextausnahmen · **V4** NFKC/`Cf`-Normalisierung vor dem Abgleich |
| 7 Vor/Nachteile | V1 trivial, ändert nur den Code. V2 erhält Abdeckung, aber gezielte Unterdrückung einzelner Sätze bleibt möglich (sichtbar). V3 senkt Fehlalarme, Risiko echter KI-Noten → nur mit Korpus. V4 schließt Zero-Width-Umgehung, erhöht Treffer (**T+E**) |
| 8 Bestand | keine (volatil); V2–V4 ändern Befundmengen neuer Läufe |
| 9 UX | „[entfernt – Noten-/Punktesprache · Befund-ID]“ statt „Agent fehlgeschlagen“ |
| 10/11 | deterministisch; Code + Feldpfad (inhaltsfrei) im `AgentReport` |
| 12 Empfehlung | **V1 (T)** als nächste kleine Änderung (Response-Enum prüfen); **V2 + V4 (F)**; **V3 nur mit fachlich abgenommenem Korpus (F)** |
| 13 Begründung | „Keine KI-Noten“ bleibt hart; fail-closed darf kein Abschalthebel sein |
| 14 Tests | FP-Korpus (jetzt als Charakterisierung `test_grade_guard_currently_rejects_ordinary_metric_language`), echte Note „Gesamtnote 1,3“ bleibt blockiert, Zero-Width-Variante, `quote`-Felder weiter ausgenommen |
| 15 Doku | `DOC-R13`, `PI-04`, `status…` |

## 9. Entscheidungsvorlage `PI-05` — „intern“ und DOI/Retraction

| # | Inhalt |
|---|---|
| 1 Zustand | `\bintern(?:al|e|es|er)?\b` über die ganze Literaturzeile (`citations.py:86`), Vorrang vor DOI → kein Lookup, Status nur `INTERNAL_SOURCE`, `retraction_coverage: UNKNOWN` |
| 2 Problem | autorgesteuert und versehentlich („Internal Medicine“, Autor „Intern“, „(intern geprüft)“) |
| 3 Security | MEDIUM: Retraktionshinweis verschwindet trivial |
| 4 Fachlich | veröffentlichte Quelle wirkt intern |
| 5 Fehlalarm der Änderung | gering (Abgleich nur bei DOI/ISBN) |
| 6 Varianten | A Status quo · **B** DOI/ISBN immer prüfen, `INTERNAL_SOURCE` Zusatzlabel · C „intern“ nur im Typ-/Herausgeberfeld · **D** B + Konfliktmarker `INTERNAL_LABEL_WITH_PUBLIC_IDENTIFIER` · **E** offline Titel-/Autor-Fuzzy auch ohne DOI (Red Team: sonst lässt die Autor:in die DOI einfach weg) |
| 7 Vor/Nachteile | B/D einfach und transparent; E schließt die DOI-Weglassung, Fuzzy-Fehlalarme möglich → nur als Kandidat „`RETRACTED?`“ |
| 8 Bestand | neue sichtbare Status für „intern“+DOI; `academic_benchmark.py:194` muss angepasst werden; keine Note |
| 9 UX | kombinierte Badges „Interne Quelle“ + „Retraktionshinweis“, Hinweis „Kennzeichnung stammt aus dem Literatureintrag“ |
| 10/11 | deterministisch, Snapshot-SHA in `checks` |
| 12 Empfehlung | **B + D (T+E)**, E als Kandidatenhinweis (T+E); Zählwirkung von `RETRACTED` (**F**) |
| 13 Begründung | Ein öffentlicher Identifikator ist vertrauenswürdiger als eine Selbstkennzeichnung |
| 14 Tests | „intern“+DOI+Retraction-Fixture → `RETRACTED` ∧ `INTERNAL_SOURCE`; Journalname mit „Internal“; ohne DOI nur Label (+ Kandidat nach E) |
| 15 Doku | `MOS-R9`, `PI-05` |

## 10. Entscheidungsvorlage `PI-06` — Snapshots, Freigaben, Signierung

| Frage | Befund |
|---|---|
| Wer erstellt Snapshots? | Human-Snapshot mit `actor=principal().subject`; **AI-Snapshot `actor=None`**; Scientific-Hash aus `integrity.py` |
| Wer signiert? | **Niemand** – ungeschlüsselte SHA-256, `integrity_sha256` im selben Objekt; Ledger-Hashkette ungeschlüsselt |
| Wer darf ändern? | Jeder mit Prozess- oder `config/`-Schreibzugriff, konsistent neu gehasht; `validate_binding` prüft nur innere Konsistenz |
| Wer erzeugt Freigaben? | `release_ai`: Bool + RAM-Event, **kein Ledger-Eintrag**; `approve_rubric`-Dateien im **Repo-Pfad**; Profile/Methoden: Freitext `approved_by`, nicht inhaltsgebunden |
| Ersteller = Freigeber? | ja, keine Prüfung; eine Demo-Identität |
| Änderung nach Freigabe? | RAM-Record mutierbar; Ledger-Kopie wird nie gegen den Record abgeglichen |
| Fehlt im Hash | AI-Actor, Prompt-Text-Hash (nur Label `prompt_version`), Policy-Version, Agenten-/Limits-Konfiguration im Binding, Release-Entscheidung, verifizierte Identität, vertrauenswürdige Zeit |

| # | Inhalt |
|---|---|
| 1–5 | Zustand: Konsistenz ohne externen Anker. Problem: konsistente Fälschung durch Insider. Security: LOW in DEV, HIGH ab Go-Live. Fachlich: unbemerkt geänderte Kriterien/Schwellen wirken auf alle Fälle, im Widerspruchsverfahren nicht verteidigbar. Fehlalarm: Re-Serialisierung/Migration → 409, Kanonisierung versionieren |
| 6 Varianten | **Minimal (T):** (a) Ledger-Eintrag `AI_RELEASED`; (b) Binding um Digest von Agenten-/Limits-/Policy-Datei und Prompt-Text je Agent; (c) Approval-Manifest außerhalb von Repo und Datenverzeichnis, read-only, mit `content_sha256`; (d) Mechanik `created_by ≠ approved_by`; (e) `audit.jsonl` als Hashkette. **High-Assurance:** Signaturen über Manifest und Snapshot via HSM/KMS (Hochschul-PKI), RFC-3161-Zeitstempel, WORM-Collector, getrennte Administration, SSO mit `identity_verified=True`, Rotation/Widerruf |
| 7 Vor/Nachteile | Minimal: klein, offline, testbar, nicht gegen Root. High-Assurance: auch gegen Host-Admins, braucht PKI/Betrieb; **ohne SSO Scheinsicherheit** (signiert würde nur „synthetic-demo“) |
| 8–11 | keine Wirkung auf Befunde; nicht verifizierbarer Anker sperrt die KI fail-closed (ob `MANUAL_ONLY` weiterläuft: **F**); Konfigurationsgleichheit wird prüfbar; Minimal = interne Erkennung, High-Assurance = externe Beweiskraft |
| 12 Empfehlung | **(a), (b), (e) und die Mechanik von (c) jetzt (T)**; wer freigibt und welche Objekte vier Augen brauchen (**F/organisatorisch**); High-Assurance als Go-Live-Gate mit `UNIVERSITY_IDENTITY_INTEGRATION` |
| 13 Begründung | die größten Lücken (Release ohne Ledger, Konfig ungebunden, Repo-Approvals) sind billig; Signaturen erst mit echter Identität |
| 14 Tests | Profil-YAML nach Bindung geändert → 409; `ai_released` ohne Ledger → `released()` lehnt ab; `approved_by == created_by` → abgelehnt; Approval-Verzeichnis im Repo → `ValueError`; geänderter Prompt-Text → Digest weicht ab; gelöschte Audit-Zeile → Kettenbruch |
| 15 Doku | `MOS-R10`, `SEC-R7`, `dhbw_und_katalog.md:145` (Repo-Pfad-Widerspruch), `PI-06` |

## 11. Security Invariants (mit Gegenbeweis-Versuch)

| # | Invariante | Ergebnis |
|---|---|---|
| I1 | Untrusted Inhalt autorisiert keine Aktion und hebt keine Sperre auf | **verletzt:** ein Satz mit Beispiel-Framing hebt Planner-Sperre/Quarantäne pro Zeile auf (`DOC-R6`) |
| I2 | Kein Modell-Output ruft eine privilegierte Operation | gilt |
| I3 | Jede Herabstufung eines expliziten Negativurteils ist auditierbar **und sichtbar** | teilweise (Event ja, UI nein, S2-Stopp unsichtbar) |
| I4 | Unsichtbarer Inhalt erhält nie höhere Belegkraft als visuell verifizierter | **verletzt** (`DOC-R11`, D-1) |
| I5 | Gerenderter untrusted Text erzeugt nie aktiven Browser-Inhalt | gilt für alle bekannten Senken (Runde 2: Kapitel, HPC, Status, Export geschlossen); ohne CSP nicht bewiesen |
| I6 | Eine Sicherheitsreaktion begünstigt nie die Verfasser:in | **verletzt** (Signal → `CHALLENGED`; Guardrail → Agent `FAILED`; „intern“) |
| I7 | Menschliche Eingaben erreichen kein Modell vor `released()` | gilt |
| I8 | Jede Route mit generierten Inhalten ruft `released()` | gilt (OpenAPI-Sweep), Ausnahme N-03 bei aktivem Klassifikator |
| I9 | Nur `LLMGateway` dispatcht an Provider | gilt (HPC = separater Operator-Transport) |
| I10 | `system`-Prompts sind Server-Konstanten | gilt; Guard lückenhaft |
| I11 | Jeder Modellaufruf trägt Label und Schema | per Konvention, nicht erzwungen |
| I12 | Kein Egress außer gepinnter Inferenz | gilt serverseitig |
| I13 | Kein fallübergreifendes Gedächtnis | gilt |
| I14 | Klassifikation wird nie gesenkt | gilt |
| I15 | Fehlende Information wird nie als Abwesenheit gezählt (UNCLEAR/NOT_VERIFIABLE) | teilweise: verdrängter/versteckter Text und `BIBLIOGRAPHY`-Fehlzuordnung bleiben unerkannt |
| I16 | Irreversible Operationen werden protokolliert | **jetzt gilt** für Begutachtungen (`DELETE`-Audit vor dem Löschen); HPC-`delete_job` offen |
| I17 | Privilegierte Rechte sind getrennt | **verletzt** in DEV (Demo-Identität) |
| I18 | Vertrauensanker liegen außerhalb der geschützten Daten | **verletzt** (`MOS-R10`) |
| I19 | Ein automatischer Sicherheitsstatus sperrt nie die rein menschliche Entscheidung | **verletzt** (`DOC-R15`) – Ziel ist `PI-07` |
| I20 | Ein Beleg wird nie stärker angezeigt als seine schwächste Provenienzdimension | **verletzt** („Originalzitat bestätigt“ grün für Ort-Treffer) |

**Inversionsanalyse** (Was müsste sich ändern, damit eine Annahme bricht? → Regression Guard):

| Annahme | Bricht durch | Guard | Stand |
|---|---|---|---|
| LLM ruft keine Tools | `tools`/`tool_choice` im Payload, Agent-Framework/MCP/SDK-Import, Tool-Loop | Payload-Snapshot aller Provider; Import-Verbot (`mcp`, `langchain*`, `openai`, `anthropic`, `langgraph`) | teilweise |
| `system` konstant | Kriterien in `system`, Helper mit Parameter | AST + **Laufzeit-Canary** (Spy-Provider über S1/S2/Gate 2/3/Prosa) | AST ja, Canary offen |
| Kein Egress | Client ohne gepinnten Transport, `requests`/`urllib`, Remote-Bild im Browser | AST „jeder `httpx.*Client` mit `trust_env=False` + Allowlist-Transport“; CSP-Proxy | Laufzeit ja, AST offen |
| Human-Input nicht vor Freigabe | Handler liest `record.human*` | AST-Call-Graph ab `_review`/`_s1_run`/`_run_s2` + Canary | Canary ja, Graph offen |
| `released()` überall | neue GET-Route | **OpenAPI-Sweep** | **umgesetzt** |
| HPC nur lokal | Default `local` auf geteiltem Host, Refactoring | **OpenAPI-Verhaltenstest je Modus** | **umgesetzt**; Opt-in offen |
| Ausgabe nur über Schema | Aufruf ohne `output_type` | Gateway-Pflicht + AST-Inventar | offen |
| Agent-Scope | Pipeline ohne Kontext | Aufruferkontext Pflicht, auch für PUBLIC (sonst in DEV unsichtbar) | offen |
| Detektor ohne Sicherheitslast | Detektor hebt Sperre auf / sperrt Mensch | Invarianten I1/I19 als Tests nach `PI-07` | Charakterisierung umgesetzt |

## 12. Fehlende Tests (Coverage-Matrix, verdichtet)

| Risiko | Control | Test | Art | Abdeckung |
|---|---|---|---|---|
| Gate-2-Herabstufung (R1, `DOC-R16`, H-15) | `_mark_challenged`, `s1_gate._gate_2b` | nur A4-16-Pfad | unit | **NONE** → P3-Property, Original im Payload |
| HIDDEN_TEXT (R2, D-1) | Indikator | keine Span↔Beleg-Verknüpfung | – | **NONE** |
| Retrieval (R4, `DOC-R17`) | – | – | – | **NONE** → T1–T9 synthetisch |
| Guardrail (R5) | `check_generated` | Charakterisierung (neu) | unit | PARTIAL |
| Markdown-Senken (R6) | `st.text` | AST-Guard (beliebiger Empfänger, Variablen) | AST | PARTIAL (kein AppTest-Property, keine CSP) |
| „intern“ (R7) | – | – | – | **NONE** |
| HPC (R3) | Pattern, argv, env, Router | Pattern, ASCII, Spawn-Spy, OpenAPI je Modus, abbrev (neu) | unit/int | FULL für argv; Audit/Upload NONE |
| Embargo | `released()` | **OpenAPI-Sweep** (neu) + Einzeltests | int | FULL (Canary nur im KI-Review-Mock) |
| Quarantäne-Fehlalarm (`DOC-R15`) | – | Charakterisierung (neu) | unit | PARTIAL |
| Löschen | `_audit_erasure` | genau eine inhaltsfreie Zeile (neu) | int | FULL für `delete`; Retention ohne eigenen Test |
| Selbstanker (PI-06) | Hash | nur Unverändertheit | unit | NONE |
| Gateway fail-open | `current_agent` | nur mit Agent | int | PARTIAL |

**Property-/Adversarial-Tests** (stdlib + Seed; `hypothesis` ist nicht im Lock):
- **P1 HPC:** Für jede akzeptierte Eingabe liefert `parse_args` exakt die Eingaben, `keep_remote=False`, `engine_bin=None`. Vorher wird der argv-Bau aus `_run` in eine reine Funktion gezogen.
- **P2 UI:** Für jeden Text t (Korpus: Bild, Link, `javascript:`, `:red[]`, `<img>`, `\n\n# H`, RTL) erzeugt `_finding_card` im AppTest ein `text`-Element gleich t und kein Markdown-Element mit t.
- **P3 Gate 2:** Für das Produkt (2a × 2b × Gegenzitat × Signal × Kern × Antwort) gilt: Das Original bleibt erhalten; `effective≠original` ⇒ Grund ∧ Event ∧ `gate_passed=False`; es gibt keine Aufwertung.
- **P4 Provenienz:** Überschneidet sich ein Beleg mit einem HIDDEN_TEXT-Span, ist das Flag gesetzt; die Anzeige ist nie stärker als die schwächste Dimension.
- **P5 Output-Firewall:** Zufalls-JSON bis Tiefe 30 mit verbotenem Schlüssel ergibt immer 502.
- **P6 Detektor:** `norm∘norm == norm`. Heute **rot**: `"e\u200d\u0301"` wird erst im zweiten Lauf zu `é`.
- **P7 IFC:** Die Klassifikation steigt monoton; eine fremde ID führt zum Fehler.
- **P8 Embargo:** umgesetzt als OpenAPI-Sweep.

## 13. Sofort umsetzbare technische Maßnahmen

**In dieser Runde umgesetzt** (keine Bewertungswirkung, jeweils mit Test):

| Prio | Risiko | Änderung | Dateien | Nutzen | Nebenwirkung | Test | Freigabe |
|---|---|---|---|---|---|---|---|
| P0 | H-01 Beacon über Kapitelname | Kapitel, HPC-Modell/Prompt, Status-Gründe, Modell-ID als `st.text` | `frontend/evidence.py`, `hpc.py`, `assessment_review.py` | schließt letzte reale Senke | Captions → Normaltext | Render-Guard | NEIN |
| P0 | Guard-Umgehung (N-01) | Guard prüft jeden Empfänger, im Modul gebundene Variablen, Felder `chapter`/`reason`/`reason_for_no`/`claim`/`model` | `tests/security/test_frontend_render_sinks.py` | Regressionsschutz | – | Selbsttest mit 3 Bypass-Klassen | NEIN |
| P0 | MD-Export-Beacon | Markdown-Download entfernt (TXT bleibt identisch), CSP-Meta im HTML-Export | `frontend/assessment_review.py`, `report_export.py` | kein Viewer-Beacon | ein Button weniger | `test_print_view_…`, `test_frontend_rework` | NEIN |
| P0 | F-13 Löschen ohne Spur | inhaltsfreies `DELETE`-Audit **vor** dem Löschen (Write-ahead) und bei Retention | `workflows/assessment_workflow.py` | I16 | Audit-I/O-Fehler blockiert Löschung sichtbar | `test_authorized_deletion…` | NEIN |
| P0 | Legacy-Route ohne Embargo | **verworfen nach Testlauf:** eine Sperre außerhalb des Mock-Modus brach Entwickler-Demos mit echten Modellen, ohne ein reales Risiko zu senken. Die tatsächliche Barriere (nur `synthetic-demo`, `local_pilot` gesperrt) ist jetzt als Test gesichert und als Ausnahme dokumentiert | `api/control.py` (Kommentar) | ehrliche Ausnahme statt Scheinkontrolle | – | `test_legacy_runs_only_ever_process_the_server_owned_synthetic_fixture` | NEIN |
| P0 | Unicode-Ziffern in `#SBATCH` | `[0-9]` statt `\d` (API + `hpc_run.py`) | `api/hpc.py`, `hpc_run.py` | Robustheit | – | `test_hpc_api_accepts_only_ascii_digits` | NEIN |
| P0 | Tests ohne Diskriminierung | Router-Verhaltenstest (OpenAPI je Modus) statt AST; Spawn-Spy prüft `require_safe_argv` + `env=` in `_run` | Suite | echte Regressionserkennung | – | neu | NEIN |
| P0 | N-02 Embargo-Handliste | OpenAPI-Sweep aller GET-Routen vor Freigabe + Positivkontrolle | `tests/integration/test_human_first_policy.py` | neue Routen automatisch geprüft | – | neu | NEIN |
| P0 | Fehlannahmen | Doku-Korrekturen (Testzahlen, L3, `BLOCKED`, `process`, Bild-Sperre, Detektorlücken) + Charakterisierungstests | Doku-Slots, Suite | Wahrheit | – | Doku-Check | NEIN |

**Als Nächstes (T, kein Freigabebedarf):**

| Prio | Risiko | Änderung | Dateien | Nutzen | Nebenwirkung | Test | Freigabe |
|---|---|---|---|---|---|---|---|
| P1 | R1/`DOC-R16` | `PI-01` V1: Original → effektiv, Liste der Grund-Codes, Gegenzitat-Text, gestoppte S2-Befunde als Filterprotokoll; append-only statt Überschreiben | `finding_interfaces.py`, `gate2.py`, `s1_gate.py`, `review_responses.py`, `s1_view.py` | HIGH-Risiko sichtbar | `scientific_snapshot_hash` neuer Läufe | P3 + Zählinvarianz | NEIN (Wording abstimmen) |
| P1 | H-04 Überzeichnung | „Originalzitat bestätigt“ → „Zitat am Fundort gefunden (nur Ort)“, neutraler Ton; „Gate-2-geprüft“ ohne PENDING | `frontend/design.py`, `s1_view.py` | Automation Bias ↓ | Wording | AppTest-Begriffsliste | NEIN (Wording abstimmen) |
| P1 | H-02/H-05 | eingefrorene Erstbewertung über dem Entscheidungsformular; S1-Karte mit Zitattext statt Span-IDs | `assessment_review.py`, `s1_view.py`, Response | Anchoring sichtbar | – | AppTest | NEIN |
| P1 | `PI-04` V1 | Diagnose-Code `S2_GUARDRAIL_GRADE_LANGUAGE` | `s2/runner.py` | Ursache sichtbar | Enum-Erweiterung | unit | NEIN |
| P1 | `PI-02` V1 | Seitenhinweis „nicht sichtbar gerenderter Text auf dieser Seite“ (Lesezeit) | `evidence_view.py`, Frontend | I4 sichtbar | Wording | Tr3-Fixture | NEIN (Wording abstimmen) |
| P2 | `PI-06` minimal | Ledger `AI_RELEASED`, Konfig-/Prompt-Digest im Binding, Audit-Hashkette | `assessment_workflow.py`, `integrity.py`, `audit_service.py` | Insider-Erkennung | 409 bei Migration | s. §10 | NEIN (Mechanik) |
| P2 | `SEC-R9` | `TrustedHostMiddleware` (inkl. `backend`, `localhost`, `127.0.0.1`) | `main.py`, `config.py` | DNS-Rebinding | Compose-Host prüfen | Host-Header-Test | NEIN |
| P2 | F-09 | Aufruferkontext im Gateway Pflicht (auch PUBLIC) | `llm/gateway.py` + 4 Einstiege | I11 erzwungen | Ausfall bei vergessenem Einstieg | AST-Inventar | NEIN |
| P2 | `DOC-R19` | Benchmark über `inspect_document` + S1/Gate 2 mit adversarialem Mock | `evaluation/*` | ehrliche Kennzahlen | – | Paritätstest | NEIN |
| P3 | H-12 | Control Center im Studienmodus sperren | `frontend/control_center.py` | Studienvalidität | – | AppTest | NEIN |
| P3 | N-T5 | idempotente Normalisierung | `injection_detection.py` | P6 grün | mehr Treffer (T+E) | P6 | empfohlen |

## 14. Maßnahmen mit fachlicher Freigabe

| ID | Entscheidung | Empfehlung | Prio |
|---|---|---|---|
| `PI-07` | Sicherheitsstatus sperrt nie die rein menschliche Finalisierung | ja, Hinweis bleibt; Muster nur mit benignem Korpus schärfen | **P0** |
| `PI-01` | Signal ohne Statuswirkung (V4), Pflichtentscheidung (V3), symmetrische Skepsis (V5) | V4 + V3, V5 prüfen | P1 |
| `PI-10` | gestoppte S2-Befunde wiedereinreihen | erst Filterprotokoll (T), dann entscheiden | P1 |
| `PI-04` | satzweise Redaktion, Normalisierung, Regex | V2 + V4, V3 mit Korpus | P1 |
| `PI-05` | DOI immer, Zählwirkung `RETRACTED` | B + D (+ E als Kandidat) | P1 |
| `PI-02` | Statuswirkung STRONG-Overlap | nach Fehlalarmmessung | P2 |
| `PI-09` | Retrieval-Paket (Überschriftenregel, Dedupe, Ankerbudget mit Strukturprüfung, Query-Kürzung, `reason_for_no` entfernen) | als ein versioniertes Paket mit Benchmark | P2 |
| `PI-03`/`PI-08` | pypdfium2-Raster (IT/Lizenz), danach Bildseiten-Übernahme | B, dann `PI-08` | P2 |
| `PI-06` | Freigeber/Vier-Augen, High-Assurance | Rollen festlegen; Signaturen mit SSO | P3 (Go-Live) |
| HPC-Opt-in | `HPC_API_ENABLED` Default aus | **Betreiberentscheidung** (ändert Operator-Ablauf) | P1 |

**Bewusst verworfen** (Overengineering/Scheinsicherheit): LLM-Relevanz-Judge als Sicherheitsgrenze (`PI-01` V2); Ankerbudget ohne Strukturprüfung; `RETRIEVAL_ANOMALY`; Detektor-Wettrüsten (D-2) statt Raster; Laundering-Fix ohne Produktnutzer; Gateway-Kontext nur für ≠ PUBLIC; Render-Allowlist mit Fallback-Maps (`label()`/`.get(k, k)` geben Rohwerte zurück); `SIGNAL`-Audit ohne Empfänger; 8-Dimensionen-Provenienz vor Raster; Signaturen vor SSO; `str.find`-Overlap für HIDDEN_TEXT.

## 15. Vorgeschlagene nächste Implementierungsschritte

1. **Entscheiden lassen:** `PI-07` (P0) und das HPC-Opt-in (Betreiber).
2. **Eigene Änderung mit Review:** `PI-01` V1. Sie umfasst Grund-Code-Liste, Original im Payload und UI, Filterprotokoll und append-only, dazu Property P3 und den Zählinvarianztest.
3. **UI-Ehrlichkeit:** Fundort-Wording, Erstbewertung über dem Formular, Zitattext statt Span-IDs, `PI-04` V1, `PI-02` V1. Das Wording wird mit der Fachseite abgestimmt.
4. **PI-06 minimal und TrustedHost**, danach Gateway-Aufruferkontext.
5. **Mit Freigabe:** zuerst das Retrieval-Paket `PI-09` mit synthetischem Adversarial-Benchmark, dann `PI-05` B+D.
6. **Mit IT/Lizenz:** pypdfium2-Raster (`PI-03`), danach `PI-02`/`PI-08`.
7. **Nur empirisch messbar:** Wirkung von Embargo, Wording, Farben und Warnungsbudget auf Anchoring und Automation Bias. Dafür ist eine Nutzerstudie nötig, und vorher muss H-12 behoben sein.

**Restrisiken auch nach allen Maßnahmen:**
- Sichtbarer, legitimer Text steuert Modellurteile. Dagegen helfen nur der Mensch und symmetrische Skepsis.
- Glyphe ≠ Text (`ToUnicode`) bleibt ohne OCR unerkannt.
- Alarmmüdigkeit bleibt als Angriffsziel. Eine menschliche Pflichtprüfung ist nur so stark wie ihr Fehlalarmanteil.
- Bis zu SSO gibt es keine Akteurtrennung.
