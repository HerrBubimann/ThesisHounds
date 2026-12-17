# DHBW-Katalog und Schicht 1 (S1)

Stand: 17.12.2026. Technische Beschreibung des Katalogs `0.3.0-entwurf`, der Standardregel
und des 126-Fragen-Executors. **Alles hier ist ein Entwurf ohne Stakeholder-Freigabe.**
Die einzige Definition der Fragen ist [thesishounds_kriterienkatalog.yaml](../Prüffragen/thesishounds_kriterienkatalog.yaml);
Struktur und Freigabestatus stehen in [der Katalogübersicht](../Prüffragen/thesishounds_bewertungsframework_konzept.md).

## Katalog 0.3.0

Neu gegenüber 0.2.0 (alle Frage-IDs und 4/18/126 sind unverändert; die Verteilung ist
20 REGEL, 19 KI+REGEL, 74 KI, 13 MENSCH, weil 4.3-E2 laut W3 von KI zu KI+REGEL wechselte):

| Feld | Inhalt |
|---|---|
| `pruefaspekt` je Frage | EXISTENCE, QUALITY oder CONSISTENCY, wird als `QuestionResult.dimension` übernommen. Die Zuordnung ist ein maschineller Vorschlag und fachlich zu bestätigen (W2). |
| `nicht_pruefbar_gruende` | Feste Gründe für NOT_VERIFIABLE: LAYOUT_DATA_UNAVAILABLE, LOCKED_APPENDIX, EXTRACTION_UNRELIABLE, SOURCE_UNAVAILABLE, RULE_NOT_APPROVED, OPEN_PARAMETER, CONTEXT_INCOMPLETE, SERVICE_DISABLED, NO_HANDLER |
| `relevance_rules` | Versioniert (`relevance-rules.v1`), Regeln R1 bis R6. Preset-Befunde sind immer LOW und gehen nie in die Standardregel ein. |
| `presets` | `neutral` (Default), `palleduhn_2026`, `individuell` mit den „?“-Optionen `zitierstil`, `anfuehrungszeichen`, `bildrahmen` (Status offen). Siehe [Entscheidungen M0](entscheidungen_und_offene_fragen.md). |
| `palleduhn_deltas` | D01–D09 als eigene Formulierungen (`vorschlag`), Kategorien `!` und `?`; Kapitelverweise bleiben mangels Original offen. Nur ausdrücklich als `Stil` markierte Einträge erhalten `s1.palleduhn_stil`. |

Deutsch und Enum: „nicht prüfbar“ entspricht `NOT_VERIFIABLE`. Es ist nie „nein“
(`NOT_FULFILLED`) und zählt in der Standardregel wie „unklar“.

`validate_katalog.py` hat dafür die Checks S22 bis S26 (einschließlich Preset-Soll,
Deckblatt-Feldern und Platzhaltern). Ohne Gutachtenbogen läuft er mit
`--nur-intern`; CI und `run_ci.py lint` nutzen diesen Modus:

```powershell
python Prüffragen/validate_katalog.py Prüffragen/thesishounds_kriterienkatalog.yaml --nur-intern
```

## Schicht 1: Eingaben und Ausgaben

Schicht 1 liest nur den Basis-Extrakt, `research_core` und `extraction_warnings`
(`S1Inputs` in `backend/app/assessments/s1_inputs.py`). Das Modell hat kein Feld für
menschliche Eingaben oder Schicht-2-Kanten. Bis P1 und P4 liefern, gelten synthetische
Mocks in `tests/fixtures/synthetic/` (`s1_research_core.json`, `s1_gate_status.json`).

| Von | Bedeutung |
|---|---|
| P1 | `pages`, `research_core` (Seite, Offset, Zitat), feste Warncodes, `supervisor_preset` am Fall-Snapshot (Default neutral) |
| P4 | Gate-Status je Frage (`GateReport`), später `quote_supports_claim` |

Warncodes werden auf Gründe abgebildet (`WARNING_TO_REASON`): `LOCKED_APPENDIX` nur für
Fragen mit Suchbereich Anhang, `EXTRACTION_UNRELIABLE` für alle Fragen, `LAYOUT_DATA_UNAVAILABLE`
und die heutigen Freitextwarnungen für `LAYOUT_DATA_UNAVAILABLE`.

Der Executor (`s1_executor.py`) beantwortet 113 Fragen. Die 13 MENSCH-Fragen erhalten nie
eine KI-Antwort (Test `test_executor_answers_113_questions_and_never_asks_the_13_human_ones`).
Sie sind über `GET /api/v1/assessments/{id}/human-questions` abrufbar: statischer
Katalogtext, keine KI-Ausgabe, daher auch vor der Freigabe für die unabhängige Erstbewertung.

| Methode | Verhalten |
|---|---|
| REGEL | Registry mit 20 einzeln versionierten Handlern für Deckblatt, Überschriften, Nummerierung, Brutto-Textteil/Umfang, Kapitelanteile, Verzeichnisse, Quellen-Negativliste, Zitationsverknüpfungen und Sprache. `rule_version` wird in `QuestionResult` und Befundversion übernommen. |
| KI | `GatewayAnswerer` bündelt je Kriterium über `LLMGateway` und das Schema `KiBatch`. Nur angefragte IDs sind zulässig; fremde oder doppelte IDs verwerfen den Batch. Fehlende Antworten bleiben UNCLEAR. „ja“ braucht ein Zitat im tatsächlich übergebenen Auszug. Kein Treffer und „nein“ bleiben UNCLEAR. |
| KI+REGEL | Erst der Handler. Messwert-Fragen ohne Handler bleiben NOT_VERIFIABLE (NO_HANDLER) und gehen nicht ans Modell. |

Ein Zitat-Treffer belegt nur den Ort. Negativ (`NOT_FULFILLED`) erzeugt Schicht 1 bisher nie,
weil Regeln und Schwellen Entwürfe sind (TODO(OF-14)). Ein Fund wird als Locator
`s1:<Seite>:<Start>:<Ende>` geführt (TODO(P1): Abbildung auf Graph-Span-IDs).

Ohne Layoutdaten bleiben 4.1-K3, 4.1-E1 und 4.2-K2 nicht prüfbar; 4.1-E2 braucht
zusätzlich den noch offenen Parameter `formatvorgaben`. Die gesetzte
`textteil_definition` ermöglicht Brutto-Messungen für 4.4-K1 bis K3, 1.3-E2/E4.
Auch ohne erkannte Bildunterschrift ist kein Netto-Abzug gesichert. Brutto-Werte
belegen kein Erreichen des Mindestumfangs und keinen Verstoß gegen den Höchstumfang.
Eine Brutto-Obergrenze unter dem Maximum kann dessen Einhaltung stützen.

`sub_checks` enthält getrennte Befunde zu KI-Erklärung, deutscher Zusammenfassung,
englischem Abstract, Matrikelnummer auf dem Deckblatt und gewählten Preset-Optionen.
Sie erzeugen keine weiteren Fragen, Coverage-Zeilen oder Standardregel-Eingaben.
Ein fehlender Suchtreffer beweist keine Abwesenheit; Extraktionswarnungen sperren
auch diese Teilprüfungen und alle Modell-/LanguageTool-Aufrufe.

D08 ändert die allgemeine Einheitlichkeitsprüfung 4.5-K2 nicht: Sie zählt weiterhin
normal. Nur der zusätzliche Sollvergleich „Harvard ohne Fußnoten“ ist `preset_only`
mit Relevanz LOW. Die übrigen `!`-Deltas behalten ihr methodisches Modul.
Kurze Delta-Hinweise in eigener Formulierung stehen als Prompt-Kontext bereit.

Befunde sind `UnifiedFinding` mit `layer="S1"`, den festen Modulen `s1.regel`, `s1.ki`
oder `s1.ki_regel`, `question_id`, `is_core_question` und `preset_only`. Die neuen Felder
haben Defaults, bestehende Daten bleiben gültig.

## Feature-Flag und Routen

| Schalter / Route | Verhalten |
|---|---|
| `ENABLE_S1_EXECUTOR` (Default `false`) | Ohne Flag liefert `ScientificCatalog.coverage()` unverändert 13 HUMAN_REQUIRED und 113 BLOCKED_APPROVAL. |
| `GET /{id}/s1-results` | Ruft zuerst `released()` auf (409 bis zur Freigabe), danach das Flag (403 `S1_EXECUTOR_DISABLED`). Das Ergebnis wird je Fall berechnet und zwischengespeichert; additive Felder `sub_checks`, `model_calls` und `model_call_attempts`. |
| `GET /{id}/human-questions` | Nur Fall-ACL, kein `released()`, weil kein generierter Inhalt. |
| `ENABLE_S1_HUMAN_PRECHECK` (Default `false`, wirkt nur mit `ENABLE_S1_EXECUTOR`) | `s1-results` enthält zusätzlich `human_prechecks`: je MENSCH-Frage (außer 4.4-M1) ein Hinweis mit lokalisierter Textstelle. Kein Urteil, kein `QuestionResult`, keine Aufnahme in Coverage oder Standardregel. Die Frage bleibt `HUMAN_REQUIRED`. |

Eine echte KI-Antwort auf die 13 MENSCH-Fragen gibt es bewusst nicht. Sie bräuchte eine
freigegebene Katalogänderung (OF-09), die Verteilung 20/19/74/13 und der Test auf 13
`HUMAN_REQUIRED` würden sich ändern.

Die Berechnung läuft heute nach der Freigabe aus dem unveränderten Dokument, nicht im
unabhängigen KI-Zweig. Sie liest keine menschlichen Eingaben, daher bleibt die
Unabhängigkeit gewahrt. TODO(P3/P4): Modellroute für S1 festlegen, derzeit Rolle
`synthesis` (Modell `agents.synthesis_model`).

Die Bündelung benötigt etwa 15 bis 18 Aufrufversuche für die automatischen Fragen;
`model_call_attempts` zählt diese Versuche, `model_calls` die vom Gateway tatsächlich
zugelassenen Frageaufrufe (ohne optionale menschliche Vorprüfung und Fachbegrifffilter).
S1 teilt sich das Fallbudget mit dem bisherigen KI-Lauf. Dessen Restbudget kann
weitere Aufrufe sperren (429 → SERVICE_DISABLED/NOT_VERIFIABLE). Eine Budget- oder
Orchestrierungsfreigabe steht aus; Limits werden nicht automatisch erhöht.

`ENABLE_LOCAL_LANGUAGE_TOOL` bleibt getrennt und ebenfalls aus. LanguageTool läuft
lokal (`http://127.0.0.1:8081/v2/check`) und nur für PUBLIC-Dokumente. Die Fehlerquote je
Seite zählt ausschließlich abgegrenzte Textteilseiten mit mindestens 500 Zeichen,
ohne Zitate und Fachbegriffe. Ein Modell darf nur bereits markierte Zeichenfolgen als
Fachbegriff streichen. Betrieb: [lokale Infrastruktur](research/local_scientific_infrastructure.md);
die Server-Doku beschreibt den lokalen Java-Server (<https://dev.languagetool.org/http-server>).
Vorblätter, Verzeichnisse und Anhänge gehören nicht zur Seitenbasis. Fehlen belastbare
Grenzen oder ist die Extraktion unvollständig, wird keine Quote berechnet. Die
Seitenzählung ist weiterhin eine Textheuristik; OF-07 sowie die Kalibrierung der
Fehlergrenzen und Fehlerraten nach OF-11/OF-14 brauchen fachliche Bestätigung.

## Standardregel

`backend/app/assessments/standard_rule.py` ist reines Python ohne I/O und rechnet nur auf
Antworten, die Gate 1 bzw. 2b bestanden haben (`QuestionInput.gate_passed`).

- Stufe je Kriterium nach `regel_standard`. Unklare Antworten werden einmal als ja und einmal
  als nein gezählt (G3). Ergebnis ist ein Wert, eine Spanne oder „offen“.
- K.o. je Kriterium (nur bei sicherem „nein“ in beiden Läufen), G8 je Block als
  „Kandidat extremer Mangel“ (nie automatische Ablehnung).
- Sonderregeln: 2.5 nur Befunde, 4.4 eigene Stufenregel mit Zustimmung (4.4-M1) als
  menschlicher Eingabe.
- Nachvollziehbar je Kriterium: gezählte Kern- und Exzellenz-IDs, ausgeschlossene IDs,
  unklare IDs, K.o.-Bedingung, `rule_version` (`standard-rule.v1`).
- `show_tendency` (Default `False`, TODO(OF-10)) blendet Tendenzen aus. `enable_points`
  (Default `False`) löst bei `True` einen Fehler aus; Punkte sind nicht freigegeben (TODO(OF-01)).
- Der Validator importiert `standard_level`, `level_range` und `scope_level` aus diesem Modul,
  Validator (S11 bis S14) und Laufzeit rechnen also mit denselben Funktionen
  (`test_validator_and_runtime_use_the_same_functions`).
- Palleduhn-Stilhinweise (`stilhinweis: true` in `palleduhn_deltas`) und Preset-Abweichungen
  (`preset_only`) werden über `evaluate(style_hints=..., preset_only=...)` ausgeschlossen
  (`excluded`: `STYLE_HINT`, `PRESET_ONLY`) und nie gezählt.
- Nachrechnen in 30 Sekunden: jedes Kriterium nennt `k_n`, `k_yes_min`/`k_yes_max` (unklar als
  nein bzw. ja), dasselbe für E, die Stufen beider Läufe (`level_if_unclear_no`/`_yes`), `form`
  (`stufe`, `spanne`, `offen`, `keine`), die IDs (`yes_ids`, `no_ids`, `unclear_ids`, `excluded`),
  `rule_version`, `catalog_version` und eine Zeile `summary`, z. B.
  `1.1 (standard): K 3/3, E 1-2/5, K.o. no -> o bis +`. Rechnung: K = 3/3 = 1; E = 1/5 = 0,2
  (unklar als nein) ergibt `o`, E = 2/5 = 0,4 (unklar als ja) ergibt `+`; Spanne `o bis +`.

## Offene Punkte und Defaults

| ID | Stand im Code |
|---|---|
| W1 | Sieben Zustände im Code, Abbildung auf fünf Werte (`to_five_values`). Nur ja, nein und nicht anwendbar entscheiden; PARTIAL, CONTRADICTORY, UNCLEAR und NOT_VERIFIABLE zählen als unklar (`# TODO(W1)`). |
| W2 | D01–D09 und getrennte Unterprüfungen; 126 IDs unverändert, Quelle und Kapitelverweise offen. |
| W3 | 4.3-E2 ist KI+REGEL. Der Handler zählt ich, wir und man außerhalb von Zitaten: höchstens eine Perspektive gilt als erfüllt, mehrere bleiben UNCLEAR, weil ein begründeter Wechsel nicht zählbar ist. |
| W6 | Ohne Layoutdaten NOT_VERIFIABLE (LAYOUT_DATA_UNAVAILABLE). |
| W8 | `question_id`, `is_core_question`, `preset_only` am `UnifiedFinding` (`# TODO(W8)`). |
| OF-01 bis OF-14 | Unverändert offen, nur konfigurierbar. |

In diesem Repository sind W1 bis W15 (außer W01 bis W08 der Brainstorming-Nachverfolgung mit
anderer Bedeutung), E1 bis E6, SCRUM-20 und SCRUM-32 nicht definiert. Das 6-Kriterien-Limit
(W15) steht an fünf Stellen im Code und bleibt unberührt, Details in
[Entscheidungen M0](entscheidungen_und_offene_fragen.md). Offen sind außerdem die Quelle für
Palleduhn-Kapitelverweise und E3 (Wer wählt das Preset?). Die Umlaute in den drei DS-Profilen
sind korrigiert. Die Umstellung der
Fakultätsrichtlinie-5.0-Regeln auf Palleduhn/DS ist noch nicht erfolgt, weil sie die
Institutionsprofile betrifft und die Quelle fehlt.
