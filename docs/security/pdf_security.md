# Lokaler PDF-Eingang und Originalansicht

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Technische Geltung: Kriterienkontext, unabhängige Bewertungen und Kalibrierungsbeispiele bleiben getrennte Datenflüsse. Der Dokumentationsabgleich erteilt keine neue Rechts-, Hochschul- oder Produktionsfreigabe.
<!-- /documentation-review -->

Implementierungsabgleich 15.12.2026. Die Dateigrenze wurde auf ausdrücklichen
Nutzerwunsch auf 30 MB erhöht. Die übrigen Worker-/Parsergrenzen vom 27.11.2026
bleiben bestehen; die Browseransicht ersetzt keine Sicherheitsprüfung.

`backend/app/services/pdf_security.py` und `pdf_worker.py` bilden den gemeinsamen
PDF-Pfad für kontrollierte PUBLIC-Pilotdokumente und Knowledge-Kandidaten. Sie
erweitern den vorhandenen Import; private Uploads werden nicht freigeschaltet.

## Upload und vollständige Seitenabrechnung

Die Oberfläche „Neue Begutachtung“ nimmt jetzt vollständige Test-PDFs entgegen.
Der serverseitige SHA-256 muss vor Parserstart eine offline hinterlegte
`PilotApproval` besitzen; Clientklassifikation oder Testdatenhäkchen sind keine
Freigabe. Die vorhandene Operator-CLI unterstützt `--approve-upload-only`;
[Einrichtung](../setup.md#pdf-upload-für-freigegebene-testdateien).

`AssessmentWorkflow` hält Importjobs in seinem flüchtigen RAM und verwendet seine
ACL/Aufgabenverwaltung. Der vorhandene Worker liefert abgearbeitete Seiten als
begrenzte Fortschrittsereignisse. Zustände: UPLOADED, VALIDATING, QUEUED,
EXTRACTING, STRUCTURING, PREPARING, PREVIEW_AVAILABLE, PARTIALLY_PROCESSED,
FAILED, CANCELLED und ADOPTED. Rohfehler und Worker-stderr werden nicht geloggt
oder angezeigt. Abbruch/Deadline beenden den Kindprozess und warten auf sein Ende.
Wiederholung ist maximal dreimal möglich; identische eigene Uploads erzeugen
keine parallelen Doppeljobs. Nach Backendneustart gibt es ausdrücklich keine Recovery.

Jede Seite bleibt in `Document.pages`: extrahierbarer Text als TEXT_EXTRACTED,
leere/Scan-Seiten als OCR_REQUIRED (kein tatsächlicher OCR-Lauf), andere
seitenweise Extraktionsverluste als NOT_VERIFIABLE. Ressourcen-/Strukturfehler
verwerfen den gesamten Import. Originaloffsets und alle Abschnitte werden mit
`LocalContextIndex` aufbereitet. Neue Uploads besitzen ausdrücklich
`Document.structure_version = text-structure.v2`; vorhandene Dokumente behalten
die bisherige Absatzzerlegung (`text-structure.v1`) und ihre Kontextauswahl.
Auch führende Satzzeichen bleiben erhalten;
Überschriften ohne Leerzeilen, Inhaltsverzeichnis, Literatur und Anhang erhalten
Strukturkandidaten. Das sind Heuristiken, keine verifizierte Dokumentsemantik.

Erkannte Bild-/Form-/Shadingoperatoren und textuell erkannte Tabellen, Abbildungen,
Formeln oder Code erhalten Warnungen; solche Imports bleiben unvollständig.
Komplexe visuelle Inhalte ohne erkennbare Signale können weiterhin unentdeckt
bleiben. Eine texttragende Seite beweist weder korrekte Lesereihenfolge noch
verlustfreie visuelle Extraktion. Keine automatische OCR und keine visuelle Vollständigkeitsgarantie.

Vor Übernahme muss der Mensch die an Dokument, Katalog, Anlage und Abschnittsreferenzen
gebundene Vorschau bestätigen. Originalbytes, Vorschauhash, Rechte und aktuelle
Betreiber-/Katalogfreigabe werden erneut geprüft. Unvollständige Übernahmen
bleiben gesperrt: eine fachliche Teilfreigaberegel fehlt. Die unabhängigen
Bewertungen beginnen erst im vorhandenen Workflow; die Extraktionsvorschau enthält
keine KI-Befunde. Sämtliche späteren Modellinhalte behalten `released()`.

Originalbytes bleiben ausschließlich im Import-RAM und wechseln bei Übernahme
zum bestehenden Assessment. Keine temporären PDF-/Text-/Embeddingdateien werden
angelegt; der Vorbereitungsindex wird geschlossen. TTL/Delete/Shutdown entfernen
die zugehörigen Objekte, Tasks und ACLs. Löschen eines übernommenen Falls entfernt
auch verbliebene Importmetadaten. Die externe Operatorfreigabe enthält keine
Dokumenttexte und hat wie vorhandene öffentliche Kataloge einen eigenen Lebenszyklus.
Keine physische RAM-/Swap-/Crashdump-Löschgarantie und keine dauerhafte Fallhaltung.

| Prüfung / Begrenzung | Tatsächliches Verhalten |
|---|---|
| Dateityp/Signatur | PDF-Header 1.0–1.7 oder 2.0, EOF-Marker in letzten 1.024 Bytes, anschließend strikter pypdf-Parser; kein alleiniger MIME-/Endungsvertrauen |
| Umfang | maximal 30.000.000 Eingabebytes (30 MB), 1–200 Seiten, 20.000 besuchte Strukturknoten, 200.000 Inhaltsoperatoren/Seite, 2.000.000 extrahierte UTF-8-Bytes |
| Eingebettete Objekte | Rohstream maximal 4.000.000 Bytes; EmbeddedFile/EF/EmbeddedFiles abgelehnt; keine vollständige Analyse aller dekodierten Bild-/Fontdaten |
| Aktive Inhalte | JS/JavaScript, OpenAction, AA, Launch, RichMedia, XFA sowie SubmitForm/ImportData/GoToR/GoToE-Aktionen abgelehnt, auch in verschachtelten Annotationen |
| Verschlüsselung/Struktur | verschlüsselte und nicht strikt parsbare PDFs abgelehnt, keine Passworteingabe oder Reparatur im Bewertungsprozess |
| URLs | URI nur passiver Indikator; niemals automatisch laden/anklicken; Referenzen werden nicht als Netzwerkauftrag interpretiert |
| Metadaten/Annotationen | ausgewählte Stringfelder Contents/T/Subject/Author/Title/Keywords auf Regeln/Länge prüfen; normale Metadaten kein pauschaler Angriff; keine vollständige XMP-/Producer-/Creator-Prüfung |
| Fehler | stabile technische Ablehnung, keine rohen Parserexceptions, Dateinamen oder PDF-Inhalte an Client/Logs |

### Prozessgrenze

Der feste Worker startet über `python -I -B`, Eingabe über stdin, bereinigte
Umgebung, 20 Sekunden äußere Deadline. Windows: JobObject mit 384 MiB Prozess-RAM,
10 CPU-Sekunden und einem aktiven Prozess. POSIX: RLIMIT_AS/RLIMIT_CPU; dieser
Zweig wurde auf dem aktuellen Windows-Host nicht ausgeführt. Fehler beim Setzen
der Grenzen lehnen die Verarbeitung ab. stdout wird nach Abschluss auf 4 MB
geprüft; dies ist keine während des Lesens durchgesetzte 4-MB-Streamgrenze.

Nach lokalen Imports verbietet ein Python-Audithook Socketoperationen, neue
Prozesse, Dateischreibzugriffe und zusätzliche Bibliotheksladungen. Lesezugriffe
sind auf Python-/Backend-Verzeichnisse beschränkt; der Input kommt über stdin.
Die Regression führt Socket-/Prozess-/Dateischreibversuche tatsächlich in einem
separaten Python-Prozess aus und erwartet Ablehnung.

**Das ist keine vollständige Betriebssystem-Sandbox.** Native Exploits können
Python-Hooks umgehen; der Worker läuft unter derselben OS-Identität. Keine
AppContainer-/seccomp-/Netznamespace-/Hostfirewallabnahme, kein Antivirusnachweis.
Die vorhandenen internen Compose-Netze und Egressrichtlinien ersetzen diese
ausstehende Worker-/Zielhostgrenze nicht. Daher keine Freigabe privater Dateien.

### Studiengangs- und Jahrgangserkennung

`assessments/study_detection.py` (`study-detection.v1`) liest nach dem Strukturieren
ausschließlich die Deckblattseiten 1–2 desselben extrahierten Texts. Feste Regeln
ohne Modell, Netz oder Logausgabe. Jahrgang und Kurs zählen nur in Feldform
(Bezeichnung am Zeilenanfang, danach nur der Wert); Sätze im Deckblatt, die einen
Jahrgang erwähnen, sind keine Evidenz. Die Mosbacher Deckblattzeile
„Matrikelnummer, Kurs … 999999, MOS-DS24“ (auch mit dem Wert in der Folgezeile) und
jede Kursangabe hinter „Kurs“ mit `DS` oder `WI` plus zweistelliger Jahreszahl
(z. B. `DS24`, `WDS24`, `MOS-WDS24A`, `WWI23`) gelten als sichere Angabe für
Studiengang und Jahrgang; Kurse ohne DS/WI erfordern die manuelle Studiengangswahl.
Die Fundstelle umfasst nur
den Kurs, nie die Matrikelnummer. Jahreszahlen in Abgabe-, Datums- und
Bearbeitungszeilen werden als Abgabejahr geführt und nie als Jahrgang übernommen.
Widersprüche, unbekannte Studiengänge, nicht unterstützte Jahrgänge, ein Jahrgang
nach dem Abgabejahr oder ein textloses Titelblatt ergeben keinen Wert und
erzwingen eine manuelle Auswahl. Nur `HIGH` darf das Formular vorbelegen.
Die Antwort `study_detection` enthält Seite, Offsets, Regelart und Status, aber
keinen Dokumenttext; Fundstellen werden über die ACL-geschützte Dokumentroute
aufgelöst. Das Ergebnis geht in `preview_sha256` ein. Ein Profil wird nur
vorgeschlagen, wenn genau ein institutionelles Profil für Studiengang, Jahrgang und
Arbeitstyp eine gültige menschliche Freigabe (`InstitutionalRegistry.approved`) hat;
mitgelieferte Profile sind `CANDIDATE`, daher derzeit nie ein Vorschlag.

### Original und Belegkette

`services/document_store.py` speichert akzeptierte Originalbytes unverändert,
SHA-256-gebundene Pilot-ID, Dokument-/Extraktionsversion, Importzeitpunkt, tatsächliche
pypdf-Version und `secure-pdf-preflight.v1`-Inspektion. Text- und
Inspektionshash gehen in `assessments/provenance.py` ein und werden erneut
geprüft. Abgelehnte aktive/verschlüsselte Dateien werden nicht als registrierte
Originale aufbewahrt. Es gibt keine stillschweigende Bereinigung.

Alte Katalogeinträge ohne neuen Inspektionsnachweis werden abgelehnt; kontrolliert
erneut importieren/prüfen, nicht Metadaten von Hand als geprüft markieren.
Blank-PDFs sind ausschließlich als Knowledge-Kandidaten zulässig, nicht als
bewertbares Pilotdokument; im neuen Upload erscheinen sie als unvollständige,
nicht übernehmbare Vorschau. Speicher liegt außerhalb des Repositorys. Ein
vollständig schreibberechtigter Speicheroperator kann Metadaten neu fälschen;
Hashes sind keine signierte Attestation. `chmod(0600)` beweist keine NTFS-ACL.

### Hidden Content: vorhandene Heuristiken und Lücken

pypdf-Visitor erfassen kleine Schrift, Render-Modus 3/7, geringe Alpha-Werte,
weiße Füllfarbe, Position außerhalb der Cropbox, Clipping und möglicherweise
überlagerte Textursprünge. Originaltext wird erhalten. Weißer Text bedeutet
ausdrücklich **nicht** geprüften weißen Hintergrund; Clipping beweist keine
Unsichtbarkeit. Mehrspaltigkeit, Transformationen, Formulare und komplexe PDFs
können Koordinaten verfälschen. Normale Schrift/Metadaten haben Negativkontrollen.

Serverseitiger Sicherheits-Rastervergleich, Hintergrundrekonstruktion, OCR-Mismatch und Anweisungen in Bildern
sind `NOT_IMPLEMENTED`. Befunde bleiben Verdachtsindikatoren. Es gibt keinen
Dual-Extraction-Erfolg oder visuell geprüften Rastervergleich.

### Werkzeugentscheidung

| Werkzeug | Eignung nach Primärquelle | Aktuelle Grenze |
|---|---|---|
| [pypdf](https://github.com/py-pdf/pypdf/blob/main/docs/user/extract-text.md) | vorhandene Text-/Visitor-API, keine neue Abhängigkeit | kein OCR; komplexe Visitor-Koordinaten können unzutreffend sein |
| [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html) / [Lizenz](https://pymupdf.io/licensing) | Kandidat für lokales Raster/Layout | AGPL/kommerzielle Lizenz projektspezifisch prüfen; nicht installiert/aktiviert |
| [pikepdf](https://pikepdf.readthedocs.io/en/stable/topics/security.html) | Struktur-/Verschlüsselungsverarbeitung | kein Rendering/semantischer Angriffsbeweis; nicht installiert |
| [qpdf --check](https://qpdf.readthedocs.io/en/stable/cli.html#option-check) | zusätzliche Strukturdiagnostik | keine Malware-/Promptprüfung; CLI nicht vorhanden |
| Tesseract / lokale Malwareprüfung | mögliche weitere lokale Prüfschichten | Tesseract/ClamAV nicht vorhanden, keine Ausführung oder Scanfreigabe; keine Cloudscanner verwenden |

Zusätzliche Werkzeuge erst nach Lizenz-/Dependencyprüfung und isoliertem Lauf
einführen. Für diese zusätzlichen Sicherheits-/OCR-Schichten wurden keine neuen
Parser-/Modellpakete freigegeben. Davon getrennt ist der lokale PDF-Viewer unten.
[OWASP File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
begründet die Kombination aus Inhaltsprüfung, Größenlimit und getrennter
Verarbeitung, stellt selbst aber keinen projektspezifischen Sicherheitsnachweis dar.

Tests: `tests/security/test_secure_document_gateway.py`,
`tests/security/test_pilot_boundaries.py`, `tests/unit/test_knowledge_import.py`.
Die historischen Worker-Suitezahlen stehen im [Validierungsstand](../validation.md),
der aktuelle vorhandene Gesamtnachweis in [validation.md](../validation.md).

## Geschützter Browserviewer

`GET /api/v1/assessments/{id}/original-pdf` verlangt Objektzugriff, registrierte
PUBLIC-Herkunft, passende Dokument-/Inspektionsversion, unveränderte Originalbytes
und erneut geprüften SHA-256. Dateien mit Sicherheitsindikatoren bleiben für die
Browservorschau gesperrt. Synthetische Textfixtures besitzen kein Original-PDF.
Übernommene Uploads liefern statt einer weiteren Dateikopie ihre unveränderten,
SHA-256-geprüften RAM-Originalbytes unter derselben ACL und Sicherheitsprüfung.

Der gepinnte Frontendclient prüft MIME, Signatur und Antwortgrenze. `st.pdf` nutzt
`streamlit-pdf==2.1.0` mit lokal gebündelten Assets/Worker/Fonts. Das ist eine
Originalansicht, kein unabhängiger serverseitiger Rendering-/OCR-Sicherheitsvergleich.
Zitat-/Textoffsets und PDF-Seiten werden getrennt angezeigt; bestätigte visuelle
Highlightkoordinaten fehlen. Browsernachweis mit generierter Datei und tatsächlichem
Canvas: [Frontendprüfung](../frontend/testing.md).
