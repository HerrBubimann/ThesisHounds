# ThesisHounds einfach erklärt

Stand: 13.12.2026. ThesisHounds unterstützt Menschen beim Prüfen wissenschaftlicher
Arbeiten. Es ist eine lokale Entwicklungsdemo, kein freigegebenes Prüfungs- oder Notensystem.

## So arbeitet man damit

Zuerst liest und beurteilt die Gutachterin oder der Gutachter die Arbeit selbst.
Die KI kann unabhängig davon prüfen, erhält aber keine menschliche Erstbewertung.
Ihre Ergebnisse bleiben verborgen, bis beide Bewertungen vollständig vorliegen
und der Mensch den Vergleich ausdrücklich öffnet.

Danach zeigt ThesisHounds Originalbelege, Gegenbelege, offene Fragen und Grenzen
der Prüfung. Unterschiede zur eigenen Erstbewertung können bewusst eingeblendet
werden. Der Mensch entscheidet, welche Aussagen in den Gutachtenentwurf gehören,
und schließt ihn selbst ab. Eine Note vergibt ausschließlich der Mensch.

Bei `MANUAL_ONLY` entfallen KI-Aufträge und Modellaufrufe vollständig. Das ist ein
gleichwertiger Weg zur menschlichen Schlussentscheidung und zum Entwurf.

## Was ein Beleg bedeutet

Der gemeinsame Evidenzgraph verbindet Textstellen und wissenschaftliche
Befundvorschläge mit einem bestimmten Dokumentstand. Ein exakter Zitatfund zeigt,
wo etwas steht. Er beweist noch nicht, dass die Interpretation richtig ist.
Widersprüche und Unsicherheit werden deshalb erhalten.

Die Prüfverantwortlichkeiten V1–V5 umfassen Ankerprüfung, Bedeutung, Gegenprüfung,
Konflikte/Dubletten und eine Zusammenstellung bestehender Befunde. Die Stufen sind
keine Pflicht zu fünf Modellaufrufen und kein Mehrheitsvotum über wissenschaftliche Wahrheit.

## Was derzeit möglich ist

Die Demo nutzt synthetische Daten und Mock-Inferenz. Gesonderte Piloten können
geprüfte öffentliche Dokumente und lokale Modelle verwenden. Der DHBW-Katalog
mit 126 Fragen und die elf Methodenprofile sind weiterhin Entwürfe. Die Fragen
werden als menschlich erforderlich oder bis zur Freigabe gesperrt ausgewiesen.
Die ausführbare Demo verwendet eigene Beispielprofile.

Fälle und Sitzungsentwürfe sind flüchtig. Ein Backendneustart verliert den Fall;
Hashes ersetzen kein dauerhaftes Archiv. Vertrauliche Arbeiten, Hochschul-SSO,
vollständige Fall-Recovery und wissenschaftliche Produktivfreigabe fehlen.

[Bedienablauf](docs/frontend/review_workflow.md) ·
[Funktionsstand](docs/architecture/implementation_status.md) ·
[Offene Entscheidungen](docs/stakeholders/open_questions.md).
