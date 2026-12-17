# Implementierungsstatus

Stand des Codeabgleichs: 17.12.2026 (inklusive HPC-Modus). Die Software ist eine lokale Entwicklungsbasis.
Implementiert bedeutet weder institutionell freigegeben noch wissenschaftlich validiert.
Ausgangscommit der 2.0-Erweiterung: `bfa9505c9e4024e336db65117742a72cf3a0bc9c`.
Aktuelle Testnachweise stehen ausschließlich in [validation.md](../validation.md).

## Gelieferter Stand

| Bereich | Implementierung | Grenze / ausstehende Voraussetzung |
|---|---|---|
| Human-First | Unabhängige Erstbewertung, unveränderliche Snapshots, explizite Freigabe und MANUAL_ONLY | Gemeinsame Demo-Identität; keine Hochschul-SSO-/Mandantenabnahme |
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
| HPC-Modus | `run_dev.py --inference hpc`: vLLM-Job auf Abruf auf dem DHBW-Cluster hinter SSH-Tunnel, gepinnte Hostschlüssel, Snapshot-Prüfsummen im Job, Leerlauf-/Zeitlimit, Statusanzeige mit Embargo | vLLM 0.34.0 und Qwen3-8B installiert, serverseitige Inferenz über den Tunnel gemessen. Registry-Eintrag `qwen3_hpc` am 16.12.2026 freigegeben (außerhalb des Repositorys); externe Konfiguration, `serving.env`, Pilotprofil `pa1-hpc-pilot` und ein synthetisches Dokument sind angelegt und bestehen die Startprüfungen. Am 17.12.2026 lief der volle App-Pfad live (synthetisches Dokument, PA1-Bewertung bis Abschluss); die KI-Befunde waren durchweg `NOT_ASSESSABLE`, die Qualität ist nicht belegt. Fingerprints sind nicht vom Administrator bestätigt |
| Dependency-Sicherheit | Feste Legacy-Sequenz ohne ungenutzten LangGraph-/orjson-Abhängigkeitsbaum | Saubere Installation aus aktuellen Locks nötig; kein generelles Sicherheitszertifikat |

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
