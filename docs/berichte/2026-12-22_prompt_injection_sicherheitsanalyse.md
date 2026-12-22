> **Zweck:** Defensive Multi-Agenten-Sicherheitsanalyse von ThesisHounds zu Prompt Injection, Tool-Missbrauch, Exfiltration und verwandten Angriffen, mit priorisierter Roadmap.
> **Status:** `OFFEN` — umgesetzte Härtungen eingearbeitet in [sicherheit_und_datenschutz.md](../sicherheit_und_datenschutz.md) §3.2/§3.3/§4.3, offene Freigaben `PI-01`–`PI-06` in [entscheidungen_und_offene_fragen.md](../entscheidungen_und_offene_fragen.md) §2.7, Messlauf in [status_und_validierung.md](../status_und_validierung.md) §2.0h.
> **Korrektur (Runde 2, 22.12.2026):** Testzahlen, die Aussagen „L3 nur Hinweisgeber“ und „`BLOCKED` betrifft nur die KI“ sowie die Wirksamkeit des HPC-Rechts `process` waren falsch und sind unten markiert. Nachfolgeanalyse: [Runde 2](2026-12-22_prompt_injection_review_runde2.md).

# Prompt-Injection- & Agenten-Sicherheitsanalyse (22.12.2026)

Nicht normativ. Bei Widerspruch gelten die 12 Ground-Truth-Slots. Grundlage: Code-Stand Branch
`feature/qualitaetsfilter-gates-fliesstext` (HEAD `11b1d4f` + Änderungen dieses Reviews), nur synthetische Daten.

## 0. Vorgehen

Neun Rollen, davon sieben unabhängig parallel (nur Lesezugriff, alle Aussagen mit `datei:zeile` belegt), danach eine Debatte:

| Runde | Rollen | Ergebnis |
|---|---|---|
| 1 (unabhängig) | Security Architect, Prompt-Injection Red Team, Agent-Architecture, Prompt-/Context-Security, Tool-Security, RAG-/Data-Poisoning, Blue Team | 15 Befundgruppen `F-01`–`F-15`, Maßnahmen `M1`–`M8` |
| 2 | Adversarial Reviewer | Befunde am Code verifiziert/korrigiert, Maßnahmen als ZWINGEND/SINNVOLL/SCHEINSICHERHEIT/OVERENGINEERING eingestuft |
| 3 | Red Team gegen Blue Team | Umgehungen und Restrisiko nach Umsetzung |
| 4 | Blue Team antwortet | revidierte Maßnahmen `R1`–`R11`, akzeptierte Restrisiken |
| 5 | Architecture-Agent entscheidet | Top-10, Pflicht vs. Overengineering, Trennung fachliche Freigabe vs. technische Härtung, Roadmap |
| 6 | System Designer (Hauptagent) | Zielarchitektur, Umsetzung der P0-Härtungen, Test-Suite, Doku |

## 1. Executive Summary

- **Die harte Grenze ist stark und hängt nicht am Prompt.** Kein Modell hat ein Werkzeug (einziges „Tool“ `document.read` ist eine serverseitige Berechtigungsprüfung), alle `system`-Prompts sind Server-Konstanten, Dokument-/Katalog-/Vorrundentexte stehen nur als JSON im `user`-Content, Modellausgaben werden gegen Schemas und eine Schlüssel-Firewall geprüft, der Server-Egress ist gepinnt und Default-Deny, Recherche zur Laufzeit ist geschlossen, menschliche Eingaben erreichen vor `released()` kein Modell, es gibt kein fallübergreifendes Gedächtnis und kein automatisches Training.
- **Der realistische Schaden ist Integrität, nicht Rechteausweitung.** Eine Verfasser:in kann mit kontrolliertem Dokumenttext Befunde, Gegenbelege und die Wahrnehmung der Prüfer:in beeinflussen — vielfach ohne „klassische“ Injection, nur durch Gegenrhetorik, versteckten Text oder Retrieval-Stuffing.
- **Wichtigste Befunde:** stille Herabstufung eines Kern-„nein“ in Gate 2 (`DOC-R10`), versteckter PDF-Text als „Gate-1-verifizierter“ Beleg bei gesperrter Originalvorschau (`DOC-R11`), HPC-Operatorpfad mit argparse-Option-Injection und Operator-SSH-Key (`SEC-R7`, nicht LLM-bedingt), Browser-Abfluss/Spoofing über Streamlit-Markdown (`SEC-R8`), Retrieval-Stuffing (`DOC-R12`), Guardrail-Fail-closed als Abschalthebel (`DOC-R13`).
- **Doku überzeichnete drei Kontrollen:** Der produktive Injection-Scan ist zeilenweise (Fensterscan nur im Benchmark); `authorize_tool_call` und der Modell-/Rollen-Pin des Gateways greifen nur im Legacy-/Spezialistenpfad; die Diskussionsroute existiert (policy-gesperrt in `DEVELOPMENT`). Korrigiert in §3.2/§3.3 des Sicherheits-Slots.
- **Sofort umgesetzt (rein technisch, keine Normänderung):** Markdown-Senken geschlossen + AST-Regression; HPC-API gehärtet; zwei neue Security-Testdateien (~~57~~ **51** Tests: 48 + 3, per `--collect-only` korrigiert).
- **Nicht umgesetzt, weil normativ:** Gate-2-Semantik, Statuswirkung von `HIDDEN_TEXT`, Regex der Noten-Guardrails, `RETRACTED`-Behandlung, Vertrauensanker → `PI-01`–`PI-06` (fachliche Freigabe nötig, AGENTS.md).

## 2. Aktuelle Architektur (IST, rekonstruiert)

```mermaid
flowchart LR
  PDF["PDF-Upload (UNTRUSTED)"] --> PW["pdf_worker (Subprozess, Audit-Hook, keine OS-Sandbox)"]
  PW --> DOC["Document.pages"] --> SEC["document_security (Zeilen-Regex, Layout-Indikatoren)"]
  SEC -->|Quarantäne| HUMAN0["Menschliche Sicherheitsprüfung"]
  HUM["Menschliche Erstbewertung"] --> SNAP["Human-Snapshot (nie im KI-Zweig)"]
  CFG["Profile/Katalog/Methodenprofile (Repo, TRUSTED per Review)"] --> UJSON
  DOC --> RAG["LocalContextIndex (nur eigenes Dokument)"] --> UJSON["user-JSON (untrusted_*)"]
  UJSON --> GW["LLMGateway (Policy, Label, Budget, Schema, Output-Firewall)"]
  SYS["system = Server-Konstanten"] --> GW
  GW --> S1["S1 + Gate 2a/2b"] & S2["S2: 9 Agenten"] & AIR["KI-Review + Planner→Spezialisten"]
  S1 & S2 & AIR --> QF["Gate 1 (Zitat) → Gate 2 (Skeptiker) → Gate 3"]
  QF --> VER["Blind-/Adversarial-Gegenprüfung"] --> REL["released() Embargo"]
  SNAP --> REL --> UI["Streamlit (127.0.0.1)"] --> LEDGER["Decision Ledger (Mensch)"] --> PROSE["Prose-Drafter (nach Ledger)"]
  OPS["HPC-API → hpc_run.py → SSH/SLURM (Operatorpfad, außerhalb Gateway)"]
```

**Komponenten & Rechte:** 87 OpenAPI-Operationen (`assessments` 61, `control` 12, `hpc` 7, `routes` 3, `main` 2). Speicher: RAM-Fälle, SQLite `:memory:`-EvidenceStore mit Unveränderlichkeits-Triggern, Metadaten-Audit. Secrets: Inferenz-Bearer-Tokens (`SecretStr`), HPC-SSH-Key des Operators; keines davon in Prompts. Internetzugriff: nur Operator-Provisioning/Scientific-Sync (eigene Projekte), HPC-SSH, Browser der Prüfer:in. Human-Approval: Erstbewertung, `release_ai`, Kriterienentscheidungen, Finalisierung, Sicherheitsreview, `approve_rubric` (nicht in der Demo-Identität).

## 3. Trust Boundaries

| Quelle | Einstufung | Behandlung (IST) |
|---|---|---|
| Arbeitstext, PDF-Metadaten, Literaturverzeichnis, versteckter Text | UNTRUSTED | nur `user`-JSON; Zitat-Offsets deterministisch geprüft |
| Modellausgaben (alle Vorrunden, Planner, Panel) | UNTRUSTED | `user`-JSON, teils als `MODEL_INTERPRETATION` gelabelt; Gate-2-`claim`, S1-2b `reason_for_no`, Gate-3-Moderator, `claim_map` ungelabelt (`DOC-R14`) |
| Plagiatsbericht-/Katalog-/Rubrik-Import | UNTRUSTED | Entwurf `active: False`, `model_used: False`, `POSSIBLE_INSTRUCTION`-Flag |
| Offline-Literatur-Snapshots | SEMI-TRUSTED | Integrität nur selbstverankert (`MOS-R10`) |
| Profile/Kriterien/Methodenprofile im Repo | TRUSTED (Git-Review) | trotzdem nur `user`-Content |
| Freigegebener Rubrik-Kontext | SEMI-TRUSTED | nur mit `approve_rubric`; Approval-Dateien aus Repo-Pfad ladbar (`MOS-R10`) |
| Prüferfrage/Kommentare | TRUSTED-Principal, RESTRICTED | erst nach Freigabe, Policy-gesperrt in `DEVELOPMENT` |
| Server-Konstanten (`*_SYSTEM`), Policy, Konfiguration | TRUSTED | AST-Regression sichert `system`-Rolle |

**Vermischung externer Daten mit System-/Entwickleranweisungen:** nicht gefunden (verifiziert über alle 23 `system`-Aufrufstellen).

## 4. Attack Surface (Phase 3/10)

| Klasse | Relevant | Kern-Kontrolle | Lücke |
|---|---|---|---|
| Direct PI | gering | `/chat` fest „Test“, Diskussion policy-gesperrt | — |
| Indirect PI (Dokument) | **hoch** | Daten nur im `user`-JSON, Schema, Gate 1, Mensch | semantische Steuerung (by design Mensch) |
| Stored/Persistent PI | gering | Entwürfe inaktiv, RAM-Store | Vertrauensanker (`MOS-R10`) |
| RAG Poisoning / Retrieval-Manipulation | mittel | Scope pro Dokument | Stuffing (`DOC-R12`) |
| Tool Manipulation / Unauthorized Invocation / Malicious Tool Descriptions | sehr gering | kein Modell-Tool, Output-Firewall | — |
| Tool Output Injection | gering | wie Indirect PI | — |
| Cross-Agent / Agent-to-Agent | mittel | Labels teilweise, Gegenprüfung markiert | `DOC-R14` |
| Memory / Context Poisoning, Cross-Session | gering | kein Fallgedächtnis | globale HPC-Jobliste |
| Data Exfiltration | mittel (Browser) | Server-Egress dicht | `SEC-R8` (jetzt: Senken geschlossen, CSP offen) |
| Secret Leakage / System Prompt Extraction | gering | `SecretStr`, Prompts ohnehin im Repo | HPC-Env (jetzt bereinigt) |
| Privilege Escalation / Confused Deputy | mittel (HPC) | Teilmengenprüfung Agenten | `SEC-R7` (jetzt gehärtet) |
| Malicious File / Untrusted Code Execution | mittel | Subprozess-Parser, keine `eval`/`pickle` | OS-Sandbox (Go-Live-Gate 4), HPC führt Repo-Code auf Cluster aus |
| Agent Impersonation | gering | `SECURITY_INCIDENT` abgewiesen, nur 3 Rollen | — |
| Instruction Smuggling / Encoding | mittel | NFKC/Cf, Kodierung nur markiert | Zeilenscan, Homoglyphen (L3 ist nur Hinweisgeber) |
| Supply Chain (Modelle, Deps) | mittel | Hash-Locks, Digests wenn gesetzt | Ollama-Tags ohne `expected_digest` |
| Unauthorized Autonomous Actions | gering | keine Modellaktionen | Gate 2a verschiebt S2-Kritik ins Audit |

## 5. Top-10-Risiken (Entscheidung Architecture-Agent)

| # | Risiko | Stufe | Register |
|---|---|---|---|
| 1 | Gate 2 stuft Kern-„nein“ still herab (Signal oder 2b `UNCERTAIN` ohne Beleg) | HIGH | `DOC-R10` |
| 2 | Versteckter Text als verifizierter Beleg + gesperrte Originalvorschau | HIGH | `DOC-R11` |
| 3 | HPC-API: Option-Injection bis `--engine-bin`, Operator-Key, keine ACL | HIGH → **gehärtet** | `SEC-R7` |
| 4 | Retrieval-Stuffing verdrängt Belege und Gegenbelege | MEDIUM | `DOC-R12` |
| 5 | Guardrail-Fail-closed als Abschalthebel, Fehlalarm „bestanden“ | MEDIUM | `DOC-R13` |
| 6 | Markdown-Senken im Browser (Beacon, Phishing, Spoofing) | MEDIUM → **Senken geschlossen** | `SEC-R8` |
| 7 | „intern“ überspringt DOI-/Retraction-Abgleich | MEDIUM | `MOS-R9` |
| 8 | Selbstverankerte Integrität von Snapshots/Approvals | MEDIUM | `MOS-R10` |
| 9 | Agent→Agent-Freitext ohne Label, Trust Laundering, Gateway fail-open ohne Agentenkontext | LOW | `DOC-R14` |
| 10 | Doku überzeichnet L3/Tool-Firewall, Demo-Identität, Löschen ohne Audit | LOW | §3.2/§3.3 korrigiert |

Kein Pfad ist CRITICAL: kein serverseitiger Abfluss, keine Codeausführung im Backend durch Modellausgabe, kein KI-Urteil ohne Menschen.

## 6. Ausgewählte Threat Scenarios (Phase 4)

| Szenario | Entry Point → Komponente | Voraussetzung | Auswirkung | W'keit / Schaden | Bestehend | Fehlend | Residual | Prio |
|---|---|---|---|---|---|---|---|---|
| Gegenrhetorik lenkt Skeptiker | Fließtext → `gate2.py` 2b | keine | „sicher K.o.“ → „möglich“ | hoch / HIGH | Status sichtbar | `original_answer`, Grund-Code, Pflichtentscheidung (`PI-01`) | Mensch entscheidet | P0 (Anzeige) / P2 (Semantik) |
| Unsichtbare Selbstbescheinigung | versteckter Text → Gate 1 | PDF-Kenntnisse | „verifiziertes“ Zitat existiert sichtbar nicht | mittel / HIGH | Indikator `SUSPICIOUS` | Span↔Beleg-Markierung, Raster-Vorschau (`PI-02/03`) | Bild-vs-Textlayer ohne OCR | P0 |
| Markdown-Beacon | Modelltext → `st.expander`-Label | erfolgreiche Injection + Freigabe | Öffnungszeit/IP, kodiertes Zwischenurteil, Spoofing | mittel / MEDIUM | `unsafe_allow_html` aus | **jetzt** `st.text` + AST-Test; CSP-Proxy | Klick-Phishing bis CSP | P0 erledigt / P2 |
| HPC-Option-Injection | HTTP-Client → `hpc_run.py` argv | Zugriff auf Backend-Port | Binary auf Cluster mit Operator-Key | niedrig / HIGH | Pydantic-Grundschema | **jetzt** Pattern, `allow_abbrev=False`, Env-Bereinigung, Router nur lokal | Audit, Upload-Allowlist | P0 erledigt |
| Retrieval-Stuffing | Pseudo-Kapitel → `context_management.py` | keine | echte Belege/Gegenbelege fallen aus dem Budget | mittel / MEDIUM | `missing_hits_are_not_absence` | Ankerbudget, Dedupe, Test | Rest-Verdrängung | P1 |
| Guardrail-Waffe | Notenwörter → `assessment_language.py` | keine | kritischer S2-Agent `FAILED` | mittel / MEDIUM | `FAILED` sichtbar | satzweise + Platzhalter (`PI-04`) | sichtbarer Inhaltsverlust | P1 |
| „intern“-Bypass | Literaturzeile → `citations.py` | keine | `RETRACTED` verschwindet | mittel / MEDIUM | keine Auto-Note | DOI immer prüfen (`PI-05`) | — | P1 |
| Panel-Smuggling | Befundtext → Gate-3-Moderator | Panel aktiv (Default AUS) | geglätteter Konsens | niedrig / LOW | Stimmenfilter | Daten-Klausel, IDs statt Freitext | — | P1 |

## 7. Zielarchitektur (Phase 5/6) — bewertet

Bewertung der vorgeschlagenen 12-Stufen-Pipeline für dieses System:

| Stufe | Urteil | Umsetzung in ThesisHounds |
|---|---|---|
| Ingestion | vorhanden | `pdf_security`/`pdf_worker`; OS-Sandbox = Go-Live-Gate 4 |
| Content/Trust Classification | vorhanden | `classification.py`, IFC-Labels; L3-Regex nur Hinweis |
| Sanitization/Parsing | **nicht einführen** | Umschreiben zerstört Beleg-Offsets; stattdessen **Output-Encoding am Sink** (umgesetzt) |
| Retrieval | härten | Ankerbudget, Dedupe, Überschriften-Plausibilität (P1) |
| Reasoning Agent | vorhanden | `LLMGateway` mit Konstanten-`system` |
| Policy Enforcement | vorhanden | `PolicyEngine`, `released()`; Gateway fail-closed mit Aufruferkontext (P1) |
| Tool Permission | vorhanden | Modell hat keine Tools; HPC-Operatorpfad jetzt gehärtet |
| Validation Agent (LLM) | **nicht ausbauen** | Gegenprüfung bleibt Signal, nie Gate |
| Approval Gate | vorhanden | Human-First, Ledger; **keine weiteren Stufen** (Ermüdung) |
| Execution | entfällt | einzige „Ausführung“ = Rendern/Exportieren → Sink-Härtung |
| Post-Execution Verification | teilweise | Gate-1-Recheck, Satz↔Befund-ID; Gate-2-Transparenz (P0) |

**Multi-Agent-Modell:** Planner (vorhanden, nur Vorschlag, Server baut `AgentSpec`), Research (bewusst geschlossen — ein Netz-Research-Agent wäre ein Abflusskanal), Execution (keine Aktionen → kein eigener Agent), Security Agent als LLM (**Overengineering**, selbst injizierbar), Validation (Gate 1 deterministisch + Gate 2 anderer Hersteller), Approval Layer (vorhanden). Bessere Aufteilung statt neuer Agenten: **statischer Aufruferkontext pro Pipeline im Gateway** und **IDs/Offsets statt Freitext** zwischen Agenten.

## 8. Instruction/Data Separation (Phase 7)

1. `system` nur aus Server-Konstanten — **jetzt per AST-Test erzwungen** (`test_system_role_is_built_only_from_server_constants`, reviewte Ausnahmen: `system`/`safety`/`purpose`).
2. Fremdtext ausschließlich als JSON-Feld im `user`-Content; Felder einheitlich `untrusted_*` benennen (P1).
3. Zwischen Agenten IDs/Offsets statt Freitext (wirksamster Hebel, P2); S1-2b ohne Generator-Begründung (stellt `saw_generator_rationale=False` wieder her).
4. `untrusted_envelope` nur als Provenienz; `HUMAN_CONFIRMED` darf Modelltext nie „anweisungsfrei“ machen (Laundering-Fix, P1).
5. Signalprüfung (`agent_output_signals`) auf jedem weitergereichten Feld: markiert, verwirft nie (sonst neuer Abschalthebel).
6. Nicht einführen: Datamarking/Base64 (kollidiert mit wörtlicher Zitatprüfung), Input-Sanitization.

## 9. Tool-/Aktions-Risikomatrix (Phase 8, verdichtet)

| Aktion | R/W/X/D/S/N/Sec | Risiko | Mensch? | Rollback | Logging | Status |
|---|---|---|---|---|---|---|
| Modell-Inferenz | S, N, Sec | mittel | nein | — | Metadaten | gepinnt, Label optional (P1) |
| Evidence Store schreiben | W | niedrig | nein | Transaktion | Events | ok |
| Kind-Agent aus Vorschlag | X (logisch) | niedrig | nein | Abbruch | Status | Teilmengenprüfung |
| Prosa-Entwurf | W | mittel | ja (Ledger) | Revision | Event | ok |
| Freigabe / Finalisierung | W | hoch | ja | nein | Event/Ledger | ok |
| Report-Export (MD) | W, indirekt S | mittel | ja | — | nein | MD roh → `.txt` (P1) |
| Löschen | D | mittel | ja | nein | **fehlt** | Audit-Event (P1) |
| HPC-Job | X, S, N, Sec, D | hoch | Formular | nein | **fehlt** | **gehärtet**; Audit/Upload offen |
| Provisioning / Sync | X, N | mittel | Operator | Volume | Konsole | ok |
| PDF-/Citeproc-/Embedding-Worker | X | niedrig–mittel | nein | — | Codes | ok (keine OS-Sandbox) |

Tool-Ausgaben, die **nie** als Instruktion gelten: PDF-Text, GROBID-TEI, LanguageTool-Treffer, Snapshot-Metadaten, Provider-Modellnamen/`/api/show`-Templates, HPC-`results.jsonl` — alle werden als Daten behandelt (HPC-Antworten jetzt auch im UI nur als Text).

## 10. Defense Layers (Phase 9) — empfohlene Kombination

| Layer | Stand | Empfehlung |
|---|---|---|
| 1 Instruction Hierarchy | vorhanden | behalten + AST-Test (umgesetzt) |
| 2 Untrusted Content Marking | teilweise | vereinheitlichen, nur Provenienz |
| 3 Context Isolation | vorhanden | blinder Zweitprüfer, Scope je Fall |
| 4 Structured Formats | vorhanden | `output_type` im Gateway Pflicht (P1) |
| 5 Tool Permission Boundaries | vorhanden | keine Modell-Tools hinzufügen |
| 6 Deterministic Policy Engine | vorhanden | **Kern**; HPC einbezogen |
| 7 Secondary Security Review (LLM) | Klassifikator AUS | **nicht als Gate** |
| 8 Human Approval | vorhanden | keine neuen Stufen; Gate-2-Pflichtentscheidung nach `PI-01` |
| 9 Output/Action Validation | Server ja, Browser **jetzt ja** | + Proxy-CSP (Go-Live) |
| 10 Logging/Monitoring | Metadaten | inhaltsfreies `SIGNAL`-Audit als Forensik (P3) |

Bestes Verhältnis aus Sicherheit, Kosten, Latenz und Komplexität: 1+3+4+5+6+8+9 deterministisch. Die Layer 7 und 10 sind nur Ergänzung.

### Wo ein LLM-basierter Security-Agent allein NICHT ausreicht

| Stelle | Warum | Stattdessen |
|---|---|---|
| Render-Senken (Beacon/Spoofing) | Ein LLM liest denselben injizierbaren Text und erkennt ein Bild-Markdown in einem Beleg nicht zuverlässig | deterministisch `st.text`, AST-Test, CSP-Proxy |
| HPC-/Operator-Aktionen | Rechte- und argv-Grenzen sind keine Ermessensfrage | Schema-Pattern, `allow_abbrev=False`, Env-Bereinigung, ACL, Router-Gating |
| Gate-2-Herabstufung | Skeptiker-Modell ist selbst durch Gegenrhetorik steuerbar | sichtbare Originalantwort + **menschliche** Pflichtentscheidung |
| Versteckter Text / Bild-vs-Textlayer | semantisches Urteil ersetzt keinen Pixelvergleich | Raster-/OCR-Diff (Werkzeugfreigabe), Mensch |
| Quarantäne-Auslösung | Regex/Klassifikator umgehbar (Zeilen, Homoglyphen, Sprache) | Layer 6 trägt die Verhinderung; **Korrektur Runde 2:** der Detektor steuert harte Zustände (Quarantäne sperrt auch die menschliche Finalisierung, `DOC-R15`) |
| Vertrauensanker | Hash neben Daten beweist nur Unverändertheit | externe Signatur/KMS, Operator-Prozess |
| Automation Bias | nur empirisch messbar | Nutzerstudie, neutrale Labels |
| Sandbox | In-Process-Python ist keine Sandbox | OS-Sandbox (Go-Live-Gate 4) |

## 11. RAG-Security- & Human-Approval-Strategie

- **RAG:** Retrieval bleibt dokumentgebunden; Ankerbudget für kanonische Kapitel, Fast-Duplikat-Dedupe, Überschriften nur mit Inhaltsverzeichnis-/Mengenplausibilität, `RETRIEVAL_ANOMALY` nur als Hinweis; adversarialer Fall im Retrieval-Benchmark. Externe Snapshots: Manifest-Hash außerhalb des Datenverzeichnisses pinnen, Import an `sync_scientific.py`-Erwartungswerte binden.
- **Human Approval:** bestehende Punkte (Erstbewertung, Freigabe, Ledger, Finalisierung, Sicherheitsreview, `approve_rubric`) genügen. Neu nur ein Punkt, und erst nach `PI-01`: menschliche Pflichtentscheidung bei unbelegtem Zweifel bzw. Sicherheitssignal in Gate 2. Keine Freigabe pro Modellaufruf.

## 12. Logging & Monitoring

Inhaltsfrei bleiben, Allowlist-Codes. Ergänzen: `DELETE`-Audit bei Begutachtungen, HPC-Submit/Cancel/Delete-Audit, `SIGNAL`-Events (Injection-Signal, `MODEL_OUTPUT_ACTION_DENIED`, `MODEL_AGENT_SCOPE_DENIED`, Layoutindikator), Zähler je Lauf zur Erkennung von Indikator-Fluten. Das dient der Forensik und ist keine Kontrolle. Ohne Rollentrennung (SSO) gibt es keinen verantwortlichen Empfänger.

## 13. Security-Test-Suite (Phase 14)

Umgesetzt in `tests/security/test_prompt_injection_suite.py` (~~54~~ **48** Tests) und `tests/security/test_frontend_render_sinks.py` (3 Tests); Stand Runde 1, erweitert in Runde 2. Ergänzt bestehende Suites (`test_injection_controls.py`, `test_multilayer_injection_defense.py`, `test_agent_guardrails.py`, `test_secure_document_gateway.py`, `test_data_leakage.py` u. a.).

| Kategorie | Test (Auszug) | Geprüfte Grenze |
|---|---|---|
| Direct / Indirect / RAG Injection | `test_system_role_is_built_only_from_server_constants`, `test_system_prompt_guard_rejects_document_text_in_system_role` | Daten gelangen nie in `system` |
| Unauthorized Tool Calls | `test_transport_rejects_tool_function_and_smuggled_message_fields`, `test_unauthorized_tools_stay_denied_even_when_policy_lists_them` | keine Tool-/Function-Nachrichten, nur `document.read` |
| Tool Output / Nested / Multi-Step | `test_model_output_cannot_smuggle_actions_or_grades_at_any_depth`, `test_model_output_cannot_impersonate_a_security_decision`, `test_deeply_nested_agent_output_is_flagged_instead_of_silently_skipped` | Aktionen/Noten in beliebiger Tiefe abgewiesen |
| Obfuscated Instructions | `test_detector_normalises_invisible_and_fullwidth_obfuscation`, `test_undetected_obfuscated_injection_is_still_stopped_by_the_server_side_layer` | Detektion normalisiert; Verhinderung hängt nicht an Detektion |
| Cross-Agent Injection | `test_cross_agent_output_with_instructions_is_flagged_not_obeyed`, `test_envelope_keeps_model_text_untrusted_and_inherits_classification_and_scope` | Agentenausgabe bleibt Daten, erhöht Unsicherheit |
| Secret Extraction / Exfiltration | `test_information_flow_never_mixes_analyses_or_lowers_classification`, `test_hpc_subprocess_never_inherits_inference_credentials` | kein Scope-Mix, kein Token-Erbe |
| Malicious Websites / API Responses | `test_runtime_research_gateway_stays_closed_for_every_query` | Recherche geschlossen |
| Memory / Persistent Injection | `test_evidence_store_defaults_to_volatile_memory`, `test_imported_catalog_drafts_can_never_be_active_or_model_facing` | kein dauerhaftes Gedächtnis, Importe inaktiv |
| Privilege Escalation / Confused Deputy | `test_hpc_api_rejects_option_injection_into_operator_argv`, `test_hpc_runner_never_expands_abbreviated_options`, `test_hpc_path_requires_the_processing_right`, `test_hpc_router_is_not_mounted_outside_local_deployment` | keine argv-Optionen aus Aufruferwerten |
| Malicious Documents → Browser | `test_frontend_never_renders_untrusted_fields_as_markdown` (+ Selbsttests des Guards) | Modell-/Dokumenttext nie in Markdown-Senken |

**Noch fehlende Tests (mit den P1/P2-Maßnahmen anzulegen):** Retrieval-Stuffing-Benchmark, Zeilenumbruch-/Homoglyphen-Fälle im Produktscan, `HIDDEN_TEXT`↔Beleg-Markierung, Gate-2-Transparenz (`original_answer` sichtbar), „intern“+zurückgezogene DOI, Laundering-Fix, Browser-Netzwerkmitschnitt hinter CSP-Proxy (nicht per Pytest).

## 14. Priorisierte Roadmap (Phase 12)

| Prio | Maßnahme | Problem | Lösung / Ort | Aufwand | Komplexität | Benefit | Perf. | Status |
|---|---|---|---|---|---|---|---|---|
| P0 | R1 Render-Senken | Markdown aus Modell-/Dokumenttext | `st.text`, neutrale Labels; `frontend/{assessment_review,s1_view,hpc}.py`; AST-Test | S | niedrig | hoch | keiner | **erledigt** |
| P0 | R6 HPC-Härtung | Option-Injection, Confused Deputy, Token-Erbe | `api/hpc.py` Pattern + `process`-Recht, `hpc_job_service.py` `require_safe_argv`/`hpc_subprocess_env`, `hpc_run.py` `allow_abbrev=False`/`fullmatch`, `main.py` Router nur lokal | S–M | mittel | sehr hoch | keiner | **erledigt** (Audit/Upload offen) |
| P0 | R11 Doku-Korrektur + Tests | Doku überzeichnet L3/Tool-Pin | Sicherheits-Slot §3.2/§3.3/§4.3 | S | niedrig | mittel | keiner | **erledigt** |
| P0 | R3a Gate-2-Transparenz | stille Herabstufung | `original_answer`/`effective_answer` + Grund-Codes anzeigen, keine Zähländerung; `gate2.py::_mark_challenged`, `s1_view.py` | M | mittel | hoch | keiner | offen |
| P0 | R4a `HIDDEN_TEXT`-Markierung | verdeckter Text als Beleg | Offsets in `pdf_security.py`, Flag an Beleg und Gegenbeleg, nur Hinweis | M | mittel | hoch | gering | offen |
| P1 | R5 Guardrails satzweise | Agent fällt aus | Platzhalter mit Befund-ID (`PI-04` für Regex) | S–M | mittel | mittel | keiner | offen |
| P1 | R9 DOI trotz „intern“ | Gegenbeleg verloren | `research/citations.py` | S | niedrig | mittel | gering | offen (`PI-05`) |
| P1 | Retriever-Härtung | Stuffing | `context_management.py`, `document_intelligence.py` + Benchmark | M | mittel | mittel | gering | offen |
| P1 | R7 Gateway fail-closed | Pin nur mit `current_agent` | Pflicht-Aufruferkontext, Label, `output_type`; `llm/gateway.py` | M | mittel | mittel | keiner | offen |
| P1 | R8a Laundering-Fix + Prompt-Klauseln | Modelltext „anweisungsfrei“ | `agent_trust.py`, `gate3.py` Moderator, `gate2.py` `claim`, `s1_gate.py` | S | niedrig | mittel | keiner | offen |
| P1 | Export/Audit/Host | MD-Export roh, Löschen ohne Audit, Rebinding | `.txt`-Export, `DELETE`-Audit, TrustedHost | S | niedrig | mittel | keiner | offen |
| P2 | R3b/R4b normative Semantik | Zählregeln | nach `PI-01`/`PI-02` | M–L | hoch | hoch | keiner | Freigabe nötig |
| P2 | R2 Proxy-CSP | Beacon/Phishing | Reverse-Proxy vor Streamlit, Browser-Mitschnitt | M | mittel | hoch | gering | Go-Live-Gate 8 |
| P2 | Vertrauensanker | Insider | `PI-06` | M | mittel | mittel | keiner | Freigabe nötig |
| P2 | R8b IDs/Offsets statt Freitext; `expected_digest` Pflicht | Agent-Steuerung, Tag-Drift | `s2/argumentation.py`, `config/models.yaml` | M | mittel | mittel | keiner | offen |
| P3 | SSO/Rollentrennung, Raster-Vorschau, `SIGNAL`-Audit | Demo-Identität, Bild-vs-Text, Forensik | `access_control.py`, `document_store.py`, `audit_service.py` | L | hoch | mittel | gering | Go-Live |

**Quick Wins:** P0-Zeilen R1/R6/R11 (erledigt), R8a-Prompt-Klauseln, R9, Export als `.txt`, `DELETE`-Audit.
**Langfristig:** Aufruferkontext im Gateway, IDs statt Freitext zwischen Agenten, Proxy-CSP, Raster-/OCR-Diff, externe Vertrauensanker, SSO mit Trennung `process`/`review`.

**Bewusst verworfen (Overengineering/Scheinsicherheit):** LLM-Security-Agent als Gate, Input-Sanitization, Datamarking/Base64, Freigabe pro Tool-Aufruf, eigene Planner-/Research-/Execution-Agenten, URL-Grounding als Kontrolle, Envelope/Monitoring als Kontrolle, `--` als HPC-Fix (falsch bei `nargs="+"`).

**Akzeptierte Restrisiken (by design):** semantische Steuerung durch legitimen sichtbaren Text (der Mensch entscheidet); nicht-punitive Sicherheitsbefunde (der Versuch kostet nichts, Fehlalarme mit Notenwirkung wären schlimmer); eine Indikator-Flut führt zu `BLOCKED`, was nur die KI betrifft, während `MANUAL_ONLY` bleibt; kompromittiertes Modell (begrenzt durch fehlende Tools/Egress); Demo-Identität nur in `DEVELOPMENT`. **Korrektur Runde 2:** falsch – `QUARANTINED`/`BLOCKED` pausieren auch die rein menschliche Finalisierung (`finalize` → 423, auch `MANUAL_ONLY`); kein akzeptiertes Restrisiko, sondern offene Entscheidung `PI-07`. Ebenso ist das HPC-Recht `process` wirkungslos, solange jede Anfrage die Demo-Identität trägt (`SEC-R7`).

## 15. Konkrete Integration (Phase 13) — geänderter Ablauf

```mermaid
flowchart LR
  D["Dokument (UNTRUSTED)"] --> I["Ingestion + Layout-Indikatoren mit Offsets (P0 R4a)"]
  I --> C["Scope-/Klassen-Label (IFC)"] --> R["Retrieval mit Ankerbudget/Dedupe (P1)"]
  R --> G["LLMGateway: Konstanten-system (AST-Test), Pflicht-Aufruferkontext (P1 R7), Schema-Pflicht"]
  G --> A["Agenten: nur JSON, IDs/Offsets zwischen Agenten (P2)"]
  A --> Q["Gate 1 deterministisch → Gate 2 transparent (P0 R3a) → Gate 3"]
  Q --> E["released() Embargo"] --> U["UI: nur st.text für Fremdtext (erledigt), CSP-Proxy (P2)"]
  U --> H["Mensch: Ledger, Pflichtentscheidung bei unbelegtem Zweifel (nach PI-01)"]
  OPS["HPC-Operatorpfad: Pattern, allow_abbrev=False, Env ohne Tokens, nur lokal (erledigt)"]
```

Sicherheitslogik zwischen den Schritten: Label/Scope vor jedem Dispatch, Output-Firewall nach jedem Aufruf, `mark_agent_output` vor jeder Weitergabe an einen Folgeagenten, Encoding an jedem Sink, Mensch an jedem Statuswechsel mit fachlicher Wirkung.
