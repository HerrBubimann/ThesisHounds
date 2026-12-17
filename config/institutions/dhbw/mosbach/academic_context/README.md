# Versionierte Kriterieninterpretationen und Erwartungen

> Konfigurations-Guardrail · Siehe [DHBW & Katalog](../../../../../docs/dhbw_und_katalog.md) ·
> [Architektur & Verträge](../../../../../docs/architektur_und_vertraege.md) ·
> [Status & Validierung](../../../../../docs/status_und_validierung.md).

Hier liegen ausschließlich vom Operator freigegebene `PUBLIC`-Konfigurationen.
Der ausgelieferte Stand enthält **keine Hochschulfreigabe**, keine Bewertungsanker und keine
erfundenen Unterschiede zwischen PA1, PA2 und Bachelorarbeit.

- `prepare_context(profile, program, cohort)` erzeugt eine arbeitsunabhängige Wiedergabe (`PENDING`).
- `AcademicContextRegistry.approve` verlangt die serverseitige Berechtigung `approve_rubric`; die
  synthetische Demoidentität besitzt sie nicht.
- Zwei freigegebene Versionen desselben Scopes werden nicht automatisch nach „neueste“ ausgewählt.
- Speicherformat: `context-<sha256>.json` plus `approval-<sha256>.json` (max. 200.000 Bytes).
- **Keine studentischen Arbeiten oder vertraulichen Inhalte hier speichern.**
