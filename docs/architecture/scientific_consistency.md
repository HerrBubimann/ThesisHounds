# Wissenschaftliche Evidenz und Verifikation

Stand: 13.12.2026. Die Verarbeitung erweitert den bestehenden kriteriumsbezogenen
Zweitreview. Sie erfindet keine Hochschulkriterien oder fachlich gesicherten Tatsachen.

## Gemeinsame Grundlage

`build_graph` erzeugt aus Originaltext exakte versionierte Spans und Strukturkandidaten.
`enrich_graph` verarbeitet bereits vorhandene wissenschaftliche Claim-Ausgaben in
einer neuen Graphversion; es gibt dafür keine zweite Modell-Claim-Extraktion.
Dokumentreihenfolge ist OBSERVED, wissenschaftliche Relationen bleiben INFERRED.
Kapitelanker und leere Kandidatenlisten beweisen weder Inhaltsklasse noch Abwesenheit.

Die fachlichen Spuren umfassen Argumentation, Methodik, Literatur sowie Qualität/
Balance. Research Alignment verknüpft Frage, Methode, Ergebnisse und Fazit als
Kandidaten. Validität, Beitrag und Reproduzierbarkeit erzeugen begründete Rückfragen;
ohne geeignete Quellen entsteht kein globaler Neuheits- oder Wahrheitsnachweis.

## Claims, Beziehungen und Gegenbelege

`AIObservation.scientific_claims` unterscheidet Tatsachenbehauptung, Hypothese,
eigenes Ergebnis, Schlussfolgerung, methodische Annahme, Verallgemeinerung und
literaturbasierte Aussage. Pro Kriterium sind höchstens sechs Kandidaten mit
Originalstelle, Unterstützung, Gegenbelegen, Quellen-IDs und Begründung vorgesehen.
`update_evidence` prüft Fundstellen mit dem bestehenden Validator und lokalen Quellenchecks.

Beziehungen wie ALIGNED, POSSIBLE_CONTRADICTION, UNANSWERED oder
UNSUPPORTED_CONCLUSION bleiben Modellinterpretationen. Geerdete Beziehungen
brauchen unterschiedliche echte Spans und Aspekte; ein GROUNDED_PROPOSAL ist kein
bestätigter Kritikpunkt. Mehrdeutige Quellen-IDs werden nicht erfunden aufgelöst.

| Evidenzqualität im bestehenden Befund | Bedeutung |
|---|---|
| DIRECT_EVIDENCE / MULTIPLE_EVIDENCE | Ein oder mehrere passende Textbelege; Interpretation offen |
| INFERRED | Textlich geerdeter Beziehungsvorschlag |
| CONTRADICTORY | Passender Gegenbeleg, dessen Deutung weiter geprüft wird |
| INSUFFICIENT | Unzulängliche Belege, Kontext- oder Reviewkonflikt |
| NOT_ASSESSABLE | Im vorliegenden Kontext fachlich nicht beurteilbar |

Diese Qualität, der mechanische `evidence_status` und der wissenschaftliche
Verifikationsstatus sind getrennte Dimensionen. Die ursprüngliche Modellaussage
bleibt als Kandidat erhalten; menschliche Korrektur/Annotation überschreibt sie nicht.

## V1–V5 im wissenschaftlichen Output

`verification.scientific_review` projiziert die bestehenden Befunde auf Unified
Findings und protokolliert jede Verantwortung mit Eingabehash und Version.

| Stufe | Tatsächliche Verarbeitung | Aussagegrenze |
|---|---|---|
| V1 | Exakter Anker und Extraktionsqualität | Falscher/mehrdeutiger Anker INVALID; unzureichende Extraktion NOT_VERIFIABLE; Suche beweist keine semantische Absenz |
| V2 | Bedeutung anhand der vorhandenen Gegenprüfung | Kein eigener Wahrheitsbeweis; fehlende oder unsichere Prüfung bleibt UNRESOLVED |
| V3 | Begrenzter adversarialer Kontext-/Gegenbelegreview | Spätere Zustimmung entfernt früheren Dissens nicht; keine erzwungene Mehrheit |
| V4 | Exakte gleiche Typ-/Status-Dubletten gruppieren, Provenienz und Gegenbelege erhalten | Ähnliche Wörter/gleiche Seite beweisen keine gemeinsame Ursache; Konfliktkandidaten sichtbar |
| V5 | Extraktive Zusammenstellung vorhandener Befunde und Fragen | Keine neuen Tatsachen, keine KI-Note; unsichere Befunde als offene Fragen |

V2/V3 verwenden die vorhandene bounded Gegenprüfung, keine vorgetäuschten zusätzlichen
Modellaufrufe. Herstellerunterschied ist nur ein technisches Unabhängigkeitskriterium.
INVALID wird im neuen wissenschaftlichen Output nur im geschützten Prüfprotokoll
geführt; Legacy-Ansichten bleiben ausdrücklich gewarnte Kompatibilitätskandidaten.

## Zahlen und lokale Werkzeuge

`routine_checks.py:numerical_consistency` verwendet extrahierten Originaltext,
Decimal-Arithmetik, bekannte Einheiten und konservative Rundung. Metrikvergleiche
brauchen passende Experiment-/Modell-/Datensatz-/Splitangaben; erkannte abweichende
Seeds, Runs, Folds oder Aggregationsarten verhindern einen vorschnellen Konflikt.
Mehrdeutige Werte, Tabellen, Intervalle und unlesbare Objekte bleiben ungeprüfte
Kandidaten. Ein nicht gefundener Textanker bedeutet nicht, dass die Abbildung im Original fehlt.

Quellen-, Sprach-, Retrieval- und Zitierformatdienste sind lokale begrenzte
Prüfpfade. Optionale GROBID-, Embedding-, LanguageTool- und citeproc-Artefakte
brauchen eigene Freigaben; fehlende Dienste werden nicht als fachlicher Erfolg ausgegeben.
[Werkzeuge und Betrieb](../research/local_scientific_infrastructure.md).

[Verträge im Code](../../backend/app/assessments/contracts.py) ·
[Methodenplanung](semantic_adaptive_planning.md) · [Testnachweise](../validation.md).
