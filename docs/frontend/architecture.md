# Frontend-Architektur

Stand: 15.12.2026. Streamlit ist die einzige Oberfläche. FastAPI erzwingt Rechte,
Integrität und Freigaben; versteckte UI-Elemente sind keine Sicherheitsgrenze.
Es gibt keine zusätzliche React-/Node-Buildkette und keinen dauerhaften Browserstore.

## Module und Navigation

| Modul unter `frontend/` | Aufgabe |
|---|---|
| `app.py`, `navigation.py` | App-Shell, fachliche/technische Seiten und Navigation |
| `pages.py` | Dashboard, Fallliste, Anlageassistent, Modell-/Sicherheits-/Systemseiten |
| `wizard.py` | Flüchtiger Schrittstatus des Anlegeformulars, erlaubte Rück-/Vorsprünge und Rücksetzen abhängiger Bestätigungen; keine zweite Backend-Zustandsmaschine |
| `assessment_review.py` | Menschlicher Review, Freigabe, wissenschaftliche Projektion und Schlussentscheidungen |
| `evidence.py` | Textleser, Original-PDF, Such-/Filteransichten und servergeprüfte Originalbelege |
| `sources.py` | Quelleninspektor und institutionelle Richtlinienvorschau |
| `api_client.py`, `egress.py` | Zentraler gepinnter Backendclient, Größen-/Timeoutgrenzen und sichere Fehlermeldungen |
| `revision_editor.py` | Explizite gelesene Revision, Entwurferhalt und Abgleich nach Konflikten |
| `retention.py` | Lokale Ablaufanzeige aus `expires_at`, ohne Verlängerung der Frist |
| `design.py`, `viewmodels.py` | Gemeinsame Gestaltung (Seitenkopf, Fortschrittsleiste, Statusbadges, Hinweisbox), Statussprache und reine Ansichtsaufbereitung |
| `report_export.py` | Eigenständige, escapte HTML-Druckansicht des menschlichen Entwurfs ohne Skripte oder externe Ressourcen |
| `control_center.py` | Ausdrücklich gekennzeichnete technische Legacy-Experimente |

Gutachter beginnen mit Dashboard/Fallliste und Anlage. Quellen-/Richtlinienseiten
und technische Modell-/Agenten-/Sicherheits-/Systemansichten sind getrennt erreichbar.
Der aktuelle Fall und Formularzustand sind an die Assessment-ID gebunden.

## Darstellung und Sitzungszustand

Native Streamlit-Komponenten nutzen gemeinsame Design-Tokens, sichtbare Labels,
ruhige Statusfarben und Leer-/Fehlerzustände. Benutzerdaten werden als Text oder
sicher escaped ausgegeben. Assets, PDF-Worker und Fonts bleiben lokal.
Jede Seite besitzt eine eigene Hauptüberschrift; ein schmaler Hinweis markiert den
Testbetrieb. Fallansichten zeigen Kopf, Fortschrittsleiste und nächsten Schritt;
die Fortschrittsleiste hat eine gleichlautende Textfassung für Screenreader.
Badgefarben sind reine Darstellung und bewerten keine Arbeit. Vor der Freigabe
stehen Dokument und Formular nebeneinander; nach der Freigabe gliedern Registerkarten
Übersicht, Belege, Entscheidungen, Gutachten und weitere Prüfungen.
Registerkarten sind die Alternative zur Drei-Spalten-Ansicht auf kleineren Displays.
Barrierefreiheit ist Entwicklungsziel; eine umfassende Konformitätsabnahme fehlt.

Die dunkle Seitenleiste besitzt eigene Farben für aufklappbare Bereiche sowie
normale, hervorgehobene und ausgewählte Navigationsschaltflächen. Weiße
Expanderflächen sind auf den Hauptbereich begrenzt, damit sie die hellen
Beschriftungen der Seitenleiste nicht überlagern.

Die Anlegeschritte sind native Schaltflächen in einer umbrechenden horizontalen
Leiste. Der erste noch unvollständige Vorgänger begrenzt die erreichbaren Schritte.
Unveränderte Formularangaben und die ausgewählte PDF bleiben bei Rücksprüngen im
Sitzungsentwurf; neue Kontext-/Dokumentwerte setzen abhängige Bestätigungen zurück.
Streamlit entfernt ausgeblendete Widgetwerte, deshalb bleiben dafür getrennte
Sitzungswerte erhalten. Das erzeugt keine Browser-/Dateipersistenz. Alle
serverseitigen Freigaben gelten zusätzlich und bleiben unverändert.
Neue Fälle aus dem Assistenten erhalten fest `AI_ASSISTED`; ein Radiofeld für
den Bewertungsmodus entfällt. Alte manuelle Anlegeentwürfe verlieren vor der
Umstellung ihre finale Bestätigung. Vorhandene Fälle und Importaufträge werden
nicht verändert; `MANUAL_ONLY` bleibt im Backend-/API-Vertrag erhalten.

Entscheidungs- und Notizformulare behalten ihre gelesene Revision über Neuläufe.
Ein neuer Backendstand überschreibt diese Basis und den eigenen Entwurf nicht
automatisch. Bei HTTP 409 wird ausdrücklich abgeglichen; kein automatischer zweiter POST.

Text, Original-PDF und Befundfilter sind getrennte Fragmente. Jeder Abruf geht erneut
durch die Backendpolicy; Dokument/PDF oder Berechtigungen werden nicht als dauerhafte
Clientfreigabe gecacht. Aktive Läufe werden im Fünf-Sekunden-Fragment abgefragt,
im Ruhezustand wird nicht laufend gepollt. Ein eigenes Fragment aktualisiert die
verbleibende Aufbewahrungszeit lokal; die Anzeige ändert keine Backendfrist.

## Evidenz und Grenzen

Vor Freigabe sind nur zulässige Dokument-/Statusdaten sichtbar. Danach stehen
Originaltext, Gegenbelege, Abdeckung, offene Fragen und Prüfprotokoll vor optional
eingeblendeten Bewertungsunterschieden. Übernahmen und Urteile sind nicht vorgewählt.
Eine serverseitig erzeugte Arbeitsliste zeigt offene Schlussentscheidungen,
ungeprüfte Belege, Konflikte und nicht ausgeführte Prüfschritte je Kriterium.
Das Frontend stellt diese Daten dar; es berechnet keine zweite Bewertungslogik.
Die Befundfilter lesen bei Fragment-Neuläufen den freigegebenen Vergleich erneut.
Beleg und Gegenbelege stehen nebeneinander; Graphdetails bleiben aufklappbar.
Der PDF-Viewer nutzt registrierte, serverseitig erneut geprüfte Originale; aus
Textoffsets werden keine PDF-Boxen erfunden.

Sitzungsentwürfe und Backendfälle bleiben flüchtig. Evaluations-Report-API,
Assessment-Teilagenten-Liveereignisse, synchronisierte PDF-Geometrie und vollständige
visuelle/Barrierefreiheitsabnahme fehlen. RESTRICTED-Diskussion ist im aktuellen
Modus für Modelle gesperrt. Der Export enthält deterministisch menschliche Entscheidungen;
die Druckansicht verändert den Entwurfstext nicht. Der optionale JSON-Download des
Sitzungsentwurfs ist eine vom Menschen ausgelöste lokale Sicherung (RESTRICTED), keine
Serverpersistenz.

[Bedienablauf](review_workflow.md) · [API](api_integration.md) ·
[Sicherheit](security.md) · [Tests und Abnahmegrenzen](testing.md).
