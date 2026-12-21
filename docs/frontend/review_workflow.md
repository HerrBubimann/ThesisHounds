# Begutachtungsworkflow

Stand: 15.12.2026. Alle fachlichen Freigaben werden zusätzlich im Backend geprüft.

Jeder geöffnete Fall beginnt mit demselben Kopf: Titel (Arbeitstyp, Studiengang,
Jahrgang), Status, Fortschrittsleiste der Workflowschritte und „Ihr nächster
Schritt“ aus dem öffentlichen Workflowstatus. „Zur Fallübersicht“ schließt nur die
Ansicht; Fall und Sitzungsentwurf bleiben erhalten. Statusaktualisierung, neue
Begutachtung, Betriebs-/Datenschutzangaben, Abbruch und Löschen stehen gebündelt
unter „Fallverwaltung“ am Seitenende.

Im Anlegeassistenten sind die fünf Schrittpunkte anklickbare Schaltflächen.
Ein Schritt wird erreichbar, sobald alle vorherigen Schritte vollständig sind;
der aktuelle Schritt ist hervorgehoben, erledigte Schritte tragen einen Haken.
Rücksprünge bewahren Studiengang, Jahrgang, Dokument/PDF, Katalog und Datenschutz-
bestätigung im flüchtigen Sitzungsentwurf. Änderungen an früheren
Angaben sperren die nachfolgenden Schritte erneut. Bei geändertem Arbeitstyp oder
Dokument müssen Datenschutz und Katalog erneut geprüft werden; der finale
Anlegehaken wird zurückgesetzt. Ein Schrittwechsel allein legt keinen Fall an
und startet keine KI. Neue Begutachtungen nutzen den regulären Ablauf mit
unabhängiger KI-Zweitbewertung; eine Modusauswahl entfällt.

1. PA1, PA2 oder BA sowie Studiengang/Jahrgang und ein zugelassenes Dokument wählen.
   Zulässig sind die servereigene Fixture, registrierte PUBLIC-Pilotdateien oder
   der neue PDF-Upload für exakt betreiberfreigegebene Testdateien. Es gibt keinen
   freien privaten PDF-Upload.
2. Tatsächlich angebotenes Beispiel-/Experimentprofil, Herkunft und
   Testdatengrenze in der Zusammenfassung prüfen und die Anlage bestätigen.
   Beim Upload startet zunächst der begrenzte Worker. Die Oberfläche zeigt
   Dateiname, Bytes, Status und tatsächlich bearbeitete Seiten. Anschließend
   Original-PDF mit eigener Seitennavigation, Seitentext, Kapitel, Abschnittsreferenzen,
   nicht auswertbare Seiten und Warnungen prüfen. Erst „PDF für Begutachtung
   übernehmen“ legt den Fall an. Unvollständige Extraktion (auch erkannte visuelle
   Objekte) bleibt gesperrt. Abbruch und Wiederholung (höchstens drei Versuche)
   sowie das Verwerfen/Löschen des Imports sind möglich. Backendneustart verliert
   laufende Imports; erneut hochladen statt einen wiederhergestellten Erfolg zu behaupten.
3. Original lesen und unabhängig bewerten. Das Dokument steht standardmäßig neben
   dem Formular (abschaltbar für schmale Bildschirme); die Suche nennt Treffer auf
   allen Seiten. Jedes Kriterium hat Beurteilbarkeit, Einschätzung, Beobachtungen
   und Begründung als Pflichtangaben; Stärken, Kritikpunkte, offene Fragen und
   Fundstellen sind aufklappbar. Zeichenlimits entsprechen dem Backendvertrag.
   Eine lokale JSON-/YAML-/PDF-/DOCX-Vorschau kann übernommen, geprüft und ergänzt
   werden; keine fehlenden Urteile werden generiert.
   „Entwurf in Sitzung speichern“ veröffentlicht keine Bewertung. Danach lässt sich
   der Entwurf als JSON-Datei lokal sichern und nach einem Neustart über den Import
   wieder einlesen; vollständig ausgefüllte Kriterien werden übernommen, unvollständige
   bleiben nach der bestehenden Importregel leer und stehen im Originaltext.
   Optionales **Prüferfeedback** steht als Freitext je Bewertungsschwerpunkt des
   Gutachtenbogens (Abschnitte 1–4) plus zusammenfassendem Feld im selben Formular.
   Es ist ohne Dateiimport nutzbar, wird mit dem Sitzungsentwurf gespeichert und mit
   der Erstfreigabe unveränderlich eingefroren; die unabhängige KI erhält es nie.
   Optional lässt sich ein **Bewertungskatalog als PDF oder DOCX** als fallbezogene
   Referenz einlesen. Die Vorschau zeigt erkannte Abschnitte, Kriterien, Beschreibungen
   und nur ausdrücklich angegebene Gewichtungen mit Fundstelle, markiert unklare oder
   nicht erkannte Stellen und ist editierbar. Der Entwurf bleibt `DRAFT`, ändert weder
   Profil noch Bindung, erhält bestehende Katalog-IDs und die 13 reinen Mensch-Fragen
   und wird mit dem Fall gelöscht. Ausgefüllte Werte eines Bogens (Kreuze, Punkte,
   Bemerkungen, Note) werden nicht übernommen.
4. Die vollständige Erstbewertung ausdrücklich einfrieren. Fehlende Pflichtangaben
   werden vorher je Kriterium benannt, ohne Werte zu ergänzen. Im assistierten Modus
   darf die unabhängige KI bereits parallel laufen; sie erhält keine menschlichen Bewertungsdaten.
5. Nach Abschluss beider Zweige und nötiger Dokumentsicherheitsprüfung den Vergleich
   ausdrücklich öffnen. Vorher bleiben Befunde, Pläne, Zahlen und Teilergebnisse gesperrt.
6. Nach der Freigabe gliedern fünf Registerkarten die Arbeit: Übersicht
   (Arbeitsliste, Abdeckung, gemeinsames Ergebnis), Belege & Befunde, Entscheidungen,
   Gutachten und Weitere Prüfungen (Evidenzgraph, Formalien/Quellen, Richtlinien,
   Dokumentsicherheit, Herkunft). Originalbelege, Gegenbelege, Extraktionslücken und
   offene Fragen prüfen. Abweichungen zur menschlichen Erstbewertung nur bei Bedarf
   bewusst einblenden. Die Übersicht zeigt offene Schlussentscheidungen, ungeprüfte
   Belege, Konflikte und Prüfschritte ohne Modellaufruf. Die Arbeitsliste bleibt auch
   nach einer gespeicherten Entscheidung sichtbar; Speichern bestätigt keine Belegqualität.
   Im Befundbereich lassen sich Kriterien ohne Schlussentscheidung sowie Befunde
   ohne Feedback, mit ungeprüftem Beleg, Widerspruch oder fehlender Ausführung filtern.
7. Eigenes Feedback, Notizen und Gegenargumente festhalten. Die freie RESTRICTED-
   KI-Diskussion bleibt gesperrt; eine dokumentierte menschliche Prüfung ist möglich.
8. Pro Kriterium eigene Schlussfolgerung und Begründung versioniert speichern. Eine
   Tabelle zeigt gespeicherte und offene Entscheidungen. Zusätzliche Befunde werden
   nur für das gewählte Kriterium angeboten. Übernommene Befunde/Notizen ausdrücklich
   auswählen; nichts ist voreingestellt.
9. Den deterministischen Entwurf prüfen, menschlich finalisieren und bei Bedarf als
   Druckansicht (eigenständige HTML-Datei ohne externe Ressourcen, im Browser als PDF
   druckbar), TXT oder Markdown lokal herunterladen. Ein direkter DOCX-Export fehlt.

## Bestehende rein menschliche Begutachtungen

`MANUAL_ONLY` bleibt als Backend-/API-Fähigkeit und für bestehende Fälle erhalten;
der Anlegeassistent bietet diese Auswahl nicht mehr an. In solchen Fällen
entfallen KI-Aufträge, Modellaufrufe, KI-Freigabe und -Vergleich. Nach der
vollständigen Erstbewertung folgen direkt
menschliche Schlussentscheidungen, Entwurf und Finalisierung in den Registerkarten
Schlussentscheidungen, Gutachtenentwurf und Weitere Prüfungen.
Die Fortschrittsanzeige enthält in diesem Modus nur die menschlichen Schritte.
Ein noch nicht angelegter manueller Sitzungsentwurf wechselt beim Öffnen des
Anlegeassistenten zum Standardablauf und benötigt eine neue finale Bestätigung.
Bereits angelegte Fälle und übernommene Importaufträge werden nicht umgestellt.

## Orientierung und Kontextlücken

Der nächste Handlungsschritt wird aus dem öffentlichen Workflowstatus angezeigt.
Vor der ausdrücklichen KI-Freigabe werden keine Arbeitslisten oder generierten
Befundzahlen abgerufen. Danach stehen Beleg, Gegenbelege und Unsicherheit direkt
am Befund. Ein Texttreffer bestätigt ausschließlich die Fundstelle.

Kontexthinweise unterscheiden fehlende Suchtreffer, entfernte Passagen wegen des
Byte-/Modelllimits und bekannte Extraktionslücken. Sie fordern zur manuellen
Originalprüfung auf. Fehlende Gegenbelege bestätigen keine Widerspruchsfreiheit.
Wissenschaftliche Graphdaten und Herkunft bleiben bei Bedarf aufklappbar.

## Versionen und Aufbewahrung

Eigene Entwürfe bleiben bei Versionskonflikten erhalten; die neue Vergleichsbasis
wird erst nach ausdrücklichem Abgleich übernommen. Wenn das Ergebnis eines POST
unklar ist, zuerst den Zustand lesen und keine Schreibanfrage blind wiederholen.

Menschliche Bewertungen sind RESTRICTED, auch bei öffentlichem Testdokument.
Fälle und Sitzungsentwürfe sind flüchtig. Backendneustart oder Ablauf kann sie
entfernen. Löschen eines Falls entfernt nicht den separat kuratierten Pilotkatalog.
Zitatfund, Metadatentreffer oder Modellübereinstimmung belegen keine fachliche Richtigkeit.

[Zustandsmodell](../architecture/human_first_assessment.md) ·
[API](api_integration.md) · [Aufbewahrung](../security/data_retention.md).
