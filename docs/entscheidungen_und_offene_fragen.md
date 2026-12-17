# Entscheidungen und offene Fragen: Schicht 1 (Meilenstein M0)

Stand: 17.12.2026. Abstimmungsgrundlage für P1, P4 und P5. **Jede Entscheidung unten ist ein
Vorschlag mit einem im Code umgesetzten Default. Eine Zustimmung der Beteiligten liegt nicht vor.**
Das Briefing Schicht 1 ist im Repository nicht enthalten, deshalb kann dort nichts abgehakt
werden; der Stand steht nur hier. Fachliche Freigaben verwaltet weiter die
[gemeinsame Entscheidungsliste](stakeholders/open_questions.md). Technische Details:
[DHBW-Katalog und Schicht 1](dhbw_und_katalog.md).

## Schnittstellen

### S1: Presets (P1, P5)

| Punkt | Stand |
|---|---|
| Preset-IDs | `neutral` (Default), `palleduhn_2026`, `individuell` (Katalog `presets`) |
| Gesteuerte „?“-Optionen | `zitierstil`, `anfuehrungszeichen`, `bildrahmen` (eigene Bezeichnungen, Status offen, Kapitelverweise fehlen) |
| Optionswerte | `AUS`, `DURCHGAENGIG`, `STRENG`, `GUTACHTER` |
| Neutral | alle Optionen `DURCHGAENGIG` (nur Einheitlichkeit) |
| individuell | alle Optionen `GUTACHTER`; wie die Gutachter:in sie setzt, ist offen (E3) |
| Befundflag | `UnifiedFinding.preset_only`: Relevanz immer LOW, nie in der Standardregel |
| Bindung | `supervisor_preset` am hash-gebundenen Fall-Snapshot, Default `neutral` |
| E3 | Wer wählt das Preset, wenn Gutachter:in und Betreuer:in verschieden sind? Offen |

Beispiel: `tests/fixtures/synthetic/s1_preset.json`.

### S2: research_core und Warncodes (P1)

`research_core` hat die Listen `problem`, `ziel`, `hauptfragen`, `teilfragen`, `abgrenzung`,
je Eintrag `page`, `start`, `end`, `quote` (Modell `ResearchCore`). Beispiel:
`tests/fixtures/synthetic/s1_research_core.json`.

| Warncode (P1) | Grund (`nicht_pruefbar_gruende`) | Wirkung |
|---|---|---|
| `EXTRACTION_UNRELIABLE`, `OCR_NOT_EXECUTED`, `TABLES_UNVERIFIED` | `EXTRACTION_UNRELIABLE` | alle Fragen nicht prüfbar |
| `CONTEXT_INCOMPLETE` | `CONTEXT_INCOMPLETE` | alle Fragen nicht prüfbar |
| `LOCKED_APPENDIX` | `LOCKED_APPENDIX` | nur Fragen mit Suchbereich Anhang |
| `LAYOUT_DATA_UNAVAILABLE` und die heutigen Freitextwarnungen | `LAYOUT_DATA_UNAVAILABLE` | nur Fragen, die Layout brauchen |
| (kein Code, Parameter offen) | `OPEN_PARAMETER` | Fragen mit offenem Parameter |

Weitere Gründe: `SOURCE_UNAVAILABLE`, `RULE_NOT_APPROVED`, `SERVICE_DISABLED`, `NO_HANDLER`.
„nicht prüfbar“ ist `NOT_VERIFIABLE` und nie „nein“. TODO(P1): endgültige Codeliste bestätigen.

### S3: Contracts und Gate (P4)

- Additive Felder am `UnifiedFinding`: `question_id`, `is_core_question`, `preset_only`
  (Defaults, bestehende Daten bleiben gültig). `quote_supports_claim` liefert P4 über
  `GateAnswer`. Mock: `tests/fixtures/synthetic/s1_finding_with_gate.json`.
- Relevanz: LOW, MEDIUM, HIGH (Katalog `relevance_rules`). Eine Stärke ist `kind=STRENGTH`
  mit Relevanz LOW. Einen eigenen Wert STRENGTH gibt es nicht.
- Modulnamen (`S1Module`): `s1.regel`, `s1.ki`, `s1.ki_regel`, `s1.palleduhn_stil`, `s1.preset`.
  Ergänzung dieser Umsetzung: `s1.vorpruefung` (Hinweise zu MENSCH-Fragen ohne Urteil).
- Gate-Rückgabe: `GateReport` je Frage (`PASSED`, `REJECTED`, `PENDING`). Die Standardregel
  zählt nur `PASSED`; alles andere gilt als unklar.

### MENSCH-Checkliste (P5)

`GET /api/v1/assessments/{id}/human-questions` liefert die 13 Fragen aus dem Katalog,
statischer Text ohne KI:

```json
{
  "work_type": "PA2",
  "catalog_version": "0.3.0-entwurf",
  "ai_answer_allowed": false,
  "questions": [
    {
      "question_id": "2.5-M1",
      "criterion_id": "2.5",
      "criterion_name": "Eigenständige Ansätze",
      "question": "Ist der Beitrag tatsächlich eigenständig, also nicht aus Quellen oder vom Praxispartner übernommen?",
      "not_applicable_if": "",
      "disposition": "HUMAN_REQUIRED",
      "ai_answer_allowed": false
    }
  ]
}
```

## Entscheidungen

| ID | Frage | Umgesetzter Default (Vorschlag) | Status |
|---|---|---|---|
| W1 | 7 oder 5 Antwortwerte? | Im Code bleiben 7 Zustände. Für Regel und Cockpit gilt die Abbildung `FULFILLED`→ja, `NOT_FULFILLED`→nein, `PARTIAL`/`CONTRADICTORY`/`UNCLEAR`→unklar, `NOT_APPLICABLE`→nicht anwendbar, `NOT_VERIFIABLE`→nicht prüfbar (`to_five_values`). | Zustimmung offen |
| W2 | Palleduhn-„!“-Prüfungen als Unterprüfungen oder neue Fragen? | Unterprüfungen. D01–D09 verweisen auf bestehende Frage-IDs, 126 bleibt stabil. Teilprüfungen sind separate Befunde ohne Regel-/Coverage-Eingang. Eigene Formulierungen mit Status `vorschlag`; Kapitelverweise und Originalquelle fehlen. | Zustimmung offen |
| W3 | 4.3-E2 auf KI+REGEL umstellen? | Ja, umgesetzt auf Anweisung vom 17.12.2026. Die Verteilung ist jetzt 20/19/74/13 (`catalog.py` und Katalogtest angepasst), 126 und 13 MENSCH bleiben. Handler zählt Schreibperspektiven; ein Wechsel bleibt UNCLEAR für den Menschen. | Umgesetzt, fachliche Bestätigung offen |
| W8 | Feldnamen in `UnifiedFinding` | `question_id`, `is_core_question`, `preset_only` | Zustimmung offen |
| W15 | Wer hebt das 6-Kriterien-Limit auf? | Nicht geändert. Das Limit steht in `AssessmentProfile.criteria` (`profile_registry.py:37`), `HumanReviewSubmission.criteria` (`schemas.py:57`), `document_store.py:100`, `rubric_understanding.py:91` und `schemas/domain.py:185`. Der Katalog hat 18 Kriterien. Der S1-Executor liest den Katalog und ist nicht betroffen, eine menschliche Erstbewertung aller 18 Kriterien wäre es. Die Änderung berührt die menschliche Erstbewertung und braucht eine Entscheidung der Verantwortlichen. | Offen, ohne Verantwortliche:n |

Weitere Punkte, die diese Umsetzung offen lässt: Quelle der Palleduhn-Kapitelverweise,
OF-01 bis OF-14 (Defaults aus, nur konfigurierbar), E1 bis E6 (im Repository nicht definiert).

D08: Die normale Prüfung auf konsistenten Zitierstil (4.5-K2) bleibt gezählt; der
strengere Preset-Sollvergleich wird separat als `preset_only`/LOW ausgegeben. Die
Textteildefinition ist als Vorschlag gesetzt und liefert nur Brutto-Messungen, keinen
gesicherten Netto-Umfang. Für Layoutdaten ist [P1-LAYOUT-01](stakeholders/open_questions.md#p1-layout-01-layout-extraktion)
als lokales Arbeitsticket erfasst. S1 und bisheriger KI-Lauf teilen das Fallbudget;
die Budgetzuteilung für einen vollständigen Lauf bleibt P3/P4 zur Abstimmung.
