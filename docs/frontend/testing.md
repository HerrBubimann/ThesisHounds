# Frontendtests und Abnahmegrenzen

Stand: 15.12.2026. Frontendregressionen laufen in den vorhandenen pytest-Suiten;
die kombinierte Coverage-Grenze bleibt 80 %. Aktuelle Gesamtzahlen werden nur
in [validation.md](../validation.md) geführt.

| Prüfthema | Automatisierter Nachweis |
|---|---|
| Anklickbare Anlegeschritte, vorherige Pflichtangaben, Rücksprünge mit erhaltenen Formular-/PDF-Entwürfen, Invalidierung bei Kontextwechsel, feste KI-Unterstützung ohne Auswahl und erneute Bestätigung alter manueller Entwürfe | `test_wizard_navigation.py` |
| PDF-Upload, echte Extraktion, Vorschau und bestätigte Übernahme für PA1/PA2/BA | `test_pdf_import_frontend.py`, `test_pdf_import.py`; nur Dateiauswahl im AppTest injiziert, Backend/Worker tatsächlich ausgeführt |
| Menschlicher Ablauf und Finalisierung | `tests/integration/test_assessment_frontend.py` |
| Navigation und Backendausfall | `test_frontend.py`, `test_frontend_workspace.py` |
| CSS-Geltungsbereich der Expander und rechnerischer Textkontrast der Seitenleisten-Navigation | `tests/unit/test_sidebar_design.py`; statische CSS-Regression, kein Browser-Renderingnachweis |
| ACL-/Embargo-/Original-PDF-Projektionen | `test_frontend_read_api.py`, `test_evidence_explorer.py` |
| Mehrere Tabs und veraltete Revisionen | `test_review_revisions.py` |
| Befund-/Dokumentfragmente | `test_review_fragments.py` |
| Freigegebene Arbeitsliste, aktuelle Schlussentscheidungen und Kontextfilter | `test_review_worklist.py` |
| Wissenschaftliche Projektion und MANUAL_ONLY | `test_thesishounds2_workflow.py` |
| Pflichtangaben vor Freigabe, Entwurfssicherung, Registerkarten, Befundauswahl je Kriterium, Fallkopf | `test_frontend_rework.py` |
| Zeitformat, Fallreihenfolge, Lücken, JSON-Rundlauf über den Import, Druckansicht, Dokumentsuche | `tests/unit/test_frontend_viewmodels.py` |
| Lokaler Startbefehl (Loopback, Mock, Prozessende, Frontend-Polling und Uploadrahmen) | `tests/unit/test_run_dev.py` |
| Transport, Inhalte und Fehlermeldungen | bestehende Tests unter `tests/security/` |

Dateinamen ohne Präfix liegen unter `tests/integration/`. Streamlit-AppTests und
In-Process-API-Tests sind funktionale Softwareprüfungen, keine Browser-/GPU-Abnahmen.

## Interaktiver HTML-Workflow

Der aktuelle Atlas wurde auf eindeutige IDs, vorhandene Controls, externe Ressourcen
und JavaScript-Syntax geprüft. Ein DOM-Testdouble prüft sechs Ansichten, Drilldown,
Optionalfilter, Technikdetails, Pfeiltasten und Präsentationsmodus.
Die tatsächliche Browser-Sichtprüfung war wegen nicht verfügbarem Browser-Host und
abgelaufener nativer Sitzung blockiert. Dafür werden keine Screenshots oder
bestandenen visuellen Abnahmen behauptet.

## Noch zu prüfen

- Vollständiger Tastaturdurchlauf, sichtbarer Fokus und verständliche Feld-/Fehlerlabels.
- Screenreader, Zoom, Kontrast, lange Inhalte sowie Desktop-/Tablet-/schmale Ansichten.
- Bedienung der Original-PDF und eine bestätigte Geometrie für Belegmarkierungen.
- Menschliche Evidenzprüfung vor Delta und ausdrückliche Übernahmeentscheidungen.
- Zielhost, reale Modellartefakte, unterstützte Browser und Parsergrenzen.

Barrierefreiheit bleibt Entwicklungsziel, keine bestätigte WCAG-Konformität.
[Frontendarchitektur](architecture.md) · [Funktionsstand](../architecture/implementation_status.md).
