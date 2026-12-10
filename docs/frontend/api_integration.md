# API-Anbindung

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> GET /api/v1/assessments/{id}/academic-context liefert zugewiesene eingefrorene Standards ohne KI-Ergebnisse oder Kalibrierungsbeispiele. Der Abruf erfolgt erst nach Betätigung der Anzeigeoption.
<!-- /documentation-review -->

`frontend/api_client.py` bleibt der einzige produktive HTTP-Client. `egress.py` pinnt
das Backendziel. HTTP nur für freigegebene interne/Loopbackhosts auf Port 8000;
kein Proxy aus Umgebungsvariablen, keine Redirects, URL-Querys, Fremdhosts oder
Browseraufrufe interner FastAPI-Adressen. GET-Timeout 15 s, POST konfiguriert und
begrenzt; Antworten maximal 8 MB. Modellaufrufe bleiben ausschließlich im Backend.

| Oberfläche | Tatsächlicher Vertrag |
|---|---|
| Dashboard / Fälle | `GET /api/v1/assessments` – neue explizite ACL-/Metadatenprojektion |
| Anlage | `GET .../profiles`, `GET .../pilot-documents`, `POST /api/v1/assessments` |
| Dokument | `GET .../{id}/document`; `GET .../{id}/original-pdf` für registrierte Originale |
| Vergleich / Belege | vorhandene `/comparison`, `/findings/{finding_id}/evidence`, `/provenance` |
| Review | bestehende `/human-review`, `/human-review/start`, `/ai-review`, `/release`, `/finding-feedback`, `/discussion`, `/manual-review`, `/decisions` |
| Import / Verlauf | `POST`/`GET`/`DELETE .../human-review/import-preview` für die lokale Importvorschau; `GET .../decision-ledger` für den menschlichen Entscheidungsverlauf |
| Dokumentsicherheit | `GET .../document-security`, `POST .../document-security/review` nach der Erstbewertung |
| Gutachterwerkzeuge | bestehende `/reviewer-notes`, `/review-methods`, `/reviewer-time` |
| Quellen / Formalien | bestehende `/academic-checks`, `/academic-decisions` |
| Richtlinien | neues `POST /api/v1/assessments/rules-preview` mit festem validiertem Schema |
| Modelle | bestehendes `/api/v1/models/status` inklusive `engine_comparison`; lesendes `/api/v1/models/capabilities` inklusive `engine_results` (Model Center und Evaluation Lab) |
| Sicherheit / Ressourcen | bestehende `/api/v1/security/status`, `/api/v1/system/resources`, `/health` |
| Abschluss / Verwaltung | bestehende `/draft`, `/finalize`, `/cancel`, `DELETE .../{id}` |

Der PDF-Pfad prüft ACL, registrierten PUBLIC-Import, Dokumentversion, Sicherheitshinweise
und SHA-256 erneut. Verdachtsindikatoren erlauben keine Browser-PDF-Vorschau. Die
Originalbytes laufen durch denselben gepinnten Client, MIME-/Signatur-/Größenprüfung
und den lokalen Viewer. Synthetische Textfixtures besitzen kein Original-PDF.

Statuspolling nur für aktive Assessment-/Legacy-Läufe im 5-s-Fragment, ohne POST.
Im Ruhezustand kein Hintergrundpolling. Der Backendstatus liefert keine laufenden
Teilbefunde. Ein nicht bestimmbarer Fortschritt bleibt als solcher beschriftet.
Fehlertexte verwenden bekannte sichere Statusmeldungen, keine Rohantworten.

Die Evaluations-Report-API fehlt weiterhin ausdrücklich. Die Oberfläche liest keine
beliebigen Reportpfade und erfindet weder API-Endpunkte noch Messergebnisse.
