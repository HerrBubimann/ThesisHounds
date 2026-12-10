# RubiSCoT: kontrollierte ThesisHounds-Adaption

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Die Adaption nutzt zusätzlich dieselbe lesbare Kriterienbasis für Menschen und KI. Kalibrierungsbeispiele bleiben aus der regulären Vorabansicht und ankerfreien Bedingungen ausgeschlossen.
<!-- /documentation-review -->

Quelle: [Originalfassung 2510.17309v1, Kapitel 3.3](https://arxiv.org/html/2510.17309v1).
Die Quelle beschreibt Vorprüfung, sechs Bewertungsgruppen, Content Extraction/Flow,
Rubrikbewertung sowie Zusammenfassung. Sie nutzt Erwartungsdokumente, schlägt eine
Bachelor-/Masterzuordnung und generierte Rubriken mit Prozentstufen vor.
Das ist ein methodisches Artefakt, kein hier reproduzierter Wirksamkeitsbeleg.

| Schritt der Adaption | Vorhandener Integrationspunkt | Konkrete Grenze |
|---|---|---|
| 1 Vorprüfung | document_security; document_intelligence; AssessmentRequest | Arbeitstyp aus bestätigtem Scope; keine Ableitung neuer Maßstäbe aus Dokumenttext |
| 2 Kriterienverständnis | rubric_understanding.prepare_context / Registry | strukturiert vor Bewertung, unabhängig vom Dokument; neue Interpretation nur nach Fachfreigabe |
| 3 Erwartungsdokument | AcademicContext.expectations | versioniert, Profilhash/Studiengang/Jahrgang; Empfehlung bleibt unverbindlich |
| 4 Anspruchsniveau | freigegebenes AcademicContext.academic_level | ohne Freigabe UNSPECIFIED; keine erfundenen PA1/PA2/BA-Unterschiede |
| 5 Content Extraction | ScientificClaim, ASPECTS, DocumentStructure | exakte Passagen, Problemstellung/Durchführung ergänzt; Kandidaten statt bewiesener Semantik |
| 6 Flow Analysis | ScientificRelationship, consistency_map, relationship_graph | Methode↔Frage, Ergebnisse↔Frage, Schluss↔Ergebnis, Limitationen, Widersprüche; Originalbelege beider Seiten |
| 7 Einzelbewertung | AISecondReviewer._observe / vorhandene feste und begrenzte adaptive Rollen | aktive Kriterien bleiben unverändert, keine Gesamtbenotung |
| 8 kritische Nachprüfung | blind_review, adversarial_verification, quality_gate | fehlender Treffer ist kein Fehlensbeweis; ungeklärte Semantik benötigt Menschen |
| 9 Bericht | release_ai → fachliche Entscheidungen → build_report → finalize | deterministischer Entwurf nur aus menschlich ausgewählten Inhalten |

Es gibt keinen parallelen RubiSCoT-Orchestrator. Das bestehende Gateway, RAG,
Document Intelligence, gemeinsame Budgets, Review Gate und die Assessment State Machine bleiben zuständig.
Der Prozess enthält strukturierte Beobachtungen und kurze begründete Befunde;
interne Denkprotokolle werden nicht als zusätzlicher Evidenztyp gesammelt.

Bewusste Abweichungen: keine modellgenerierten verbindlichen Rubriken, Prozentnoten,
neuen Gewichtungen oder automatischen akademischen Niveauentscheidungen.
Ein fehlender Abschnitt in begrenztem Retrieval stoppt nicht automatisch die gesamte
Bewertung und rechtfertigt keine negative Feststellung. Unzureichende Evidenz führt zur
Enthaltung beziehungsweise menschlichen Klärung. Fachliche Interpretation und methodische
Empfehlung werden getrennt geführt; originale Mosbacher Regeln haben Vorrang.

Die neue Methodik ist im Lab als `catalog` / `rubiscot` / `anchors` getrennt vom
bereits bestehenden A–E-Architekturcode prüfbar. Die letzteren beiden Bedingungen
benötigen freigegebene Erwartungen; Anker zusätzlich ein eingefrorenes Splitmanifest.
Ohne diese Voraussetzungen wird kein RubiSCoT-Versuch als erfolgreich ausgegeben.
