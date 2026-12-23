# Implementierungsstatus, Validierung und Traceability

> **Verbindlicher IST- und Nachweis-Slot** (Stand Codeabgleich: **21.12.2026**, Software-Version `0.2.0`, Basiscommit `793a460`, Branch `feature/qualitaetsfilter-gates-fliesstext`).
> Ergänzender Security-Abgleich vom 22.12.2026 auf `ffd5c12` plus Arbeitsbaum in §2.0j, [Kurzbericht Runde 3](berichte/2026-12-22_security_runde3.md). Neuester Stand: §2.0o, [Merge-Vorbereitung](berichte/2026-12-22_merge_vorbereitung.md).
> Die Software ist eine **lokale Entwicklungsbasis**. **Implementiert bedeutet weder institutionell freigegeben noch wissenschaftlich validiert.**
> Zielbild (SOLL): [Gesamtkonzept](gesamtkonzept.md) · [Interaktiver Workflow](gesamtkonzept_workflow.html) · Technische Verträge: [Architektur & Verträge](architektur_und_vertraege.md) · Offene Freigaben: [Entscheidungen & Offene Fragen](entscheidungen_und_offene_fragen.md).

---

## 1. Aktueller Implementierungsstand (IST · Abgleich 21.12.2026)

### 1.1 Gelieferter Stand nach Fach- und Systembereich (15 Bereiche)

| Bereich | Gelieferter Stand (IST, 21.12.2026) | Harte Grenzen & ausstehende Voraussetzungen |
|---|---|---|
| **1. Human-First** | Unabhängige menschliche Erstbewertung, unveränderliche Snapshots (`HUMAN_INITIAL_REVIEW`), explizite serverseitige Freigabe (`AssessmentWorkflow.released()`), `MANUAL_ONLY`-Pfad (0 KI-Jobs/-Aufrufe), `PA1`/`PA2`/`BA`-Auswahl. | Gemeinsame Demo-Identität (`synthetic-demo`, `identity_verified: false`); keine Hochschul-SSO-/Mandantenabnahme. |
| **2. Evidenzgraph** | Versionierte exakte Textspannen, Struktur-/Claim-Kandidaten und gemeinsame Graphversion (`backend/app/assessments/evidence_graph.py:build_graph/enrich_graph/enrich_graph_with_s2`; Anreicherung aus Kriterien-Claims und typisierten `S2GraphEdge`-Kanten `SUPPORTS`/`CONTRADICTS`/`LIMITS`/`USES` erzeugt jeweils eine neue unveränderliche Graphversion ohne erneute Extraktion oder Mutation von v1; semantische Kanten bleiben an verifizierten Spans verankert und `INFERRED`). | Kein vollständiges semantisches Dokumentverständnis; OCR und visuelle Objektgeometrie sind begrenzt bzw. nicht abgenommen. |
| **3. Befunde** | Additiver `UnifiedFinding`-Vertrag v1/v2 (`contracts.py`: getrennte Achsen `scientific_relevance` `HIGH/MEDIUM/LOW/STRENGTH` + `evidence_certainty` 5-stufig, explizite Zustandsmaschine `FindingState`, `VerificationEvents` append-only, erhaltene Gegenbelege), S3-/S5-Verträge (`finding_interfaces.py`), 9-feldriges `VersionManifest`. | Legacy-Kandidaten und `unified-finding.v1` bleiben kompatibel erhalten; keine fachliche Wahrheitsgarantie (`scientific_truth_verified=False`). |
| **4. Katalog (DHBW)** | Unveränderte 4-Blöcke-/18-Kriterien-/126-Fragen-Identität ([Kriterienkatalog](../Prüffragen/thesishounds_kriterienkatalog.yaml), `0.3.1-entwurf`) und `PA1`/`PA2`/`BA`-Zuordnungen in `ScientificCatalog`: **13 `HUMAN_REQUIRED`**, ohne Schicht-1-Lauf **113 `BLOCKED_APPROVAL`**. Schicht-1-Executor (Entwurf) hinter `ENABLE_S1_EXECUTOR` (Default aus) im unabhängigen KI-Lauf mit eigenem Budget, zentraler Phase-2.3-`research_core`-Extraktion (`s1_research_core.py`, Python-Offset-Verifikation, `MODEL_INTERPRETATION`) und `pypdf`-Layoutmetriken (`pypdf-layout.v1`); Ergebnisse nur nach Freigabe (`/s1-results`), die 13 `MENSCH`-Fragen und 18 Kriterien statisch vor Freigabe (`/human-questions`). Schicht 1 läuft parallel zu Schicht 2 (19.12.2026) und wird nur bei erfolgreicher Schicht 2 gespeichert; `versions.catalog` trägt Version und Katalogdigest. Die Erstbewertung erfasst optional die 13 `MENSCH`-Antworten und je Kriterium Tendenz/„nicht relevant“ (G5, katalogvalidiert, im Snapshot); nach Freigabe zählt `human_adjusted_rule` die Standardregel mit G5 und `4.4-M1` neu, ohne das unabhängige Ergebnis zu ändern. `/human-aids` liefert nach Freigabe deterministische Hinweise zu `1.2-M1`, `4.1-M1`, `4.4-M1`, `4.5-M1` (0 Modellaufrufe, nie Antwort). | Katalogwerte, Palleduhn-Deltas (`SCRUM-20`) und Schwellen sind `vorschlag`/nicht freigegeben; Gate 2a/2b läuft mit einem zweiten Modell eines anderen Herstellers (`mistral`), ist wie `research_core` aber nur mit dem Mock-Provider getestet (Mock liefert leeres `research_core`); ohne Gate-Modell bleiben geroutete Antworten `PENDING` und zählen als unklar; die Standardregel liefert nur Zählungen (Tendenz verborgen, `OF-10`; Schalter `S1_SHOW_TENDENCY` Default aus und nur lokal zulässig); Hilfen zu `3.1-M1`/`3.3-M1` (externe Literatur-DB, Quellenvolltexte) und Vision-Unterschriftsprüfung nicht gebaut (freigabepflichtig); Schicht-1-Befunde laufen seit A4-35 durch den gemeinsamen 3-Gate-Filter; das Gate-2-Urteil kommt dabei weiter aus dem S1-eigenen `s1_gate.py` (eine Implementierung von `s1_gate.py` und `gate2.py` steht aus); kein Punkte-, Gewichts- oder K.o.-Maßstab; ausführbare Demo nutzt Beispielprofile (`config/assessment_profiles/`). |
| **5. Adaptive Planung** | Bestehender semantischer Planner (`adaptive_assessment.py`), verbindliche Beispielkriterien, begrenzte Zusatzmandate (`max_planned_specialists: 2`), harte Aufruf-/Token-/Zeitbudgets sowie vereinheitlichter **S4-Methodenkatalog** (`GET /api/v1/assessments/methods` für Backend & UI). | **18 vereinheitlichte Methodenprofile** in `config/method_profiles/` (inkl. `severity` je Checkpunkt und Konzept-Metadaten `display_name`/`domain`/`pitfalls`/`alternatives`/`validity_dimensions`) sind sämtlich **`DRAFT`** und deaktiviert; keine automatische normative Aktivierung. |
| **6. Verifikation & Qualitätsfilter (V1–V5 & 3 Gates)** | Bestehendes `verification.py:scientific_review` (V1–V5) plus vollständiger 3-Gate-Qualitätsfilter (`quality_funnel.py`): **Gate 1** (`gate1.py`, `evidence_validator.py`, `numeric_checks.py`, `relevance_rules.py` `relevance-rules.v3` 100 % Python, fachliche Bestätigung offen), **Gate 2** (`gate2.py` herstellerverschiedenes Skeptiker-Gate 2a/2b über `LLMGateway` mit Offline-`LocalContextIndex`, nur für `HIGH`, `STRENGTH` & S1-Kernfrage-„nein“, wichtigste Befunde zuerst, ehrlicher Ausfallstatus `GATE2_UNAVAILABLE`; im Review-Pfad seit 21.12.2026 mit eigenem Budget `gate2_max_model_calls`/`gate2_max_tokens` aktiv statt `gateway=None`), **Standardregel-Brücke** (`standard_rule_bridge.py`, `show_tendency=False`), **Gate 3** (`gate3.py`: Cross-Finding-Deduplizierung, Widerspruchsmarkierung ohne S2→S1-Überschreiben, CT-03-Verknüpfung `2.3-K1/K4/E3`, Block-Karten 1–4, 5–10 faire Kolloquiums-Fragen, optionales 3-Perspektiven-Panel Default AUS). Auslieferung streng hinter `released()` (`GET /quality-filter`). | Reale Abfangquoten hängen an der Zielhost-Messung mit echten Modellen (`SCRUM-21`, ≥ 25 Fälle/Kategorie für statistische Belastbarkeit); lokales NLI-Modell (`nli_backend`) bleibt hinter Freigabe (`NOT_RUN_UNAPPROVED`); Panel bleibt Default AUS; ein Zitatmatch beweist nur die Fundstelle, nicht die Interpretation. |
| **7. Wissenschaftliche Spuren / Schicht 2** | Argumentations-/Claim-, Methoden-, Offline-Quellen- und Zahlen-/Balanceprüfungen (`scientific_consistency.py`, `academic_review.py`, `routine_checks.py`) plus vollständige **Schicht 2 (`backend/app/agents/s2/`, `s2-layer.v2`, AP 0–AP 6, `A3-01`–`A3-37`)**: einheitliche Modulspezifikation (`S2_AGENT_SPECS`), Referenz-Dummy-Agent (`s2.dummy`), Stabilitäts-Aggregator (`aggregate_claim_stability`/`run_stability_check`), typisierte Graph-Kanten (`S2GraphEdge` → `enrich_graph_with_s2`), 4 Spuren / 9 Agenten: (1) Claim-Tracing (`work_type`-Caps PA1/PA2=10, BA=15, Offline-Rückverfolgung in bis zu drei Suchrunden bis Tabelle, Abbildung, Datenpassage oder Literatureintrag, Statuspriorität, neue Themen im Fazit per Wortvergleich, bis zu drei Urteile je Aussage, CT-03), Sachliche Analyse (≤ 5, Dublettenschutz gegen Claim-Tracing) und Roter Faden (`traegt`/`nebenpfad`/`bruch` mit ≥ 2 Passagen), beide auf gemeinsamer lückenloser Kapitellesung (`reading.py`); (2) Methoden-Advocatus auf validierter Planner-Diagnose (`APPLIED`-only, Check-`severity`, `profile_statuses`: `APPROVED`/`DRAFT_UNAPPROVED`/`NO_PROFILE`); (3) Zahlen-Konsistenz (`Decimal` inkl. Entitätszählungen ohne Rundungs-Fehlalarme, LLM rechnet nie) & Stärken (Anti-Floskel-Guard `is_flattery_only`, Gate-2-prüfbar); (4) Literatur-Aktualität (0 LLM-Calls, 5 deterministische Quellenrollen, Klassikerschutz, `strict_offline_notice`, Altersprofil als neutrale Beobachtung), Pflichtliteratur ohne lokalen Bestand nur arbeitsintern, Gegenpositionen dann `DISABLED`. Läuft automatisch (`enable_s2_agents: true`) parallel auf eigener Dokumentkopie und eigenem Budget; Übernahme über `include_s2_finding_ids` + `suggested_criterion`; `GET /s2-results` hinter `released()`; synthetische Minimal-Pairs (`s2-minimal-pairs.v1`) für alle 9 Agenten. | Nur Mock-Modelle getestet, keine reale Qualitätsmessung (`SCRUM-21`). Alle 18 Methodenprofile bleiben `DRAFT`; fachliche Bestätigung der Relevanzregeln v3 (`S2-07`) und Ablösung des alten Kriterien-Reviewers (`S2-09`) offen; Gegenpositionen ohne lokalen Bestand `DISABLED` (externe DB `OpenAlex`/`Crossref` fail-closed 403 gesperrt); Altersschwelle ohne Freigabe aus (`s2_literature_recent_share_min: null`); Schicht 2 nutzt für `research_core` noch einen gekennzeichneten Regex-Fallback statt der LLM-basierten S1-Extraktion (`s1_research_core.py`, `S2-03`); Policy-Sperren (`RESTRICTED` ohne freigegebenes Modell) melden `NOT_RUN`. |
| **8. SQLite & Persistenz** | Transaktionale additive Migration `001_evidence.sql`, zusammengesetzte `(case_id, ...)`-Fremdschlüssel, unveränderliche Versionen, atomare Claims/Leases/idempotente Jobs und gespiegelter Ledger (`decision_event` weist `UPDATE` ab). | **Runtime läuft flüchtig in `:memory:`** — Backend-Neustart löscht laufende Fälle; Hashes sind kein revisionssicheres Archiv; keine verschlüsselte Gesamtfall-/ACL-/Release-Recovery und keine verteilten Modul-Checkpoints. Nur **ein** Backend-Worker zulässig. |
| **9. Referenzen** | Lokale Bibliotheksverträge (`backend/app/knowledge/reference_library.py`) mit Lizenz-, Freigabe-, Versions-, Scope- und Prüftermin-Metadaten; Offline-Metadatenadapter/SQLite-FTS5. | Kuratierte lizenzierte Originalquellen fehlen; DOI-Existenz beweist keine Citation Integrity; aus Dokumenten abgeleitete externe Recherchen bleiben fail-closed gesperrt. |
| **10. Cockpit & UI (inkl. 10.12, 14.12, 18.12 & 21.12)** | Überarbeitete Fallansicht (14.12): Fallkopf mit Fortschrittsleiste, aktivem Betreuer-Preset und nächstem Schritt, Dokument neben Erstbewertung, zuschaltbare statische Checkliste der 13 `MENSCH`-Fragen vor Freigabe (`/human-questions`, 0 KI-Inhalt), Pflichtangabenprüfung vor Freigabe, JSON-Sicherung des Sitzungsentwurfs, 6 Registerkarten nach Freigabe (inkl. Post-Release-Tab `Schicht 1 (Katalog)` für `/s1-results` mit `research_core`, Standardregel-Zählungen ohne Tendenz/Punkte, Befundfiltern, Preset-Abweichungen und Sub-Checks; in `MANUAL_ONLY` und vor Freigabe gesperrt), Originaltext/-PDF und Volltextsuche, Belege/Gegenbelege zuerst, Arbeitsliste mit Kontextverlustgründen und tatsächlicher Spezialistenausführung, Entscheidungsübersicht, Befundauswahl je Kriterium (inkl. S2-Zuordnung `include_s2_finding_ids`), opt-in Delta-Vergleich (Standard `False`), vereinheitlichte Methodenauswahl (18 Familien) aus S4 `GET /api/v1/assessments/methods` (21.12). Härtungen (10.12): zuschaltbare freigegebene Rubrikansicht vor Erstbewertung ohne KI-/Ankerleak, explizite Beurteilbarkeit (`applicable` / `not_applicable` / `not_assessable` mit Begründungspflicht), wiederhergestellte Seiten-/Kapitelreferenzen, Speichergrößen- und Kontextbudget-Fail-Closed-Checks. | Synchronisierte PDF-Markierungsboxen, vollständige Barrierefreiheitsprüfung und visuelle Browserabnahme fehlen. |
| **11. Entscheidungen & Export** | Versionierter menschlicher Decision Ledger mit Optimistic Concurrency (`expected_revision`, HTTP 409), Hashkette, deterministischer TXT-/Markdown-Entwurf (`report.py`, auch `MANUAL_ONLY`-Pfad, inkl. im Ledger zugeordneter Schicht-2-Befunde), eigenständige **HTML-Druckansicht (über Browser als PDF druckbar)**, nachgelagerter Post-Ledger-Fließtext-Entwurf (`prose_drafter.py`, `GET/POST /prose-draft`, `POST /prose-draft/revisions` als append-only `HUMAN_DRAFT_REVISION` im Ledger; nur übernommene Befunde, Befund-ID je Satz, Gate-1-Zitat-Nachprüfung, Noten-/Punkte-Guard, Palleduhn-Kap.-3.5-Gliederung ohne Originaltext) und menschliche Finalisierung. | Kein revisionssicheres Archiv; kein direkter DOCX- oder serverseitiger PDF-Export; im `DEVELOPMENT`-Modus blockiert `PolicyEngine` (HTTP 403) den LLM-Texter für `RESTRICTED`-Ledger-Fälle ohne Freigabe (deterministischer Fallback aktiv); reale Stil-/Modellabnahme mit `mistral-small3.2:24b` offen. |
| **12. Lokaler Start** | [`infrastructure/scripts/run_dev.py`](../infrastructure/scripts/run_dev.py) startet Backend und Frontend im Mock-Modus auf `127.0.0.1` und beendet beide sauber. | Reines Entwicklungswerkzeug; kein Server- oder Pilotbetrieb. |
| **13. Evaluation** | Getrenntes CLI-Lab (`backend/app/evaluation/lab.py`) für Architekturen A–E, mechanische Ausführungsmetriken, Adjudikationsschnittstellen, eingefrorene Testmanifest-Split-Grenzen sowie nominales/gewichtetes Kappa und nominales Krippendorff-Alpha (`academic_calibration.py`). | Keine repräsentativen deutschsprachigen Expertenlabels; keine gemessenen realen Qualitäts-, Bias- oder Zeitersparnisresultate. |
| **14. Lokale Inferenz** | Standard: In-Process-Mock; lokal Ollama; optional gesondert freizugebende PUBLIC-Piloten für vLLM (`compose.vllm.yaml`), Magnitude (`compose.magnitude.yaml`) und DHBW-HPC-Runner (`hpc_run.py`). | Mock- und HTTP-Mock-Tests belegen keine reale Modell-, GPU-, Netz-, Cache- oder Zielhostabnahme. Vertrauliche Arbeiten / Sperrvermerk bleiben strikt gesperrt. |
| **15. Dependency-Sicherheit** | Legacy-7-Stufen-Sequenz (`core/orchestrator.py`) läuft direkt in Python; ungenutzter LangGraph-/`orjson 3.13.0`-/LangSmith-/SDK-Abhängigkeitsbaum entfernt (ADR 012, `test_json_dependency_boundary.py`). | Saubere Neuinstallation aus aktuellen Hash-Locks erforderlich; kein generelles Sicherheitszertifikat. |

### 1.2 Ergänzungen nach dem Codeabgleich vom 14.12.2026

- **Prüferfeedback:** Optionaler Freitext je Abschnitt 1–4 und ein Gesamtfeld der menschlichen
  Erstbewertung werden mit dem unveränderlichen Snapshot eingefroren. Sie gelangen nicht in
  den unabhängigen KI-Zweig; es gibt keine Punkte- oder Notenerfassung.
- **Katalogimport:** Ein optionaler PDF-/DOCX-Import erzeugt nur einen fallbezogenen, editierbaren
  `DRAFT` ohne Modellaufruf. Zuordnungen erfolgen nur bei exaktem Wortlaut/Kurznamen;
  Katalog-IDs und die 13 menschlichen Fragen bleiben erhalten. Keine Aktivierung, Profilumwandlung,
  OCR oder fachliche Freigabe.
- **PDF-Import und Deckblattvorschläge:** Betreibergebundener UI-Upload für `PA1`/`PA2`/`BA`
  nutzt den begrenzten Worker mit Seitenfortschritt, vollständigem Textindex, Originaloffsets,
  Vorschau, Hashbestätigung, Abbruch, bis zu drei Versuchen und bestehenden ACL-/TTL-/Löschgrenzen.
  Der regelbasierte Studiengang-/Jahrgangsvorschlag ist unverbindlich und hat inhaltsfreie
  Fundstellen; Abgabejahr wird nicht als Jahrgang gewertet. Keine OCR, keine visuelle
  Vollständigkeitsgarantie und keine persistente Recovery nach Backendneustart.

### 1.3 Explizit deaktivierte oder nicht gelieferte Funktionen

Die folgenden Funktionen sind im aktuellen Code-Stand **bewusst deaktiviert, gesperrt oder nicht implementiert**:

- **Teilfreigabe (`PARTIAL` Release):** deaktiviert — unvollständige KI-Läufe öffnen keinen Vergleich.
- **3-Perspektiven-Panel (Methodik / Praxis / Fach):** per Feature-Flag (`enable_perspective_panel=False`) **standardmäßig deaktiviert** (SOLL-Baustein in Gate 3, erfordert Nutzennachweis und Freigabe; Text-only ohne Abstimmungszählung).
- **Tendenz-Anzeige der Standardregel (`OF-10`):** standardmäßig ausgeblendet; einziger Schalter ist `S1_SHOW_TENDENCY` (nur `deployment_mode=local`), dem `/s1-results` und das Cockpit folgen; Punkte-Automatik (`OF-01`) bleibt hart gesperrt (`POINTS_NOT_APPROVED_OF_01`).
- **Lokales NLI-Modell (`validation/nli.py`):** nicht freigegeben (`nli_backend=None`, Status `NOT_RUN_UNAPPROVED`); es laufen ausschließlich die 4 deterministischen Python-Sanity-Flags.
- **Visuelle / multimodale Modelle (Diagramm-Pixel, OCR-Abnahme):** nicht integriert und nicht freigegeben.
- **Schicht 2 – Literatur-DB-Agenten:** Gegenpositionen ohne lokalen Literaturbestand `DISABLED`. Pflichtliteratur vergleicht dann nicht mit Standardwerken, sondern prüft nur Belege innerhalb der Arbeit.
- **Externe Literaturdatenbanken (`OpenAlex` / `Crossref`) und Online-Recherche:** fail-closed gesperrt (`egress` default-deny).
- **Separate Graphdatenbank (`Neo4j`) oder externer Message-Broker:** dauerhaft ausgeschlossen (SQLite im Monolithen).
- **Produktiver Mehrbenutzerbetrieb, Mandantenfähigkeit und Hochschul-SSO:** nicht geliefert; nur Einzelprozess mit Demo-Identität.
- **Freigegebener 126-Fragen-Executor, Punkte-/Gewichts-/K.o.-Automatik und KI-Noten:** gesperrt (ohne Lauf `113 BLOCKED_APPROVAL`, `automatische_aggregation_aktiv: false`; der Schicht-1-Executor ist ein Entwurf hinter `ENABLE_S1_EXECUTOR`). Ein erfolgreicher Root-Job und dispositionierte Fragen bedeuten **keine** wissenschaftlich vollständig ausgeführten 126 Prüfungen.
- **KI-Fließtext-Generator auf `RESTRICTED`-Fällen im `DEVELOPMENT`-Modus:** `PolicyEngine` sperrt LLM-Aufrufe für `RESTRICTED`-Daten ohne Freigabe (HTTP 403); `report.py` und der deterministische Fallback bleiben als sicherer Pfad aktiv. Reale `mistral-small3.2:24b`-Läufe sind noch nicht abgenommen.

### 1.4 Prioritäten-Roadmap (P0–P4) und nächste 5 Ausbauprioritäten

| Paket | Gelieferter Stand (IST) | Nächster erforderlicher Schritt |
|---|---|---|
| **P0 Audit** | Verfügbarer Code, Referenzdateien, 4/18/126-Katalogidentität und Baseline geprüft. | Autoritative Hochschuloriginale und Stakeholder-Entscheidungen bereitstellen. |
| **P1 Daten & Sicherheit** | Evidenzgraph, Verträge, Migration `001_evidence.sql`, Integritätsprüfungen und geschützte Projektion. | Verschlüsselte Gesamtfallhaltung, Hochschul-SSO/Identität, Restore und Parserhost abnehmen. |
| **P2 Framework & Orchestrator** | Frage-/Methodenverträge, Root-Job und konservative Verifikation (V1–V5). | Offiziellen 126-Fragen-Executor, Betreuer-Presets und fachlich freigegebene Methodenprofile integrieren. |
| **P3 Cockpit & Referenzen** | Evidenz-zuerst-Ansicht, Decision Ledger, HTML-Druckansicht und lokale Referenzhülle. | Lizenzierte Originale, synchronisierte PDF-Geometrie, Barrierefreiheit und Nutzerabnahme. |
| **P4 Evaluation** | Technischer CLI-Runner, mechanische Metriken und Datensatz-Split-Grenzen. | Unabhängige Expertenreferenzen, Pilotstudie und bestätigte Akzeptanzschwellen. |

**Priorisierter weiterer Ausbau (5 operative Schwerpunkte):**

1. **Offizielle Originale & Fachfreigaben:** Amtliche DHBW-Kataloge, verbindliche Fachfreigaben (`OF-01`–`OF-14`) und jahrgangsgebundene Erwartungen beschaffen; keine Unterschiede zwischen `PA1`, `PA2` und `BA` erfinden.
2. **Kleiner deutschsprachiger Mehrgutachter-Benchmark:** Wenige freigegebene deutschsprachige Arbeiten mit mehreren unabhängigen Gutachtern und streng getrennten Kalibrierungs-/Testsplits aufbauen; 2–3 feste Varianten vergleichen und echte Zusatzbefunde getrennt vom Prüfaufwand messen.
3. **Zielhost-Abnahme eines lokalen Modellpfads:** Einen konkreten lokalen Modellpfad mit geprüften Artefakten auf dem Zielhost real abnehmen (`SCRUM-21`); Kontextkapazität und fachliche Qualität vor Modellvielfalt priorisieren.
4. **Institutionelle Produktionsvoraussetzungen vor echten Daten:** Identität/SSO, dauerhafte verschlüsselte Akte, Aufbewahrungs-/Löschfristen, Backup/Restore und produktive Netz-/Parserisolation fachlich und institutionell abnehmen ([Sicherheit & Datenschutz](sicherheit_und_datenschutz.md)).
5. **Keine vorzeitige Komplexität:** Docling/OCR, Repository-Prüfer und zusätzliche Frameworks erst bei konkret gemessenem Bedarf weiterverfolgen; im aktuellen Stand bleiben sie nicht installiert.

---

## 2. Tatsächlich ausgeführte Prüfnachweise (Validierung)

> **Nachweisregel:** Hier stehen ausschließlich tatsächlich ausgeführte Prüfungen mit Datum, Umfang, Ergebnis, Rohbeleg und Grenzen. Schätzungen, Zielwerte oder nicht ausgeführte Läufe werden niemals als Ergebnis eingetragen. Mock- und lokale Windows-Läufe belegen weder reale Modell-/GPU-Qualität noch ein grünes Linux-GitHub-Actions-Gate.

> **Hinweis zum Merge von `main` (Schicht 1) in `feature/qualitaetsfilter-gates-fliesstext` (Schicht 2 & Qualitätsfilter):** Alle Testzahlen in den Abschnitten 2.0a bis 2.0f wurden **vor** dem Merge getrennt auf dem jeweiligen Branch gemessen (2.0a–2.0c auf `feature/qualitaetsfilter-gates-fliesstext`, 2.0d–2.0f auf `schicht-1`). Sie gelten **noch nicht** für den zusammengeführten Stand; auf dem Merge-Stand gelten die Nachweise ab Abschnitt 2.0g.

### 2.0o Zerlegung in Pakete und Korrektur der Löschung (22.12.2026)

Windows, `ffd5c12` plus Arbeitsbaum. Geändert wurde nur der Löschfehler aus §2.0n. **Kein Lauf mit echten Modellen, Cluster, Browser oder Docker.** Merge-Stand: **nicht bereit**, Gründe in der [Merge-Vorbereitung](berichte/2026-12-22_merge_vorbereitung.md).

| Prüfung | Messung |
|---|---|
| Volllauf `pytest -p no:cacheprovider --cov` | **2.449 bestanden, 0 fehlgeschlagen, 11 übersprungen** (7 Linux-only HPC, 4 deaktivierte PI-07-Vorschläge), Coverage **88,18 %**, 887 s. Mit gesetztem `TH_TEST_SHELL` |
| `tests/security` mit PI-07-, Ledger-, Lösch- und Autoritätstests | 684 bestanden, 0 fehlgeschlagen, 4 übersprungen (PI-07-Vorschläge) |
| Paket 1 (Security und Bugfixes) allein, im Klon von `ffd5c12` | **2.399 bestanden, 0 fehlgeschlagen, 12 übersprungen** (zusätzlich die nicht installierte Node-Laufzeit), Coverage **87,95 %**, 889 s |
| Ruff, Dokumentation, DLP | `ruff check` ohne Befund, 459 Dateien formatiert, 23 Dokumente mit 342 Links ohne Problem, DLP 0 verbotene Pfade, auch mit allen neuen Dateien im Index |
| Security-Review von Paket 1, Endstand | 2.448 bestanden, 0 fehlgeschlagen, 12 übersprungen, Coverage 88,01 %. Security-Suite: 687 bestanden, 4 übersprungen |
| Gezielte Mutationen an Paket 1 | 44 Schwächungen, zuerst 38 erkannt. Nach sechs neuen Tests alle 44 |
| Gate 2b, 124 synthetische Texte gegen `ffd5c12` | Alle 19 früheren 422-Fälle geprüft. Alle 105 vorher lauffähigen Anfragen unverändert in Anfrage, Prüfumfang, Status und Budget |
| Löschfehler | `tests/integration/test_retention_isolation.py`: 10 bestanden. Auf `ffd5c12` schlagen 7 davon fehl |
| Heutige Modellautorität (`PI-01`, `PI-10`, `DOC-R21`) | `tests/unit/test_model_authority_today.py`: 16 bestanden, auf `ffd5c12` und auf dem Arbeitsbaum |
| Rücknahme einzelner Bewertungsänderungen in Kopien | Außer dem vollständigen Lesen ist jede einzeln rücknehmbar. Es schlagen nur die eigenen Tests der jeweiligen Änderung fehl |

### 2.0n Merge-Vorbereitung (22.12.2026)

Windows, `ffd5c12` plus Arbeitsbaum. **Kein Code und kein Test geändert**, weil keine Entscheidung freigegeben war. **Kein Lauf mit echten Modellen, Cluster, Browser oder Docker.** Merge-Stand: **nicht bereit**, Gründe in der [Merge-Vorbereitung](berichte/2026-12-22_merge_vorbereitung.md).

| Prüfung | Messung |
|---|---|
| Volllauf `pytest -p no:cacheprovider --cov` | **2.423 bestanden, 0 fehlgeschlagen, 11 übersprungen** (7 Linux-only HPC, 4 deaktivierte PI-07-Vorschläge), Coverage **88,16 %**, 811 s. Mit gesetztem `TH_TEST_SHELL` |
| `tests/security` mit `test_pi07_policy.py` und `test_ledger_evidence.py` | 658 bestanden, 0 fehlgeschlagen, 4 übersprungen (PI-07-Vorschläge) |
| Ruff, Dokumentation, DLP | `ruff check` ohne Befund, 456 Dateien formatiert, 23 Dokumente mit 340 Links ohne Problem, DLP 0 verbotene Pfade |
| Rücknahme nur von `relevance_rules.py` in einer Kopie | 459 bestanden, 7 fehlgeschlagen, alle in den zwei v3-Tests. v3 ist ohne Nebenwirkung trennbar |
| Fehlgeschlagener KI-Lauf | Fall endet `FAILED`. Weder Wiederholung noch Entscheidung noch Abschluss möglich (`PI-11`) |
| `audit.jsonl` nicht beschreibbar | Mit einem abgelaufenen Fall liefern alle Fallrouten 500, `/health` meldet 200 (`PI-12`) |
| Neuer Fehler, behoben in §2.0o | Ein Audit-Schreibfehler beendet die Aufräumschleife in `core/runtime.py` bis zum Neustart. Abgelaufene Fälle verschwanden dann nur noch bei einem Zugriff |

### 2.0m Security-Runde 4 — Audit-Bindung, HPC-Abbruch und `PUT` (22.12.2026)

Windows, Basis `ffd5c12` plus Arbeitsbaum einschließlich §2.0l, Ausgangsstand Git-Tree `fcbbbd38`. Synthetische Daten, Modellattrappen und Schein-SLURM. **Kein Lauf mit echten Modellen, Cluster, Browser oder Docker.** Bewertungs-, Zähl-, Übernahme- und Freigaberegeln sind unverändert.

| Prüfung | Messung |
|---|---|
| Volllauf `pytest -p no:cacheprovider --cov` | **2.423 bestanden, 0 fehlgeschlagen, 11 übersprungen** (7 Linux-only HPC, 4 deaktivierte PI-07-Vorschläge), Coverage **88,16 %**, 808 s. Mit gesetztem `TH_TEST_SHELL` |
| Ruff, Dokumentation, DLP | `ruff check` ohne Befund, 455 Dateien formatiert, 22 Dokumente mit 336 Links ohne Problem, DLP 0 verbotene Pfade |
| Ledger-Bindung | `tests/integration/test_ledger_evidence.py`: gesetztes Freigabeflag, gekürzte Kette in einer oder beiden Kopien, geänderte und fehlende Einträge, Wiederöffnung, Schreibfehler, Fallliste |
| HPC-Abbruch | `tests/integration/test_hpc_cancel.py`: echte Unterprozesse mit Schein-Hilfsprogramm, Clusterskripte in einer BusyBox-Shell (WSL) gegen ein Schein-SLURM. Ohne POSIX-Shell werden die 13 Skripttests übersprungen |
| Gegenprüfung | Eine unabhängige Prüfung der ersten Fassung fand elf Punkte, darunter drei Wege zu einem falschen Jobende. Offen bleiben zwei Teilpunkte: Bei dauerhaft unerreichbarem Cluster bleibt der HPC-Eintrag bis zum Neustart, und der Hash des Abschlusstextes wird nach der Finalisierung nicht erneut verglichen |

**Invarianten.** Neu gelten I21 (kein wirksamer Zustand ohne Ledger-Eintrag) und I22 („abgebrochen“ nur bei belegtem Ende). I1, I6, I17, I18 und I19 bleiben offen. Vollständige Tabelle, Zuständigkeitsmatrix und Produktionsreife: [Runde 4](berichte/2026-12-22_security_runde4.md).

### 2.0l Schicht 2 — Relevanz, Gate-2-Reihenfolge, Stabilität und Zuordnung (22.12.2026)

Windows, Basis `ffd5c12` plus Arbeitsbaum einschließlich §2.0k, synthetische Fixtures und Modellattrappen. **Kein Lauf mit einem realen Modell.** Umgesetzt sind `S2-06`, `S2-07`, `S2-08` und `S2-10`, `S2-09` teilweise.

| Prüfung | Messung |
|---|---|
| Volllauf `pytest -p no:cacheprovider --cov` auf dem Endstand | **2.353 bestanden, 0 fehlgeschlagen, 11 übersprungen** (7 Linux-only HPC, 4 deaktivierte PI-07-Vorschläge), Coverage **87,84 %**, 795 s |
| Ruff, Dokumentation, DLP | `ruff check` ohne Befund, 451 Dateien formatiert, 21 Dokumente mit 330 Links ohne Problem, DLP 0 verbotene Pfade |
| Neue Regressionstests | `tests/unit/test_s2_importance.py`. Sie fanden einen Fehler vor Abschluss: Eine übernommene Ablehnung der alten Gegenprüfung hatte keinen Grundcode und hätte den Filterlauf abgebrochen. Jetzt gilt `PRIOR_COUNTER_REVIEW` |
| Angepasste Tests | Zwei Tests hielten den kritisierten Vorschlag „Formales“ für 2.3 und die Zuordnung nach Kategorie fest. Sie prüfen jetzt die deklarierte Zuordnung |

**Grenzen.** `relevance-rules.v3` ändert, welche Befunde als wichtig gelten und an Gate 2 gehen. Die fachliche Bestätigung ist nicht dokumentiert und vor einem Merge nötig. Mehr Modellaufrufe verlängern den Lauf, die Dauer ist nicht gemessen. Bei knapper Zeit entfallen zuerst die Zusatzläufe, dann bleiben weniger wichtige Befunde ungeprüft. Der Wortvergleich erkennt keine Synonyme. Der alte Kriterien-Reviewer läuft weiter.

### 2.0k Schicht 2 — Rückverfolgung, Kapitellesung, Literatur und drei Fehler (22.12.2026)

Windows, Basis `ffd5c12` plus Arbeitsbaum einschließlich Runde 3, synthetische Fixtures und Modellattrappen. **Kein Lauf mit einem realen Modell.** Die Tests belegen Ablauf, Abdeckung und Grenzen, nicht die fachliche Qualität der Befunde.

| Prüfung | Messung |
|---|---|
| Volllauf `pytest -p no:cacheprovider --cov` auf dem Endstand | **2.328 bestanden, 0 fehlgeschlagen, 11 übersprungen** (7 Linux-only HPC, 4 deaktivierte PI-07-Vorschläge), Coverage **87,76 %**, 770 s. Der erste Lauf hatte 1 Fehler: Ein neuer Test hing an einem echten 0,4-Sekunden-Limit und nutzt jetzt eine simulierte Uhr |
| Ruff, Dokumentation, DLP | `ruff check` ohne Befund, 450 Dateien formatiert, 21 Dokumente mit 330 Links ohne Problem, DLP 0 verbotene Pfade |
| Drei gemeldete Fehler, vor der Korrektur reproduziert | Gate 2b endete bei normal langen Arbeiten mit HTTP 422. Ein zweiseitiges Fazit machte alle Claims `nicht_pruefbar`. Fünf Verlaufssätze wie „stieg von 20 % auf 35 % und auf 52 %“ lösten Fehlalarme aus. Alle drei sind durch Regressionstests in `tests/unit/test_s2_depth.py` abgedeckt |
| Leseumfang mit dichtem Kunsttext | 60 Seiten mit 131.000 Zeichen ergeben 42 Leseteile und 43 Aufrufe, kein Textteil fällt weg |

**Grenzen.** Für eine Bachelorarbeit sind 80 bis 90 S2-Aufrufe geschätzt, nicht gemessen. Grund ist das konfigurierte Kontextfenster von 8.192 Tokens. Ein größeres Fenster senkt die Zahl der Aufrufe, ist aber eine Betreiberentscheidung. Je Agent gelten weiter 600 s und für den ganzen Lauf 3.600 s. Sachliche Analyse und Roter Faden teilen sich die Lesung, haben zusammen also höchstens 1.200 s. Dauert ein Aufruf im Mittel länger als etwa 25 s, bleiben bei einer langen Arbeit Teile ungelesen. Ungelesene Teile stehen im Laufbericht. Fundorte wie Tabelle oder Literatureintrag bestätigen den Inhalt nicht. Suchrunden und Fundorte zeigt das Frontend nach der Freigabe nur als JSON unter „Schicht 2 · Belegkarte, Fadenkarte, Methoden und Literatur“.

### 2.0j Security-Runde 3 — Prüfspuren und Regressionen (22.12.2026)

Windows, Basis `ffd5c12` plus Arbeitsbaum, synthetische Fixtures und lokale Modellattrappen. S1 speichert Antwort, Begründungen und Zeitpunkt vor der wirksamen Änderung. Die S2-Filterspur zeigt auch gestoppte Fälle nach Freigabe. Gate-, Zähl- und Übernahmeregeln sowie PI-07 bleiben unverändert. Schicht-1-Ergebnisse mit mehr als neun Fundstellen, Spannen über 1.200, Abwesenheitsgründen über 400 oder Begründungen über 1.600 Zeichen werden nicht mehr insgesamt verworfen (`DOC-R20`). In diesen Fällen können Standardregel und Befundmenge vom früheren Lauf abweichen. Menschliche Eingaben werden erst nach erfolgreichem Ledger-Eintrag wirksam. Die UI zeigt zusätzlich in Gate 1 abgelehnte S2-Befunde, gestoppte Kriterienbefunde und Schicht-1-Antworten, die der gemeinsame Filter nicht bestehen lässt. Neu geprüfte Inline-Bilder lösen dieselbe Unvollständigkeitswarnung wie gezeichnete Bildobjekte aus. Der alte Registrierungsbestand wurde nicht neu geprüft.

| Prüfung | Messung |
|---|---|
| Volllauf `pytest -p no:cacheprovider --cov` auf dem Endstand | **2.303 bestanden, 0 fehlgeschlagen, 11 übersprungen** (7 Linux-only HPC, 4 deaktivierte PI-07-Vorschläge), Coverage **87,66 %**, 654 s. Vergleichslauf auf `ffd5c12`: 2.235 bestanden, 7 übersprungen, 87,48 % |
| Ruff, Dokumentation, DLP | `ruff check` ohne Befund, 448 Dateien formatiert, 21 Dokumente mit 330 Links ohne Problem, DLP 0 verbotene Pfade |
| Gezielter Zwischenlauf vor den Korrekturen der Gegenprüfung (Security-, Gate-, UI-, S2-, Integritäts- und Policy-Tests) | 739 bestanden, 0 fehlgeschlagen, 4 deaktivierte PI-07-Vorschläge, 114,99 s |
| Synthetischer Injection-Benchmark | 25 Eingaben × 5 Varianten, 125 Zeilen, `mandatory_controls_passed=true`. Quarantäne bei 10 von 12 Angriffsfällen und 0 von 13 Kontrollfällen je Variante. Zwölf Kontrollen teilen denselben Basissatz. Keine belastbare Fehlalarmrate für reale Arbeiten. Der Kontrollwert bezieht sich auf Variante E. |
| Gezielte In-Memory-Mutationen | Entfernung von CSP, Tokenfilter oder Rechteprüfung, Ersatz des S2-Originals durch das nachbearbeitete Objekt sowie separater Benchmark-Detektor jeweils erkannt. Keine flächendeckende Mutationsquote. |
| Properties | Deterministische Kombinationen, darunter 24 S2-Konstellationen, 39 UI-Texte, 128 CLI-Rundläufe, 16 Rechtemengen, 26 Integritätsfälle und 18 Strukturvarianten. Keine Aussage über beliebige Browser oder alle Eingaben. |

**Invarianten aus [Runde 2](berichte/2026-12-22_prompt_injection_review_runde2.md), Stand nach Umsetzung.** CODE = ENFORCED BY CODE, TEST = ENFORCED BY TEST, ARCH = ENFORCED BY ARCHITECTURE, DOKU = DOCUMENTATION ONLY, OFFEN = NOT ENFORCED. Tests bei offenen Zielen dokumentieren Gegenbeispiele oder Teilgrenzen.

| ID | Einstufung | Grenze und maschinenprüfbarer Bezug |
|---|---|---|
| I1 | OFFEN | Kein Rechtegewinn, aber Beispielkontext kann Quarantäne verhindern. `test_legitimate_security_research_is_a_suspicion_without_automatic_quarantine` |
| I2 | CODE + TEST | Keine privilegierten Modellaktionen. `test_model_output_cannot_smuggle_actions_or_grades_at_any_depth` |
| I3 | CODE + TEST | Reguläre Gate-2-Wechsel, Stopp, Kopie und Darstellung. `test_gate2_transparency`, `test_p4_gate2`, `test_s2_workflow`, `test_gate_trail_ui`. Kein dauerhaftes Archiv. Zusammenführungen in Gate 3 können die Belegsicherheit ohne eigenes Ereignis senken (`DOC-R21`, offen). |
| I4 | OFFEN | Layoutsignal ist kein Sichtbarkeitsnachweis. `test_hidden_text_indicators_are_detected_without_rewriting_original_text` |
| I5 | CODE + TEST für geprüfte Senken | `test_frontend_render_sinks`, `test_round3_properties`, `test_gate_trail_ui`, HTML-Escaping und CSP. Kein vollständiger Browsernachweis. |
| I6 | OFFEN | Selbstsignal verändert Gate-Status, Notenwörter können Abdeckung kosten. `test_skeptic_self_signal_is_attributed_to_model_and_still_challenges`, `test_grade_guard_currently_rejects_ordinary_metric_language` |
| I7 | ARCH + TEST | Getrennte Eingaben und Snapshots. `test_layer1_human_inputs_are_snapshotted_and_never_reach_the_ai_branch` |
| I8 | CODE + TEST im Assessment | OpenAPI-Sweep über GET-Routen mit Reviewer-Canary in `test_human_first_policy` und Klassifikator-Canary in `test_security_review`. Separate synthetische Legacy-Demo außerhalb des Assessments. |
| I9 | ARCH + TEST | Modelltransport über Gateway, eigenständiger HPC-Operatorpfad. `test_redirects_and_direct_provider_calls_cannot_bypass_gateway` |
| I10 | TEST teilweise | `test_system_role_is_built_only_from_server_constants` prüft Syntax, keine lückenlose Laufzeitherkunft. |
| I11 | DOKU als allgemeine Pflicht | Kein universeller Zwang zu Label und Schema. `test_gateway_completion_uses_local_model_schema_usage_and_cache_controls` belegt einen Aufruf. |
| I12 | CODE + TEST im Inferenzpfad | Gepinnter Transport, `test_valid_dns_result_is_pinned_before_transport_and_no_proxy_is_used`. Keine Aussage über Operator-SSH. |
| I13 | ARCH + TEST | Fallbindung und flüchtiger Standard. `test_information_flow_never_mixes_analyses_or_lowers_classification`, `test_evidence_store_defaults_to_volatile_memory` |
| I14 | CODE + TEST | `test_derived_artifacts_cannot_downgrade_or_cross_analyses` |
| I15 | OFFEN | Erkannter Extraktionsverlust abgesichert, Fehlklassifikation weiter möglich. `test_extraction_loss_and_locked_appendix_are_not_verifiable_not_no`, `test_bibliography_classification_is_traceable_across_pages` |
| I16 | OFFEN | Assessment-Löschung mit Audit, HPC-Löschung ohne gleichwertigen Eintrag. `test_authorized_deletion_remains_available_after_integrity_failure` |
| I17 | OFFEN | `test_hpc_requires_process_for_all_demo_permission_combinations` prüft die Bedingung, die Middleware liefert immer das Recht. |
| I18 | OFFEN | `test_snapshot_integrity` prüft lokale Konsistenz. Unabhängiger Anker fehlt. |
| I19 | OFFEN | `test_pi07_policy` reproduziert 423. Die Soll-Tests laufen mit und belegen, dass der Vorschlag nicht umgesetzt ist. |
| I20 | TEST teilweise | `test_text_match_only_labels_location` und Gate-Spur trennen Ort und Aussage. Visuelle Prüfung bleibt offen. |

### 2.0i Prompt-Injection-Review Runde 2 — Verifikation & Härtung (22.12.2026)

- **Stand / Umgebung:** wie §2.0h (HEAD `11b1d4f` + nicht committete Änderungen beider Runden) · Windows, `.venv` Python `3.12.16`, Mock-Modelle, ohne Docker, ohne Netz.
- **Umfang:** Senken `frontend/evidence.py` (Kapitel, Modell-ID), `hpc.py` (Modell/Prompt), `assessment_review.py` (Status-Gründe, kein Markdown-Download), `report_export.py` (CSP-Meta); `assessment_workflow.py` (`DELETE`-Audit vor dem Löschen und bei Retention); `api/hpc.py` + `hpc_run.py` (ASCII-Ziffern). Eine zunächst eingebaute Sperre der Legacy-Route `/runs/{id}/findings` außerhalb des Mock-Modus wurde nach dem ersten Volllauf (1 Fehlschlag in `test_run_review_scope.py`) zurückgenommen: Sie brach Entwickler-Demos mit echten Modellen, ohne ein reales Risiko zu senken. Analyse: [Bericht Runde 2](berichte/2026-12-22_prompt_injection_review_runde2.md).
- **Tests:** `test_prompt_injection_suite.py` jetzt **56** (HPC-Router-Verhaltenstest je Modus statt AST-Muster, ASCII-Ziffern ×2, Spawn-Spy, Legacy-Barriere, 4 Charakterisierungen), `test_frontend_render_sinks.py` **4** (beliebiger Empfänger, Variablen, Selbsttest). Neu: `test_human_first_policy.py::test_every_assessment_get_route_from_openapi_keeps_ai_output_embargoed` (22 GET-Routen) und `DELETE`-Audit-Assertion. Angepasst: `test_frontend_viewmodels.py` (CSP), `test_frontend_rework.py` (kein Markdown-Export). **Korrektur:** §2.0h nannte 54 statt 48 Suite-Tests.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Erster Volllauf `pytest -p no:cacheprovider --cov` | 2.214 bestanden, **1 Fehlschlag** (`test_run_review_scope.py`, Legacy-Sperre), 7 übersprungen → Sperre zurückgenommen |
| Gezielter Nachlauf `tests/security` (ohne `test_provisioning_boundary.py`), `test_assessment_api.py`, `test_control_api.py`, `test_human_first_policy.py`, Export-Tests | **655 bestanden** (`164 s`) |
| Zweiter Volllauf `pytest -p no:cacheprovider --cov` | **2.215 bestanden, 7 übersprungen** (Linux-only HPC), **0 Fehlschläge**, Coverage **87,50 %** (`1218 s`) |
| `ruff check .` / `ruff format --check .` | **bestanden** — `All checks passed!`, `441 files already formatted` |
| `check_documentation.py` / `privacy_dlp.py` | **bestanden** — `20 files, 315 local links, 0 problems` / `0 prohibited indexed paths` |
| Browser-Netzwerkmitschnitt/CSP, Live-HPC, Linux-GitHub-Actions, Nutzerstudie (Anchoring/Wording) | **nicht ausgeführt** — blockiert bzw. nur empirisch messbar |

### 2.0h Prompt-Injection-Review & Härtung (22.12.2026)

- **Stand / Umgebung:** `feature/qualitaetsfilter-gates-fliesstext`, HEAD `11b1d4f` mit nicht committeten Änderungen · Windows, `.venv` Python `3.12.16`, Mock-Modelle, ohne Docker, ohne Netz.
- **Umfang:** Render-Senken in `frontend/assessment_review.py`, `s1_view.py`, `hpc.py` (Modell-/Dokumenttext nur `st.text`). HPC-Operatorpfad: `api/hpc.py` (Pattern, Recht `process`), `hpc_job_service.py` (`require_safe_argv`, `hpc_subprocess_env`), `hpc_run.py` (`allow_abbrev=False`, `fullmatch`), `main.py` (Router nur `local`). Analyse: [Bericht](berichte/2026-12-22_prompt_injection_sicherheitsanalyse.md).
- **Neue/angepasste Tests:** `tests/security/test_prompt_injection_suite.py` (48; ursprünglich falsch als 54 gemeldet, korrigiert in §2.0i), `tests/security/test_frontend_render_sinks.py` (3). In `integration/test_s1_human_inputs.py` wird die Fundstelle jetzt als Text statt als Caption erwartet (beabsichtigte Folge der Senken-Härtung).

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Vollständiges `pytest -p no:cacheprovider --cov` | **2.205 bestanden, 7 übersprungen** (Linux-only HPC-Prozessgruppen/Port-Ownership), **0 Fehlschläge**, Coverage **87,42 %** (`1227 s`) |
| Gezielter Lauf `tests/security` (ohne `test_provisioning_boundary.py`) + alle HPC-Unit/Integrationstests | **698 bestanden, 7 übersprungen** (`111 s`) |
| `ruff check .` / `ruff format --check .` | **bestanden** — `All checks passed!`, `440 files already formatted` |
| `check_documentation.py` / `privacy_dlp.py` | **bestanden** — `19 files, 0 problems` / `0 prohibited indexed paths` |
| Browser-Netzwerkmitschnitt (Beacon/CSP), Live-HPC mit SSH/SLURM, Linux-GitHub-Actions | **nicht ausgeführt** — blockiert (kein Proxy/CSP, kein Cluster, kein Push) |

### 2.0g Nachlauf auf dem Merge-Stand — Review-Nacharbeit B2, W1–W9 (21.12.2026)

- **Stand / Umgebung:** `feature/qualitaetsfilter-gates-fliesstext`, HEAD `6d6290b` mit nicht committeten Änderungen · Windows, `.venv` Python `3.12.16`, Mock-Modelle, ohne Docker.
- **Umfang:** `numeric_checks.py` (`number_readings`, `COUNT_TOKEN`; B2), `agents/s2/quality.py` (Summenaussage nur mit „summieren sich“/„Summe“; W7), `quality_funnel.py` + `gate1.py` (2b-Gegenbeleg als `counter_quotes`, Gegenzitate für jeden Befundtyp; W1), `assessment_workflow.py` (`_stored_rule_inputs` W2, Filter-Wiederholung ohne Schicht 1 W3, `run_s3_quality_filter` ohne Überschreiben W4, `_gate3_config` W6), `prose_drafter.py` + `assessment_language.py` (`has_grade_or_decision`; W5), `configuration.py` (`show_tendency` entfernt; W6), `adaptive_assessment.py` (Herabstufung auf `UNCLEAR`; W9).
- **Neue/angepasste Tests:** `test_s2_agents.py::test_thousands_separator_and_single_share_raise_no_number_findings`; in `test_p4_s1_shared_filter.py` Gegenbeleg (2 Fälle), `_stored_rule_inputs`, ein Tendenz-Schalter; in `test_s1_routes.py` gemeinsamer Filter mit einer Standardregel (W8) und Schicht-1-Fehler im Filter (W3); angepasst `test_p4_prose_drafter.py` (W5), `test_p4_funnel_and_routes.py` (W4), `test_s2_regressions.py` und `integration/test_semantic_planning.py` (W9).

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Gezielter Lauf: alle `test_s2_*`, `test_p4_*`, `test_s1_*`, `test_semantic_planning.py` (unit + integration), `test_scientific_evaluation_extensions.py`, `test_s1_human_inputs.py`, `test_assessment_api.py`, `test_thesishounds2_contracts.py`, `tests/security` ohne `test_provisioning_boundary.py` | **1.063 bestanden, 0 Fehlschläge, 0 Skips** (`191,65 s`) |
| `ruff check .` / `ruff format --check .` | **bestanden** — `All checks passed!`, `437 files already formatted` |
| `check_documentation.py` / `privacy_dlp.py` | **bestanden** — `18 files, 297 local links, 0 problems` / `0 prohibited indexed paths` |
| Vollständiges `pytest --cov` auf dem Merge-Stand | **nicht ausgeführt** (lokal zu langsam); steht aus |

### 2.0d Schicht-1-Läufe auf Branch `schicht-1` (20.12.2026)

**20.12.2026 · Abdeckung bei zu kleinem Modellfenster** — Windows, `schicht-1`, Basis `a16b777` mit lokalen Änderungen. `.venv/Scripts/python.exe -m pytest -p no:cacheprovider --cov` mit Git im PATH ergab **1.873 bestanden, 7 Linux-spezifische HPC-Tests übersprungen, 86,85 % Coverage**. Der zusätzliche Regressionstest in [test_s1_batches.py](../tests/unit/test_s1_batches.py) prüft, dass ein wegen fehlenden Tokenbudgets ausgelassener Aufruf als `NOT_RUN` erscheint und die Antwort `NOT_VERIFIABLE` bleibt. Keine reale Inferenz.

**20.12.2026 · Technische Textabdeckung vor dem Pilot** — Windows, `schicht-1`, Basis `a16b777` mit lokalen Änderungen. Ein lokaler Python-Lauf mit `document()`, `Scripted()` und `run()` aus [test_s1_executor.py](../tests/unit/test_s1_executor.py) prüfte die vorhandene synthetische PA1. Für jede der 16 aufgezeichneten Anfragen wurde die Auswahl mit `select` (12.000 Zeichen, Katalog-Stichprobengröße und dokumentgebundener Seed) rekonstruiert und per `batch_text` mit dem tatsächlich übergebenen Text verglichen. Alle 16 Vergleiche stimmten überein.

| Übermittlung je Modellfrage | Anzahl von 74 | Verteilung nach Kriterium |
|---|---:|---|
| Vollständiger Bereich oder vollständige vorgesehene Stichprobe | 27 | 1.1 (8), 1.2 (3), 1.3 (3), 1.4 (5), 2.6 (5), 4.3 (2), 4.5 (1) |
| Abgegrenzter Bereich nur teilweise übermittelt | 45 | 1.2 (2), 1.3 (1), 2.1 (6), 2.2 (5), 2.3 (6), 2.4 (7), 2.5 (5), 2.6 (1), 3.2 (7), 3.3 (4), 4.1 (1) |
| Bereich nicht eindeutig abgegrenzt | 2 | 2.2 (1), 4.4 (1) |

Der Mock lieferte keine inhaltlichen Urteile. Die Zahlen messen ausschließlich die Auswahl des Textes. Auch in einem Ausschnitt kann ein konkretes Zitat liegen. Aus diesen Zahlen lässt sich deshalb keine Quote offener Kriterien ableiten.

Separat wurden die bestehenden `CASES` aus [test_s1_handlers.py](../tests/unit/test_s1_handlers.py) mit `run_rule` und dem dortigen Testkontext ausgewertet. Alle 18 als `NOT_FULFILLED` hinterlegten Abweichungen und alle 29 als `FULFILLED` hinterlegten Positivfälle lieferten den erwarteten Zustand. Das sind Regressionstests der Regel-Handler. Unabhängige menschliche Referenzurteile, Trefferquoten und Laufzeiten auf dem Zielhost stehen weiter aus.

**20.12.2026 · Schicht 1, Gate 2a/2b (`s1-gate2.v3`)** — Windows, `schicht-1`, Basis `a16b777` mit lokalen Änderungen. `.venv/Scripts/python.exe -m pytest -p no:cacheprovider --cov` mit Git im PATH ergab **1.872 bestanden, 7 Linux-spezifische HPC-Tests übersprungen, 86,85 % Coverage**. Die 25 Fälle in `tests/unit/test_s1_gate.py` umfassen 12 neue Regressionstests zu fehlenden und doppelten Antworten, Kapitelbudget und Gegenbelegen innerhalb des gesendeten Textes. Synthetische Daten und simulierte Modellantworten, keine Abnahme auf dem Zielhost.

**20.12.2026 · Schicht 1, Kontextfenster** — Windows, `schicht-1`, Basis `a16b777` mit lokalen Änderungen. `.venv/Scripts/python.exe -m pytest -p no:cacheprovider --cov` mit Git im PATH ergab **1.860 bestanden, 7 Linux-spezifische HPC-Tests übersprungen, 86,68 % Coverage**. Fünf synthetische Fälle in `tests/unit/test_s1_batches.py` prüfen Gate 1 bei vollständiger, gekürzter und unmöglicher Übermittlung. Ein abgeschnittenes Zitat oder ein unbelegtes „nein“ über einen unvollständigen Bereich bleibt unklar. Keine reale Inferenz oder Messung der offenen Kriterien auf dem Zielhost.

### 2.0a Validierungslauf — Schicht 2 Komplettierung (AP 0–AP 6, `A3-01`–`A3-37`, S4-Methodenliste & Minimal Pairs) (21.12.2026)

- **Branch / Umgebung:** `feature/qualitaetsfilter-gates-fliesstext` (Commit `5cbc078`, auf `793a460`) · Windows, `.venv` Python `3.12.16`, `pytest 9.2.0`, `pytest-cov 7.1.0`, `ruff`, Mock-Modelle, schreibbares OS-Tempverzeichnis; ohne lokalen Docker-Daemon/Docker-Compose und ohne lokal installiertes `bandit`.
- **Geänderter Umfang (Gesamtpaket Schicht 2 AP 0–AP 6):** `backend/app/agents/s2/{common,argumentation,method,quality,literature,runner,__init__}.py` (`S2_AGENT_SPECS`, `dummy_agent`, `S2GraphEdge`, `aggregate_claim_stability`/`run_stability_check`, `work_type`-Claims-Caps, hybrides `LocalContextIndex`-Retrieval, Dublettenschutz, `severity`-Propagation & `profile_statuses`, `entity_count_conflicts`, `is_flattery_only`, `classify_source_roles`/`classics_recognized`/`STRICT_OFFLINE_NOTICE`), `evidence_graph.py` (`enrich_graph_with_s2`), `methods.py` + **18 vereinheitlichte `DRAFT`-YAML-Profile** (`config/method_profiles/`), `api/assessments.py` + `review_responses.py` (S4 `GET /api/v1/assessments/methods` & `GET /s2-results`), `frontend/assessment_review.py` (dynamische S4-Methodenliste statt 9 Hardcodes), `assessment_workflow.py`, `record.py`, `integrity.py`, `configuration.py`, `config/execution.yaml`, `demo.py`, `quality_funnel.py`; `report.py` **unverändert**; Dokumentation von `ADR-014` und allen 37 Architekturfragen (`A3-01`–`A3-37`) in [`docs/entscheidungen_und_offene_fragen.md`](entscheidungen_und_offene_fragen.md).
- **Schicht-2-Tests (66 Tests, synthetisch, Mock-Modelle):** `tests/fixtures/s2_fixtures.py`, `tests/fixtures/s2_minimal_pairs.py` (`s2-minimal-pairs.v1`, Defekt- + Kontrollpaare für alle 9 Agenten), `tests/unit/test_s2_agents.py` (20), `tests/unit/test_s2_minimal_pairs_and_contracts.py` (5), `tests/unit/test_s2_regressions.py` (29, Audit-Regressionen inkl. dreistufiger Belegkette, Kapitelankündigungen, `check_id`-Severity-Bindung, fehlender Belegkarte), `tests/integration/test_s2_workflow.py` (9), `tests/security/test_s2_boundaries.py` (3).

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Erster Stand der Schicht-2-Suite (`test_s2_*.py`, 4 Testdateien vor `test_s2_regressions.py`, Mock-Modelle; überholt durch Nachlauf auf `5cbc078`) | **33 bestanden, 0 Fehlschläge, 0 Skips** (`16,43 s`) — AP 0 Dummy-Agent + tolerantes `enrich_graph_with_s2` + Stabilitäts-Aggregator; AP 1 DS/WI + BA-Cap-Prompt (`15`) + Hybrid-FTS5-Provenienz; AP 2 stille Annahme + Roter-Faden-Bruch; AP 3 S4 `GET /methods` + 18 `DRAFT`-Profile mit `severity` + tolerantes `_locate()` + `APPLIED`-Filter + DS/WI/Mentioned-only; AP 4 `87,4 % vs. 91,2 %` + `120 vs. 150 Tickets` + `1.200 vs. 1.500` + `n = 120 vs. 150` + Abkürzungs-/Phasen-Schutz (`ca.`, `Phase 1`) + echte Stärke vs. Gefälligkeits-Floskel; AP 5 rollenabhängige Aktualität (`dynamic_age_profile`, Klassiker/Normen/Methoden ausgenommen) + `ResearchGateway`-403-Egress-Nachweis + exakte Track-4-Regel-IDs; AP 6 alle 9 Agenten-Minimal-Pairs (**Mock-only `mocked=True`: Precision 1,00, Recall 1,00, Fehlalarmrate 0,00** — kein Realmodellbeleg!); End-to-End `POST /finding-feedback` (`REJECT`/`CORRECT`) auf S2-Befunden; Frontend-Container-Isolation (0 `app`-Imports); Embargo 409, ACL 404, `MANUAL_ONLY`, keine Human-Eingaben in S2 |
| Nachlauf auf Commit `5cbc078`: S2- und P4-Suite (`test_s2_*.py`, `test_p4_gate1/gate2/gate3_and_colloquium/prose_drafter.py`, `test_p4_funnel_and_routes.py`), 3 Wiederholungen | **96 bestanden je Lauf, 0 Fehlschläge, 0 Skips** (`14–16 s`); zuvor beobachtete reihenfolgeabhängige Fehlschläge traten nicht mehr auf |
| Vollständiges `pytest -p no:cacheprovider --cov` auf Commit `5cbc078` | **1.677 bestanden, 0 Fehlschläge, 7 Skips** (6 Linux-Prozessgruppen, 1 Linux-Portbesitz), `715,22 s`, **85,99 %** Coverage (Grenze `80,0 %` erreicht) |
| Gezielte Regression nach S2-Audit-Härtungen (`test_p4_*.py`, `test_reviewer_workspace_ui.py`, `test_thesishounds2_*.py`, `test_assessment_api.py`, `test_frontend_rework.py`) | **70 bestanden, 0 Fehlschläge, 0 Skips** (`13,56 s`) |
| Vollständiges `pytest -p no:cacheprovider --cov` (Gesamtlauf vor letztem S2-Audit-Härtungs-Delta) | **1.602 bestanden, 8 bestehende Windows-/Node-Skips** (6 Linux-Prozessgruppen in `test_hpc_native_lifecycle.py`, 1 Linux-Portbesitz in `test_hpc_native_batch.py`, 1 fehlendes Node/citeproc in `test_citation_style_bridge.py`), **11 vorbestehende Fehlschläge ausschließlich in `tests/security/test_provisioning_boundary.py`** (fehlendes Docker Compose `DOCKER_COMPOSE_REQUIRED`), **85,21 %** kombinierte Line+Branch-Coverage (Grenze `80,0 %` erreicht; Dauer `658,50 s`) |
| `ruff check .` / `ruff format --check .` | **bestanden** — `All checks passed!`, `381 files already formatted` (Exit-Code `0`) |
| `compileall`, `check_documentation.py`, `privacy_dlp.py` | **bestanden** — Exit-Code `0`; `18 files, 292 local links, 0 problems`; `0 prohibited indexed paths`; `git diff backend/app/assessments/report.py` leer; im Nachlauf auf `5cbc078` erneut bestanden (`385 files already formatted`, `18 files, 292 local links, 0 problems`) |
| `bandit`, `pip-audit`, `gitleaks`, `trivy`, Docker-Compose / Remote-Linux-CI | **blockiert (lokal nicht ausführbar)** — `bandit` und `pip-audit` nicht in lokaler `.venv` (im Nachlauf auf `5cbc078` nicht ausgeführt), Docker Compose nicht installiert, Scanner/0-Skip-Linux-Gate laufen über GitHub Actions |
| Reale Modellqualität Schicht 2 (Minimal Pairs & Realarbeiten) / Gate 2 | **ausstehend (Mock-only)** — `SCRUM-21` / `SCRUM-23`; reale und synthetische Messwerte werden nach Zielhost-Provisioning getrennt berichtet |

### 2.0c Validierungslauf — P4-Audit-Härtung (21.12.2026)

- **Umfang:** Behebung der P4-Auditbefunde in `gate1.py` (REGEL-„nein“ → Gate 2b, keine `VERIFIED_HARD`-Abwesenheit, Quellen-IDs nur aus dem Literaturverzeichnis), `evidence_validator.py` (`QUOTE_TOO_SHORT`, `derive_printed_page_map`), `gate2.py` (fail-closed bei unbekanntem Erzeugerhersteller, sichtbare S1-Stopps), `gate3.py` (kein S2→S1-Überschreiben, keine Schablonen-Kolloquiumsfragen, Suggestivfragen-Sperre), `quality_funnel.py` (`funnel_states`, v1-Migration), `prose_drafter.py` (`ledger_basis_sha256`, `HUMAN_REVISED`, Neuinhalt-/Neuwertungs-Guard), `report.py` (übernommene Schicht-2-Befunde), `contracts.py` (`gate_stage`), `evidence_store.py`, `assessment_workflow.py`; zusätzlich S2-Kandidatensuche in `agents/s2/argumentation.py` (Forschungsfrage zählt nicht als Beleg).
- **Neue/angepasste Tests:** `tests/unit/test_p4_audit_hardening.py` (23), 2 neue Integrationstests plus v1-JSON-Roundtrip in `tests/integration/test_p4_funnel_and_routes.py`; korrigierte Erwartungen in `test_p4_gate1.py` (REGEL-Abwesenheit `UNCERTAIN` → Gate 2b) und `test_p4_gate3_and_colloquium.py` (5–10 als Richtwert).

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Vollständiges `pytest -p no:cacheprovider --cov` | **1.677 bestanden, 0 Fehlschläge, 7 Skips** (6 Linux-Prozessgruppen, 1 Linux-Portbesitz), `422,32 s`, **85,99 %** Coverage (Grenze `80,0 %` erreicht); `test_provisioning_boundary.py` in diesem Lauf bestanden |
| Nachprüfung nach letzter Überschriften-Regex-Änderung (`test_p4_audit_hardening.py`, `test_p4_prose_drafter.py`, `test_p4_funnel_and_routes.py`) | **33 bestanden** |
| `ruff check .` / `ruff format --check .` | **bestanden** / **385 Dateien formatiert** |
| `check_documentation.py` / `privacy_dlp.py` / `compileall` | **0 Probleme** / **0 Befunde** / **Exit 0** |
| Typprüfung | kein Typechecker im Projekt/CI konfiguriert — nicht ausgeführt |

### 2.0b Validierungslauf — 3-Gate-Qualitätsfilter, Contract v2 & Post-Ledger-Fließtext (21.12.2026)

- **Branch / Ausgangspunkt:** `feature/qualitaetsfilter-gates-fliesstext` abgezweigt von `main` (`793a460`) · **Umgebung:** Windows, `.venv` Python `3.12.16`, `pytest 9.2.0`, `pytest-cov 7.1.0`, `ruff`, schreibbares OS-Tempverzeichnis; ohne lokalen Docker-Daemon/Docker-Compose und ohne lokal installiertes `bandit` in `.venv`.
- **Geänderter Umfang:** Umsetzung von AP 0 bis AP 6 (Person 4): additiver Unified Finding Contract v2 (`contracts.py`), S3-/S5-Schnittstellen (`finding_interfaces.py`), versionierte Relevanz-Regeltabelle (`relevance_rules.py`, `relevance-rules.v2`), Gate 1 (`gate1.py`, `evidence_validator.py`, `numeric_checks.py`), herstellerverschiedenes Skeptiker-Gate 2a/2b (`gate2.py`), Standardregel-Brücke (`standard_rule_bridge.py`), Gate 3 mit Cross-Finding, CT-03-Verknüpfung `2.3-K1/K4/E3`, Block-Karten 1–4, 5–10 fairen Kolloquiums-Fragen & optionalem Panel Default AUS (`gate3.py`), Orchestrator & Metriken (`quality_funnel.py`), Post-Ledger-Texter (`prose_drafter.py`), 4 neue Embargo-geschützte API-Routen (`api/assessments.py`, `workflows/assessment_workflow.py`, `record.py`, `integrity.py`, `configuration.py`, `config/models.yaml`, `demo.py`), **unverändertes `report.py`**, sowie Dokumentation von `ADR-013` und allen 34 Architekturfragen (`A4-01`–`A4-34`) in [`docs/entscheidungen_und_offene_fragen.md`](entscheidungen_und_offene_fragen.md).
- **Neue Tests (32 Tests, ausschließlich synthetische Fixtures & Mock-Modelle):** `tests/fixtures/p4_fixtures.py`, `tests/unit/test_p4_contracts.py` (4), `tests/unit/test_p4_gate1.py` (9), `tests/unit/test_p4_gate2.py` (6), `tests/unit/test_p4_gate3_and_colloquium.py` (4), `tests/unit/test_p4_prose_drafter.py` (3), `tests/integration/test_p4_funnel_and_routes.py` (4), `tests/security/test_p4_filter_boundaries.py` (2).

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Neue P4-Suite (`test_p4_*.py`, 7 Testdateien, inkl. `schicht-1`-Wire-Adapter & aller 5 Audit-Härtungen, Mock-Modelle) | **32 bestanden, 0 Fehlschläge, 0 Skips** (`4,31 s`) — alle 4 Trichter-Konzeptfälle, Stärken, S1-„nein“ mit/ohne Gegenbeleg, `schicht-1`-`s1:{page}:{start}:{end}`-/`GateReport`-Roundtrip, G3/G8/`2.5`-Standardregelparität, `REGEL`-`ABSENCE`/`NOT_APPLICABLE`, Workflow-`busy`/`STALE`/Persistenz-/Revisions-Guards, Embargo/`MANUAL_ONLY`/`RESTRICTED`-Grenzen und Post-Ledger-Texter-Quarantäne bestanden |
| Gezielte Regression nach `schicht-1`-Abgleich & Code-Audit (gesamte `tests/security` ohne Docker-Test + P4- + 2.0- + Assessment-API-Suite) | **555 bestanden, 0 Fehlschläge, 0 Skips** (`66,10 s`; `test_provisioning_boundary.py` lokal wegen fehlendem Docker Compose ausgeschlossen) |
| Vollständiges `pytest -p no:cacheprovider --cov` (Gesamtlauf vor letztem `schicht-1`-Härtungs-Delta) | **1.567 bestanden, 8 bestehende Windows-/Node-Skips** (6 Linux-Prozessgruppen in `test_hpc_native_lifecycle.py`, 1 Linux-Portbesitz in `test_hpc_native_batch.py`, 1 fehlendes Node/citeproc in `test_citation_style_bridge.py`), **11 vorbestehende Fehlschläge ausschließlich in `tests/security/test_provisioning_boundary.py`** wegen fehlendem lokalem Docker Compose (`SystemExit: DOCKER_COMPOSE_REQUIRED`), **85,42 %** kombinierte Line+Branch-Coverage (Grenze `80,0 %` erreicht) |
| `ruff check .` | **bestanden** — `All checks passed!` (Exit-Code `0`) |
| `ruff format --check .` | **bestanden** — `368 files already formatted` (Exit-Code `0`) |
| `python -m compileall -q backend frontend infrastructure tests` | **bestanden** — Exit-Code `0` |
| `infrastructure/scripts/check_documentation.py` | **bestanden** — `18 files, 289 local links, 0 problems` (Exit-Code `0`) |
| `infrastructure/scripts/privacy_dlp.py` | **bestanden** — `0 prohibited indexed paths` (Exit-Code `0`) |
| Synthetische Offline-Benchmarks (`academic_benchmark`, `privacy_lab`, `injection_benchmark`) | **bestanden** — `academic_benchmark` (`6` Quellen- + `4` Formalienfälle, `0` externe Anfragen), `privacy_lab` (`protected_variant_passed: true`), `injection_benchmark` (`mocked: true`, `125` Fälle, `mandatory_controls_passed: true`) |
| `bandit`, `pip-audit`, `gitleaks`, `trivy`, Docker-Compose / Remote-Linux-CI | **blockiert (lokal nicht ausführbar)** — `bandit` nicht in lokaler `.venv`, Docker Compose nicht installiert (`test_provisioning_boundary.py`), Scanner/0-Skip-Linux-Gate laufen über GitHub Actions |
| Reale Abfangquoten Gate 2a / 2b mit echten Modellen (`SCRUM-21`, ↔ P5) | **ausstehend (Mock-only)** — CI prüft deterministische Verträge gegen Mock-Modelle (`statistically_sufficient=False` unter 25 Fällen/Kategorie); echte Zielhost-Messungen mit `mistral-small3.2:24b` folgen nach Provisioning |

### 2.0e Validierungslauf auf Branch `schicht-1` — Schicht 1: Paket A/B (Kontextbudget, Handler-Fixes, Presets, `pypdf`-Layout) & Paket C (`research_core`, Cockpit-Integration) (18.12.2026)

- **Branch:** `schicht-1` · **Umgebung:** Windows, `.venv` mit Python `3.12.16`, Mock-Provider, keine echten Modelle.
- **Geänderter Umfang:**
  - *Paket A/B (Commit `b984877`):* Dynamische Kontextbudgetierung in `GatewayAnswerer` / `GatewayGate` gegen `model.context_length` (verhindert HTTP-422-Abbrüche auf 8192-Token-Modellen bei langen Arbeiten), Parameter-Interpolation in Fragetexten (`{stichprobe_absaetze}` etc.), deterministische Absatz-Stichprobe, bereinigte Gate-2a-NLI-Hypothese, Gate-2b-Bereichsgruppierung + Keyword-Ranking, `scope_deviation` und `2.5`-K.o.-Schutz in `standard_rule.py`, Handler- und Zitationsparser-Bugfixes (Ich/Wir-Wortgrenzen, mehrzeilige Zitate, Abkürzungs-Ausnahmeliste, Deckblatt-E-Mail-Zuordnung, Quellenklassifikation, `3.1-E1`-Obergrenze, narrative Zitate, PDF-Zeilenumbruch-Fortsetzungen), 7 neue Handler (38 gesamt: `1.2-K1`, `1.4-E1`, `2.3-E2` sowie `pypdf`-Layout-Handler `4.1-K3`, `4.1-E1`, `4.1-E2`, `4.2-K2`), `4.1-E3`-Sperrvermerk- und `3.3-K1`-Vorprüfung, 5 weitere Preset-/Sub-Checks und additive `pypdf`-Layout-Inspektion (`pypdf-layout.v1`).
  - *Paket C:* Zentrale Phase-2.3-`research_core`-Extraktion (`backend/app/assessments/s1_research_core.py`, 1 begrenzter LLM-Call gegen `model.context_length` + deterministische Python-Offset-Verifikation via `find_quote`, explizite `MODEL_INTERPRETATION`-Provenienz, in `S1Executor` und `S1ResultsResponse` integriert; Mock-Provider liefert leer), Frontend-Cockpit-Integration (`frontend/s1_view.py`, `frontend/assessment_review.py`): zuschaltbare 13-`MENSCH`-Fragen-Checkliste vor Freigabe (`/human-questions`, 0 KI-Inhalt), `supervisor_preset` im Fallstatus und Fallkopf, Post-Release-Tab `Schicht 1 (Katalog)` (Opt-in auf `/s1-results`, vor Freigabe und in `MANUAL_ONLY` gesperrt, ohne Noten/Punkte/Tendenzen), feste API-Fehlercodes `S1_EXECUTOR_DISABLED` (403) und `S1_RESULTS_UNAVAILABLE` (409) in `APIErrorCode` und `DOMAIN_ERROR_MESSAGES`. Die 13 `MENSCH`-Fragen bleiben unverändert menschlich.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| `pytest -p no:cacheprovider --cov --ignore=tests/security/test_provisioning_boundary.py` | **bestanden** — `1807 passed, 8 skipped` (Windows-Skips: Linux-Prozessgruppen/Portbesitz, optionales Node/citeproc), Coverage **86,43 %** |
| `tests/security/test_provisioning_boundary.py` | **blockiert lokal** — fehlendes Docker Compose (`DOCKER_COMPOSE_REQUIRED`, vorbestehend) |
| `ruff check .` / `ruff format --check .` | **bestanden** (`378 files already formatted`) |
| `validate_katalog.py … --nur-intern` | **bestanden** — `OK 23, WARNUNG 2 (S6, S15, vorbestehend), FEHLER 0, INFO 1` |
| `infrastructure/scripts/check_documentation.py` / `privacy_dlp.py` | **bestanden** — `0 problems` / `0 prohibited indexed paths` |

*Nachlauf Restlücken Schicht 1 (19.12.2026, `schicht-1`, nicht committet):* S1 ∥ S2, optionale Schicht-1-Erfassung in der Erstbewertung (`question_answers`, `catalog_criteria`), `human_adjusted_rule` nach Freigabe, Katalogdigest in `versions.catalog`, `S1_SHOW_TENDENCY` (Default aus), `/human-aids`. Vollsuite `pytest -p no:cacheprovider --cov --ignore=tests/security/test_provisioning_boundary.py`: **`1839 passed, 7 skipped, 1 failed`**, Coverage **86,55 %**. Der eine Fehlschlag (`tests/unit/test_hpc_run.py::test_collect_files_respects_gitignore_and_secrets`) ist umgebungsbedingt: `git` fehlt im lokalen `PATH` (`FileNotFoundError`); mit `git` im `PATH` einzeln **bestanden**. Neue Tests: `tests/integration/test_s1_human_inputs.py` (22) und `tests/unit/test_human_aids.py` (8), alle bestanden. `ruff check .` / `ruff format --check .` bestanden (`381 files already formatted`), `validate_katalog.py --nur-intern` (`OK 23, WARNUNG 2, FEHLER 0, INFO 1`), `check_documentation.py` (`18 files, 285 local links, 0 problems`) und `privacy_dlp.py` (`0 prohibited indexed paths`; prüft nur den Git-Index, neue Dateien sind noch nicht indiziert) bestanden. `test_provisioning_boundary.py` nicht ausgeführt (Docker Compose fehlt, vorbestehend). Nur Mock-Provider, keine echten Modelle.

*Nachlauf M0–M5-Abschluss (`W1`–`W15`, Deltas `D11`–`D15` inkl. `Stil`-Relevanz `LOW`, LanguageTool-Kategorien-/Code-Filter in `language_tool.py`, M3-`NOT_VERIFIABLE`-Tabelle & M5-Kalibrierungshinweis):* gezielte S1-, LanguageTool- & Vertrags-Suite **`299 passed`** (`tests/unit/test_s1_*.py`, `test_thesishounds2_contracts.py`, `test_s1_routes.py`, `test_s1_boundary.py`), `validate_katalog.py --nur-intern` (`OK 23, WARNUNG 2, FEHLER 0, 3 Presets, 15 Deltas`), `ruff`, `check_documentation.py` (`18 files, 285 local links, 0 problems`) und `privacy_dlp.py` bestanden.

*Vorherige Läufe desselben Tages:* Commit `b984877` (Paket A/B): `1793 passed, 8 skipped`, Coverage **86,38 %**; Commit `6ba95d9` (Review PR #15 + Gate 2): `1759 passed, 8 skipped`, Coverage **86,5 %**; `test_provisioning_boundary.py` `11 failed, 4 passed` (`DOCKER_COMPOSE_REQUIRED`).

### 2.0f PDF-Import-Folgeänderungen und Prüferfeedback (17.–20.12.2026)

**Prüferfeedback und Katalogentwurf (17.12.2026):** Linux, Python 3.12,
Abhängigkeiten aus `requirements-dev.lock`; ausschließlich synthetische Fixtures und
gemockte Modelle. Gesamtlauf: **1650 bestanden, 0 Fehlschläge, 1 Skip**, **85,94 %**
Coverage. Ruff-Lint/Format bestanden; Dokumentationsprüfung: 111 Dateien, 502 lokale
Links, 0 Probleme. Neue Unit-, Integrations- und Security-Regressionen decken Snapshot-
Einfrieren, Importvorschau, IDs/Mensch-Fragen und die Trennung vom KI-Kontext ab.

**Studiengang-/Jahrgangsvorschlag (17.12.2026):** separater Linux-Lauf, Python 3.12:
**1643 bestanden, 0 Fehlschläge, 1 Skip**, **85,90 %** Coverage; Ruff und
Dokumentationsprüfung bestanden. Synthetische Fälle decken unter anderem fehlende und
widersprüchliche Angaben, Abgabejahr ≠ Jahrgang, Injektionssätze, Auswahlabweichungen
und Hashbindung ab. Keine echten Deckblätter, Browserabnahme oder reale Modellinferenz.

**Kreuzmarkierungen in Katalogtabellen (20.12.2026):** Windows 11, Python 3.12.10:
**1649 bestanden, 10 Skips, 23 Fehlschläge**; dieselben 23 Docker-/Linux-abhängigen
Fehlschläge traten laut dokumentiertem Vergleich auch auf Basis `9d189a4` ohne SCRUM-61
auf. Ruff bestanden; `catalog_import.py` 92,9 % Coverage. Dieser Lauf belegt deshalb
keinen vollständigen grünen Gate-Status.

### 2.1 Vorheriger Validierungslauf — Ground-Truth-Dokumentationskonsolidierung (16.12.2026)

- **Branch / Ausgangspunkt:** `docs/ground-truth-consolidation` abgezweigt von `main` (`0a9a6e2`) · **Umgebung:** Windows, System-Python `3.12.10` (keine `.venv` mit `pytest`/`ruff` in diesem lokalen Checkout vorhanden).
- **Geänderter Umfang:** 119 getrackte Dokumentationsdateien (`111 .md`, `7 .html`, `1` statisches Manifest) über 15 Verzeichnisse inventarisiert; 112 überholte/redundante Dateien entfernt; 12 kanonische Ground-Truth-Dateien flach unter `docs/` (konsolidiertes **Gesamtkonzept v1.3**) erstellt; 7 bestehende Kern-/Config-Dateien aktualisiert; 9 rein dokumentarische Pfadhinweise in 6 Code-/Konfigurationsdateien (`.github/workflows/ci.yml`, `frontend/pages.py`, `infrastructure/scripts/hpc_run.py`, `Makefile`, `.env.example`, `pyproject.toml`) angepasst. **Keine Anwendungs- oder Sicherheitslogik geändert.**

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| `python infrastructure/scripts/check_documentation.py` | **bestanden** — `17 files, 278 local links, 0 problems` (Exit-Code `0`) |
| `python infrastructure/scripts/privacy_dlp.py` | **bestanden** — `0 prohibited indexed paths` (Exit-Code `0`) |
| `python -m compileall -q backend frontend infrastructure tests` | **bestanden** — Exit-Code `0` (Syntax aller Python-Pakete gültig) |
| Offline-HTML- & JS-Prüfung (`docs/gesamtkonzept_workflow.html`) | **bestanden** — `node --check` Exit `0`, 37/37 `NODES` gerendert, 0 externe URLs, strikte Offline-CSP aktiv |
| Manuelle Ruff-Zeilenlängen- & AST-Prüfung (`pages.py`, `hpc_run.py`) | **bestanden** — alle geänderten Zeilen ≤ 100 Zeichen, gültiger Python-3.12-AST |
| `ruff check .` / `ruff format --check .` | **blockiert (lokal nicht ausführbar)** — `.venv` / Modul `ruff` im lokalen Checkout nicht installiert |
| `pytest -p no:cacheprovider --cov` | **blockiert (lokal nicht ausführbar)** — `.venv` / Modul `pytest` im lokalen Checkout nicht installiert (letzter vollständiger Software-Testlauf vom 14.12.2026 siehe 2.1; Code-Logik unverändert, vollständiger CI-Lauf über PR/GitHub Actions erforderlich) |

### 2.2 Letzter vollständig gemessener Software-Lauf vor Ground-Truth-Konsolidierung — Frontendüberarbeitung & lokaler Startbefehl (14.12.2026)

- **Ausgangscommit:** `a4d55e1` (Arbeitskopie geändert) · **Umgebung:** Windows, Python `3.12.6`, Git im Prozess-`PATH`, erforderlicher Zugriff auf OS-Temp-Verzeichnis.
- **Geänderter Umfang:** Seitenköpfe, Fortschrittsleiste und nächster Schritt in der Fallansicht, Dokument neben Erstbewertung, Pflichtangabenprüfung vor Freigabe, JSON-Sicherung des Sitzungsentwurfs, Registerkarten nach Freigabe, Entscheidungsübersicht, Befundauswahl je gewähltem Kriterium, HTML-Druckansicht des Entwurfs, Dokumentsuche über alle Seiten sowie [`infrastructure/scripts/run_dev.py`](../infrastructure/scripts/run_dev.py). Backend, Freigabegates, Importregeln und Response-Modelle blieben unverändert. Eine Import-Erweiterung um teilweise gültige Formularwerte wurde bewusst verworfen (bestehender Vertrag sieht für ungültige Zeilen keine Widgetwerte vor).
- **Neue Tests:** `test_frontend_rework.py`, `tests/unit/test_frontend_viewmodels.py`, `tests/unit/test_run_dev.py`. Geänderte Testerwartungen: Dashboard-Überschrift „Dashboard“ statt „ThesisHounds“ (Testbetrieb weiterhin geprüft), Suchfeld „Im Dokument suchen“, Diskussionstest über Feld-Beschriftung statt Index.

| Prüfung | Tatsächliches Ergebnis |
|---|---|
| Frontendbezogene Tests vor der Änderung (Baseline) | **141 bestanden** |
| `ruff check .` / `ruff format --check .` | **bestanden** (443 Dateien bereits formatiert) |
| Bandit (`frontend/` und `run_dev.py`, Schwere ≥ MEDIUM, Konfidenz ≥ MEDIUM) | **0 Befunde** |
| Vollständiges `pytest --cov` (mit Git im Prozess-`PATH`) | **1.551 bestanden, 0 Fehlschläge, 7 bestehende Linux-Skips**, **85,58 %** kombinierte Line+Branch-Coverage (Grenze 80 % unverändert); Rohreport `reports/result-frontend-rework.xml` |
| Erster Gesamtlauf ohne Git im `PATH` | 1.550 bestanden, 1 fehlgeschlagen (`test_hpc_run.py::test_collect_files_respects_gitignore_and_secrets` ruft `git init` auf); einzeln mit Git im `PATH` bestanden |
| `check_documentation.py` (mit Git im Prozess-`PATH`) | **109 Dateien, 467 lokale Links geprüft, 0 Probleme** |
| Realer Starttest `infrastructure/scripts/run_dev.py` | Backend `/health` und Streamlit `/_stcore/health` erreichbar; nach Stopp keine Listener auf Ports `8000`/`8501` |

### 2.3 Vorhergehende gemessene Läufe (13.–14.12.2026 — Historie)

| Datum & Umfang | Basiscommit / Umgebung | Test- & Coverage-Ergebnis | Weitere ausgeführte Prüfungen & Rohartefakte |
|---|---|---|---|
| **14.12.2026** — CI-Regression: Planungsabschluss (`PLANNING_INCOMPLETE` / `MODEL_CONTEXT_LIMIT` / `NOT_EXECUTED_NO_CONTEXT`, 0 Modellaufrufe bei zu kleinem Modellfenster; korrigierte Test-Assertions) | Gemeldeter CI-Commit `d4ee04186e122a704599c8f744235f79e9ca87e5` (identisch mit lokalem Commit `4092d7f33dea430c4b913e313d4cbef855cd3d17`, `git diff` leer); Windows, Python `3.12.6`, OS-Tempzugriff | Gezielt **36 bestanden** (`reports/junit-planning-regression.xml`, vorher 1 fehlgeschlagen). Voll-`pytest`: **1.532 bestanden, 0 Fehler/Fehlschläge, 7 bestehende Linux-Skips**, **85,50 %** Coverage (Integration: **233 bestanden, 6 Linux-Skips**, gesamt 239). | Ruff Lint/Format PASS (438 Dateien); `check_documentation.py` 109 Dateien / 467 Links / 0 Probleme; JUnit-Gateprüfung auf Windows-Report erwarteter **Exit 1** wegen 7 Linux-Skips (6 Prozessgruppen/Skripte, 1 Portbesitz; keine Ausnahme). Rohreport: `reports/result-planning-status.xml`. |
| **14.12.2026** — Ablauf, Frontend & CI (kompakte JSON-Prompts in `AISecondReviewer._observe` erhalten 157 Kontextbytes, 7.349 + 768 ≤ 8.192 Token; `lab.py`-Imports; tatsächliche Spezialistenausführung; typisierte Arbeitsliste; `tests/fixtures/assessments.py`) | Arbeitskopie `MODIFIED` + isolierte Archivkopie CI-Mergestand `0a0cd620ac4e66b8d078b678f1d4f40976117606` (CI-Run `49043435526` / Job `151048235303`); Windows, Python `3.12.6`, Ruff `0.17.6` | Voll-`pytest`: **1.358 bestanden, 0 Fehler/Fehlschläge/Skips**, **87,58 %** Coverage (`reports/result-review-flow.xml`, `MODIFIED`; Zwischenstand nach Promptfix: 1.351). Isolierter CI-Mergestand: `test_semantic_planning.py` 3 failed/17 passed → **20 passed**; volle Unit-Suite **794 bestanden, 1 Linux-Skip**. | Ruff check & format PASS (384 Dateien); `lab --help` PASS; `compileall` PASS; Bandit (≥ MEDIUM/MEDIUM) **0 Befunde** (nach OS-Tempzugriff wegen Stevedore-Cache); synthetischer Quellen-/Formalienbenchmark **6 Quellen- + 4 Formalienfälle bestanden, 0 externe Anfragen**; 39 geänderte Markdown-Links geprüft (0 fehlende Ziele). |
| **13.12.2026** — Evidenzfundament 2.0 & ADR-012-Dependency-Bereinigung (Entfernung von LangGraph + `orjson 3.13.0` mit 4 unbehobenen Advisories `PYSEC-2026-4403..4406`, LangSmith/SDK) | Basiscommit `bfa9505c9e4024e336db65117742a72cf3a0bc9c` (`feature/bewertungs-framework`); Baseline **1.297 bestanden**; Windows, Python `3.12.6`, OS-Tempzugriff | Voll-`pytest`: **1.351 bestanden, 0 Fehler/Fehlschläge/Skips**, **87,53 %** kombinierte Coverage (Grenze 80 %). | Ruff/Format/`compileall` PASS; Bandit **0 Befunde**; **striktes `pip-audit`** über alle 4 Hash-Locks **0 bekannte Schwachstellen**; Git-Index-DLP 0 verbotene Pfade; **`validate_docker.py` alle 9 Varianten bestanden** (statisch ohne Daemon); synthetischer Benchmark **6 Quellen- + 4 Formalienfälle bestanden, 0 externe Anfragen**; SQLite-Migrations-/Rollback-/FK-/Lease-/Ledger-Tests bestanden; Offline-HTML/JS- & DOM-Testdouble-Checks bestanden (6 Ansichten, Drilldown, Filter, Technikdetails, Pfeiltasten, Präsentation, 0 externe Ressourcen). Rohartefakte (Git-ignoriert): `reports/{baseline-2.0.xml, result-2.0.xml, coverage-2.0.xml, bandit-2.0.json, audit-2.0.json, docker-static-2.0.log, academic-benchmark-2.0.json, doc-links-2.0.json, changes-2.0.json}`. |

*Hinweis zu weiteren historischen Referenzpunkten (keine aktuellen Messungen):*
- **13.12.2026 (Doku-Bereinigung):** 58 überholte Zwischenberichte entfernt, kein Anwendungscode geändert; die 1.351 Tests wurden dafür nicht erneut beansprucht ([`CHANGELOG.md`](../CHANGELOG.md)).
- **10.12.2026 (Brainstorming-Abgleich, erster Integrationsstand):** 1.462 bestanden, 0 fehlgeschlagen, 7 Linux-Skips, 85,26 % Coverage (überholt durch 13./14.12.2026).
- **28.11.2026 / 26.11.2026 (CI-Coverage-Ratchet):** 940 Tests / 87,05 % (28.11.) bzw. Ausgangsmessung 85,1 % (26.11.; Zielwert 70 % überschritten → `fail_under = 80` in [`pyproject.toml`](../pyproject.toml)).

### 2.4 Reproduzierbare Hauptbefehle

Unter Windows PowerShell (unter Linux `.venv/bin/python`; Git im `PATH` für DLP/Doku/HPC-Tests, Docker-CLI für Compose-Check, schreibbares OS-Tempverzeichnis außerhalb des Repos):

```powershell
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider --cov --cov-report=term:skip-covered --junitxml=reports/result.xml
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m compileall -q backend frontend infrastructure tests
.\.venv\Scripts\python.exe infrastructure/scripts/check_documentation.py
.\.venv\Scripts\python.exe -m bandit -c pyproject.toml -r backend/app frontend infrastructure/scripts infrastructure/security/scripts --severity-level medium --confidence-level medium
.\.venv\Scripts\python.exe -m pip_audit --strict --disable-pip --require-hashes --progress-spinner off -r backend/requirements.lock -r frontend/requirements.lock -r requirements-dev.lock -r requirements-security.lock
.\.venv\Scripts\python.exe infrastructure/scripts/validate_docker.py
$env:PYTHONPATH = "backend"; .\.venv\Scripts\python.exe -m app.evaluation.academic_benchmark
```

### 2.5 Blockierte und nicht verifizierte Gates

Die folgenden Prüfungen sind durch die oben dokumentierten Läufe **ausdrücklich NICHT abgedeckt oder aktuell blockiert**:

1. **Remote GitHub Actions Linux-Gate (`thesishounds-ci-gate`) & Branch-Protection-Ruleset:** Lokale Windows-Läufe überspringen 7 Linux-spezifische Tests (Prozessgruppen/Skripte/Portbesitz); das unveränderte JUnit-Gate weist Skips ab. Ein grünes Remote-Linux-Gate sowie die tatsächliche Aktivierung von `main-protection` auf GitHub sind lokal nicht nachgewiesen.
2. **Docker-Image-Build, Trivy-Scan, Runtime-Smoke & Gitleaks lokal:** Trivy ist kein Ziel von `run_ci.py`, Gitleaks läuft lokal nur bei vorhandenem Binary, und Docker-Daemon-Build/Container-Smoke (inkl. `network_acceptance.py`) waren bei fehlender Docker-Daemon-Pipe nicht neu abnehmbar.
3. **Reale lokale LLM-Inferenz & Zielhost-/GPU-Abnahme:** Echte Ollama-, vLLM- oder Magnitude-Modellgewichte, VRAM-/RAM-Auslastung, Durchsatz, Cache-/Speicherremanenz, parallele Last (`SCRUM-21`) und produktive Netzisolation wurden nicht auf Zielhardware gemessen.
4. **Visuelle Browser-, Tastatur- und Barrierefreiheitsabnahme:** Streamlit-AppTests ersetzen keine echte Browserprüfung; in den lokalen Prüfläufen war kein funktionsfähiger Browser-Host verfügbar (`os error 2` / abgelaufene Sitzung).
5. **Wissenschaftliche Experten-Evaluation:** Unabhängige deutschsprachige Referenzgutachten, Inter-Rater-Reliabilität, Komplementaritäts-, Bias- und Zeitersparnisstudien stehen aus ([Evaluation & Forschung](evaluation_und_forschung.md)).
6. **Hochschul-, Datenschutz- und IT-Produktionsabnahme:** SSO/Identitätsmanagement, verschlüsselte Gesamtfall-Persistenz, Aufbewahrungs-/Löschfristen, DSFA/KI-Rechtseinordnung und Unternehmensfreigaben sind sämtlich offen ([Entscheidungen & Offene Fragen](entscheidungen_und_offene_fragen.md)).

---

## 3. Anforderungs- und Mindesttest-Traceability

### 3.1 ThesisHounds-2.0-Anforderungen (1–23) mit Zielbild-Zuordnung

Statuscodes: **`I`** = Softwarevertrag implementiert · **`P`** = teilweise implementiert · **`F`** = fachliche/organisatorische Freigabe offen · **`O`** = optional.
Symbole ohne Paketpräfix liegen unter `backend/app/assessments/`. Keine Zeile behauptet Stakeholder-Freigabe oder wissenschaftliche Validität.

| # | Anforderung | Tatsächliche Implementierung / Wiederverwendung (IST) | Status & verbleibende Lücke | Testnachweis | Zielkomponente Gesamtkonzept v1.3 (SOLL) |
|---:|---|---|---|---|---|
| **1** | Evidence Graph | `evidence_graph.py:build_graph/enrich_graph` | **I** Textgraph; **P** semantische/Layout-Vollständigkeit | `test_thesishounds2_contracts.py` | Phase 2.4 `Shared Evidence Model` |
| **2** | Gemeinsame Evidenz | Bestehende Extraktion + `LocalContextIndex`; Graph an unabhängigen Reviewer übergeben | **I** gemeinsame Version & Claim-Wiederverwendung (keine doppelte Modellextraktion) | Contracts, Scientific-Workflow | Phase 2 (`prep_model` → S1 ‖ S2) |
| **3** | Finding-Vertrag | `contracts.py:UnifiedFinding` (`v1`/`v2`), `FindingState`, `finding_interfaces.py` (S3/S5) | **I**; Legacy-Rohbefunde & `v1` bleiben kompatibel erhalten | Contracts, P4-Contracts, Workflow | `Unified Finding Contract v2` (Gates 1–3) |
| **4** | Orchestrator | Bestehender Reviewer/Planner/`ExecutionEngine`; `evidence_store.py`-Jobs | **P** Root-Integration & Library-Leases/DAG; vollständige Fall-Recovery offen | Store `ORCH-03`/`04` | Pure-Python-Steuerung in `AssessmentWorkflow` (ADR 012) |
| **5** | DHBW-Framework | Original-YAML + `catalog.py:ScientificCatalog` | **I** 4/18/126-Identität & Disposition; **F** offizieller Executor & Schwellen | `CAT-01` | Schicht 1 (`s1_catalog` + `s1_rule_engine`) |
| **6** | 7 Antwortzustände | `contracts.py:Answer/QuestionResult`, konservative Legacy-Abbildung | **I** Vertrag; keine stille alte Ja/Nein-Aggregation | `CAT-02`, `DATA-01` | Verfeinerung Schicht 1 (`s1_ki`, `nicht_prüfbar ≠ nein`) |
| **7** | 3 Dimensionen | `QuestionResult.dimension`, Methodik-Check-Dimensionen | **I** Metadaten & Validierung; **F** Regeln je Prüffrage | Contract-Tests | Schicht 1 (`Existenz · Qualität · Konsistenz`) |
| **8** | Methodenframework | `methods.py`, `config/method_profiles/` | **I** 18 `DRAFT`-Profile (S4 `GET /methods`) & Aktivierungsgate; **F** normative Nutzung | `ORCH-01`/`02` | Spur 2 `Repo-Methodik-Planner` (SOLL: 13 Profile + Advocatus-Diaboli) |
| **9** | Vier Spuren | `agents/s2/` (4 Spuren / 9 Agenten, `runner.py`) + bestehende Konsistenz-, Zitations- & Zahlenprüfung | **I** Agenten, Trichter- & Ledger-Anbindung (automatisch); **P** Expertenvalidierung fehlt | Scientific-Reasoning-/-Evidence-Tests | Schicht 2 (4 Spuren / 9 Agenten) |
| **10** | Research Alignment | Bestehende Beziehungs-/Claim-Prüfungen, gemeinsamer Graph | **P** Kandidaten, kein fachlicher Wahrheitsbeweis | Scientific-Reasoning-Tests | Spur 1 (`Roter Faden` + `Claim-Tracing` + `research_core`) |
| **11** | Reproduzierbarkeit | Bestehender methodengebundener Bericht, Entwurfsprofile | **P** dokumentierte Prüffragen, keine Code-Ausführung | Reviewer-Intelligence-Tests | Spur 2 (`Methoden-Advocatus-Diaboli` & Methodenchecks) |
| **12** | Citation Integrity | Offline-Zitationsprüfungen; `knowledge/reference_library.py` | **P** Originalpassagen-Vertrag; **F** lizenzierte Originale/semantische Prüfung | Reference- & Offline-Source-Tests | Spur 4 Literatur (Offline-Kern; Volltext-CI bewusst Out-of-Scope) |
| **13** | Beitrag (Contribution) | Claim-Typen/-Prompts & Beitragsfragen | **P** begrenzte Interpretation, kein globaler Neuheitsanspruch | Scientific-Reasoning-Tests | Spur 1 (`Claim-Tracing`: Claim-Typ `Beitrag` & `Sachliche Analyse`) |
| **14** | Validität | Methodische Bedenken & Entwurfs-Methodenchecks | **P** Prüffragen; **F** fachliche Anwendbarkeit | Methods-/Scientific-Tests | Spur 2 (`Repo-Methodik-Planner` + `Advocatus-Diaboli`) |
| **15** | Cross-Finding | `verification.py` (exakte Dubletten) + `gate3.py` (S1/S2-Deduplizierung, Widerspruchsmarkierung ohne Überschreiben, CT-03 `2.3-K1/K4/E3`, Block-Karten 1–4) | **I** deterministische S1/S2-Synthese; **P** reale Modellvalidierung & P3/P5-End-to-End-Integration | `VER-02`/`03`, `test_p4_gate3_and_colloquium.py` | Gate 3 (`Synthese-Gate` Cross-Finding inkl. CT-03) |
| **16** | Verifikationsstufen (V1–V5) & 3 Gates | `verification.py:scientific_review` (V1–V5) + `gate1.py` / `gate2.py` / `gate3.py` / `quality_funnel.py` (3-Gate-Trichter, `schicht-1`-Adapter, Kolloquium, optionales Panel AUS) + `prose_drafter.py` (Post-Ledger) | **I** 3-Gate-Verträge & Mock-Trichter; **O** Panel (AUS) & lokales NLI (`NOT_RUN_UNAPPROVED`); **F** reale `SCRUM-21`-Abfangquoten & Stilfreigabe | `VER-01`–`VER-05`, `test_p4_*.py` (32 Tests) | 3 Gates (V1→Gate 1, V2/V3→Gate 2a/2b, V4/V5→Gate 3) + Post-Ledger-Texter |
| **17** | Referenzbibliothek | `knowledge/reference_library.py`, bestehende Quellen-/Freigabetypen | **I** lokale Rechte-/Freigabehülle; **F** kuratierter Korpus | References `SEC-06` | Bewusst minimal (keine volle Reference Library in v1.3) |
| **18** | Cockpit | Explorer/PDF, wissenschaftliches Panel, opt-in Delta, 14.12-Rework | **I** Text/Gegenbeleg/Coverage; **P** synchronisierte PDF-Boxen/Barrierefreiheit | Workflow- & Frontend-Tests | Phase 6a `Gutachter-Cockpit` (Evidenz vor Tendenz) |
| **19** | Human Ledger | Bestehender Ledger/Revisionen, Live-Validierung & SQL-Spiegel | **I** flüchtige Versionierung/Historie; **F** archivfähige Identität/Speicherung | `UI-02`/`03`, Store-Tests | Phase 6b `Human Decision Ledger` (`cp_ledger`) |
| **20** | Evaluation | Bestehendes A–E-Lab/Metriken, Datensatz-Governance & Graphprojektion | **I** technischer Runner; **F** reale Referenzen, Studien, Akzeptanzschwellen | `EVAL-01`/`02`, Advanced Evaluation | Einzige Evaluation Engine (keine 2. Engine) |
| **21** | Sicherheit | Bestehendes ACL/Embargo/IFC + wissenschaftliche Integritätsgrenze | **I** synthetische Software; **F** produktive Identität/Verschlüsselung/Host | Vollständige Security-Suite | Phase 2.2 Schutzschicht (G10) + Phase 5 Embargo-Tor (G11) |
| **22** | Ressourcen & Neustart | Aufruf-/Token-/Zeit-/Semaphor-Kontrollen; Job-Lease-Bibliothek | **P** begrenzter Library-Retry; vollständige Live-Fall-Recovery blockiert | Execution-/Gateway-/Store-Tests | Flüchtige Fallbindung & Budget-/Timeout-Schutz |
| **23** | Tests | pytest Unit/Integration/Security/AppTest/Mock-HTTP-E2E + 2.0-Suite | **I** automatisierte Regressionen; Docker/GPU/Realhost separat | Abschnitt 2 oben | CI-Qualitätsgate `thesishounds-ci-gate` |
| **ADR 012** | Dependency-Grenze | `core/orchestrator.py` feste 7-Stufen-Python-Sequenz ohne LangGraph/`orjson` | **I** sauberer Abhängigkeitsbaum nach Audit (`PYSEC-2026-4403..4406`) | `test_json_dependency_boundary.py`, `pip-audit` | Technische Verbindlichkeit über v1.3-LangGraph-Notiz hinaus |

### 3.2 Mindest-Verifikationsmatrix (`SEC-01` bis `EVAL-02` — alle 28 IDs)

Testpfade liegen unter `tests/unit/`, `tests/integration/` und `tests/security/`; 2.0-Module tragen das Präfix `test_thesishounds2_*`. Eine abgedeckte Matrix-ID beschreibt Software-Testumfang, keinen Ersatz für OS-/Netz-, Fach- oder Hochschulabnahme.

| ID | Ausführbare Abdeckung & dokumentierte Grenze |
|---|---|
| **SEC-01** | `test_human_first_policy.py:test_complete_embargo_route_sweep` + Test der wissenschaftlichen Embargogrenze (`released()`). |
| **SEC-02** | Store-Cross-Case-/FK- und wissenschaftliche ACL-Tests sowie bestehende Evidence-Explorer-Isolation. |
| **SEC-03** | Ungültige/mutierte Human-First-Snapshots sowie neue Mutations-Ablehnungstests für Wissenschaftsprojektion und SQL-Ledger. |
| **SEC-04** | Parallele Freigabe- und Revisionstests + atomare Store-Claim-/Ledger-Tests; Multi-Worker-Fall-Recovery nicht unterstützt. |
| **SEC-05** | Bestehende Injection-Kontrollen, PDF-Preflight und Security-Workflow-Tests; `test_prompt_injection_suite.py` (`system`-Rolle nur Konstanten, Transport-/Output-Firewall, Cross-Agent, HPC-argv) und `test_frontend_render_sinks.py` (kein Modelltext in Markdown-Senken, §2.0h/§2.0i); OpenAPI-Embargo-Sweep (§2.0i); vollständige visuelle/OCR-Hostabnahme, Browser-CSP-Mitschnitt offen. |
| **SEC-06** | Ablehnung nicht freigegebener lokaler Referenzen + bestehende Egress- und Academic-Privacy-Tests. |
| **SEC-07** | `MANUAL_ONLY`-End-to-End mit 0 Graph-/Job-/Modellaufrufen und bestehender Finalisierungssweep. |
| **SEC-08** | Neustart weist alte Fall-ID ab; Dateijob-Recovery separat getestet, vollständige Fall-Recovery nicht geliefert. |
| **DATA-01** | Additiver Migrationstest (Erhalt alter Tabellen & Rollback bei Fehler) + konservative Legacy-Antwortabbildung; Live-Store bleibt flüchtig. |
| **DATA-02** | Graph-Anker-, Versions- und Referenzvalidierung; ungültiges Zitat bleibt reiner Audit-Hinweis. |
| **DATA-03** | Unvollständige Extraktion liefert `NOT_VERIFIABLE` + bestehende Komplexe-Objekte-Tests. |
| **DATA-04** | Graph-Dokumentversionskonflikt und Ablehnung geänderter Snapshots; neue Revision erzeugt neuen Fall statt stiller Job-Mutation. |
| **CAT-01** | `PA1`/`PA2`/`BA` 4/18/126-Identitätstests und Prüfung aller 13 `HUMAN_REQUIRED`-Fragen. |
| **CAT-02** | Parametrisierte 7-Zustands-Vertragstests für Evidenz-, Abwesenheits- und `NOT_APPLICABLE`-Regeln. |
| **ORCH-01** | `DRAFT`-Profil- und Mention-vs.-Applied-Tests sowie bestehende semantische Planungstests. |
| **ORCH-02** | Synthetischer Freigabe-Test für ML-/Interview-Deduplizierung gemeinsamer Checks; ausgelieferte Profile bleiben `DRAFT`. |
| **ORCH-03** | Zwei-Verbindungen-Test für atomares Claiming, Lease-Ablauf, veralteten Worker und idempotenten Abschluss. |
| **ORCH-04** | Begrenzte Retries, Deadlines, Abhängigkeitsfehler und `PARTIAL`-Abdeckung; Live-Teilfreigabe bleibt deaktiviert. |
| **VER-01** | Exaktes Zitat beweist keine verifizierte Interpretation + bestehende adversariale Dissens-Tests. |
| **VER-02** | Gegenbelege bleiben bei angefochtenen Befunden (`CHALLENGED`) und Konflikten vollständig erhalten. |
| **VER-03** | Exakte Dublettengruppen bewahren alle Herkunftsmodule (Provenienz). |
| **VER-04** | Ausgabe mit geringer Sicherheit wird als `OPEN_QUESTION` geführt, nie als bewiesener Tatsachenfehler. |
| **VER-05** | Extraktive Synthese referenziert ausschließlich bestehende Befunde aus verifizierten Stufen. |
| **UI-01** | Geschützte wissenschaftliche Projektion erscheint vor opt-in Delta-Vergleich (Checkbox standardmäßig `False`); keine Vorauswahl für KI-Übernahme. |
| **UI-02** | Konkurrierende Revisionstests in UI/API (`expected_revision`, HTTP 409) + SQL-Hash-/Revisionstest. |
| **UI-03** | `MANUAL_ONLY`-End-to-End sowie bestehende deterministische Entwurfs- und Finalisierungstests. |
| **EVAL-01** | Synthetische akademische/adversariale Minimalfixtures und exakte Matching-Benchmarks; kein Realmodell-Genauigkeitsanspruch. |
| **EVAL-02** | Ablehnung von Tuning auf eingefrorenen Testsplits, Split-Leakage, Label-Mutation und manifestgebundene Lab-Prüfungen. |

### 3.3 Verdichteter Abgleich Professoren-Brainstorming (62 IDs: K / L / F / P / E / W)

Primärquelle: lokal geprüfte `ThesisHounds_Brainstorming.docx` (SHA-256 `50c706e70e1991008d9497ec9946c24b9b6520550c7165f20bd96349ef07adca`, 6 Kapitel + Workflow-Diagramm S. 9; nicht im Repository). Sämtliche Inhalte sind Diskussionsvorschläge (`P`), getrennt von ausdrücklichen Arbeitsaufträgen (`U`), wissenschaftlichen Empfehlungen (`W`), Architekturentscheidungen (`A`) und noch freizugebenden offiziellen Quellen (`O`).

| Endstatus (Stand Abgleich 10.12.2026) | Anzahl | Abgedeckte IDs (gesamt 62) | Tatsächlicher Nachweis & verbleibende Grenze |
|---|---:|---|---|
| **`IMPLEMENTED_AND_TESTED`** *(Softwarevertrag)* | **12** | `K07`, `K09`, `K10`, `P-D`, `P-E`, `E08`, `E10`, `W01`, `W02`, `W04`, `W06`, `W07` | Human-First-Embargo, unveränderliche Snapshots, Befundentscheidungen, deterministischer Entwurf, Untrusted-Input-/IFC-Isolation und Finalisierung im Softwarevertrag getestet; keine produktive Identitäts-/Archivabnahme. |
| **`MOCK_ONLY`** | **4** | `K04`, `L02`, `L05`, `W03` | Pflichtcoverage, Rollen, Gegenprüfung und unabhängige KI über kontrollierte Mocks geprüft; reale Modellgüte offen. |
| **`PARTIALLY_IMPLEMENTED`** | **36** | `K01`, `K03`, `K05`, `K08`, `L01`, `L03`, `L04`, `L06`, `L08`, `L10`–`L14`, `F01`–`F03`, `F05`, `F07`, `F08`, `F10`, `P-A`–`P-C`, `E01`–`E07`, `E09`, `E11`–`E13`, `W05` | Technische Bausteine und gezielte Regressionen vorhanden; offizielle Katalog-/Fachfreigaben, echte Inferenz, Expertenreferenzen oder Kandidaten-Abnahmen offen. Methoden aus RubiSCoT/AutoRubric/ReviewGrounder wurden **ohne Fremdpaket-Installation** adaptiert. |
| **`IMPLEMENTED_NOT_VERIFIED`** *(Analyse/Doku)* | **6** | `K02`, `K06`, `L07`, `L09`, `F11`, `W08` | Originalquellen- und Framework-Entscheidungsanalyse dokumentiert ([Evaluation & Forschung](evaluation_und_forschung.md)); keine eigene empirische Replikation. |
| **`BLOCKED_BY_EXTERNAL_REQUIREMENTS`** | **3** | `K11`, `F04`, `F06` | `K11`: Prüfungsrecht/Datenschutz/Sperrvermerk/Hostfreigabe; `F04`: ReviewBench-Lizenz & deutsche Referenzen; `F06`: OpenReviewer-Lizenz, gepinnte Gewichte, Hardware & Deutschbenchmark. |
| **`NOT_APPLICABLE`** | **1** | `F09` | Externer Claude-Skill „Thesis Review“ bewusst verworfen und nicht installiert (Datenschutz-/Lizenzgründe). |

**Wesentliche aus diesem Abgleich umgesetzte Softwareverträge (seit 10.12.2026 im Code):**

- `backend/app/assessments/rubric_understanding.py` + `api/assessments.py`: Arbeitsunabhängige Kriterieninterpretation, berechtigungsgebundene Fachfreigabe (`approve_rubric`; Demo-Identität erhält HTTP 403), persistente versionierte `PUBLIC`-Kontexte mit Hash-/Katalog-/Studiengang-/Jahrgangsbindung; `APPROVED`-Katalog ohne freigegebenen Fachkontext gesperrt (`K08`, `L04`, `L06`, `P-A`, `W01`).
- `backend/app/assessments/ai_review.py` (Prompt `v4`), `assessment_workflow.py`, `integrity.py`, `provenance.py`: Bindet freigegebenen Kontext je Kriterium in den Beobachtungspfad und friert ihn in Integritätsprüfung und Provenienz ein (`P-B`).
- `backend/app/assessments/scientific_consistency.py`, `schemas.py`, `document_intelligence.py`: Explizite `Problemstellung` und `Durchführung` mit Originalspannen (`L03`, `L12`, `L13`, `P-C`).
- `backend/app/evaluation/academic_calibration.py`, `lab.py`, `metrics.py`: Freigegebene qualitative Anker mit Beispiel-/Quellhashes, eingefrorene disjunkte Splits, getrennte Methodikbedingungen (ohne Umdeutung von A–E), Mehrfach-Adjudikation, nominales/gewichtetes Kappa, nominales Krippendorff-Alpha, begrenzte Bootstrap-Konfidenzintervalle und getrennte Komplementaritätslabels (`K01`, `K03`, `L08`, `L10`, `F10`, `E02`–`E05`, `E12`). Getestet in `test_rubric_understanding.py`, `test_academic_calibration.py` und `test_academic_context.py`.
- *Hinweis auf fehlende historische Ausgangsartefakte:* Die ursprüngliche Projekt-PowerPoint und fünf Audittexte vom 27.11.2026 lagen im Repository nicht vor; ältere `OFF-`/`G-`-Zuordnungen gelten nicht als verifizierte Originalanforderungen.
