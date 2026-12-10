# Limitations and outstanding prerequisites

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Kriterienvorbereitung und faire Enthaltung verbessern die Softwareverträge, belegen aber noch keinen fachlichen Nutzen. Reale Modelle, Expertenreferenzen, Host- und Hochschulfreigaben fehlen weiterhin.
<!-- /documentation-review -->

Implementierungsabgleich 28.11.2026: Die Grundgrenzen bleiben bestehen. Ergänzt sind
optionale freigabegebundene lokale Encoder, SQLite-/FTS5-Snapshots, CSL-/Sprachadapter,
methoden-/kontextgebundene Gutachterwerkzeuge und die neue Streamlit-Oberfläche.
Codepfad vorhanden ist nicht gleich Artefakt abgenommen oder fachliche Güte gemessen.
Aktuelle vorhandene Software-/Docker-/Browsernachweise: [validation.md](../validation.md).

## Advanced Review, 27.11.2026

Lokale Satz-/Kapitelretrievalheuristik mit Feature-Hash-Vektoren ist implementiert;
sie ersetzt keine evaluierte gelernte Embeddingsuche. Strukturelle Aspektkandidaten,
passende Zitate und Modellkonsens beweisen keine fachliche Beziehung oder Abwesenheit.
Pseudonymisierung betrifft nur explizite Header und schützt nicht vor Reidentifikation.
Adaptive Eskalationsregeln sind transparent, aber noch nicht fachlich kalibriert.
Mock-Fairness und Komponentenablation prüfen Software, keine tatsächliche Modellgüte.
Historischer Checkpoint: [Advanced Review](advanced_review_results.md).

Mit dem Professor zu klären: freizugebender Kriterien-/Jahrgangsstand und kritische
Befundarten; Referenzpassagen und Expertenadjudikation; erlaubte Identitätsmaskierung;
lokale Embedding-/Modellartefakte und Hardware; maximal sinnvolle Reviewbudgets;
Freigabe/Zweckbindung von Feedbackaggregation und einer Zeit-/Bias-Nutzungsstudie.
Keine dieser Entscheidungen wird durch einen grün getesteten Mock vorweggenommen.

Stand: 2026-11-26. Die Erweiterung liefert einen vollständig durchgängigen
synthetischen Engineering-MVP, kein empirisch validiertes Zweitgutachtersystem.

- Offizielle Detailkataloge, Palleduhn-/Gewichtungsgrundlagen und fachliche Freigaben
  fehlen. Die drei Beispielprofile mit maximal sechs Kriterien sind keine DHBW-Norm.
- Es liegen keine tatsächlich adjudizierten Expertenreferenzen oder echten lokalen
  Modellbenchmarks vor. Capability-Scores bleiben leer und das Routing manuell markiert.
- A–E vergleichen implementierte Ausführungspfade mit gemeinsamen Sicherheits-/
  Quote-Audits. Mehr Agenten oder Hersteller beweisen keinen Qualitätsgewinn.
  Die Legacy-A–D-Runs sind ein anderer historischer Versuchsaufbau.
- Adaptive Auswahl ist eine begrenzte Themenheuristik; sie kann notwendige Expertise
  übersehen oder unnötige Ergänzungen anfordern. Pflichtkriterien bleiben unabhängig.
- Modellverifikation kann korrelierte Fehler wiederholen. Gegenargumente und
  Unsicherheit bleiben erhalten; automatische Korrekturen oder Konsensnoten fehlen bewusst.
- Das Dokumentmodell strukturiert vorhandenen Text. Kein echter PDF-/OCR-/Bild-/
  Tabellen-/Formelparser wurde neu freigegeben. Textspannen beweisen keine Layouttreue.
- Bibliografische Snapshots können unvollständig/veraltet sein. DOI-/Zitatpräsenz
  beweist keine inhaltliche Unterstützung; Relevanz und Quellenqualität brauchen Experten.
- Messungen betreffen Softwarelaufzeit, strukturierte Outputs und Backendressourcen.
  Inferenz-GPU-Peaks, reale Tokenizer-/Hardwareprofile, legitime Tool-Calling-Leistung,
  Noten-/Punktkonsistenz und Zielhost-Datenabflussrisiken sind nicht gemessen.
- Die Pilotvariationen sind kein ausreichendes Biasexperiment. Stichprobe, Counter-
  balancing, statistische Auswertung, Expertenkonsens und Nutzenevaluation fehlen.
- Echte Arbeiten, freie KI-Diskussion, Hochschulbetrieb und produktive Mehrbenutzer-
  verarbeitung bleiben bis zu den vorhandenen technischen/organisatorischen Freigaben
  gesperrt. Die neue Software schafft keine Ausnahme vom Privacy Gate.
- GitHub Actions und aktiver Rulesetstatus müssen im Remote-Repository separat
  beobachtet werden. Lokale Tests belegen keine tatsächlich erzwungene Merge-Sperre.

Nächste wissenschaftliche Schritte: freigegebenen Katalog erhalten, Experten-
Adjudikationsprotokoll pilotieren, lokale Artefakte/Hardware festlegen, elf Capability-
Dimensionen real messen, Kandidaten ohne erfundene Werte vergleichen und anschließend
den kontrollierten A–E-Versuch sowie den Human-in-the-Loop-Nutzen empirisch untersuchen.
