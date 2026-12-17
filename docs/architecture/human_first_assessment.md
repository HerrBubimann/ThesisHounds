# Human-First und Zustandsübergänge

Stand: 13.12.2026. `AssessmentWorkflow` ist die maßgebliche Steuerung für die
unabhängige menschliche und KI-gestützte Begutachtung. Es gibt keinen zweiten Fallstore.

## Unabhängigkeit und bestätigte Eingabe

Bei Anlage bestätigt `profile_confirmed: true` Dokument, Katalog und Modus.
Die Bindung umfasst Text/Metadaten, Profil, institutionellen Regelstand und Modus.
Beispiel- oder Experimentprofile erhalten dadurch keine Hochschulverbindlichkeit.
Ein geändertes Original oder Profil erfordert einen neuen Fall.

Die KI erhält nur eigene Kopien des zugelassenen Dokuments und Katalogs sowie
autorisierte lokale Prüfdaten und Budgets. Menschliche Entwürfe, Importvorschauen,
Erstbewertungen, Notenannahmen und Schlussentscheidungen gehören nicht in diesen Kontext.
Die menschliche und die KI-Prüfung dürfen unabhängig voneinander laufen.

## Erstbewertung und Freeze

Pflichtkriterien müssen vollständig, eindeutig und mit eigener Beobachtung und
Begründung vorliegen. Fremde/duplizierte IDs und leere Pflichttexte werden abgewiesen.
Optionale Kriterien dürfen fehlen; begründetes NOT_ASSESSABLE ist zulässig.
Stärken, Schwächen und Rückfragen haben keine Quote. Die Software beweist nicht,
dass ein Mensch die Arbeit gelesen oder wissenschaftlich verstanden hat.

JSON-/YAML-/PDF-/DOCX-Importe erzeugen lokale Vorschauen mit Originaltext,
Zuordnung, unbekannten Feldern und fehlenden Kriterien. Keine KI ergänzt Bewertungen.
Die menschliche Bestätigung der Vorschau ersetzt nicht die vollständige Einreichung.
Der eingefrorene `HUMAN_INITIAL_REVIEW` ist unveränderlich. Korrekturen gehören in
spätere versionierte Entscheidungen, Feedback oder Notizen.

Optionales Prüferfeedback (`HumanReviewSubmission.feedback`: Freitext je Abschnitt 1–4
des Gutachtenbogens und zusammenfassend) ist Teil dieses Snapshots und wird von der
bestehenden Integritätsprüfung erfasst. Ein optional eingelesener Bewertungskatalog
liegt getrennt als fallbezogener `DRAFT` (`record.catalog_draft`, nur RAM). Er ist
weder Teil der Bindung noch der Snapshots, aktiviert keine Kriterien, Schwellen oder
Gewichte und erreicht wie das Feedback nie den unabhängigen KI-Zweig. Eine Aktivierung
setzt die verantwortliche fachliche Freigabe voraus und ist nicht implementiert.

## Zustände und Freigabe

Menschlicher Fortschritt, KI-Ausführung und Offenlegung sind getrennte Zustände;
die bestehenden öffentlichen Kompatibilitätslabels bleiben erhalten.

```mermaid
flowchart TB
  Create[Fall und Modus bestätigt] --> Mode{Modus}
  Mode --> Human[Menschlicher Entwurf]
  Human --> Freeze[Unveränderlicher Human-Snapshot]
  Mode -->|AI_ASSISTED| AI[Unabhängige KI-Prüfung]
  AI --> Seal[Vollständiger KI-Snapshot unter Embargo]
  Freeze --> Gate{Integrität, Rolle, Sicherheit und explizite Freigabe}
  Seal --> Gate
  Gate --> Evidence[Evidenzansicht]
  Evidence --> Decide[Menschliche Schlussentscheidung]
  Freeze -->|MANUAL_ONLY ohne KI| Decide
  Decide --> Draft[Deterministischer Entwurf]
  Draft --> Final[Ausdrückliche menschliche Finalisierung]
```

Ein fertiger KI-Zweig öffnet keinen Vergleich. Das Servergate verlangt beide
vollständigen, passenden Snapshots, menschliche Zustimmung und geklärte
Sicherheitssperren. Integrität von Dokument/Katalog, Graph/Projektion und Ledger
wird bei erneutem Zugriff geprüft. Teilfreigabe bleibt deaktiviert.
[Vollständige Offenlegungsregeln](review_embargo.md).

## MANUAL_ONLY, Fehler und Lebenszyklus

MANUAL_ONLY startet keine KI-Jobs, erzeugt keinen KI-Graph und benötigt keinen
KI-Snapshot. Nach dem menschlichen Freeze folgen Schlussentscheidungen, Entwurf
und Finalisierung. Die manuelle Prüfung nach einer assistierten Freigabe ist ein
anderer Schritt und kein Embargobypass.

Pflichtausfälle, Timeout oder Abbruch führen im aktuellen Workflow zu einem
gesperrten terminalen Zustand; ein neuer Fall ist erforderlich. Die Jobbibliothek
kann begrenzte Retries und Lease-Reclaims prüfen, ohne eine vollständige
Fall-Recovery zu behaupten. Neustart verliert die flüchtigen Fälle und Zuweisungen;
eine alte ID oder ein UI-Flag gibt nichts frei.

Die Freigabe-/Revisionsschritte laufen synchron ohne Yield in einem Backendprozess.
Mehrere Worker, dauerhafte Auditarchivierung und Hochschulidentitäten sind nicht
implementiert. [Ledger](human_decision_ledger.md), [API](../frontend/api_integration.md),
[Bedienung](../frontend/review_workflow.md).
