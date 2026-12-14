# Aktueller Projektstand und nächste sinnvolle Schritte

Technischer Stand: 10.12.2026. ThesisHounds unterstützt Menschen bei einer unabhängigen
Zweitbegutachtung von PA1, PA2 und Bachelorarbeiten. Der Hauptpfad bleibt
`AssessmentWorkflow` mit FastAPI als Entscheidungsinstanz und Streamlit als Oberfläche.
Der LangGraph-Pfad ist ein getrennt gekennzeichnetes Experiment. Eine weitere
Orchestrierungsplattform oder ein zusätzlicher Pflichtparser würde den aktuellen
Use Case ohne belegten Zusatznutzen komplizierter machen.

## Bedienbarer Ablauf

1. Zulässiges Testdokument, passenden Katalog, Studiengang und Jahrgang bestätigen.
2. Dokument lesen. Bei Bedarf das gebundene Kriterienverständnis und die freigegebenen
   Erwartungen anzeigen; methodische Empfehlungen bleiben ausdrücklich unverbindlich.
3. Eigene Erstbewertung verfassen. Beurteilbarkeit je Kriterium angeben: anwendbar,
   nicht anwendbar oder nicht ausreichend beurteilbar. Die letzten beiden Zustände
   führen zur Enthaltung und benötigen eine eigene Begründung.
4. Entwurf bei Bedarf in der Sitzung speichern. Seiten-/Kapitelreferenzen und
   Beurteilbarkeit bleiben beim Zurückkehren erhalten. Es gibt keine dauerhafte Akte.
5. Unabhängige KI-Analyse ausführen. Bis zur Freigabe beider Bewertungen bleiben ihre
   Inhalte verborgen. Die Kriterienansicht öffnet keinen Vergleichs-/KI-Endpunkt.
6. Originalbelege prüfen, Unterschiede diskutieren, einzelne KI-Befunde übernehmen,
   korrigieren oder vollständig ablehnen; dann menschlich entscheiden und finalisieren.

## Verbesserungen aus dem aktuellen Projektabgleich

| Problem im bisherigen Ablauf | Umsetzung | Nachweisgrenze |
|---|---|---|
| Freigegebene Interpretationen nur in später Provenienz, nicht vor Erstbewertung lesbar | zugewiesener Leseendpunkt und zuschaltbare Kriterien-/Erwartungsansicht; identischer eingefrorener Kontext | keine KI-Befunde oder Kalibrierungsbeispiele vorab |
| Nichtanwendbarkeit im Schema, aber kein ausdrücklicher Formularweg | Auswahl plus serverseitiger Konsistenzvertrag; keine negative Bewertung bei fehlender Beurteilbarkeit | Menschen müssen die fachliche Nichtanwendbarkeit begründen |
| gespeicherte Seiten-/Kapitelreferenzen nach Widget-Neuaufbau verloren | Wiederherstellung zusammen mit den anderen Entwurfsfeldern und Importwerten | Sitzungsspeicher, keine Wiederanlaufgarantie |
| Ankerfreitext konnte über Kriterieninterpretationen in ankerfreie Bedingungen gelangen | nur passende Anker-IDs zulässig; IDs und Beispiele in ankerfreien Projektionen entfernt | eine fachliche Freigabeprüfung bleibt erforderlich |
| vollständige Kontextvalidierung für jedes Kriterium/Ergänzung wiederholt | einmalige Validierung und reine Projektion innerhalb eines Reviewaufrufs | keine Sicherheitsentscheidung über Requests hinweg gecacht |
| beschädigte Kontextdatei konnte einen Labvergleich unstrukturiert abbrechen | jede Bedingung erhält einen sicheren Fehlerstatus ohne Inferenz/Fehlertextleck | fehlerhafte Konfiguration wird nicht ignoriert |
| sehr große Kontexte konnten freigegeben, aber später nicht gelesen werden | Größenprüfung des tatsächlichen Speicherformats vor Schreiben | keine Änderung der Modellkontextgrenzen |
| 152 verstreute Markdown-Dateien mit verschiedenen historischen Ständen | Einordnung je Datei, zentraler Wegweiser und automatische lokale Link-/Ankerprüfung im bestehenden CI-Gate | Recherche-, Rechts- und Messzeitpunkte werden nicht rückdatiert |

Die Laufzeitänderung spart wiederholte Vollvalidierungen pro Review; daraus folgt
kein behaupteter LLM-Durchsatz- oder GPU-Geschwindigkeitsgewinn. Kleine Modelle müssen
weiterhin den vollständigen fixen Prompt inklusive aktiver Interpretation aufnehmen
können. Bei zu kleinem Kontextbudget wird geschlossen abgebrochen, nicht still gekürzt.

## Zulässiger Betrieb und Belege

Standard bleibt die servereigene synthetische Mock-Demo. Registrierte, unabhängig
geprüfte öffentliche Testdateien können nur im gesondert zugelassenen lokalen Pilot
mit freigegebenen Modellartefakten verarbeitet werden. Keine vertraulichen Arbeiten,
externen Modellfallbacks oder aus privaten Dokumenten abgeleiteten Suchanfragen.

Die tatsächlichen aktuellen Prüfzahlen stehen ausschließlich in
[Validierung](validation.md). Historische Berichte behalten Zahlen und Messzeitpunkt.
Mock-/HTTP-Mocktests prüfen Softwareverträge; sie ersetzen keine echte Inferenz,
Expertenstudie, Hochschulfreigabe oder Host-/Egressabnahme.

## Priorisierter weiterer Ausbau

1. Offizielle Originalkataloge, verantwortliche Fachfreigaben und passende Erwartungen
   beschaffen. Keine Unterschiede zwischen PA1, PA2 und BA erfinden.
2. Wenige freigegebene deutschsprachige Fälle mit mehreren unabhängigen Gutachtern
   und getrennten Kalibrierungs-/Testdaten aufbauen. Zwei bis drei feste Varianten
   vergleichen; korrekte zusätzliche Befunde und Prüfaufwand getrennt messen.
3. Einen lokalen Modellpfad mit geprüften Artefakten auf dem Zielhost tatsächlich
   abnehmen; Kontextkapazität und fachliche Qualität vor Modellvielfalt priorisieren.
4. Vor echten Prüfungsdaten Identität, dauerhafte Akte, Aufbewahrung, Backup und
   produktive Netz-/Parserisolation fachlich und institutionell abnehmen.
5. Docling/OCR, Repositoryprüfer und weitere Frameworks nur bei einem konkret
   gemessenen Problem weiterverfolgen. Der aktuelle Stand installiert sie nicht.

## Dokumentations- und Prüfweg

[Dokumentationswegweiser](README.md) · [Professorenabgleich](requirements/professor_brainstorming_traceability.md) ·
[Kriterienverständnis](architecture/rubric_understanding.md) ·
[Frameworkentscheidungen](research/framework_comparison.md) ·
[Produktionsblocker](security/production_readiness.md).

Lokale Dokumentationsprüfung ohne Netzwerk:

```powershell
.venv/Scripts/python.exe infrastructure/scripts/check_documentation.py
```

Die Prüfung läuft außerdem über `run_ci.py lint` / `make lint` im bestehenden
Code-Quality-Job. Sie prüft projektverwaltete Markdown-Dateien, interne Dateiziele
und Abschnittsanker; Codebeispiele und HTML-Kommentare sind keine Live-Links.
Externe URLs, installierte Pakete und generierte Reports werden nicht als neue Quellen
abgerufen. Ein fehlendes Git-Inventar führt zum Fehlschlag statt zu einem leeren Erfolg.
