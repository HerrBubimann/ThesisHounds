# API-Anbindung

## Wissenschaftliche Evidenz

Stand: 13.12.2026. `GET /api/v1/assessments/{assessment_id}/scientific-evidence`
liefert den strikten `ScientificEvidenceResponse` mit `graph`, `review`,
`question_coverage`, `job_coverage`, `catalog_status` und `classification`.
`comparison` kann dieselbe Projektion als `scientific_evidence` einbetten.
Beide nutzen `released()`: 409 vor Freigabe oder bei Integritäts-/Versionskonflikt,
uniforme 404 bei fremden/fehlenden Fällen. Keine Jobkontrolle, rohe SQLite-Abfrage,
externen Downloads oder Modellnoten werden dadurch angeboten.

`comparison.review_worklist` ist als `ReviewWorklistResponse` strikt typisiert.
Sie enthält pro Kriterium den Speicherstand menschlicher Schlussentscheidungen,
betroffene Befund-IDs und Kontextgründe sowie die Zahl lokal nicht verifizierbarer
Quellen. Sie wird über denselben `released()`-Pfad geliefert und ist weder Teil
des öffentlichen Status noch ein zusätzlicher Endpunkt. Gespeicherte Entscheidungen
entfernen keine Beleg-/Kontextprobleme aus dieser Übersicht.

## Zentraler Client

`frontend/api_client.py` bleibt der einzige produktive HTTP-Client. `egress.py` pinnt
das Backendziel. HTTP nur für freigegebene interne/Loopbackhosts auf Port 8000;
kein Proxy aus Umgebungsvariablen, keine Redirects, URL-Querys, Fremdhosts oder
Browseraufrufe interner FastAPI-Adressen. GET-Timeout 15 s, POST konfiguriert und
begrenzt; JSON-Antworten maximal 8 MB, binäre Original-PDFs maximal 30 MB.
Modellaufrufe bleiben ausschließlich im Backend.

Der PDF-Pfad prüft ACL, registrierten PUBLIC-Import, Dokumentversion, Sicherheitshinweise
und SHA-256 erneut. Verdachtsindikatoren erlauben keine Browser-PDF-Vorschau. Die
Originalbytes laufen durch denselben gepinnten Client, MIME-/Signatur-/Größenprüfung
und den lokalen Viewer. Synthetische Textfixtures besitzen kein Original-PDF.

Statuspolling nur für aktive Assessment-/Legacy-Läufe im 5-s-Fragment, ohne POST.
PDF-Importjobs werden während aktiver Verarbeitung im 1-s-Fragment gelesen;
nach Abschluss gibt es kein Hintergrundpolling der Vorschau.
Im Ruhezustand kein Hintergrundpolling. Der Backendstatus liefert keine laufenden
Teilbefunde. Ein nicht bestimmbarer Fortschritt bleibt als solcher beschriftet.
Fehlertexte verwenden bekannte sichere Statusmeldungen, keine Rohantworten.

Die Evaluations-Report-API fehlt weiterhin ausdrücklich. Die Oberfläche liest keine
beliebigen Reportpfade und erfindet weder API-Endpunkte noch Messergebnisse.


## API-Verträge

Der PDF-Eingang liegt unter `/api/v1/assessments/pdf-imports`. POST erwartet
`assessment` (bestehender `AssessmentRequest`), `content_base64` und die bestätigte
Testdatenerklärung. Die Erklärung ersetzt keine SHA-256-Betreiberfreigabe.
Antwort 202 und `PDFImportResponse`; identische eigene Datei/Anlage ist idempotent.
GET `/{import_id}` zeigt ausschließlich Importstatus, Seiten-/Abschnittsreferenzen
und inhaltsfreie Verarbeitungsvorgänge; `/{import_id}/document` liefert die rohe
Extraktion und `/{import_id}/original-pdf` die sicherheitsgeprüften Originalbytes.
POST `/{import_id}/cancel`, `/retry` und `/adopt` (letzteres mit `confirmed: true`
und `preview_sha256`) sowie DELETE `/{import_id}` verwenden dieselbe Objekt-ACL.
`PDFImportResponse.study_detection` enthält den Deckblattvorschlag für Studiengang
und Jahrgang je mit `status`, `value`, `confidence` (`HIGH`/`MEDIUM`),
`requires_manual_selection`, Gründen und inhaltsfreien Fundstellen (Seite/Offsets),
außerdem `submission_years`, `profile_suggestion` (nur freigegebene Profile) und
`selection_mismatch` gegenüber der Formularauswahl. Der Vorschlag ersetzt keine
Bestätigung. Die Übernahme liefert den vorhandenen Assessmentstatus; menschliche Bewertung und
KI-Freigabe bleiben eigenständige Schritte. Keine neuen Modellinhalt-Routen.
Nur dieser Uploadpfad erhält ein größenbegrenztes Base64-Requestbudget; alle
anderen Routen behalten die vorhandene 1-MiB-Grenze. Strikte Response-Modelle
verhindern versehentliches Serialisieren des Importjobs oder Originalbytes als JSON.

| Methode | Pfad unter `/api/v1` | Zweck |
| --- | --- | --- |
| GET | `/status` | Backend-/Provider-/Standardmodellstatus inklusive `inference_engine` und `provider_status`; unter vLLM meldet das Altfeld `ollama` `not_configured` |
| GET | `/models` | Bestehende lokale Modellliste mit Name, Größe und Digest |
| GET | `/models/status` | Registry-Einträge, providergebundene Discovery, registrierte/aktive Engine und `engine_comparison` (Ollama/vLLM/Magnitude ohne Messwerte); unter Mock keine echte Artefaktverfügbarkeit |
| GET | `/models/capabilities` | Vorhandene Fähigkeitsnachweise (derzeit leere Matrix) und `engine_results` je Routingdatensatz |
| GET | `/security/status` | Betriebsmodus, Produktionsblocker und Freigabestatus |
| POST | `/chat` | Fester synthetischer Verbindungstest, ausschließlich `{ "prompt": "Test" }` |
| GET | `/agents` | Konfigurierte statische Definitionen und erstellte Agenteninstanzen |
| GET | `/agents/{agent_id}` | Laufzeitstatus eines Agenten |
| GET / POST | `/runs` | Läufe auflisten / neue synthetische Analyse starten |
| GET | `/runs/{run_id}` | Status, Fortschritt, Metriken, Snapshots und Ausgabe |
| GET | `/runs/{run_id}/graph` | Agentenknoten und Parent-Child-Kanten |
| GET | `/runs/{run_id}/findings` | Befunde, Belege, Reviews, Konflikte und Human-Status |
| POST | `/runs/{run_id}/cancel` | Lauf kontrolliert abbrechen |
| DELETE | `/runs/{run_id}` | Lauf einschließlich Dokument, Agenten und Befunden löschen |
| POST | `/runs/{run_id}/findings/{finding_id}/review` | Menschliche Entscheidung und optionale Bearbeitung innerhalb des angegebenen Runs |
| GET | `/system/resources` | Lokale Ressourcen, aktive Ausführungen und aktive Engine; unter vLLM bleiben Aktivitätsmetriken während eines offenen Embargos `null` |

Zusätzlich `GET /health` für Backend-Liveness. Fehlender Modellbestand macht den Backend-Prozess nicht unhealthy. Ein verfügbarer Modelltag bestätigt noch keine erfolgreiche Inferenz.

Zulässiger Run-Body: `{ "document_id": "synthetic-demo", "mode": "D" }`. Freie Aufgaben oder abweichende Kriterien sind im Entwicklungsmodus gesperrt; die Defaults aus `RunRequest` beibehalten. Klassifizierung, beliebige Dokumentpfade und Provider lassen sich nicht über den Body setzen. Review-Body: `{ "decision": "ACCEPTED", "note": "Beleg geprüft", "edited_statement": "Optional bearbeiteter Befund" }`; `REJECTED` ist ebenfalls möglich. Ohne Bearbeitung `edited_statement` weglassen.

Der Review-Endpoint validiert beide IDs und sucht ausschließlich im angegebenen Run. Ein Befund aus einem anderen Run liefert 404; der frühere globale `/findings/{finding_id}/review`-Endpoint ist entfernt. Die Run-ID ist keine Benutzerberechtigung: Objektzuweisung und read/process/review/delete-Prüfungen sind implementiert, aber alle DEVELOPMENT-Anfragen erhalten dieselbe Demo-Identität; eine echte Anmeldung/Mandantentrennung fehlt. Mehrbenutzerbetrieb benötigt Authentifizierung und Autorisierung für alle Run-Endpunkte (Backlog PROD-1).

Fehler enthalten `detail` und bei zentral behandelten Fehlern zusätzlich `code`. 403 bedeutet Policy-Sperre, 404 fehlendes/bereinigtes Objekt, 409 unpassenden Zustand, 422 Schema-/Planfehler, 429 Budget-/Kapazitätslimit, 502 fehlerhafte Providerantwort, 503 fehlenden Provider/Modell, 504 Zeitlimit. Kein Fehler spiegelt vertrauliche Eingabewerte zurück. Hintergrundfehler stehen im Run-Status statt als nachträglicher HTTP-Fehler des Startaufrufs.

Backend und Ollama bleiben intern. Ohne zusätzliche Portfreigaben in PowerShell oder POSIX-Shell prüfen:

```bash
docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/api/v1/models/status').read().decode())"
docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/api/v1/runs').read().decode())"
```

Für Start, Review und Abbruch das Dashboard oder den Smoke-Test nutzen. Im nativen Backend-Entwicklungsmodus stehen OpenAPI und interaktive API-Tests unter `http://localhost:8000/docs` bereit.

### Fallbezogene Endpunkte

Alle fallbezogenen Pfade beginnen mit `/api/v1/assessments/{assessment_id}`.
Die genaue OpenAPI-Spezifikation entsteht aus `backend/app/api/assessments.py`;
UUID, Schemata, Scope, Zustand und Freigabe werden serverseitig geprüft.

| Methode / Suffix | Zweck / Grenze |
|---|---|
| GET / POST `/api/v1/assessments` | ACL-gefilterte Metadatenliste / zugelassenen Fall anlegen |
| GET `/api/v1/assessments/profiles`, `/api/v1/assessments/pilot-documents` | tatsächlich angebotene öffentliche Kataloge / registrierte Pilotdateien |
| POST `/api/v1/assessments/rules-preview` | validierte Mosbach-Richtlinienvorschau ohne Freigabe |
| GET Fallbasispfad; GET `/document` | sichere Statusprojektion / zugewiesener Dokumenttext |
| GET `/original-pdf` | erneut geprüftes registriertes PUBLIC-Original; kein Ersatz-PDF für Textfixtures |
| POST `/human-review/start`; POST / GET `/human-review` | idempotenter Bearbeitungsbeginn; vollständige Erstfreigabe / eigener eingefrorener Stand. Optionales Feld `feedback` (`general`, `sections[{section_id: "1"–"4", remarks}]`) gehört zum eingefrorenen Snapshot |
| POST / GET / DELETE `/human-review/import-preview` | lokale JSON-/YAML-/PDF-/DOCX-Importvorschau ohne KI anlegen / anzeigen / verwerfen |
| POST / GET / DELETE `/catalog-import-preview`; POST `/catalog-import-preview/edits` | optionaler PDF-/DOCX-Bewertungskatalog als fallbezogener `DRAFT` ohne Modell: einlesen / anzeigen / verwerfen; menschliche Änderungen mit `revision` (409 `CATALOG_DRAFT_REVISION_CONFLICT` bei veraltetem Stand). Fehlercodes 422: `CATALOG_OCR_REQUIRED`, `CATALOG_STRUCTURE_NOT_RECOGNIZED`, `CATALOG_IMPORT_REJECTED` |
| POST `/ai-review`, `/release` | KI-Start (HTTP 202) / ausdrückliche Vergleichsfreigabe |
| GET `/decision-ledger` | versionierter menschlicher Entscheidungsverlauf |
| GET `/comparison`, `/scientific-evidence`, `/provenance`, `/findings/{finding_id}/evidence` | freigegebene Ergebnisse, Herkunft und Originalbelege |
| GET `/academic-checks`; POST `/academic-decisions` | lokale Formalien-/Quellenprüfung und menschliche Entscheidungen |
| GET `/document-security`; POST `/document-security/review` | menschliche Klärung von Sicherheitshinweisen nach Erstbewertung |
| POST `/finding-feedback`, `/reviewer-notes`, `/review-methods`, `/reviewer-time` | versioniertes Feedback/Notizen, belegte Methodenbestätigung, explizite Sitzungszeit |
| POST `/discussion` | RESTRICTED-Modellweitergabe aktuell durch Privacy-Gate gesperrt |
| POST `/manual-review`, `/decisions` | menschliche Prüfung ohne KI-Diskussion / Kriterienentscheidung |
| GET `/decisions` | eigene Kriterienentscheidungen nach Freigabe; auch nach menschlicher Erstbewertung in MANUAL_ONLY |
| GET `/draft`; POST `/finalize` | menschlich zusammengestellter Entwurf / endgültige Freigabe |
| POST `/cancel`; DELETE Basispfad | abbrechen / zugewiesenen Fall löschen |

Keine HTTP-Schnittstelle importiert beliebige PDFs oder erteilt Modell-/Hochschulfreigaben.
Bewertungen, Diskussionsdaten und Notizen bleiben flüchtig. TXT/Markdown werden im
Frontend aus dem autorisierten Entwurf heruntergeladen; keine automatische externe Abgabe.
Alle übrigen Suffixe der Tabelle sind fallbezogen. Kein Backend-/Ollama-Port wird
im Standard nach außen veröffentlicht.

Entscheidungen und Notizänderungen verwenden `expected_revision`. Für die erste
Version ist der Wert `0` (auch der Standard bei fehlendem Feld); weitere Änderungen
müssen die zuletzt gelesene `revision` desselben Kriteriums beziehungsweise derselben
Notiz-ID mitsenden. Ein veralteter Stand erhält HTTP 409 und den Fehlercode
`REVIEW_REVISION_CONFLICT`, ohne neue Historieneinträge. Die Oberfläche behält den
Entwurf und verlangt vor einem erneuten Versuch einen ausdrücklichen Versionsabgleich.

Der Fallstatus liefert `expires_at` für die bestehende Aufbewahrungsfrist ab Anlage.
Die Oberfläche zeigt die Frist in Europe/Berlin, aktualisiert die Restzeit lokal alle
30 Sekunden und warnt in den letzten fünf Minuten. Das Lesen und Bearbeiten eines
Falls verlängert die Frist nicht; laufende Verarbeitung kann die Bereinigung verzögern.
