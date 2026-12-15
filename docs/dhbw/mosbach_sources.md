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

[Quellenstände und Prüfsummen](#dokumentierte-quellenstände) · [Anwendbarkeit](assessment_profiles.md)

## Dokumentierte Quellenstände

Öffentliche Abrufe am 26.11.2026 UTC. Die Archive und extrahierten Originaltexte liegen nur im ignorierten lokalen Arbeitsverzeichnis; sie werden nicht als Repository-Dokumente ausgeliefert. Freigabe/Gültigkeit bleiben unbestätigt.

| Quelle | Original-URL | SHA-256 / Befund |
|---|---|---|
| ba-ds23 | [Original](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/studiengaenge/wi/bachelorarbeit/Unterlagen_Bachelorarbeit_DS23.zip) | 7463e01ede60309f17b037b443346d088ae7022b32ad5779c564287184f61d2e |
| pa2-ds24 | [Original](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/studiengaenge/ds/Unterlagen_Projektarbeit2_DS24.zip) | 365623e8031412c32320ff59620be163e61e356f4605fcf3adf756483e00ff09 |
| pa1-ds25 | [Original](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/studiengaenge/ds/Unterlagen_Projektarbeit1_DS25.zip) | dd7b73139eaaf876233068c5bdf28e67261d59a691ee71ce84493996d525b532 |
| ds-work-page | [Original](https://www.mosbach.dhbw.de/studium/studienangebot-bachelor/data-science-kuenstliche-intelligenz/projekt-und-bachelorarbeiten/) | af393b6d2de7a086f76fc984b5b18e0e22fcf711501861525231992531d0a412 |
| faculty-5-0 | [Original](https://www.mosbach.dhbw.de/fileadmin/user_upload/dhbw/ressorts/esc/Lehrende/Richtlinien_Version2023-07-18.pdf) | HTTPError |
| confidentiality-may-2026 | [Original](https://www.dhbw.de/fileadmin/user_upload/Dokumente/Qualitaetsmanagement/Infoblatt_Vertraulichkeit.pdf) | 7d0128920e3c8e0828b932d4d895c03127f4e8490f3656c3f1951b1cedb11639 |

## Vollständiges öffentliches Paketinventar

Alle unten aufgeführten PDFs und Word-Dateien wurden lokal textuell untersucht. Dokumente mit identischen Bytes bleiben über denselben Hash erkennbar. Die Dateinamen sind öffentliche Hochschulvorlagen, keine Namen vertraulicher Arbeiten.

### ba-ds23

| Öffentliches Mitglied | Bytes | SHA-256 |
|---|---:|---|
| BacArbeitenTermineInfos.pdf | 360672 | 8bf2830653a2f28f70a4d4237e1940557caf4d961882cc2bb099519d20edbc58 |
| Aufsetzen einer LateX-Umgebung.pdf | 105831 | d84132988a1061c663956d90c1c40abf2d570e301a3c8d0d67709be49ebeb2b0 |
| Bachelorarbeit_Vergabeformular.pdf | 490486 | c67a7496e593f626a0c219cdef2c54e0e199b23035c88bb57f98f4ceb013675a |
| DHBW_MOS_Expose.pdf | 111885 | 9832994cbfbae1f303f5dcc28c744701e28d1eea47d6a63e28a8b8f9a2c98960 |
| Gutachtenformular_PA-BA_09.01.2023.dotx | 67942 | d073a2dfe703f5d42d678315b70a8ecec76e441580f7f84a12be712ce3873ca9 |
| WI_DS-Regeln-Bachelorarbeiten-2026.pdf | 217162 | 5499288fc52ac73d73af0955d92846062d3e3efbc57998a6331ab52a17b7d533 |

### pa2-ds24

| Öffentliches Mitglied | Bytes | SHA-256 |
|---|---:|---|
| ProjektarbeitenTermineInfos_PA2.pdf | 297533 | 91c7e5078ece3839fd939c4ce002440620ac2fc5314bd5afe43d9473123e2f52 |
| Aufsetzen einer LateX-Umgebung.pdf | 105831 | d84132988a1061c663956d90c1c40abf2d570e301a3c8d0d67709be49ebeb2b0 |
| Projektarbeit_2_Vergabe.docx | 27891 | 076b8ecba27c27f0b677755610911291e523ae35d3c66cfd49b895d6cf3b4f28 |
| Projektarbeit_2_Vergabe.pdf | 33369 | 6adf499510f1ce97b6ba59e5c98d339ec3147d962bb74c69aa9125ccabddf2f2 |
| DHBW_MOS_Expose.pdf | 111885 | 9832994cbfbae1f303f5dcc28c744701e28d1eea47d6a63e28a8b8f9a2c98960 |
| Gutachtenformular_PA-BA_09.01.2023.dotx | 67942 | d073a2dfe703f5d42d678315b70a8ecec76e441580f7f84a12be712ce3873ca9 |

### pa1-ds25

| Öffentliches Mitglied | Bytes | SHA-256 |
|---|---:|---|
| ProjektarbeitenTermineInfos_PA1.pdf | 294141 | 5c81233e4a91722fec7736e235c8d6052fb390ab430b29d4a226ba99febea622 |
| Aufsetzen einer LateX-Umgebung.pdf | 105831 | d84132988a1061c663956d90c1c40abf2d570e301a3c8d0d67709be49ebeb2b0 |
| Projektarbeit_1_Vergabe.docx | 28334 | d676eae340a38f396428febd85b1ebadcafbce447e36b31d8bdbd27747d976c5 |
| Projektarbeit_1_Vergabe.pdf | 17437 | c53ba36638002c109b2508bb14063890ffb2b69727bf25744dff3d8aada3013c |
| DHBW_MOS_Expose.pdf | 111885 | 9832994cbfbae1f303f5dcc28c744701e28d1eea47d6a63e28a8b8f9a2c98960 |
| Gutachtenformular_PA-BA_09.01.2023.dotx | 67942 | d073a2dfe703f5d42d678315b70a8ecec76e441580f7f84a12be712ce3873ca9 |

## Fehlende Verbindlichkeit

Dokumentationsabgleich 28.11.2026: Dies ist das historische Quelleninventar der
oben datierten Abrufe. Originalhashes wurden unverändert erhalten; aktuelle externe
Erreichbarkeit und unveränderte Bytes wurden in dieser Dokumentationspflege nicht
erneut geprüft. Die Einträge ersetzen keine institutionelle Freigabe.


Die im Webwerkzeug gelesene Fakultätsfassung 5.0 vom 18.07.2023 ist nicht byteweise gehasht: der direkte Download scheiterte. Es wird kein Hash aus einer Webtextdarstellung als Originaldateihash ausgegeben. Box/Palleduhn ist noch nicht verfügbar; weder Version noch Hash werden erfunden.

Die Studiengangsseite verweist auf das aktuelle Rahmenplan-PDF (Dateiname 26-09-21), Kurzbeschreibung (2025-04-07) und das DS/KI-Modulhandbuch. Diese wurden im Webwerkzeug geöffnet, nicht als aktive Bewertungskataloge importiert. Ebenso wurden die StuPrO-Wirtschaft-Ausgabe 26/2026 und allgemeine StuPrO 21/2025 eingesehen; ihre kohortenspezifische Anwendbarkeit ist nicht bestätigt.

Keine dieser Quellen ist durch den Coding-Agenten als institutionell APPROVED markiert. Separate menschliche Nachweise müssen die konkrete Version, Originalbytes und Anwendbarkeit binden.
