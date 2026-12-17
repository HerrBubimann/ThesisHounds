# DHBW-Kriterienkatalog: Struktur und Freigabestatus

Stand: 17.12.2026 (Katalog `0.3.0-entwurf`). **Entwurf, nicht stakeholder-freigegeben.** Einzige gepflegte
Definition der Kriterien, Fragen, IDs und historischen Regelentwürfe ist
[thesishounds_kriterienkatalog.yaml](thesishounds_kriterienkatalog.yaml).
Diese Anleitung führt keine zweite Kopie aller 126 Fragen.

## Umfang und ausführbarer Stand

| Block | Kriterien |
|---|---|
| 1 Themenerfassung und Strukturierung | 1.1–1.4 |
| 2 Themenbearbeitung | 2.1–2.6 |
| 3 Quellenauswahl und Quellenauswertung | 3.1–3.3 |
| 4 Formale Aspekte | 4.1–4.5 |

4 Blöcke, 18 Kriterien und 126 Fragen bleiben mit bestehenden IDs erhalten.
Die Methodenverteilung beträgt 20 REGEL, 19 KI+REGEL, 74 KI und 13 MENSCH
(4.3-E2 wechselte laut W3 von KI zu KI+REGEL, Anweisung vom 17.12.2026).
PA1/PA2/BA-Typzuordnungen bleiben im YAML, nicht in einem getrennten Regelwerk.

`ScientificCatalog` führt 13 Fragen als HUMAN_REQUIRED und 113 als BLOCKED_APPROVAL.
Ein Executor für die 113 automatisierbaren Fragen existiert hinter dem Flag
`ENABLE_S1_EXECUTOR` (Default aus), ohne offizielle Freigabe der Regeln. Die Demo
verwendet eigene Beispielprofile. Ein Prüffragen-Inventar ist keine abgeschlossene
fachliche Prüfung. Ab 0.3.0 trägt jede Frage ein `pruefaspekt`; hinzu kommen
`nicht_pruefbar_gruende`, `relevance_rules`, `presets` und `palleduhn_deltas`
(Details: [DHBW-Katalog und Schicht 1](../docs/dhbw_und_katalog.md)).

## Antwortvertrag

| Zustand | Bedeutung |
|---|---|
| FULFILLED | Mit prüfbarem Primärbeleg erfüllt |
| PARTIAL | Begründet teilweise erfüllt, mit Primärbeleg |
| NOT_FULFILLED | Begründete negative Feststellung bei ausreichender Extraktion und dokumentierter Suchabdeckung/Regel |
| CONTRADICTORY | Primär- und Gegenbelege bleiben erhalten |
| UNCLEAR | Erfolglose Suche oder unsichere Interpretation; keine automatische Nichterfüllung |
| NOT_APPLICABLE | Belegte Ausnahme, Regelversion und Begründung erforderlich |
| NOT_VERIFIABLE | Extraktion/Originalquelle reichen für die Prüfung nicht aus |

Existenz, Qualität und Konsistenz sind Dimensionen bestehender Fragen, keine neuen
offiziellen Kriterien. MENSCH-Fragen werden nicht als KI-Antworten erzeugt.
Die alten Werte bleiben unter `legacy_antworten` nachvollziehbar und erfordern
erneute Prüfung; sieben Zustände dürfen nicht still in Ja/Nein-Aggregation eingehen.

## Regeln und offene Freigaben

Im YAML enthaltene Tendenzen, Gewichte, Quoten, Stufenbeschreibungen, K.o.-Auslöser
und Punkteumrechnung sind deaktivierte Entwürfe. Sie erzeugen keine KI-Note.
Welche Originalfassung des Gutachtenbogens und welche Arbeitstyp-/Jahrgangsvorgaben
verbindlich sind, ist fachlich zu bestätigen. OF-01 bis OF-14 bleiben offen und
werden nicht durch technische Tests geschlossen.

[Offene Entscheidungen](../docs/stakeholders/open_questions.md) ·
[Profilfreigabe](../docs/dhbw/assessment_profiles.md) ·
[Anforderungen und Tests](../docs/requirements/traceability.md).

## Validierung

`validate_katalog.py` prüft Katalogstruktur und kann mit tatsächlich vorhandenem
Original-PDF einen Bogenabgleich ausführen. Dafür lautet das Kommando:

```powershell
python Prüffragen/validate_katalog.py Prüffragen/thesishounds_kriterienkatalog.yaml <Original-Gutachtenbogen.pdf>
```

Mit `--nur-intern` läuft nur die interne Stimmigkeitsprüfung (S1 bis S25) ohne PDF; CI
nutzt diesen Modus. Ohne dieses Original wird kein erfolgreicher Bogenabgleich behauptet. Automatisierte
Vertragstests prüfen Identität, Frageanzahl, Methodenverteilung, Arbeitstypen und
menschliche Disposition. Aktuelle Gesamtnachweise: [Validierung](../docs/validation.md).
