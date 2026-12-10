# KI-Agenten: qualitative Bewertungsschicht (Konzept)

Stand 10.12.2026 · **Entwurf, nicht von den Stakeholdern freigegeben**

Dieser Ordner beschreibt die zweite Bewertungsschicht von ThesisHounds. Die Prüf-Checkliste (Bewertungsframework, nicht in diesem Repository) bleibt das reproduzierbare Fundament (Schicht 1). Darüber legen zehn KI-Agenten eine qualitative Schicht (Schicht 2): Sie suchen selbstständig nach Schwächen, Lücken und Stärken, belegen jeden Befund mit einer Textstelle und bleiben verdeckt, bis die Gutachter:in ihre Erstbewertung freigegeben hat.

## Inhalt

| Datei | Inhalt |
| --- | --- |
| [agenten_pitch.html](agenten_pitch.html) | Pitch-Seite: Problem, Lösung in zwei Schichten, klickbares Flowchart, Steckbriefe aller Agenten, Beispiel-Cockpit mit dem Ergebnis für die Gutachter:in, Leitplanken, Nutzen, Fahrplan |
| [agenten_flowchart.html](agenten_flowchart.html) | Reines Flussdiagramm mit Schwimmbahnen (Gutachter:in, ThesisHounds lokal, externe Literaturdatenbank), Entscheidungen, Datenflüssen und Steckbrief je Station |
| [claim_tracing_konzept.md](claim_tracing_konzept.md) | Ausgearbeitetes Konzept für den Agenten Claim-Tracing |

Beide HTML-Seiten sind eigenständig und lassen sich direkt im Browser öffnen.

## Die zehn Agenten

| Agent | Herkunft | Bereich |
| --- | --- | --- |
| Sachliche Analyse | Dozent | Argumentation |
| Pflichtliteratur | Dozent | Literatur |
| Literatur-Aktualität | Dozent | Literatur |
| Claim-Tracing | neu | Argumentation |
| Methoden-Advocatus-Diaboli | neu | Argumentation |
| Gegenpositionen | neu | Literatur |
| Zahlen-Konsistenz | neu | Qualität |
| Stärken-Agent | neu | Qualität |
| Perspektiven-Panel | neu | Synthese |
| Kolloquiums-Fragen | neu | Ausgabe |

Dazu kommen die Systemstationen Aufbereitung, Schutzschicht, Verifier, Gutachten-Bericht und Freigabe-Tor.

## Hinweise

- Alle Beispiele und Zahlen in den Dateien sind synthetisch.
- Die Literatur-Agenten brauchen Zugriff auf öffentliche Literaturdatenbanken (z. B. OpenAlex, Crossref). Nach außen gehen nur Suchbegriffe und Titel öffentlicher Werke, nie Text der Arbeit. Diese Anbindung widerspricht der aktuellen Regel „keine externen Dienste“ und braucht eine ausdrückliche Freigabe.
- Die HTML-Seiten laden Schriften von Google Fonts. Ohne Internetzugang fallen sie auf Systemschriften zurück.
