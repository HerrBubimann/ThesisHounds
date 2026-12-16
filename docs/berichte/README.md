# Arbeitsberichte & Notizen (`docs/berichte/`)

> **Wichtig — kein Ground-Truth-Status!**
> Dateien in diesem Ordner sind **nicht verbindliche Arbeitsartefakte** (Meeting-Notizen,
> Brainstorming-Auswertungen, einmalige Analysen, Zwischenberichte).
> Bei jedem Widerspruch gelten ausschließlich die **12 kanonischen Ground-Truth-Dateien**
> direkt in [`docs/`](../README.md) — zentral das [einheitliche Gesamtkonzept v1.3](../gesamtkonzept.md).

## Die 4 verbindlichen Regeln für `docs/berichte/`

1. **Kein Ground-Truth-Status:** Hier liegen keine verbindlichen Konzepte, Architekturentscheidungen,
   offiziellen Testnachweise oder Freigaben. Sobald eine Erkenntnis verbindlich wird, gehört sie
   in den zuständigen Slot direkt unter `docs/` (siehe [Dokumentationskonzept](../dokumentationskonzept.md)).
2. **Datums-Präfix Pflicht:** Jede Datei heißt `YYYY-MM-DD_kurztitel.md`
   (z. B. `2026-12-16_abstimmung_palleduhn.md`), damit das Alter sofort erkennbar ist.
3. **Pflicht-Kopf (2 Zeilen):** Jede Datei beginnt oben mit Zweck und Übernahme-Status:
   ```markdown
   > **Zweck:** Kurze Beschreibung (1 Satz)
   > **Status:** `OFFEN` | `EINGEARBEITET in docs/<slot>.md` | `ARCHIV`
   ```
4. **Aufräum- & Sicherheitsregel:**
   - **Keine HTML-Workflows** (im Repo existiert weiterhin genau eine HTML-Datei: [`docs/gesamtkonzept_workflow.html`](../gesamtkonzept_workflow.html)).
   - **Keine vertraulichen Arbeiten, Prompts oder personenbezogenen Daten** (`privacy_dlp.py` gilt auch hier).
   - **Keine Unterordner** in `docs/berichte/`.
   - Erledigte Arbeitsberichte (`EINGEARBEITET`) werden spätestens am nächsten Meilenstein gelöscht.
