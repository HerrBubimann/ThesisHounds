# Versionierte Bewertungsprofile und Freigabe

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Profile bleiben die maßgebliche Kriterienquelle. Interpretationen und Erwartungen binden deren vollständigen Hash; die neue Ansicht erklärt sie, ohne neue amtliche Anforderungen zu erzeugen.
<!-- /documentation-review -->

Die drei Kandidaten liegen unter
`config/institutions/dhbw/mosbach/data_science_ai/profiles/{pa1,pa2,ba}.yaml`.
Sie enthalten die jeweilige Kohorte, Version, Regel-ID, Kategorie, Verpflichtungsgrad,
Messverfahren, Parameter, Originaldokument/Fundstelle und Freigabestatus.
Gewichte und Maximalpunkte sind optional; nur tatsächlich im gemeinsamen Formular
gefundene Kategorie-Maximalpunkte wurden eingetragen. Die älteren synthetischen
Beispielprofile bleiben eine ausdrücklich gekennzeichnete Demonstration.

Importablauf für autorisierte lokale Operatoren:

1. Öffentliche Herkunft, Lizenz und genaue Dokumentversion unabhängig prüfen.
2. Metadaten nach `SourceDocument` bereitstellen; Klassifizierung ist standardmäßig RESTRICTED.
3. Ausschließlich ausdrücklich öffentliche Dateien offline importieren:

```powershell
$env:PYTHONPATH='backend'
.venv\Scripts\python.exe -m app.knowledge.cli public-guideline.pdf metadata.yaml `
  --store C:\ApprovedPublicLibrary --curator reviewer-id --public-provenance-reviewed
```

4. Import bleibt `CANDIDATE`. PDF/DOCX/DOTX/XLSX/Markdown/HTML/YAML/JSON werden
   begrenzt lokal extrahiert. Keine Makros, Formelauswertung, externen Ressourcen,
   OCR, visuelle Vollständigkeit oder zuverlässige Seitengeometrie werden behauptet.
5. Kriterien und Zahlen manuell mit Originalfundstellen abgleichen. Palleduhn-Original
   erst nach Bereitstellung identifizieren; Beispielkriterien niemals als sein Original ausgeben.
6. Gültigkeit, Jahrgang, StuPrO und Konflikte durch zuständige Personen bestätigen.
   Separate `HumanApproval`-Belege binden Reviewer, Zeitpunkt und Inhaltshash.

**Der Entwicklungsserver hat keinen Freigabe-/Import-HTTP-Endpunkt und lädt keine
Approval-Dateien aus dem Repository.** Die Bibliothekslogik für überprüfte Freigaben
wird synthetisch getestet; produktive Rollen-/Freigabespeicherung bleibt gesperrt,
bis Identität, Parser und Speicher auf der Hochschule abgenommen sind. Eine
CLI-Angabe ist kein SSO-Rollennachweis und autorisiert keine vertraulichen Importe.

`KnowledgeStore` speichert Originalhash/Extraktion/Metadaten in einer privaten
Verzeichnisstruktur außerhalb des Repositorys. Exklusive Dateierstellung und
Symlink-/Traversal-/ZIP-Expansionsprüfungen begrenzen Dateirisiken. Geprüfte öffentliche
Bibliotheksbestände haben einen anderen Lebenszyklus als flüchtige Begutachtungsdaten.
Private Bibliotheken und analyseübergreifende RAG-Indizes sind nicht freigegeben.

Formalien liefern PASS/FAIL nur bei aktiver Regel und zuverlässigem Messwert.
Seitenumfang verwendet eine überprüfte, dokumenthashgebundene Inhaltssegmentierung;
die Gesamtzahl der PDF-Seiten wird nie als Inhaltsumfang ausgegeben. Unklare Grenzen,
Layout, Unterschriften und organisatorische Nachweise bleiben `MANUAL_REVIEW_REQUIRED`.
Die Abstractzählung unterstützt explizit abgegrenzte Textblöcke; unsichere Seitenumbrüche
werden nicht als vollständiges Abstract gezählt.

## Anwendbarkeit und Quellenhierarchie

Die anwendbare Studien- und Prüfungsordnung bildet den Rahmen. Darunter gilt die
Reihenfolge: DS/KI Mosbach für konkreten Jahrgang → Mosbacher Bewertungsbogen →
ausdrücklich delegierte WI-Mosbach-Vorgaben → Fakultät Wirtschaft Mosbach →
DHBW-Ergänzungen → allgemeine Wissenschaftsstandards → andere Standorte nur Orientierung.

| Studiengang | Jahrgang | Arbeit | Öffentliche Kandidaten | Noch fehlend |
|---|---|---|---|---|
| DS/KI Mosbach | DS25 | PA1 | DS-Seite, PA1-Paket, gemeinsames Formular, Fakultät 5.0 | StuPrO-/Versionsbindung, Konfliktentscheidung, menschliche Freigabe |
| DS/KI Mosbach | DS24 | PA2 | DS-Seite, PA2-Paket, gemeinsames Formular, Fakultät 5.0 | Wie oben; widersprüchlichen Moodle-Jahrgang klären |
| DS/KI Mosbach | DS23 | BA | DS-Seite, BA-Paket und BA-Regeln 2026, gemeinsames Formular, Fakultät 5.0 | Dokumentkopf „Stand 2024“ versus Titel 2026 und Seitenzählung klären |
| DS/KI Mosbach | andere | alle | kein übertragbares Profil | Originalvorgaben für genaue Kombination |
| WI Mosbach | alle | alle | noch kein eigenständiges Profil | Programmeigene Bestätigung; DS-Delegation legitimiert keine umgekehrte Übertragung |
| andere Standorte | alle | alle | höchstens Orientierung | niemals automatisch verbindlich |

`InstitutionalRegistry.resolve` wählt **exakt** Studiengang, Jahrgang und Arbeitstyp.
Mehrere Profilversionen werden nicht durch eine vermeintlich neueste ersetzt.
Unbekannte Gültigkeit, fehlende Prüfsumme/Freigabe oder offene Konflikte verhindern
Aktivierung. Menschliche Konfliktentscheidungen müssen am Profilhash hängen;
eine rangniedrigere Regel kann dabei den Prüfungsrechtsrahmen nicht überstimmen.
Nicht öffentliche Quellen werden im DEVELOPMENT-Katalog weder inhaltlich noch als
Metadaten ausgegeben. Eine behauptete höhere Clearance öffnet diesen Bestand nicht.

Tests: `test_institutional_rules.py`, `test_academic_privacy.py`, `test_academic_workflow.py`.

Die drei DS-Kandidatenprofile referenzieren `wi-box-palleduhn` zusätzlich in
`candidate_source_ids`. Das Feld nennt nur eine noch zu prüfende Herkunft und
aktiviert keine Regel. Der vorhandene Quelleintrag bleibt CANDIDATE,
MANUAL_IMPORT_REQUIRED, ohne Originalhash oder bestätigte Version. Die Regeln aus
`faculty-5-0` bleiben bis zur Quellen-/Konfliktentscheidung bestehen (PR-H offen).
