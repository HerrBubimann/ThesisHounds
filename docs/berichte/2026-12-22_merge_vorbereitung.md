> **Zweck:** Diff seit `ffd5c12` nach Freigabebedarf zerlegen, trennbare Pakete messen, Entscheidungen vorlegen
> **Status:** `OFFEN` (freigegeben war nur die Korrektur des Löschfehlers)

# Merge-Vorbereitung: Zerlegung, Pakete und Entscheidungen

Nicht normativ. Stand 22.12.2026, Basis `ffd5c12` plus Arbeitsbaum, nichts committet. Alle Messungen mit synthetischen Texten und Modellattrappen unter Windows.

**Klassen:** A Security-Härtung · B Bugfix · C Bewertungslogik · D Betrieb · E Laufzeit und Modellbudget · F nur Test · G nur Doku · H neue notwendige Datei · I gemischt.
**Freigabe:** F fachlich · B Betreiber · S Security-Review · – keine.
**Paket:** 1 Security und Bugfix · 2 Bewertung und Budget. Beide enthalten die zugehörige Doku.

## 1. Zerlegung

### 1.1 Gemischte Dateien, nach Bereich

| Datei · Bereich | Änderung | Klasse | Freigabe | Hängt ab von | Paket | Test | Risiko beim Herauslösen |
|---|---|---|---|---|---|---|---|
| `gate2.py` · `scan_fields`, `injection_scan` | Herkunft gescannter Modelltexte | A | S | `injection_detection.py` | 1 | `test_p4_gate2` | gering |
| `gate2.py` · `_s2_change`, `s2_reviews` | Original und Prüfspur je Befund | A | S | `S2GateChange` | 1 | `test_s2_gate_trail_…` | gering |
| `gate2.py` · `_excerpt_cost`, `_free_excerpt_bytes`, `skeleton_2b` | 2b bricht bei langen Arbeiten nicht mehr mit 422 ab | **B mit Bewertungswirkung** (1.3) | Kenntnis F | – | 1 | `test_gate2b_window` | gering |
| `gate2.py` · Begründungstexte, `stage` in `_mark_unavailable` | genauere Benennung | B | – | – | 1 | `test_p4_gate2` | gering |
| `gate2.py` · `review_order`, `_RELEVANCE_ORDER`, Rücksortierung | Prüfung nach Wichtigkeit | **C4a** | F | – | 2 | zwei in `test_s2_importance` | gering |
| `gate2.py` · `_is_legacy`, `LEGACY_COUNTER_REVIEW`, `PRIOR_COUNTER_REVIEW` | alte Ablehnung gilt endgültig | **C4b** | F | – | 2 | `test_refusal_by_the_old_…` | gering |
| `gate2.py` · `max_seconds`, `deadline` | Zeitgrenze | **C5** | F, B | Aufrufer | 2 | `test_time_limit_…` | gering |
| `quality_funnel.py` · `_fit`, Zitat- und Fundstellengrenzen | lange Texte verwerfen Schicht 1 nicht mehr (`DOC-R20`) | **B mit Bewertungswirkung** (1.3) | Kenntnis F | `MAX_*` | 1 | `test_p4_s1_shared_filter` | gering |
| `quality_funnel.py` · `suggest_profile_criterion` | deklarierte Zuordnung zuerst | **C6** | F | Profile | 2 | drei Tests | gering |
| `quality_funnel.py` · `gate2_max_seconds` | Durchreichen | **C5** | F, B | `gate2.py` | 2 | wie C5 | gering |
| `finding_interfaces.py` · `MAX_*`, `absence_reason` | Feldgrenzen | B | – | – | 1 | `test_p4_s1_shared_filter` | gering |
| `finding_interfaces.py` · `S2GateChange`, `s2_gate_changes` | Prüfspur | A | S | – | 1 | `test_gate_trail_ui` | gering |
| `finding_interfaces.py` · `centrality` | Lage im Argument | **C1** | F | v3 | 2 | v3-Tests | gering |
| `finding_interfaces.py` · Felder von `ClaimTracingEntry`, zwei Statusgründe | Runden, Fundorte, Stabilität | **C2, C3, C7** | F | `argumentation.py` | 2 | `test_s2_depth` | mittel, nur mit C7 |
| `assessment_workflow.py` · Ledger vor Zustand, `validate_binding(store)`, `AI_RELEASE` | kein wirksamer Zustand ohne Nachweis | A | S | `integrity.py`, `evidence_store.py` | 1 | `test_ledger_evidence` | gering |
| `assessment_workflow.py` · Text des Sicherheitsmodells gesperrt | Embargo vor Freigabe | A | S | – | 1 | `test_security_review` | gering |
| `assessment_workflow.py` · `status`, `unverified_status` | beschädigter Fall sperrt die Liste nicht | B | – | `api/assessments.py` | 1 | `test_ledger_evidence` | gering |
| `assessment_workflow.py` · `gate_changes`, `gate1_rejections` | Prüfspur ausliefern | A | S | `S2GateChange` | 1 | `test_s2_workflow` | gering |
| `assessment_workflow.py` · `cleanup` | **neu:** Fehler je Fall isoliert | B | freigegeben | `runtime.py` | 1 | `test_retention_isolation` | gering |
| `assessment_workflow.py` · `started`, `gate2_max_seconds`, `layer_timeout_seconds` | Zeitanteile 95 % und 70 % | **C5** | F, B | Gate 2, Runner | 2 | nur Gate 2 getestet | gering |
| `assessment_workflow.py` · `stability_runs` | Anzahl der Urteile | **C3** | F, B | Konfiguration | 2 | vier Tests | gering |
| `runner.py` · `BibliographySpan` | Literaturblöcke sichtbar | A | S | – | 1 | `test_bibliography_classification_…` | gering |
| `runner.py` · `layer_end`, `ctx.deadline` | Zeitgrenze Schicht 2 | **C5, C7** | F, B | `common.py` | 2 | `test_reading_stops_…` | mittel, nur mit C7 |
| `frontend/assessment_review.py` · Prüfspur, Erstbewertung, `max_selections=7` | Anzeige, Servergrenze sichtbar | A | – | API-Felder | 1 | `test_gate_trail_ui` | gering |
| `frontend/assessment_review.py` · Sammelauswahl | bis zu sieben Vorschläge per Klick | **C6** | F | Zuordnung | 2 | `test_suggested_findings_…` | gering |
| `configuration.py`, `execution.yaml` · Budgets | Abschnitt 5 | **E** | B | C7 | 2 | `test_every_page_…` | gering, Lesen wird dann unvollständig |
| `configuration.py`, `execution.yaml` · `s2_stability_runs` | drei Urteile | **C3** | F, B | – | 2 | wie C3 | gering |
| `argumentation.py` · Suchrunden, Lesenotizen, Schemas | vollständiges Lesen | **C7** | F, B | `common.py`, `reading.py` | 2 | `test_s2_depth` | hoch, Umbau der ganzen Datei |
| `argumentation.py` · `absent_topic_words` | „neu im Fazit“ | **C2** | F | C7 | 2 | drei Tests | gering |
| `argumentation.py` · `_repeat_judgements` | Mehrheit | **C3** | F, B | C7 | 2 | vier Tests | gering per Schalter |
| `argumentation.py` · `_centrality`, `_CENTRAL_CLAIM_TYPES` | Lage im Argument | **C1** | F | C7 | 2 | v3-Tests | gering |
| `common.py` · `centrality` | Durchreichen | **C1** | F | – | 2 | v3-Tests | gering |
| `common.py` · `TextPart`, `text_parts`, Unterkapitel, Aufrufgrenzen, Wiederholung bei Warteschlange | Lesen in Teilen | **C7, E** | F, B | – | 2 | `test_s2_depth` | hoch, nur mit C7 |
| `literature.py` · Kernkonzepte, Altersprofil | neue Fragen und Beobachtung | **C8a** | F | C7 (`cited_entries`) | 2 | drei Tests | gering |
| `literature.py` · `_ACCESS_DATE` | Abrufdatum ist kein Erscheinungsjahr | B | – | – | 2, abtrennbar | kein eigener Test | gering |
| `test_s2_agents`, `test_s2_workflow` | Prüfspur und Literaturblöcke gegen geänderte Erwartungen zu C6 bis C8 | F | wie Produktivcode | – | 1 und 2 | – | gering, getrennt |

### 1.2 Dateien mit einer Klasse

| Dateien | Änderung | Klasse | Freigabe | Paket | Test |
|---|---|---|---|---|---|
| `integrity.py`, `evidence_store.py`, `reviewer_activity.py` | Ledger-Bindung und Reihenfolge | A | S | 1 | `test_ledger_evidence`, `test_snapshot_integrity` |
| `injection_detection.py` | Herkunftsangabe, Erkennung gleich | A | S | 1 | `test_injection_controls` |
| `pdf_security.py` | Inline-Bilder melden unvollständige Extraktion | A mit Bewertungswirkung (1.3) | S | 1 | `test_pdf_visual_objects` |
| `gate3.py`, `review_responses.py`, `s1_gate.py`, `s1_inputs.py`, `s1_executor.py`, `frontend/s1_view.py` | Prüfspur durchreichen und zeigen | A | S | 1 | `test_gate2_transparency`, `test_gate_trail_ui` |
| `frontend/design.py`, `frontend/evidence.py` | Texttreffer heißt nur Fundort | A | – | 1 | `test_gate_trail_ui` |
| `hpc_job_service.py`, `api/hpc.py`, `frontend/hpc.py`, `hpc_run.py` | „abgebrochen“ nur bei belegtem Ende | B | S | 1 | `test_hpc_cancel` |
| `runtime.py` | **neu:** Aufbewahrung überlebt Fehler | B | freigegeben | 1 | `test_retention_isolation` |
| `api/assessments.py`, `responses.py`, `frontend/pages.py` | Fallliste mit beschädigtem Fall | B | – | 1 | `test_ledger_evidence` |
| `frontend/api_client.py` | `PUT` für eine Route | B | – | 1 | `test_api_client_put` |
| `s1_checks.py`, `s1_doc_handlers.py` | absurde Abbildungsnummer bricht nicht ab | B | – | 1 | `test_absurd_caption_…` |
| `provenance_view.py` | falscher Feldname | B | – | 1 | `test_assessment_reports` |
| `main.py` | nur Kommentar | G | – | 1 | – |
| `injection_benchmark.py`, `status_benchmark.py` | misst den Produktionsscanner, Ledger-Aufbau | F | – | 1 | `test_injection_controls` |
| `relevance_rules.py` | v3 | **C1** | F | 2 | v3-Tests |
| `ba.yaml`, `pa1.yaml`, `pa2.yaml`, `profile_registry.py`, `ai_review.py` | Zuordnung, nicht im Prompt | **C6** | F | 2 | drei Tests |
| `quality.py` | Prozentsummen | **C8b** | F | 2 | `test_percentage_series_…` |
| `demo.py`, `s2_fixtures.py`, `test_s2_regressions.py` | Schema und Grenze für C7 | **C7**, F | F | 2 | – |
| acht weitere geänderte Testdateien | zusätzliche Prüfungen | F | – | 1 | – |
| `setup_und_betrieb.md`, `sicherheit_und_datenschutz.md`, `evaluation_und_forschung.md` | Stand und Grenzen | G | – | 1 | Doku-Prüfung |
| `architektur_und_vertraege.md` | wenige Zeilen zu C1 und C7, sonst Security | I | – | 1 und 2 | Doku-Prüfung |
| `gesamtkonzept.md` | **ändert das SOLL für C7 und C8a** | G zu C | F | 2 | – |
| `status_und_validierung.md`, `entscheidungen_und_offene_fragen.md`, `CHANGELOG.md` | beschreiben beide Pakete, abschnittsweise getrennt | I | – | 1 und 2 | Doku-Prüfung |

### 1.3 Bugfixes, die Bewertungen verändern können

Keine Regel wurde geändert. Trotzdem können Ergebnisse anders ausfallen als vorher. Die Fachseite sollte das wissen, bevor Paket 1 gemergt wird.

| Fix | Vorher | Jetzt |
|---|---|---|
| Gate 2b bei langen Absätzen | Prüfung fiel aus, Befund „nicht geprüft“ | Prüfung läuft, Befund kann bestätigt oder angefochten werden. |
| `DOC-R20` | ein zu langer Text verwarf ganz Schicht 1 | Schicht 1 bleibt, Befunde und Zählung erscheinen |
| Inline-Bilder | Seite galt als vollständig | Übernahme der PDF wird gesperrt |

**Nachtrag aus dem Security-Review von Paket 1.** Die erste Fassung des Gate-2b-Fixes änderte auch 23 von 105 Anfragen, die vorher funktionierten. Der Fix ist jetzt eingegrenzt: Nur eine Anfrage, die nicht in das Fenster passt, bekommt weniger Auszüge. Gemessen mit 124 synthetischen Texten gegen `ffd5c12`:

| Fälle | Ergebnis |
|---|---|
| 19 Anfragen, die vorher mit 422 scheiterten | alle geprüft |
| 105 Anfragen, die vorher liefen | Anfrage, Prüfumfang, Status, Unsicherheiten und Budget identisch |

Der Wortlaut der Begründung ist neu, die Aussage gleich: „Gate 2b meldet keine Gegenstelle“ statt „bestätigt ohne Gegenbeleg“. Offen bleibt, ob eine Suche ohne weiteren Text einen Befund bestätigen darf. Das ist das unveränderte Verhalten von `ffd5c12`.

## 2. Die Bewertungsänderungen einzeln

Alle entstanden auf Projektauftrag. Für keine ist eine fachliche Freigabe dokumentiert. **REQUIRES DOMAIN APPROVAL: YES** gilt für alle. CURRENT BEHAVIOR ist überall die Spalte „Neu“.

| ID | Alt (`ffd5c12`) | Neu | Warum | Wirkung auf die Bewertung | Mögliche Nebenwirkung |
|---|---|---|---|---|---|
| **C1** Relevanz v3 (`S2-07`) | Überdehnte Aussage immer `MEDIUM`, Kritik der sachlichen Analyse immer `HIGH` | Überdehnte Hauptaussage `HIGH`, Kritik an Nebenstelle `MEDIUM` | Relevanz hing am Agenten, nicht am Inhalt | andere Reihenfolge und anderer Prüfweg | Mehr Befunde gehen durch Gate 2 und können dort gestoppt werden (`PI-10`). Nebenkritik verliert die Gegenprüfung |
| **C2** „neu im Fazit“ (`S2-06`) | `nicht_pruefbar` | `neu_im_fazit`, wenn kein Hauptwort vorher vorkommt | Neues Thema blieb unerkannt | neue Frage an die Gutachter:in | Synonyme gelten als fehlend |
| **C3** Mehrheit (`S2-10`) | ein Urteil | bis zu drei, zwei müssen übereinstimmen | Schwankung sichtbar machen | Status kann vom ersten Urteil abweichen | rund 16 Aufrufe mehr. Dasselbe Modell bestätigt sich selbst |
| **C4a** Gate-2-Reihenfolge (`S2-08`) | nach Eingang | nach Wichtigkeit, Module abwechselnd | Schicht 2 blieb oft ungeprüft | bei knappem Budget werden andere Befunde geprüft | Unwichtiges bleibt häufiger ungeprüft |
| **C4b** alte Ablehnung gilt (`S2-09`) | Gate 2 urteilte neu | Befund ist sofort angefochten | spart Aufrufe | siehe unten | die alte Prüfung sah die Begründung des Erstmodells |
| **C5** Zeitgrenze | keine eigene | Schicht 2 endet bei 70 %, Gate 2 bei 95 % der Laufzeit | Lauf sollte nicht ganz scheitern | späte Befunde bleiben „nicht geprüft“ | Ergebnis hängt von der Hardware ab |
| **C6** Kriterienzuordnung (`S2-09`) | nach Kategorie, 2.3 als „Formales“ | Profil nennt seine DHBW-Kriterien, dazu Sammelauswahl | falscher Vorschlag | nur Vorschlag, gespeichert wird durch Menschen | Sammelauswahl kann zu ungeprüfter Übernahme verleiten |
| **C7** vollständiges Lesen | kurze Auszüge, eine Suchrunde | jeder Textteil, bis zu drei Suchrunden | Befunde in der Mitte fehlten | mehr und andere Befunde | Laufzeit, nie mit echtem Modell erprobt |
| **C8a** Literatur | ohne Datenbank abgeschaltet | Frage bei Kernkonzept ohne Quelle, neutrales Altersprofil | Lücke im Konzept | neue Fragen zu 3.1 | andere Begriffe in der Quelle führen zu Fehlfragen |
| **C8b** Prozentsummen | Signalwörter wie „insgesamt“ genügten | nur erkennbare Verteilung | Fehlalarme bei Zeitreihen | weniger Beanstandungen | echte Fehler können entfallen |

**C4b war bisher nicht als eigene Änderung ausgewiesen.** Sie gibt einem früheren Modellurteil mehr Gewicht. Nachgestellt mit einer Stärke, die die alte Gegenprüfung abgelehnt hatte:

| Urteil in Gate 2a | `ffd5c12` | Jetzt |
|---|---|---|
| gestützt | `GATE2_VERIFIED` | `GATE2_CHALLENGED` |
| teilweise | `GATE2_CHALLENGED` | `GATE2_CHALLENGED` |
| fehlgedeutet | `GATE2_STOPPED` | `GATE2_CHALLENGED` |

### Rücknahmeprobe

Je Änderung eine eigene Kopie, dort nur diese Änderung zurückgenommen. Auswahl: 522 Unit- und Integrationstests zu Gates, Schicht 2, Filter und Ledger.

| ID | Ergebnis | Fehlgeschlagen sind | Einstufung |
|---|---|---|---|
| C1 mit `centrality` | 513 bestanden, 7 fehlgeschlagen | nur die zwei v3-Tests | SAFE TO REVERT |
| C2 | 513 bestanden, 7 fehlgeschlagen | nur die drei eigenen Tests | SAFE TO REVERT |
| C3 per `s2_stability_runs: 1` | 520 bestanden | – | SAFE TO REVERT |
| C4a | 520 bestanden, 2 fehlgeschlagen | nur die zwei eigenen Tests | SAFE TO REVERT |
| C4b | 519 bestanden, 1 fehlgeschlagen | nur der eigene Test | SAFE TO REVERT |
| C5 | 519 bestanden, 1 fehlgeschlagen | nur der eigene Test. Der 70-%-Anteil hat keinen | SAFE TO REVERT |
| C6 ohne Sammelauswahl | 517 bestanden, 3 fehlgeschlagen | nur eigene Erwartungen | SAFE TO REVERT |
| C7 allein | **startet nicht** (`cited_entries` fehlt in `literature.py`) | – | **COUPLED** mit C1, C2, C3, C8a |
| C8a | 515 bestanden, 5 fehlgeschlagen | nur eigene Erwartungen | REVERT REQUIRES SPLIT, sonst geht die Korrektur der Abrufdaten mit verloren |
| C8b | 515 bestanden, 5 fehlgeschlagen | nur der eigene Test | SAFE TO REVERT |
| Budget allein | 518 bestanden, 2 fehlgeschlagen | Test zum vollständigen Lesen | COUPLED mit C7 |

Wird C7 abgelehnt, müssen C2, C3, C8a und die Lagebestimmung von C1 mit zurück. Genau das ist Paket 1. Dabei entfallen auch drei Korrekturen, die im Umbau stecken: mehrseitiges Fazit, Unterkapitel des Fazits, Wiederholung bei voller Warteschlange.

## 3. Paket 1: nur Security und Bugfixes

**Machbar und gemessen.** Aus einem Klon von `ffd5c12` plus Paket 1:

| Prüfung | Ergebnis |
|---|---|
| Umfang | 66 Dateien |
| Volllauf | 2.448 bestanden, 0 fehlgeschlagen, 12 übersprungen, Coverage 88,01 % |
| Ruff, Format, Doku, DLP | ohne Befund |

Zum Vergleich der ganze Arbeitsbaum: 2.449 bestanden, 0 fehlgeschlagen, 11 übersprungen, 88,18 %.

- Paket 1 enthält keine Bewertungsänderung aus Abschnitt 2, kein neues Budget und keine Betreiberentscheidung.
- Paket 1 und 2 ergeben zusammen genau den Arbeitsbaum einschließlich Doku (dateiweise verglichen).
- Die Doku in Paket 1 nennt keine Bewertungsänderung als umgesetzt. Nur dieser Bericht beschreibt beide Pakete.
- Nur Attrappen: Kein echtes Modell, Cluster, Browser oder Docker.

## 4. Neue Dateien

Alle 17 gehören zu einer Änderung, keine entstand versehentlich.

| Datei | Zweck | Importiert von | Laufzeit | Security | Bewertung | Commit |
|---|---|---|---|---|---|---|
| `agents/s2/reading.py` | liest jeden Textteil einmal | `argumentation.py` | **ja** | nein | **ja, C7** | mit Paket 2 |
| `test_ledger_evidence`, `test_snapshot_integrity` | Ledger, Hashbindung | – | Test | ja | nein | Paket 1 |
| `test_gate_trail_ui` | Anzeige der Prüfspur | – | Test | ja | nein | Paket 1 |
| `test_hpc_cancel` | Abbruch am Schein-SLURM | – | Test | ja | nein | Paket 1 |
| `test_pdf_visual_objects`, `test_round3_properties` | PDF-Objekte, Kombinationstests | – | Test | ja | nein | Paket 1 |
| `test_pi07_policy` | heutiges Verhalten, vier abgeschaltete Soll-Tests | – | Test | ja | nein | Paket 1 |
| `test_api_client_put` | erlaubte `PUT`-Route | – | Test | ja | nein | Paket 1 |
| **neu** `test_retention_isolation` | Löschfehler | – | Test | ja | nein | Paket 1 |
| **neu** `test_model_authority_today` | heutige Modellautorität | – | Test | ja | hält fest | Paket 1 |
| **neu** `test_gate2b_window` | 2b bei langen Arbeiten, aus `test_s2_depth` verschoben | – | Test | nein | nein | Paket 1 |
| `test_s2_depth`, `test_s2_importance` | C1 bis C8 | – | Test | nein | ja | Paket 2 |
| Berichte Runde 3 und 4 | Nachweis | – | Doku | ja | nein | Paket 1 |
| dieser Bericht | Entscheidungsvorlage | – | Doku | ja | beschreibt sie | Paket 1 |

**`reading.py`:** Ohne die Datei startet die Anwendung mit Paket 2 nicht. Paket 1 braucht sie nicht. Sie ändert die Bewertung, weil sachliche Analyse und Roter Faden ihre Befunde aus diesen Notizen bilden.

## 5. Modellbudget Schicht 2: 16 → 130

**Obergrenze.** `max_calls = min(s2_max_model_calls, Summe der Modulgrenzen)`

| | Alt | Neu |
|---|---|---|
| Budget Schicht 2 | 16 Aufrufe, 120.000 Tokens | 130 Aufrufe, 1.070.000 Tokens |
| Summe der Modulgrenzen | 3+1+1+6 = 11 | 56+60+60+6 = 182 |
| **wirksam** | **11** | **130** |
| Gate 2 | 12 Aufrufe, 60.000 Tokens | 30 Aufrufe, 250.000 Tokens |
| ganzer KI-Lauf (Kriterien 32, S1 24, S1-Gate 12, Schicht 2, Gate 2) | 96 | 228 |

**Ursache.** Jeder Textteil kostet einen Aufruf, das Fenster fasst 8.192 Tokens. Dazu kommen zwei Zusammenführungen, bis zu fünf Teile des Fazits, drei Suchrunden und zwei weitere Urteile. Acht Aufrufe bleiben für die übrigen Agenten reserviert.

**Gemessen mit Attrappe** (dichter Kunsttext, Tokens sind Reservierungen):

| Arbeit | Aufrufe bei 1 Urteil | bei 3 Urteilen | Tokens bei 3 |
|---|---|---|---|
| 30 Seiten, 10 Aussagen | 32 | 42 | 312.829 |
| 60 Seiten, 15 Aussagen | 58 | 74 | 555.713 |
| 100 Seiten, 15 Aussagen | 88 | 104 | 789.611 |

Fünf Agenten hatten in der Probe nichts zu prüfen. Sie kosten bis zu fünf Aufrufe zusätzlich. Weitere Suchrunden kommen je nach Modellantwort dazu.

**Laufzeit.** `estimated_runtime = calls × latency / parallelism`. Die Parallelität ist 1 (`max_parallel_model_calls: 1`, `sequential_model_loading: true`). Schicht 1 und Schicht 2 teilen sich diesen Platz.

| Szenario | Aufrufe | 2 s | 5 s | 10 s |
|---|---|---|---|---|
| Schicht 2 alt, Maximum | 11 | 22 s | 55 s | 110 s |
| Schicht 2 neu, 60 Seiten | 79 | 158 s | 395 s | 790 s |
| Schicht 2 neu, Maximum | 130 | 260 s | 650 s | 1.300 s |
| ganzer Lauf alt, Maximum | 96 | 192 s | 480 s | 960 s |
| ganzer Lauf neu, Maximum | 228 | 456 s | 1.140 s | 2.280 s |

Die Latenzen sind Annahmen, keine Messwerte.

**Abbruch.** Aufruf- und Tokenbudget, Modulgrenzen, 600 s je Agent, 2.520 s für Schicht 2, 3.420 s bis zum Ende von Gate 2, 3.600 s für den Lauf (unverändert). Ein einzelner Aufruf darf bis zu 300 s dauern. Nach drei Fehlern in Folge endet das Lesen. Ungelesene Teile stehen im Bericht.
**Wiederholung.** Nur bei voller Warteschlange, bis zu sechs Versuche mit je höchstens 30 s Wartezeit. Das kostet Zeit, aber kein Budget. Fehlerhafte Antworten werden in Schicht 2 nicht wiederholt.
**Kipppunkt.** Bei 60 Seiten liest der erste Agent 46 Teile. Ab rund 13 s je Aufruf reicht seine Zeit nicht, der zweite Agent liest weiter. Ab rund 25 s bleibt Text ungelesen.

**Status:** MERGE BLOCKER, bis der Betreiber freigibt oder Paket 2 entfällt.

## 6. Behobener Löschfehler

| | Vorher | Jetzt |
|---|---|---|
| Fall A lässt sich nicht löschen | alle weiteren Fälle bleiben liegen | A bleibt, alle anderen werden gelöscht |
| Zeitgesteuerte Löschung | endet bis zum Neustart | läuft weiter und versucht A erneut |
| Herunterfahren | bricht ab, Dateien alter Demo-Läufe bleiben | läuft durch |
| Meldung | keine | Warnung mit Fall-ID und Fehlertyp, ohne Pfad und Inhalt |
| Löschung ohne Protokoll | nein | nein |
| **Anfragen bei defektem Protokoll** | 500 | **500, bewusst gleich** (`PI-12`) |

`AssessmentWorkflow.cleanup` und `AnalysisRuntime.cleanup` arbeiten jetzt alle fälligen Fälle ab und melden danach den ersten Fehler. Nur der Hintergrundlauf fängt ihn ab. Sieben der zehn neuen Tests schlagen auf `ffd5c12` fehl.

**Grenzen.** Das Herunterfahren leert den Arbeitsspeicher weiter ohne `DELETE`-Eintrag. Auch abgelaufene Demo-Läufe und PDF-Importe haben keinen. Das war schon vorher so und gehört zu `PI-12`. Schlägt nach dem Protokolleintrag die Löschung in SQLite fehl, entsteht beim nächsten Versuch ein zweiter Eintrag.

## 7. PI-12: Protokoll nicht beschreibbar (UNDECIDED)

| | A · alles sperren (heute) | B · nur betroffene Fälle sperren | C · nur noch lesen |
|---|---|---|---|
| Security | kein Zugriff ohne Protokoll | abgelaufener Fall unlesbar, Löschung und KI gesperrt | abgelaufene Inhalte dürfen nicht lesbar bleiben, Zusatzregel nötig |
| Availability | ein abgelaufener Fall sperrt alle | andere Fälle nutzbar | Einsicht ja, Arbeit nein |
| Forensics | keine Lücke | keine Lücke, wenn jede protokollpflichtige Aktion scheitert | keine Lücke |
| UX | 500 ohne Erklärung | klare Meldung am Fall | Hinweis im ganzen System |
| Operations | Ausfall schwer zu deuten | `/health` muss den Ausfall melden | Wartungszustand |
| Failure Mode | global geschlossen | je Fall geschlossen | global eingeschränkt |
| Implementation Complexity | keine | gering bis mittel | mittel, jede Schreibroute |
| Testability | vorhanden | gut, je Fall | aufwendig, alle Routen |

**Empfehlung: B.** Mitzuentscheiden: Bleiben menschliche Eingaben in anderen Fällen erlaubt? Sie stehen im Ledger des Falls, nicht in `audit.jsonl`. Freigabe durch Betrieb, Datenschutz und Security.

## 8. PI-07 und PI-11: ein gemeinsames Modell (UNDECIDED)

**Heute.** Ein Sicherheitssignal sperrt auch den menschlichen Abschluss (423). Ein KI-Fall mit Dauersperre oder gescheitertem Lauf lässt sich nicht mehr abschließen (409). Der Browser legt nur KI-Fälle an.

**Vorschlag.** Der Modus ist das Kriterium, der Wechsel ist ein eigenes Ereignis. Drei Angaben bleiben getrennt: Modus, Sicherheitsstatus, Abschluss.

| Zustand | Bedeutung |
|---|---|
| `AI_ACTIVE` | KI-Fall ohne offene Sperre |
| `AI_BLOCKED` | Signal offen, dauerhaft gesperrt oder KI-Lauf gescheitert |
| `MANUAL_ONLY` | kein Modellaufruf mehr möglich |
| `FINALIZED`, `CANCELLED` | Ende |

| Übergang | Wer | Bedingung | Eintrag im Ledger |
|---|---|---|---|
| `AI_ACTIVE` → `AI_BLOCKED` | System | Signal oder Fehler | Signalliste |
| `AI_BLOCKED` → `AI_ACTIVE` | Mensch mit Prüfrecht | bestehende Sicherheitsprüfung, nie bei `BLOCKED`, nie nach Laufende | `HUMAN_DOCUMENT_SECURITY_REVIEW` |
| `AI_BLOCKED` → `CANCELLED` | Mensch mit Prozessrecht | – | heutiges Verhalten |
| `AI_BLOCKED` → `MANUAL_ONLY` | Mensch mit Prüfrecht | ausdrückliche Bestätigung mit Begründung | **neu** `HUMAN_MODE_CHANGE`: alter Modus, neuer Modus, Signale, Person |
| `MANUAL_ONLY` → `AI_ACTIVE` | niemand | verboten | – |
| `MANUAL_ONLY` → `FINALIZED` | Mensch mit Prüfrecht | Erstbewertung und alle Entscheidungen | `FINAL_HUMAN_APPROVAL` mit offenen Signalen |

Regeln: Das Signal bleibt sichtbar und wird nie automatisch aufgehoben. Kein Teilergebnis der KI erscheint nach dem Wechsel. Vorhandene Erstbewertungen bleiben unverändert.

**Technische Folge.** Der Modus ist Teil des Bindungs-Hashs. Ein Wechsel braucht eine neue Bindung, die alte bleibt im Ledger. Solange nur die Demo-Identität existiert, belegt der Eintrag keine echte Person.

**Kleinster Schritt bei Freigabe:** erst `PI-07` für `MANUAL_ONLY` und die Auswahl dieses Modus im Browser. Der Wechsel im selben Fall folgt danach.

### Zeitangabe zum Signal

| Variante | Nachweis | Migration | Mehrere Signale | Bewertung |
|---|---|---|---|---|
| neues Feld `created_at` je Signal | genau für neue Signale | Altfälle ohne Wert, Feld müsste leer bleiben | gut | erst nötig, wenn Signale zu beliebigen Zeiten entstehen |
| vorhandene Ereignisse | erster Scan läuft bei der Anlage, direkt vor `PROFILE_SELECTED`. Der optionale Modellscan endet mit `SECURITY_REVIEW_REQUIRED` | keine | zwei Zeitpunkte, eindeutig zuordenbar | **genügt heute** |
| Zeit des Statuswechsels | sagt nur, wann gesperrt wurde | keine | verschmilzt Signale | zu ungenau |
| eigenes Ereignismodell | vollständig | neue Struktur | sehr gut | zu groß für den Bedarf |

**Empfehlung:** kein neues Feld. Beim Abschluss die offenen Signale mit Kennung in den Ledger-Eintrag aufnehmen. Dessen Zeit heißt „festgehalten am“, nicht „entstanden am“. Die Ereignisliste selbst ist nicht durch einen Hash gesichert.

## 9. HPC: aus, wenn nichts konfiguriert ist (UNDECIDED)

**Heute.** `deployment_mode` ist ohne Angabe `local`, damit ist die HPC-Schnittstelle an. `process` ist unter der Demo-Identität keine wirksame Schranke.
**Vorschlag.** `HPC_ENABLED=false` als Standard. Nur ein ausdrückliches `true` zusammen mit `local` bindet den Router ein.

| Umgebung | Folge |
|---|---|
| Lokal, Entwicklung | `.env` um `HPC_ENABLED=true` ergänzen, sonst fehlt die HPC-Seite |
| Demo | bleibt aus, kleinere Angriffsfläche |
| Pilot | bleibt aus |
| Hochschulbetrieb | unverändert aus |
| Tests | zwei Tests in `test_prompt_injection_suite` setzen den Schalter, ein neuer prüft den Standard |
| CI | keine Clusterverbindung, nur Testanpassung |
| Betrieb | `hpc_run.py` auf der Kommandozeile bleibt unberührt |

**Migrationshinweis bei Freigabe:** „Die HPC-Seite und `/api/v1/hpc` sind ab dieser Version ausgeschaltet. Wer sie lokal nutzt, setzt `HPC_ENABLED=true` in `.env` und startet das Backend neu. Laufende Clusterjobs vorher mit `hpc_run.py fetch` abholen oder mit `cancel` beenden. Der Schalter ersetzt keine Anmeldung.“

## 10. Modellautorität unverändert

`test_model_authority_today.py` hält 16 Fälle zu `PI-01`, `PI-10` und `DOC-R21` fest. **Alle 16 bestehen auf `ffd5c12` und auf dem Arbeitsbaum.** Die technischen Änderungen haben die Regeln also nicht verschoben. Ausnahmen gehören zur Bewertungslogik: C1 schickt mehr Befunde zum Skeptiker, C4b macht eine alte Ablehnung endgültig.

## 11. Prüfung vor dem Merge

| Invariante | Ergebnis |
|---|---|
| keine Bewertungsänderung ohne Freigabe | **nicht erfüllt** im Arbeitsbaum, erfüllt in Paket 1 |
| keine fehlende Laufzeitdatei | erfüllt, wenn `reading.py` mit Paket 2 geht |
| keine aktive Markdown- oder HTML-Senke | erfüllt, `test_frontend_render_sinks` |
| keine unbemerkte Tool- oder HPC-Erweiterung | erfüllt. Neu und dokumentiert sind nur Abbruchstatus und `hpc_run.py cancel` |
| kein stiller Verlust von Originalbefunden | erfüllt für Gate 1 und 2. `DOC-R21` bleibt offen |
| kein globaler Abbruch der Aufbewahrung | erfüllt, für Anfragen bleibt `PI-12` |
| Doku nennt `process` nicht als wirksame Schranke | erfüllt |
| Demo-, Pilot- und Produktivstatus korrekt | erfüllt, Abschnitt 13 |
| alle neuen Dateien eingeordnet | erfüllt |

## 12. Merge-Blocker

1. Zehn Bewertungsänderungen (C1 bis C8b) ohne fachliche Freigabe.
2. Budgets für Schicht 2 und Gate 2 ohne Messung und Betreiberfreigabe.
3. Vollständiges Lesen (C7) lief noch nie mit einem echten Modell.

Alle drei betreffen Paket 2. Für Paket 1 ist kein technischer Blocker bekannt. Vor dem Merge fehlen das menschliche Security-Review und die Kenntnisnahme von Abschnitt 1.3.

Offen, aber kein Blocker für Paket 1: `PI-01`, `PI-07`, `PI-10`, `PI-11`, `PI-12`, `DOC-R21`, HPC. Das heutige Verhalten ist dokumentiert und getestet.

## 13. Produktionsstatus

Unverändert gegenüber [Runde 4](2026-12-22_security_runde4.md), es gibt keine neue Evidenz.

| Einsatz | Status |
|---|---|
| Einzelplatz, Demo | READY WITH CONDITIONS: nur synthetische oder öffentliche Texte, Dienst nicht im Netz freigeben |
| Pilot | **NOT READY** |
| Mehrbenutzerbetrieb | **NOT READY** |
| Produktivbetrieb | **NOT READY** |
