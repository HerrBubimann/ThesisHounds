# Implementierungsstatus

Stand des Codeabgleichs: 15.12.2026 (inklusive PDF-Import). Die Software ist eine lokale Entwicklungsbasis.
Implementiert bedeutet weder institutionell freigegeben noch wissenschaftlich validiert.
Ausgangscommit der 2.0-Erweiterung: `bfa9505c9e4024e336db65117742a72cf3a0bc9c`.
Aktuelle Testnachweise stehen ausschließlich in [validation.md](../validation.md).

## Gelieferter Stand

| Bereich | Implementierung | Grenze / ausstehende Voraussetzung |
|---|---|---|
| Human-First | Unabhängige Erstbewertung, unveränderliche Snapshots, explizite Freigabe und MANUAL_ONLY | Gemeinsame Demo-Identität; keine Hochschul-SSO-/Mandantenabnahme |
| Prüferfeedback | Optionaler Freitext je Abschnitt 1–4 des Gutachtenbogens plus Gesamtfeld im Formular der Erstbewertung; eingefroren mit dem Snapshot; nie im KI-Kontext | Keine Punkte-/Notenerfassung; Änderungen nach der Freigabe nur über bestehende versionierte Wege |
| Katalogimport | Optionaler PDF-/DOCX-Katalog als fallbezogener editierbarer `DRAFT` ohne Modell: Abschnitte, Kriterien, Beschreibungen, ausdrücklich angegebene Gewichte mit Fundstellen und Markierungen; Zuordnung nur bei exakt gleichem Wortlaut/Kurznamen; IDs und 13 Mensch-Fragen erhalten | Keine Aktivierung oder Profilumwandlung (fachliche Freigabe ausstehend); PDF ohne Tabellenlayout; keine OCR; RAM, mit dem Fall gelöscht |
| PDF-Import | Betreibergebundener UI-Upload für PA1/PA2/BA, bestehender begrenzter PDF-Worker mit echtem Seitenfortschritt, vollständiger Textindex und Originaloffsets, Vorschau, Hashbestätigung, Abbruch, bis zu drei Versuche, ACL/TTL/Delete/Shutdown | Maximal 30 MB/200 Seiten/2 MB Text/4096 Abschnitte; Grenzen absenkbar; keine OCR/visuelle Vollständigkeitsgarantie, unvollständige Übernahme gesperrt; RAM, keine Recovery nach Backendneustart; echte lokale Inferenz weiter PA1-Pilot |
| Studiengang/Jahrgang | Regelbasierter Deckblattvorschlag im PDF-Import mit Status, Sicherheit und inhaltsfreien Fundstellen; Abgabejahr wird nie Jahrgang; Profilvorschlag nur bei genau einem freigegebenen Profil | Noch keine Anzeige/Korrektur im Assistenten und keine serverseitige Pflichtbestätigung bei der Übernahme; Kurscode-Schema unbestätigt; keine OCR |
| Evidenzgraph | Versionierte exakte Textspannen, Struktur-/Claim-Kandidaten und gemeinsame Graphversion | Kein vollständiges semantisches Dokumentverständnis; OCR/visuelle Objektgeometrie begrenzt |
| Befunde | Unified Finding Contract, Gegenbelege, getrennte Relevanz/Sicherheit und Versionsmanifest | Legacy-Kandidaten bleiben eigene Kompatibilitätsdaten; keine fachliche Wahrheitsgarantie |
| Katalog | Unveränderte 4/18/126-Identität und PA1/PA2/BA-Zuordnungen; 13 HUMAN_REQUIRED, 113 BLOCKED_APPROVAL | Kein freigegebener automatischer 126-Fragen-Executor oder Punkte-/K.o.-Maßstab |
| Adaptive Planung | Bestehender Planner, verbindliche Beispielkriterien, begrenzte Zusatzmandate und Budgets | Elf Methodenprofile DRAFT; keine automatische normative Aktivierung |
| V1–V5 | Exakte Anker, vorhandene semantische/adversariale Gegenprüfung, Dublettengruppen, Konflikte und extraktive Synthese | V2/V3 verwenden bestehende Gegenprüfung; Panel und garantierte semantische Richtigkeit fehlen |
| Wissenschaftliche Spuren | Argumentations-/Claim-, Methoden-, Quellen- und Zahlen-/Balanceprüfungen | Alignment, Validität, Beitrag und Reproduzierbarkeit bleiben beleggebundene Kandidaten |
| SQLite | Additive Migration 001, zusammengesetzte Fall-/Graph-FKs, unveränderliche Versionen, Claims/Leases und Ledger-Spiegel | Runtime `:memory:`; keine vollständige verschlüsselte Fall-Recovery oder verteilten Modul-Checkpoints |
| Referenzen | Lokale Bibliotheksverträge mit Lizenz, Freigabe, Version, Scope und Prüftermin | Kuratierte lizenzierte Originalquellen fehlen; DOI-Existenz ist keine Citation Integrity |
| Cockpit | Fallkopf mit Fortschritt und nächstem Schritt, Dokument neben der Erstbewertung, Pflichtangabenprüfung vor Freigabe, Registerkarten nach Freigabe, Originaltext/-PDF, Belege/Gegenbelege, Arbeitsliste mit Kontextlücken und tatsächlicher Ausführung, offene Entscheidungen und optionaler Delta-Vergleich | Synchronisierte PDF-Boxen, vollständige Barrierefreiheits- und neue Browserabnahme fehlen |
| Entscheidungen | Menschliche Versionen, optimistic concurrency, Hashkette, deterministischer TXT-/Markdown-Entwurf und eigenständige HTML-Druckansicht (Browser-PDF) | Kein revisionssicheres Archiv; kein direkter DOCX-/serverseitiger PDF-Export |
| Lokaler Start | `infrastructure/scripts/run_dev.py` startet Backend und Frontend im Mock-Modus auf Loopback und stoppt beide | Entwicklungswerkzeug; kein Server- oder Pilotbetrieb |
| Evaluation | Getrenntes A–E-Lab, mechanische Metriken, Adjudikationsschnittstellen und eingefrorene Testmanifest-Grenzen | Keine repräsentativen Expertenlabels, realen Qualitäts-/Bias-/Zeitersparnisresultate |
| Lokale Inferenz | Mock; gesondert freizugebende Ollama-/vLLM-/Magnitude-Piloten | Keine reale Modell-/GPU-/Netz-/Cacheabnahme durch Mocktests |
| Dependency-Sicherheit | Feste Legacy-Sequenz ohne ungenutzten LangGraph-/orjson-Abhängigkeitsbaum | Saubere Installation aus aktuellen Locks nötig; kein generelles Sicherheitszertifikat |

## PDF-Import: Akzeptanzumfang

| Akzeptanzkriterium | Gelieferter Nachweis / Grenze |
|---|---|
| Vollständige PDF über die Oberfläche | Implementiert für SHA-256-betreiberfreigegebene synthetische/öffentliche Testdateien; Dateiauswahl und Drag-and-drop über Streamlit |
| Upload bis Begutachtung durchgängig | AppTests für PA1/PA2/BA führen echte API-/Worker-Aufrufe und bestätigte Fallanlage aus; Dateiauswahl wird im Test injiziert, keine neue Browserabnahme |
| Jede Seite verarbeitet oder als nicht auswertbar ausgewiesen | Seitenstatus und echte Zähler; auch leere/Scan-Seiten bleiben in der Extraktion; 200-Seiten-Test und Teilverlusttest |
| Keine stillen Kürzungen | Import-/Text-/Block-/Chunklimits führen zu Ablehnung; alle akzeptierten Textabschnitte verfügbar; vollständige semantische KI-Abdeckung bleibt durch bestehende Kontexte/Budgets begrenzt und ausgewiesen |
| Belege auf Originalseiten zurückführbar | Originalhash und exakte Seitentextoffsets geprüft; Seitenauswahl im PDF-Viewer, keine automatische Beleg-/PDF-Boxsynchronisierung |
| Fehler und Wiederholung | Verständliche feste Fehler, Abbruch, bis zu drei Versuche, idempotenter Upload/Übernahme; nach Backendneustart erneuter Upload statt persistenter Recovery |
| Menschliche Erstbewertung und Freigabe | Bestehende unabhängige Snapshots, Embargo, MANUAL_ONLY und menschliche Entscheidungen erhalten; keine AI-Noten |
| Datenschutz, Berechtigungen und Löschen | Gleiche Objekt-ACL; Prüfung nach asynchronem I/O, konkurrierende Bestätigungen, Delete/TTL/Shutdown getestet; private Produktion und physische Löschgarantie weiterhin nicht freigegeben |
| Automatisierte Tests / Regressionen | Aktuelle, tatsächlich ausgeführte Ergebnisse und Gategrenzen ausschließlich in [validation.md](../validation.md) |

Kein neuer Assessmentstore, Modelltransport, Grading-Executor, Broker oder
Datenbankserver. Keine Datenbankmigration: vorhandene SQLite-Migration und
flüchtige Haltung bleiben bestehen. Die neue `Document.structure_version` ist
ein additives Modellfeld; vorhandene Dokumente erhalten den bisherigen Standard.

Die Anlegeschritte sind über native Schaltflächen direkt erreichbar, sobald
ihre Vorgänger vollständig sind. Rücksprünge bewahren Sitzungsentwürfe und
PDF-Auswahl; geänderte Vorgaben setzen abhängige Bestätigungen zurück. Das ist
Formularnavigation im Frontend, keine Änderung der serverseitigen Freigaben.
Der Anlegeassistent erstellt neue Fälle ausschließlich mit `AI_ASSISTED` und
enthält keine Modusauswahl. Der bestehende API-Vertrag und vorhandene
`MANUAL_ONLY`-Fälle bleiben unverändert; alte manuelle Formularentwürfe erfordern
vor Neuanlage im Standardablauf eine erneute Bestätigung.

Die technischen Seitenleistenmenüs verwenden eigene dunkle Expanderflächen
und lesbare Navigationsfarben. Die statische CSS-Regression ersetzt keine
visuelle Browserabnahme. Der lokale Launcher aktiviert das Erkennen von
Frontend-Codeänderungen und den 30-MB-Uploadrahmen.

## Prioritäten und Freigaben

| Paket | Lieferstand | Nächster erforderlicher Schritt |
|---|---|---|
| P0 Audit | Verfügbarer Code, Referenzdateien, Katalogidentität und Baseline geprüft | Autoritative Hochschuloriginale und Stakeholderentscheidungen bereitstellen |
| P1 Daten/Sicherheit | Graph, Verträge, Migration, Integrität und geschützte Projektion | Verschlüsselte Gesamtfallhaltung, Identität, Restore und Parserhost abnehmen |
| P2 Framework/Orchestrator | Frage-/Methodenverträge, Root-Job und konservative Verifikation | Offiziellen Frage-Executor und fachlich freigegebene Methoden integrieren |
| P3 Cockpit/Referenzen | Evidenzansicht, Ledger und Referenzhülle | Lizenzierte Originale, PDF-Geometrie und Nutzerabnahme |
| P4 Evaluation | Technischer Runner und Datensatzgrenzen | Expertenreferenzen, Studie und bestätigte Akzeptanzwerte |

Teilfreigabe, Panel, visuelle Modelle, externe Literaturabfragen, Graphdatenbank und
produktiver Mehrbenutzerbetrieb bleiben deaktiviert oder außerhalb der gelieferten
Fähigkeiten. Ein erfolgreicher Root-Job und dispositionierte Fragen bedeuten keine
wissenschaftlich vollständig ausgeführten 126 Prüfungen.

[Anforderungen und Mindesttestzuordnung](../requirements/traceability.md) ·
[Offene Entscheidungen](../stakeholders/open_questions.md) ·
[Produktionsvoraussetzungen](../security/production_readiness.md).
