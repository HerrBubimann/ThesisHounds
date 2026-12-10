# Rubric Understanding Engine

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Zusätzlich implementiert: sichere Vorabansicht, einmalige Validierung je Review und strikte Ankerreferenzen. Ankertexte dürfen nicht als freie Kriterieninterpretation an ankerfreien Bedingungen vorbeigeschleust werden.
<!-- /documentation-review -->

Implementierung: `backend/app/assessments/rubric_understanding.py`.
Der vorbereitende Schritt akzeptiert ausschließlich den vorhandenen Katalog und den
bestätigten Studiengang-/Jahrgangscope. Er besitzt weder Dokument-/Humanreviewargument
noch Modell-/Netzwerkzugriff. Es entsteht kein neuer Orchestrator und kein zusätzliches
verbindliches Kriterium.

`CriterionUnderstanding` enthält `criterion_id`, `criterion_version`, `official_source`,
`criterion_description`, `expected_observations`, `required_evidence`, `applicable_methods`,
`academic_level`, `interpretation_boundaries`, `non_applicable_conditions`,
`common_misinterpretations`, `evaluation_anchors`, `human_approval_status`.
Der Feldname `official_source` bezeichnet die unverändert referenzierte Kriteriumsquelle;
bei EXAMPLE/EXPERIMENT ist sie **keine amtliche DHBW-Quelle**.

Die immer ausgeführte Grundvorbereitung stellt Beschreibung, erwartete Evidenz und
Interpretationsgrenzen verlustfrei aus dem vorhandenen Katalog zusammen. Zusätzliche
Methoden/Anker und Unanwendbarkeitsregeln bleiben leer, das akademische Niveau unbekannt.
Das ist `CATALOG_RESTATEMENT_ONLY` und keine simulierte semantische Modellanalyse.
Nicht bestätigte zusätzliche Interpretationen gelangen nicht in den Bewertungsmaßstab.
Bei einem APPROVED-Katalog ist ein freigegebener Kontext erforderlich; für vorhandene
EXAMPLE-/EXPERIMENT-Kataloge bleibt die reine Katalogwiedergabe verfügbar.

Fachlich erweiterte Interpretationen werden als vollständiger `AcademicContext`
versioniert und von `AcademicContextRegistry.approve` freigegeben. Die serverseitige
Berechtigung `approve_rubric` ist erforderlich. Das Entwicklungs-Demokonto hat sie nicht;
ein Requestfeld oder Rollenname kann sie nicht vergeben. Produktives Hochschul-SSO und
die tatsächliche Vergabe dieses Rechts bleiben externe Aufgaben.

| API | Wirkung |
|---|---|
| POST `/api/v1/assessments/academic-context/template` | gleiche Scope-/Profilprüfung wie Anlage, arbeitsunabhängiger PENDING-Entwurf |
| POST `/api/v1/assessments/academic-context/approve` | strikt typisierter Kontext, zusätzliches serverseitiges Fachfreigaberecht; Demo erhält 403 |
| bestehende Anlage | genau einen passenden freigegebenen Kontext laden oder zulässige Katalogwiedergabe vorbereiten |
| GET `/api/v1/assessments/{id}/academic-context` | zugewiesener eingefrorener Kriterien-/Erwartungsstand vor Erstbewertung; keine unabhängigen Bewertungen oder Ankerbeispiele |
| bestehende Provenienz nach Reviewfreigabe | eingefrorener Kontext mit Freigabe und Hashbindung |

Profilhash umfasst Gewichte, Quellen, Instruktionen und Kriterien. Einzelne Kriterien
müssen exakt und vollständig vertreten sein; Beschreibung/Version/Quelle und Niveau
werden erneut validiert. Erwartungs- und Ankerreferenzen dürfen keine Kriterien hinzufügen.
`model_copy`-Mutationen werden an den Grenzen erneut validiert. Ein geänderter Katalog
oder Kontext kann keine bestehende Begutachtung fortsetzen: `integrity.binding_data`
enthält den vollständigen Kontext. Originale menschliche Erstbewertung bleibt unverändert.

Die Registry schreibt ausschließlich PUBLIC-Konfiguration in inhaltsadressierte,
exklusiv neu angelegte JSON-Dateien plus separates Freigaberezept. Eine andere Version
mit gleichem Scope ist absichtlich mehrdeutig; kein implizites „latest“.
Operator-Reconciliation muss die gewünschte Version vor einer neuen Anlage eindeutig
bereitstellen. Bestehende Fälle verwenden ihren Snapshot. Das ist keine revisionssichere
oder signierte Produktionsablage und keine Freigabe für private Konfigurationen.

AISecondReviewer verwendet freigegebene Interpretationen im vorhandenen `_observe`-Pfad
für Kriterien und Ergänzungen. A bleibt die einfache Batchbaseline und benutzt keine
zusätzlichen Interpretationsprompts. Kontextbudgets werden weiter vor Modellaufrufen
geprüft; zu großer fixer Kontext schlägt geschlossen fehl. Kein Cloudfallback.

Die Vollvalidierung erfolgt einmal pro Reviewaufruf. Daraus werden begrenzte
Kriteriumsprojektionen für Pflicht- und Zusatzanalysen gebildet; kein Request-übergreifender
Autorisierungscache. `evaluation_anchors` einer Interpretation enthält ausschließlich
IDs desselben Kriteriums. Ankerfreie Bedingungen und die menschliche Vorabansicht
entfernen diese Referenzen und sämtliche Ankerbeispiele. Eine Freigabe mit einem
größeren JSON-Speicherformat als 200000 Bytes wird vor dem Schreiben zurückgewiesen.

Nachweise: `tests/unit/test_rubric_understanding.py`,
`tests/integration/test_academic_context.py`, vorhandene Embargo-/Injektionsregressionen.
Synthetische Freigabeidentitäten sind Softwaretests, keine echten fachlichen Freigaben.

## Versionierte Bausteine von Seite 7

Die Professorenprompts sind eigene Methodenbeispiele, keine wörtlichen Originalprompts
aus Forschungsartikeln. ThesisHounds implementiert zwei Teile deterministisch.

| Baustein / Version | Zweck / erlaubter Input | Ausgabe / Fähigkeiten | Bezug / Sicherheitsgrenze / Evaluation |
|---|---|---|---|
| A `catalog-restatement.v1`, `academic-context.v1` | Kriterium verstehen; ausschließlich Katalog, Quellen, bestätigter Scope | CriterionUnderstanding; deterministisch, fachliche Ergänzung durch autorisierte Menschen | RubiSCoT/Thesis Helper als Anregung; keine Arbeit und keine Bewertung. Tests: Vorbereitung, Scope, fehlende/unechte Freigabe |
| B `criterion-review.v4` | bestehendes SYSTEM + je Kriterium passende freigegebene Interpretation/Erwartung; begrenzte untrusted Originalpassagen | AIObservation; Deutsch, JSON-Schema, belegbezogene Enthaltung | RubiSCoT/GradeAgentOps; keine Gesamtnote/Gewichtsänderung/Tools. Tests: Pflichtcoverage, ungültige Outputs, Provenienz und Kontextbudgets |
| C `scientific-flow.v2` | vorhandene wissenschaftliche Claims/Relationen plus Originalpassagen/Struktur | Kandidatengraph, exakte Fundstellen, keine bewiesene semantische Wahrheit; Modellbeziehungen + deterministische Prüfung | RubiSCoT Content/Flow; kein Fehlensschluss aus Retrieval. Tests: scientific_reasoning, quality_gate, Problem-/Durchführungsspannen |
| D `perspective-comparison.v1` | unabhängige freigegebene menschliche und KI-Snapshots | bestehender deterministischer Vergleich; Diskussion separat freigegeben | Motivation Zerr/Bidler und Liang; `released` prüft beide Bewertungen und menschliche Freigabe. Tests: Human-First/API/Embargo |
| E `human-confirmed-report.v1` | menschliche Kriterienentscheidungen und explizit ausgewählte Erkenntnisse | deterministischer build_report, menschliche Finalisierung | eigener Human-First-Entwurf; keine neue LLM-Kritik/Notenänderung. Tests: Report/Revisions/API-E2E mit vollständiger Ablehnung aller KI-Befunde |

Die Versionen C/D/E bezeichnen Dokument-/Prozessverträge, keine zusätzlichen LLM-Aufrufe.
Das Lab protokolliert tatsächliche Systemprompts und Hashes; Interpretation/Erwartung/Anker
haben einen eigenen Inhaltshash. Eine Änderung benötigt neue Version/Freigabe/Regression.
