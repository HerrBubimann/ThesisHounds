# Versionierte Kriterieninterpretationen und Erwartungen

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../../../../../docs/project_status.md) · [Aktuelle Prüfnachweise](../../../../../docs/validation.md).
> Konfigurationsgrenze: Es werden keine offiziellen Hochschulkriterien oder fachlichen Freigaben ergänzt. Die vorhandenen Quellen-/Scope-/Versionsbindungen gelten auch für die lesende Standardsansicht.
<!-- /documentation-review -->

Hier liegen ausschließlich vom Operator freigegebene PUBLIC-Konfigurationen.
Der ausgelieferte Stand enthält **keine Hochschulfreigabe**, keine Bewertungsanker
und keine erfundenen Unterschiede zwischen PA1, PA2 und Bachelorarbeit.

`prepare_context(profile, program, cohort)` erzeugt eine arbeitsunabhängige,
strukturierte Wiedergabe vorhandener Kriterien. Alle Interpretationen sind PENDING.
Ein autorisierter Fachverantwortlicher ergänzt Interpretation, Anspruchsniveau,
Erwartungen und gegebenenfalls freigegebene Kalibrierungsanker.
`AcademicContextRegistry.approve` verlangt die serverseitige Berechtigung
`approve_rubric`; die synthetische Demoidentität besitzt sie nicht.

Die versionierten JSON-Dateien enthalten einen vollständigen Profilhash und den
exakten Studiengang-/Jahrgang-/Arbeitstyp-Scope. Zwei freigegebene Versionen mit
demselben Katalogscope werden nicht automatisch nach „neueste“ ausgewählt.
Eine neue Kontextversion erfordert explizite Operator-Reconciliation vor neuer Anlage.
Bestehende Begutachtungen behalten ihren gebundenen Snapshot.

Speicherformat: `context-<sha256>.json` plus `approval-<sha256>.json`.
Lokale Dateirechte schützen die Operator-Vertrauensgrenze; Hashes sind keine
Signaturen. Hochschul-SSO, private Ablage und revisionssichere Archivierung sind
weiterhin externe Freigabepunkte. Keine studentischen Arbeiten hier speichern.
