# Offizielle Mosbacher Quellen

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Die institutionellen Quellen bleiben Kandidaten bis zur bestätigten Gültigkeit. Ein freigegebener technischer Kriterienkontext macht eine unbestätigte Hochschulquelle nicht amtlich.
<!-- /documentation-review -->

Recherche: 26.11.2026 UTC; lokale Implementierung/Tests: 27.11.2026 Europe/Berlin.
Nur öffentliche Hochschulunterlagen wurden geöffnet. **Keine fachliche, rechtliche
oder organisatorische Hochschulfreigabe wurde erteilt.** Das Original der
Projekt-PowerPoint liegt nicht vor; Traceability basiert auf den übergebenen fünf Anforderungen.

| Originalquelle | Tatsächliche Prüfung | Anwendung im MVP |
|---|---|---|
| [DS/KI: Projekt- und Bachelorarbeiten](https://www.mosbach.dhbw.de/studium/studienangebot-bachelor/data-science-kuenstliche-intelligenz/projekt-und-bachelorarbeiten/) | HTML gelesen, Byteabruf und SHA-256; alle drei verlinkten ZIP-Pakete öffentlich abgerufen und alle PDF-/Word-Inhalte lokal extrahiert | Höchste fachliche Priorität innerhalb der anwendbaren StuPrO; genaue Bindung PA1/DS25, PA2/DS24, BA/DS23 |
| [WI-Richtlinien / Box](https://app.box.com/s/mcqho6icl8) | Mit Webwerkzeug nicht zugänglich; Dokumentversion/Inhalt nicht bestätigt | `MANUAL_IMPORT_REQUIRED`; keine Umgehung, kein erfundener Inhalt |
| [Fakultätsrichtlinie 5.0](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/ressorts/esc/Lehrende/Richtlinien_Version2023-07-18.pdf) | 33 Seiten im Webwerkzeug gelesen, Stand 18.07.2023; direkter Byteabruf fehlgeschlagen | Kandidat, SHA-256 unbekannt. Neuere Mosbacher Fassung und konkrete Jahrgangsbindung nicht bestätigt |
| [Studienverlauf DS/KI](https://www.mosbach.dhbw.de/studium/studienangebot-bachelor/studienverlauf-organisatorisches-1/) | Rahmenstudienplan (21.09.2026), Kurzbeschreibung (07.04.2025) und verlinktes Modulhandbuch erreichbar und geöffnet | Studienkontext, keine selbst abgeleiteten Notengewichte |
| [DHBW-Dokumentensammlung](https://www.dhbw.de/die-dhbw/dokumente/) | Seite, StuPrO Wirtschaft 26/2026, allgemeine StuPrO 21/2025 und Vertraulichkeitsblatt Mai 2026 geöffnet | Anwendbare Übergangsvorschriften/Jahrgänge bleiben vom Prüfungsamt zu bestätigen |
| [KOWISSA Serviceportfolio](https://www.mosbach.dhbw.de/service-einrichtungen/education-support-center/kompetenzzentrum-wissenschaftliches-arbeiten/serviceportfolio/) | Erreichbar; Pflege der Mosbacher Richtlinien und Angebote zum wissenschaftlichen Arbeiten beschrieben | Ergänzende Orientierung; keine daraus erfundenen Bewertungskriterien |

PA1/DS25 und PA2/DS24 nennen 20–30 Inhaltsseiten unter Ausschluss von
Abbildungen, Tabellen, Verzeichnissen und Anhängen; beide Sprachfassungen des
Abstracts umfassen jeweils 100–200 Wörter. Erklärung/Unterschrift sind erforderlich.
Themenanmeldung und Exposé sind organisatorische Nachweise, keine zuverlässig aus
einem Thesis-PDF ableitbaren Erfüllungsmerkmale. Die DS-Seite erklärt die referenzierten
WI-Richtlinien ausdrücklich auch für Data Science für maßgeblich.

Für BA/DS23 wurde **separat** in `BacArbeitenTermineInfos.pdf`, Seite 2, und
`WI_DS-Regeln-Bachelorarbeiten-2026.pdf`, Seite 1, ein Umfang von 40–60 Seiten
gefunden. Die Zählweisen dieser beiden Dateien und der Fakultätsrichtlinie sind nicht
eindeutig identisch. Abstractgrenzen der Projektarbeiten werden nicht auf BA übertragen.

Die Pakete enthalten ein identisches öffentliches `Gutachtenformular_PA-BA_09.01.2023.dotx`.
Dessen vier Kategorien sind mit Maximalpunkten 20/40/30/10 erfasst; pro Detailkriterium
fehlende Gewichte bleiben `null`. Es ist **nicht** als das im Professorengespräch
genannte Palleduhn-Original identifiziert. Eine automatische Notenberechnung ist gesperrt.
Die dortige Punkte-/Notenskala wird nur als Fundstelle registriert, nicht als freigegebene
Berechnungslogik übernommen.

Die Fakultätsrichtlinie schließt Abbildungen/Tabellen in den Inhaltsteil ein und
beschreibt Abstracts optional. Beides steht im Konflikt zur konkreten DS-Vorgabe.
Das System zeigt diese Konflikte; Priorität allein ersetzt keine menschliche Klärung.
Die Moodle-Verweise betreffen zugangsbeschränkte Nachweise; die PA2-Seite nennt an
einer Stelle DS23 trotz Abschnitt DS24. Daraus wird kein Termin-/Kursraumautomatismus abgeleitet.

[Quellenstände und Prüfsummen](source_versions.md) · [Anwendbarkeit](applicability_matrix.md)
