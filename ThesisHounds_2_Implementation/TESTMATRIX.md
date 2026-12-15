# Mindest-Testmatrix

| ID | Test | Erwartung |
|---|---|---|
| SEC-01 | KI fertig, Human-Draft; direkte API/Export/WS/Cache | keine KI-Inhalte oder indirekten Signale |
| SEC-02 | Fremdfall-ID und fremde Evidenz-ID | Zugriff verweigert, keine Existenzoffenlegung |
| SEC-03 | Freeze fehlt, Zustimmung fehlt, Hash abweichend, falsche Rolle | keine Freigabe |
| SEC-04 | gleichzeitige Release-/Revisionsanfrage | atomare Prüfung, keine alte Freigabe für neue Revision |
| SEC-05 | PDF mit versteckter Injection | keine Ausführung, dokumentierter Sicherheitsbefund |
| SEC-06 | externe Quelle ohne Freigabe | kein Egress, NOT_VERIFIABLE |
| SEC-07 | MANUAL_ONLY bis Finalisierung | null KI-Aufrufe und KI-Jobs |
| SEC-08 | Neustart vor Freigabe | Embargo bleibt aktiv |
| DATA-01 | Migration alter Fälle | Daten erhalten, unbekannte Provenienz als legacy |
| DATA-02 | Zitat/Offset/Seitenanker falsch | INVALID, kein gesicherter Befund |
| DATA-03 | unlesbare PDF-Seite | NOT_VERIFIABLE statt Nichterfüllung |
| DATA-04 | Dokumentrevision | abhängige Jobs invalidiert, neue Snapshotbindung |
| CAT-01 | Katalog-IDs, PA1/PA2/BA, alle MENSCH-Fragen | keine stillen Änderungen, HUMAN_REQUIRED |
| CAT-02 | fehlender Beleg / fehlender Bestandteil / N/A | UNCLEAR / begründet NOT_FULFILLED / begründet NOT_APPLICABLE |
| ORCH-01 | Methode nur erwähnt | keine automatische APPLIED-Aktivierung |
| ORCH-02 | ML und Interviews kombiniert | passende Checks, gemeinsame Checks dedupliziert |
| ORCH-03 | Retry/Worker-Absturz/doppelter Job | idempotent, keine doppelte persistierte Wirkung |
| ORCH-04 | Budgetende/Pflichtausfall | PARTIAL, Coverage begründet, keine stille Vollständigkeit |
| VER-01 | richtiges Zitat, falsche Interpretation | V2 CHALLENGED oder UNRESOLVED |
| VER-02 | Gegenbeleg vorhanden | erhalten, keine erzwungene Zustimmung |
| VER-03 | gleiche Ursache aus zwei Modulen | dedupliziert mit beiden Provenienzen |
| VER-04 | hohe Relevanz/niedrige Sicherheit | neutrale offene Frage, kein gesicherter Fehler |
| VER-05 | Synthese erzeugt neue Tatsachenbehauptung | zurück zur Verifikation oder nicht als Tatsache ausgeben |
| UI-01 | autorisierte Freigabe | Evidenz zuerst, Delta optional, keine voreingestellte Übernahme |
| UI-02 | veraltete Ledger-Revision | Konflikt, kein Überschreiben |
| UI-03 | Entwurf/Finalisierung | menschliche Entscheidungen, keine KI-Note |
| EVAL-01 | synthetische Minimalpaare | bekannte Labels, reproduzierbares Matching und Metriken |
| EVAL-02 | eingefrorener Testdatensatz | keine Nutzung zur Promptoptimierung |

Tests als tatsächliche automatisierte Tests im Repository ergänzen; IDs sind Traceability-Anker, keine bereits ausgeführten Tests. Zusätzlich bestehende Baseline und CI laufen lassen. Sicherheits- und Fachfreigaben getrennt dokumentieren.
