# ThesisHounds – Weiterentwicklung des Gesamtkonzepts 2.0

Analysiere das bestehende ThesisHounds-Gesamtkonzept sowie, sofern verfügbar, das vollständige Repository, die Architektur, die bestehenden KI-Agenten, den DHBW-Kriterienkatalog und die bisherigen Workflow-Definitionen.

Ziel ist es, das bestehende System nicht vollständig neu zu entwickeln, sondern es zu einem intelligenten, evidenzbasierten, methodenadaptiven und wissenschaftlich validierbaren Assistenzsystem weiterzuentwickeln.

## 1. Bestehende Grundprinzipien beibehalten

Folgende Architekturentscheidungen müssen erhalten bleiben:

- Human-First mit unabhängiger menschlicher Erstbewertung.
- Serverseitig erzwungenes Embargo der KI-Ergebnisse.
- Trennung zwischen standardisiertem Bewertungsframework (Schicht 1) und qualitativer wissenschaftlicher Tiefenanalyse (Schicht 2).
- DHBW-Kriterienkatalog mit 4 Blöcken, 18 Kriterien und 126 Prüffragen.
- Berücksichtigung unterschiedlicher Anforderungen für PA1, PA2 und BA.
- Lokale Verarbeitung und datenschutzorientierte Architektur.
- Deterministische Prüfungen, wo immer diese möglich sind.
- Versioniertes Human Decision Ledger.
- MANUAL_ONLY-Modus.
- Ausschließliche Bewertungshoheit und Notenvergabe durch den Menschen.

## 2. Scientific Evidence Graph einführen

Entwickle eine zentrale, strukturierte wissenschaftliche Wissensbasis, die sämtliche Prüfmodule gemeinsam nutzen können.

Verknüpfe insbesondere:

- Problemstellung, Forschungsfragen und Hypothesen.
- Methoden, Datensätze und Untersuchungsschritte.
- Wissenschaftliche Aussagen und zugehörige Belege.
- Tabellen, Abbildungen und Ergebnisse.
- Literaturquellen und zitierte Aussagen.
- Limitationen, Diskussion und Schlussfolgerungen.
- DHBW-Kriterien und zugehörige Prüfbefunde.

Vermeide redundante Extraktionen durch unterschiedliche Agenten. Jede Beziehung muss nachvollziehbar sein und auf überprüfbaren Fundstellen beruhen.

Prüfe zunächst, ob ein typisiertes relationales Datenmodell ausreicht, bevor zusätzliche Graphdatenbanken eingeführt werden.

## 3. Bewertungsframework verbessern

Entwickle die 126 Prüffragen weiter, ohne den zugrunde liegenden DHBW-Maßstab eigenmächtig zu verändern.

Unterscheide zwischen:

- Existenzprüfung: Ist ein geforderter Bestandteil vorhanden?
- Qualitätsprüfung: Wie angemessen ist dessen wissenschaftliche Ausgestaltung?
- Konsistenzprüfung: Passt dieser Bestandteil zum restlichen wissenschaftlichen Vorgehen?

Erweitere das Antwortschema um:

- Erfüllt
- Teilweise erfüllt
- Nicht erfüllt
- Widersprüchlich
- Unklar
- Nicht anwendbar
- Nicht prüfbar

Behandle fehlende Belege nicht automatisch als Nichterfüllung. Unterscheide zwischen tatsächlich fehlenden Informationen, unzureichender Dokumentextraktion und erfolgloser Suche.

Starre Schwellenwerte, Literaturquoten, Umfangsvorgaben und K.o.-Kriterien müssen konfigurierbar, fachlich begründet und durch die zuständigen Stakeholder bestätigt sein.

## 4. Adaptive Review Orchestrator entwickeln

Führe eine zentrale Steuerungsinstanz ein, die anhand des Dokumentprofils entscheidet, welche Prüfmodule notwendig sind.

Der Orchestrator soll:

- Pflichtprüfungen zuverlässig ausführen.
- Angewandte Forschungsmethoden erkennen.
- Fachspezifische Prüfmodule aktivieren.
- Widersprüche und Prüfungslücken erkennen.
- Gezielte Nachprüfungen auslösen.
- Tokenverbrauch, Laufzeit und Ressourcen steuern.
- Die Vollständigkeit des Prüfprozesses dokumentieren.
- Unnötige Agentenaufrufe vermeiden.

Der Orchestrator darf selbst keine wissenschaftliche Bewertung oder Note vergeben.

## 5. Wissenschaftliche Tiefenanalyse erweitern

Behalte die vier bestehenden Prüfspuren Argumentation, Methodik, Literatur sowie Qualität und Balance bei.

Integriere zusätzlich folgende Fähigkeiten, vorzugsweise als spezialisierte Module innerhalb bestehender Agenten:

- Research Alignment: Konsistenz zwischen Forschungsfrage, Methodik, Ergebnissen und Fazit.
- Reproduzierbarkeitsprüfung: Nachvollziehbarkeit der Untersuchung und ihrer Durchführung.
- Citation Integrity: Inhaltliche Übereinstimmung zwischen zitierter Aussage und Originalquelle, sofern verfügbar.
- Cross-Finding Consistency: Erkennung widersprüchlicher und redundanter Befunde.
- Multimodale Analyse: Prüfung von Tabellen, Diagrammen, Formeln und Architekturzeichnungen.
- Scientific Contribution: Analyse des beanspruchten wissenschaftlichen und praktischen Beitrags.
- Validitätsprüfung: Interne und externe Validität, Verzerrungen und alternative Erklärungen.
- Kritische Reflexion: Angemessenheit der Limitationen und Reichweite der Schlussfolgerungen.

Vermeide unnötige Agentenvermehrung. Optimiere nach Fähigkeiten, wissenschaftlichem Mehrwert, Zuverlässigkeit und Ressourcenverbrauch.

## 6. Methodik-Motor ausbauen

Entwickle ein erweiterbares, versioniertes Methodenframework mit eigenen Prüfprofilen für beispielsweise:

- Machine Learning und Data Science
- Experteninterviews
- Quantitative Umfragen
- Qualitative Inhaltsanalyse
- Systematische Literaturreviews
- Design Science Research
- Fallstudien
- Experimente
- Nutzwertanalysen
- Softwareentwicklung und Prototyping
- Mixed Methods

Jedes Methodenprofil soll Voraussetzungen, wissenschaftliche Qualitätsmerkmale, typische Fehler, erforderliche Belege, Ausnahmen und wissenschaftliche Referenzen enthalten.

Unterscheide zwischen erwähnten, geplanten, tatsächlich angewandten, teilweise umgesetzten, kombinierten und implizit angewandten Methoden.

Prüfe nicht nur, ob eine Methode korrekt beschrieben wurde, sondern insbesondere, ob ihre Auswahl, Anwendung und Interpretation wissenschaftlich angemessen sind.

## 7. Unified Finding Contract einführen

Definiere ein einheitliches, maschinenlesbares Datenmodell für sämtliche KI-Befunde.

Jeder Befund soll mindestens enthalten:

- Eindeutige Befund-ID.
- Zugehöriges DHBW-Kriterium.
- Verantwortliches Prüfmodul.
- Befundbeschreibung.
- Primärbelege mit exakten Fundstellen.
- Mögliche Gegenbelege.
- Wissenschaftliche Begründung.
- Potenzielle Auswirkungen.
- Wissenschaftliche Relevanz.
- Belegsicherheit und Unsicherheiten.
- Anwendbarkeit.
- Verifikationsstatus.
- Beziehungen zu anderen Befunden.
- Modell-, Prompt-, Dokument- und Katalogversion.
- Gegebenenfalls eine geeignete Kolloquiumsfrage.

Trenne wissenschaftliche Relevanz strikt von Belegsicherheit. Unsichere Befunde dürfen niemals als gesicherte wissenschaftliche Fehler dargestellt werden.

## 8. Qualitätsfilter weiterentwickeln

Erweitere den bisherigen 3-Stufen-Filter zu einer logisch getrennten, fünfstufigen Verifikationspipeline:

1. Deterministische Verifikation: Zitate, Seitenzahlen, Berechnungen und Quellenidentitäten.
2. Semantische Verifikation: Prüfen, ob ein Beleg die konkrete Interpretation tatsächlich unterstützt.
3. Adversariale Gegenprüfung: Aktive Suche nach Gegenbelegen, Fehlinterpretationen und alternativen Erklärungen.
4. Relevanz-, Konflikt- und Redundanzprüfung: Zusammenführen mehrfach erkannter Probleme und Sichtbarmachen von Widersprüchen.
5. Wissenschaftliche Synthese: Perspektiven-Panel, priorisierte Befunde und gezielte Kolloquiumsfragen.

Die Zustimmung mehrerer KI-Modelle oder Personas darf nicht mit einem wissenschaftlichen Wahrheitsnachweis gleichgesetzt werden.

Erhalte Dissens und Unsicherheit ausdrücklich. Vermeide erzwungenen Konsens.

## 9. Wissenschaftliche Referenzbibliothek integrieren

Entwickle eine kontrollierte, versionierte Scientific Reference Library mit:

- Wissenschaftlicher Methodenliteratur.
- Fachspezifischen Grundlagenwerken.
- Wissenschaftlichen Qualitätsstandards.
- Hochschulvorgaben.
- Freigegebenen Referenzquellen.

Unterscheide eindeutig zwischen Informationen aus der zu prüfenden Arbeit und externem wissenschaftlichem Referenzwissen.

Externe Literaturrecherchen dürfen ausschließlich unter Einhaltung der Datenschutz- und Freigabeanforderungen erfolgen.

Bewerte Literatur nicht pauschal anhand ihres Alters oder ihrer Menge, sondern hinsichtlich wissenschaftlicher Qualität, Relevanz, Aktualitätsbedarf und inhaltlicher Verwendung.

## 10. Gutachter-Cockpit optimieren

Entwickle das bestehende Cockpit zu einer evidenzbasierten wissenschaftlichen Arbeitsumgebung weiter.

Integriere:

- PDF-Viewer mit direkt markierten Fundstellen.
- Gegenüberstellung von Belegen und Gegenbelegen.
- Priorisierte wissenschaftliche Befunde.
- Stärken, Schwächen und offene Fragen.
- Abweichungen zwischen menschlicher Erstbewertung und KI-Befunden.
- Wissenschaftliche Beziehungs- und Argumentationskarten.
- Abdeckungsmatrix aller Kriterien.
- Methodikspezifische Prüfberichte.
- Literaturprüfung.
- Gezielte Kolloquiumsfragen.
- Transparente Darstellung nicht prüfbarer Aspekte.
- Versionierte menschliche Entscheidungen.
- Nachvollziehbare Gutachtenentwürfe.

Vermeide Automation Bias durch voreingestellte KI-Urteile, automatische Notenvorschläge oder unangemessen dominante Warnungen.

Zeige zunächst die Evidenz und erst anschließend gegebenenfalls freigegebene Bewertungstendenzen.

## 11. Evaluation Engine entwickeln

Entwickle eine eigenständige wissenschaftliche Evaluationsebene für ThesisHounds.

Diese soll unter anderem messen:

- Precision und Recall.
- False Positives und False Negatives.
- Beleg- und Zitiergenauigkeit.
- Semantische Interpretationsgenauigkeit.
- Wissenschaftliche Prüfungstiefe.
- Kriterienabdeckung.
- Stabilität über mehrere Durchläufe.
- Übereinstimmung mit unabhängigen Fachgutachtern.
- Automation Bias und Fairness.
- Tatsächliche Zeitersparnis.
- Laufzeit und Ressourcenverbrauch.

Erstelle ein Konzept für einen Referenzdatensatz aus freigegebenen wissenschaftlichen Arbeiten unterschiedlicher Qualität, Studiengänge und Methoden.

Ergänze gezielt synthetische Testfälle mit bekannten methodischen Fehlern, Zahlenwidersprüchen, falschen Zitaten und Prompt-Injections.

Führe Regressionstests bei Änderungen an Modellen, Prompts, Agenten und Kriterienkatalogen ein.

Definiere messbare Akzeptanzkriterien, bevor das System produktiv eingesetzt wird.

## 12. Sicherheit und technische Architektur verbessern

Prüfe und ergänze:

- Rollen- und Berechtigungsmanagement.
- Datenschutz und Datenminimierung.
- Dokumentenisolierung.
- Verschlüsselung.
- Aufbewahrungs- und Löschkonzepte.
- Prompt-Injection-Schutz.
- Embargo-Schutz einschließlich Logs, Caches und Exporten.
- Kontrollierte externe Datenübertragung.
- Modell- und Prompt-Versionierung.
- Fehlerbehandlung und Wiederanlauf.
- Idempotenz und reproduzierbare Zustandsübergänge.
- Monitoring und Ressourcenmanagement.
- Qualitätssicherung der PDF-Extraktion.
- Kontrollierte Teilresultate bei Ausfall einzelner Prüfmodule.

Nutze bestehende Repository-Komponenten, sofern sie geeignet sind. Vermeide Overengineering, redundante Infrastruktur und unnötige Frameworks.

## 13. Erwartetes Ergebnis

Erstelle auf dieser Grundlage ein vollständig konsolidiertes ThesisHounds-2.0-Gesamtkonzept mit:

1. Kritischer Analyse des bisherigen Konzepts.
2. Überarbeiteter Gesamtarchitektur.
3. Vollständigem End-to-End-Workflow.
4. Mehrstufigen Workflow-Diagrammen mit unterschiedlichen Detailebenen.
5. Beschreibung aller Agenten, Module und Verantwortlichkeiten.
6. Datenmodellen und Schnittstellen.
7. Eingabe- und Ausgabedefinitionen aller Verarbeitungsschritte.
8. Entscheidungs-, Verifikations- und Eskalationslogik.
9. Technischer Zuordnung zum bestehenden Repository.
10. Wissenschaftlichem Evaluationskonzept.
11. Priorisierter Implementierungsroadmap.
12. Offenen Fragen und notwendigen Stakeholder-Entscheidungen.
13. Risiken, Zielkonflikten und Architekturentscheidungen.
14. Einem überarbeiteten interaktiven HTML-Gesamtworkflow mit Drilldowns, Beispielen, Präsentationsmodus und technischer Detailansicht.

Unterscheide bei sämtlichen Komponenten eindeutig zwischen:

- Bereits implementiert.
- Vorhanden, aber anzupassen.
- Neu zu entwickeln.
- Optionaler Erweiterung.
- Fachlich oder organisatorisch noch freizugeben.

Behaupte keine vorhandenen Implementierungen, wissenschaftlichen Validierungen oder Leistungswerte, die nicht nachgewiesen wurden.

Hinterfrage alle bisherigen und neu vorgeschlagenen Architekturentscheidungen kritisch. Übernimm keine Erweiterung allein deshalb, weil sie in diesem Prompt genannt wird. Begründe ihren Mehrwert, ihre Notwendigkeit und ihre Auswirkungen auf das Gesamtsystem.

**Übergeordnetes Ziel:**

ThesisHounds soll sich von einer Sammlung einzelner KI-Prüfagenten zu einem vernetzten wissenschaftlichen Analysesystem entwickeln, das wissenschaftliche Arbeiten strukturiert versteht, Zusammenhänge erkennt, methodenspezifisch prüft, Befunde evidenzbasiert absichert und menschliche Gutachter bei ihrer unabhängigen Entscheidungsfindung unterstützt.

Dabei gilt stets:

**Wissenschaftliche Qualität vor Agentenanzahl. Evidenz vor KI-Konsens. Nachvollziehbarkeit vor Automatisierung. Menschliche Entscheidungshoheit vor algorithmischer Bewertung.**