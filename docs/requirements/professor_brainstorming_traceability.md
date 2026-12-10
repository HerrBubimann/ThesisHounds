# Professoren-Brainstorming: Quellenabgleich und Umsetzung

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Der frühere Abgleich bleibt als datierter Nachweis erhalten. Die nachfolgenden Use-Case-Verbesserungen ergänzen Kriterienanzeige, Formularzustände und Kalibrierungsgrenzen; aktuelle Gesamttests stehen zentral in der Validierung.
<!-- /documentation-review -->

Stand: 10.12.2026. **Initialer Gap-Abgleich vor Implementierungsänderungen.**
Primärquelle: `ThesisHounds_Brainstorming.docx`, lokal in Downloads gefunden,
SHA-256 `50c706e70e1991008d9497ec9946c24b9b6520550c7165f20bd96349ef07adca`.
Alle sechs Kapitel vollständig gelesen. Seiten aus acht expliziten OOXML-Seitenumbrüchen
ermittelt; eingebettetes Workflowbild auf Seite 9 separat visuell geprüft.
Keine Neuveröffentlichung des Originaldokuments im Repository.

## Verbindlichkeit und Nachweisgrenzen

- **P**: Professorenvorschlag; sämtliche Inhalte des Brainstormings sind Diskussionsvorschläge.
- **U**: ausdrückliche technische Vorgabe des aktuellen Arbeitsauftrags.
- **W**: wissenschaftliche Empfehlung, kein Hochschulrecht.
- **A**: eigene Architekturentscheidung.
- **O**: offizielle Quelle; wird nur nach Originalquellenprüfung und fachlicher Freigabe aktiv.

Die ursprüngliche Projekt-PowerPoint wurde in Repository, Attachments und den geprüften
Benutzerordnern nicht gefunden. Frühere OFF-/G-IDs bleiben rekonstruierte Zuordnungen
aus [bestehender Traceability](traceability.md), keine verifizierten Originalanforderungen.
Die ursprünglichen fünf Audittexte vom 27.11. fehlen im aktuellen Checkout;
`reports/repository-audit-2026-11-27/final-integrity.json`, JUnit- und Coverage-Dateien
sind historische Artefakte. Spätere Änderungen wurden am aktuellen Code geprüft.
Historische 1297 Tests/87,39 % aus [validation](../validation.md) sind **kein aktueller Lauf**.
Echte lokale Inferenz, Expertenvalidierung, SSO, private Hostabnahme und Hochschulfreigabe
sind dadurch nicht nachgewiesen. Ausgeführte aktuelle Prüfungen werden am Ende ergänzt.

Statusvokabular: `IMPLEMENTED_AND_TESTED`, `IMPLEMENTED_NOT_VERIFIED`,
`PARTIALLY_IMPLEMENTED`, `MOCK_ONLY`, `CONCEPT_ONLY`, `NOT_IMPLEMENTED`,
`BLOCKED_BY_EXTERNAL_REQUIREMENTS`, `NOT_APPLICABLE`.
Die Tabelle nennt den **initialen** Stand. Tests sind vorhandene Testdateien, bis zum
aktuellen Lauf ohne Ausführungsbehauptung. Aufwand S/M/L ist eine relative Schätzung.

## Vollständiger Vorschlagskatalog

Dateipfade mit `a/` stehen für `backend/app/`, `t/` für `tests/`.
Nachweis **H** bedeutet historisch dokumentiert, aktuell noch nicht erneut ausgeführt;
**Q** bedeutet Code-/Quelleninspektion ohne Lauf; **–** bedeutet kein Nachweis.

| ID | Quelle | Vorschlag / Art | Vorhandene Implementierung und Dateien | Tests | Nachweis | Initialstatus | Fehlende Funktion / Mehrwert | Datenschutzrisiko | Aufwand / Priorität |
|---|---|---|---|---|---|---|---|---|---|
| K01 | Kap.1 S.1 | Zerr/Bidler: ergänzende Perspektiven, P/W | a/assessments/comparison.py; evaluation/metrics.py | t/unit/test_advanced_evaluation.py | Q/H | PARTIALLY_IMPLEMENTED | getrennte Neuheits-/Richtigkeitslabels; Ergänzung messbar machen | Gutachterdaten | M/P1 |
| K02 | Kap.1 S.1 | Liang: hilfreiches Feedback, kein Notenbeweis, P/W | docs/research/references.md | – | Q | CONCEPT_ONLY | Originalmethodik prüfen; keine Übertragung der Hilfreichkeitsquote | öffentliche Literatur | S/P0 |
| K03 | Kap.1 S.1 | menschliche Varianz, Bias/Halo, P/W | evaluation/metrics.py::reliance_metrics | t/unit/test_human_ai_reliance.py | H | PARTIALLY_IMPLEMENTED | mehrere unabhängige Referenzen / Interraterstatistik | Gutachteridentitäten | M/P1 |
| K04 | Kap.1 S.1 | systematische Kriterienabdeckung, P | assessments/coverage.py; ai_review.py | t/unit/test_assessment_components.py | H | IMPLEMENTED_NOT_VERIFIED | aktueller Lauf; empirische Treffergüte offen | lokale Dokumente | S/P0 |
| K05 | Kap.1 S.2 | Gewichtskalibrierungsgrenzen, P/W | unveränderte Profilgewichte, assessment_workflow.py | t/security/test_assessment_boundaries.py | H | PARTIALLY_IMPLEMENTED | Originalpublikationsstatus und kontrollierte Kalibrierung | Referenzgutachten | M/P1 |
| K06 | Kap.1 S.2 | Fair Marking: institutionelle Kalibrierung, P/W | docs/evaluation/experiment_design.md | – | Q | CONCEPT_ONLY | empirische Entwicklungsphasen prüfen; lokale Freigaben | Personal-/Prüfungsdaten | M/P1 |
| K07 | Kap.1 S.2 | menschliche Erstbewertung vor Anzeige, P/U | assessments/state.py; workflow release_ai | t/integration/test_human_first_policy.py | H | IMPLEMENTED_NOT_VERIFIED | aktuellen Gate-/API-Lauf erbringen | Embargodurchbruch | S/P0 |
| K08 | Kap.1 S.2 | explizite Kriterien / Anker, P | profile_registry.py | t/unit/test_assessment_state.py | H | PARTIALLY_IMPLEMENTED | versionierte Interpretationen/Anker | Maßstabsmanipulation | M/P0 |
| K09 | Kap.1 S.2 | Differenzen prüfen statt automatisch korrigieren, P | comparison_view.py; feedback.py | t/integration/test_finding_feedback.py | H | IMPLEMENTED_NOT_VERIFIED | aktuelle Regressionen; Expertenstudie offen | Vermischung unabhängiger Urteile | S/P0 |
| K10 | Kap.1 S.2 | Entscheidung/Freigabe/Unsicherheit, P/U | report.py; workflow finalize; schemas.py | t/integration/test_review_revisions.py | H | IMPLEMENTED_NOT_VERIFIED | aktuellen End-to-End-Nachweis erbringen | unbestätigte Aussagen | S/P0 |
| K11 | Kap.1 S.2 | Prüfungsrecht/Datenschutz/Sperrvermerk, P/U | security/; docs/security/production_readiness.md | t/security/test_sperrvermerk.py | H | BLOCKED_BY_EXTERNAL_REQUIREMENTS | organisatorische/Hostfreigabe; keine neue Rechtsbewertung | hoch, reale Prüfungsdaten | L/P0 |
| L01 | Kap.2 S.3 | RubiSCoT Vorprüfung/Niveau, P/W | document_intelligence.py; adaptive_assessment.py | t/unit/test_review_intelligence.py | H | PARTIALLY_IMPLEMENTED | bestätigtes Niveau statt aus Arbeit ableiten | Dokument darf Maßstab nicht ändern | M/P0 |
| L02 | Kap.2 S.3 | Bewertung nach Kriteriengruppen, P/W | ai_review.py; agents/agent_factory.py | t/unit/test_agents.py | H | IMPLEMENTED_NOT_VERIFIED | kein zusätzlicher Orchestrator nötig | Rollen-/Dokumentscope | S/P0 |
| L03 | Kap.2 S.3 | Content Extraction / Flow, P/W | scientific_consistency.py; schemas ScientificRelationship | t/unit/test_scientific_reasoning.py | H | PARTIALLY_IMPLEMENTED | Problem/Durchführung ergänzen; exakte Passagen erhalten | untrusted Inhalte | M/P0 |
| L04 | Kap.2 S.3 | Erwartungen/RAG/Einzelbegründung, P/W | context_management.py; profile_registry.py | t/unit/test_context_management.py | H | PARTIALLY_IMPLEMENTED | bestätigte versionierte Erwartungen mit exaktem Scope | RAG als Maßstabsinjektion | M/P0 |
| L05 | Kap.2 S.3 | kritische Nachprüfung/konsolidierter Bericht, P | adversarial_verification.py; report.py | t/unit/test_adversarial_verification.py | H | IMPLEMENTED_NOT_VERIFIED | aktuell prüfen; Semantik nicht aus Quote ableiten | falsche Bestätigung | S/P0 |
| L06 | Kap.2 S.3 | Thesis Helper: Kriterienverständnis, P/W | criteria instructions vorhanden | – | Q | NOT_IMPLEMENTED | explizite vorbereitende Struktur/Freigabe | Maßstabsdrift | M/P0 |
| L07 | Kap.2 S.3 | MARG spezialisierte Rollen, P/W | agents/adaptive_assessment.py; execution_engine.py | t/integration/test_semantic_planning.py | H | PARTIALLY_IMPLEMENTED | Vergleich, keine automatische Ablösung | fremde Tool-/Cloudrechte | M/P2 |
| L08 | Kap.2 S.4 | Gradingstudie: Reproduzierbarkeit/Kosten/Prompts, P/W | evaluation/lab.py; metrics.py | t/unit/test_evaluation_lab.py | H | PARTIALLY_IMPLEMENTED | Prompt-/Interpretationsversionen im Experiment | Export von Testdaten | M/P1 |
| L09 | Kap.2 S.4 | Collaborative marking: Retrieval/Kontrolle, P/W | context_management.py; workflow | t/integration/test_academic_workflow.py | H | PARTIALLY_IMPLEMENTED | Originalversuch prüfen, studentischen Kontext abgrenzen | Kollaborationsdaten | S/P1 |
| L10 | Kap.2 S.4 | Bioinformatik-Fallstudie/iterative Rubrik, P/W | Profilimport mit menschlicher Bestätigung | t/unit/test_institutional_rules.py | H | PARTIALLY_IMPLEMENTED | getrennte Kalibrierungs-/Testdaten | Testdatenleck | M/P1 |
| L11 | Kap.2 S.4 | GradeAgentOps: verification first, P/W | evidence_validator.py; quality_gate.py; provenance.py | t/unit/test_scientific_quality_gate.py | H | PARTIALLY_IMPLEMENTED | Originalevidenz bewerten, kein Klausurtransfer behaupten | falsche Evidenzsicherheit | S/P1 |
| L12 | Kap.2 S.4 | Themen/Ziele/Fragen/Aufbau/Literatur, P | ASPECTS; ScientificClaim; lokale Quellenprüfung | t/unit/test_scientific_reasoning.py | H | PARTIALLY_IMPLEMENTED | Problemstellung explizit; keine neuen Pflichtkriterien | Dokumentscope | S/P0 |
| L13 | Kap.2 S.4 | Methode/Durchführung/Ergebnis/Evaluation/Grenzen, P | scientific_consistency.py; routine_checks.py | t/unit/test_local_academic_tools.py | H | PARTIALLY_IMPLEMENTED | Durchführung explizit; nur Kandidaten mit Originalbelegen | unbegründete Kritik | S/P0 |
| L14 | Kap.2 S.4 | Argumentation/Belege/Eigenständigkeit/Sprache/Formalia, P | academic_review.py; formal.py; language_tool.py | t/integration/test_academic_workflow.py | H | PARTIALLY_IMPLEMENTED | Eigenständigkeit nicht aus Stil beweisen; reale Fachgüte offen | Autorschaftsunterstellung | M/P1 |
| F01 | Kap.3 S.5 | Agentic Kriterien/Prompts/Editor/Judge, P | bestehende feste/adaptive Rollen und Humanentscheidungen | t/unit/test_agents.py | Q/H | PARTIALLY_IMPLEMENTED | Konfigurationsmuster prüfen; kein Workflowersatz | automatische Scores/Cloud | M/P1 |
| F02 | Kap.3 S.5 | Agentic Docling/Fakten/Literatur/lokale Endpunkte, P | lokales Gateway, Parser, bibliografischer Cache | t/security/test_research_gateway.py | Q/H | PARTIALLY_IMPLEMENTED | externe Datenflüsse/Lizenzen prüfen, Parserbenchmark offen | abgeleitete Suchanfragen | L/P2 |
| F03 | Kap.3 S.5 | ReviewGrounder Grounding/substanzielle Kritik, P | assessments/quality_gate.py | t/unit/test_scientific_quality_gate.py | Q/H | PARTIALLY_IMPLEMENTED | rubrikspezifische fachliche Referenzen | Asta/Semantic Scholar | M/P1 |
| F04 | Kap.3 S.5 | ReviewBench Evaluation, P | evaluation/external_benchmarks.py | t/unit/test_advanced_evaluation.py | Q | NOT_IMPLEMENTED | Datensatzlizenz und deutsche Referenzen fehlen | Datensatz-/Reviewrechte | M/P1 |
| F05 | Kap.3 S.5 | MARG lange Dokumente/Vergleich, P | context_management.py; evaluation/lab.py | t/unit/test_evaluation_lab.py | H | PARTIALLY_IMPLEMENTED | Originalbaseline nur als Referenz; Langdokumentversuch offen | Cloud/GPT-Cache | M/P2 |
| F06 | Kap.3 S.5 | OpenReviewer lokales Vergleichsmodell, P | Artefakt-/Providerfreigaben vorhanden; Modell nicht aktiviert | t/unit/test_model_routing.py | Q | BLOCKED_BY_EXTERNAL_REQUIREMENTS | Lizenz, gepinnte Gewichte, Hardware, Deutschbenchmark | Supply Chain/Modellzugang | L/P2 |
| F07 | Kap.3 S.6 | VeritaScribe Sprache/Inhalt/Zitation, P | lokale Sprach-/Zitier-/Konsistenzmodule | t/unit/test_local_academic_tools.py | Q/H | PARTIALLY_IMPLEMENTED | keine empirische Gleichwertigkeit; Clouddefaults verwerfen | externe LLMs/DSPy | M/P2 |
| F08 | Kap.3 S.6 | OSA Literatur/Struktur/Codeabgleich, P | Literatur/Struktur vorhanden; Repositorychecker fehlt | t/unit/test_scientific_evidence.py | Q/H | PARTIALLY_IMPLEMENTED | nur autorisierte lokale Artefakte; kein fremder Code ausführen | Git/Host-LLM/MCP/Web | L/P2 |
| F09 | Kap.3 S.6 | Thesis Review kapitelweise Promptreferenz, P | strukturgebundenes Retrieval | t/unit/test_context_management.py | Q/H | CONCEPT_ONLY | keine Skillinstallation; Lizenzbedingungen beachten | Upload in fremde Assistenz | S/P2 |
| F10 | Kap.3 S.6 | AutoRubric Few-Shot/Judges/Kalibrierung, P | bestehendes Modellvergleichslab | t/unit/test_evaluation_lab.py | Q/H | PARTIALLY_IMPLEMENTED | eigene lokale Anker-/Splitverträge; kein Paketimport | Datenleck/Clouddefault | M/P1 |
| F11 | Kap.3 S.6 | Vorauswahl statt Komplettintegration, P/A | modulare bestehende Architektur | – | Q | CONCEPT_ONLY | Entscheidungsmatrix vor Code | unnötige externe Flüsse | S/P0 |
| P-A | Kap.4 S.7 | Kriterien verstehen, noch keine Arbeit bewerten, P/U | Kriterienbeschreibung vorhanden | – | Q | NOT_IMPLEMENTED | versioniertes Schema, arbeitsunabhängiger Prompt, Freigabe | Maßstabsinjektion | M/P0 |
| P-B | Kap.4 S.7 | Einzelanalyse/Beleg/Unsicherheit/keine Gesamtnote, P/U | ai_review.py::SYSTEM; AIObservation | t/unit/test_assessment_components.py | H | PARTIALLY_IMPLEMENTED | Promptmetadaten/Purposeversion ergänzen | erfundene Belege | S/P0 |
| P-C | Kap.4 S.7 | wissenschaftliche Zusammenhänge prüfen, P/U | scientific_consistency.py; relationships | t/unit/test_scientific_reasoning.py | H | PARTIALLY_IMPLEMENTED | vollständige Aspekte/Promptdokumentation | fehlender Treffer als Fehlen | S/P0 |
| P-D | Kap.4 S.7 | unabhängige Perspektiven nach Freigabe vergleichen, P/U | workflow.released; comparison_view.py | t/integration/test_human_first_policy.py | H | IMPLEMENTED_NOT_VERIFIED | Version/Zweck dokumentieren, Gate beibehalten | Embargo | S/P0 |
| P-E | Kap.4 S.7 | Entwurf nur aus menschlich bestätigten Befunden, P/U | report.py::build_report | t/unit/test_assessment_reports.py | H | IMPLEMENTED_NOT_VERIFIED | deterministische Adaption dokumentieren | neue unbestätigte Kritik | S/P0 |
| E01 | Kap.5 S.8 | Evidenzqualität / falsche Aussagen, P/W | evidence_validator.py; evaluation/quality_metrics.py | t/unit/test_scientific_quality_gate.py | H | PARTIALLY_IMPLEMENTED | Fachrichtigkeit braucht Experten, Textmatch allein reicht nicht | falsche Gewissheit | M/P1 |
| E02 | Kap.5 S.8 | Komplementarität: Richtigkeit/Relevanz/Neuheit, P/W | quality_metrics in metrics.py teilweise | t/unit/test_scientific_evaluation.py | H | PARTIALLY_IMPLEMENTED | unabhängige Labels, menschlich exklusive Erkenntnisse | Gutachtervergleich | M/P1 |
| E03 | Kap.5 S.8 | Reliabilität/Wiederholungen/Modelle/Prompts, P/W | lab.py; metrics.py::consistency | t/unit/test_evaluation_lab.py | H | PARTIALLY_IMPLEMENTED | mehrere menschliche Referenzen, Unsicherheit | personenbezogene Referenzen | M/P1 |
| E04 | Kap.5 S.8 | Fairness/Interraterkontext, P/W | counterfactual.py; reliance_metrics | t/unit/test_human_ai_reliance.py | H | PARTIALLY_IMPLEMENTED | skalengerechte Statistik, keine fingierten Ratings | sensible Attribute | M/P1 |
| E05 | Kap.5 S.8 | Einzelprompt/kriterienweise/Multi-Agent vergleichen, P | lab.py A–E bestehende Architekturcodes | t/unit/test_evaluation_lab.py | H | PARTIALLY_IMPLEMENTED | neue Methodik als eigene Bedingung, A–E nicht umdeuten | Testdatenleck | M/P1 |
| E06 | Kap.5 S.8 | Aufwand/Latenz/Kosten/Qualität, P/W | performance traces; review sessions; lab | t/unit/test_inference_measurements.py | H | PARTIALLY_IMPLEMENTED | echte Messungen/fachliche Referenzen | Protokollinhalte | M/P1 |
| E07 | Kap.5 S.8 | Flüsse Parser/Modell/Vektoren/Logs/Tools, P/U | docs/security/data_flow.md; gateways | t/security/test_data_leakage.py | H | PARTIALLY_IMPLEMENTED | Frameworkdateien prüfen; keine Vollsicherheitszusage | externe Egresspfade | M/P0 |
| E08 | Kap.5 S.8 | untrusted input/freigegebene Suchbegriffe, P/U | information_flow.py; research/gateway.py | t/security/test_citation_information_flow.py | H | IMPLEMENTED_NOT_VERIFIED | aktuelle Regressionen | abgeleitete vertrauliche Queries | S/P0 |
| E09 | Kap.5 S.8 | Belege/Widerspruch/Unsicherheit darstellen, P | frontend/assessment_review.py; evidence_view.py | t/integration/test_evidence_explorer.py | H | PARTIALLY_IMPLEMENTED | Usabilitystudie fehlt | vorzeitige Anzeige | M/P1 |
| E10 | Kap.5 S.8 | einzelne Aussagen bestätigen/ablehnen, P | feedback.py; workflow.decide | t/integration/test_finding_feedback.py | H | IMPLEMENTED_NOT_VERIFIED | aktueller Lauf | Autorisierung | S/P0 |
| E11 | Kap.5 S.8 | wenige freigegebene Arbeiten/feste Kriterien, P/W | registrierter PUBLIC-Pilot | t/integration/test_pilot_workflow.py | H | PARTIALLY_IMPLEMENTED | echte Freigaben/Referenzen fehlen | Originalarbeiten | L/P0 |
| E12 | Kap.5 S.8 | unabhängige Referenznotizen / 2–3 Varianten, P/W | HumanReferenceSet; ExperimentRequest | t/unit/test_scientific_evaluation.py | H | PARTIALLY_IMPLEMENTED | Mehrgutachtervertrag und vorab fixierte Splits | Referenzleck | M/P1 |
| E13 | Kap.5 S.8 | vorab Qualitätsmaßstäbe/Fehler/Grenzen, P/W | docs/evaluation/limitations.md | – | Q | PARTIALLY_IMPLEMENTED | Protokoll mit eingefrorenen Ankern, keine Generalisierung | wenige Daten/Reidentifikation | M/P1 |
| W01 | Kap.6 S.9 Bild | Arbeit + Bewertungsrichtlinien, P/U | workflow.create; integrity.binding_data | t/integration/test_assessment_api.py | H | PARTIALLY_IMPLEMENTED | Interpretation/Erwartung an Binding binden | Maßstabswechsel | M/P0 |
| W02 | Kap.6 S.9 Bild | Mensch liest/notiert/vorläufiges Urteil, P/U | submit_human; human_snapshot; reviewer_activity | t/integration/test_review_revisions.py | H | IMPLEMENTED_NOT_VERIFIED | aktuelle Tests; RAM ist kein revisionssicheres Archiv | Gutachterdaten | S/P0 |
| W03 | Kap.6 S.9 Bild | unabhängige KI: Kriterien/Belege/Stärken/Schwächen, P/U | AISecondReviewer ohne Humanargument | t/security/test_assessment_boundaries.py | H | IMPLEMENTED_NOT_VERIFIED | aktueller Lauf; reale Inferenz offen | Humaninfos im AI-Kontext | S/P0 |
| W04 | Kap.6 S.9 Bild | Abgleich Übereinstimmung/Widerspruch/Zusatz, P/U | release_ai/released; comparison.py | t/integration/test_human_first_policy.py | H | IMPLEMENTED_NOT_VERIFIED | reale Vergleichsqualität offen | Embargo | S/P0 |
| W05 | Kap.6 S.9 Bild | fachlich validieren/entscheiden/Note festlegen, P/U | criterion decisions; decision ledger | t/integration/test_review_revisions.py | H | PARTIALLY_IMPLEMENTED | offizieller Katalog/Notenskala bleibt externer Blocker | Prüfungsrelevanz | M/P0 |
| W06 | Kap.6 S.9 Bild | Entwurf auf bestätigten Erkenntnissen, P/U | deterministic build_report | t/unit/test_assessment_reports.py | H | IMPLEMENTED_NOT_VERIFIED | aktuelle Bestätigungs-/Ablehnungsregression | unbestätigte Befunde | S/P0 |
| W07 | Kap.6 S.9 Bild | Finalisierung/Freigabe durch Gutachter, P/U | finalize; TerminalState | t/integration/test_workflow.py | H | IMPLEMENTED_NOT_VERIFIED | aktueller E2E; SSO/Archiv weiter blockiert | Identitäts-/Archivgrenze | M/P0 |
| W08 | Kap.6 S.9 Text | Wiederverwendung/Kontrollpunkte prüfen, P/A | vorhandene Gateway-/State-Machine-Schnittstellen | – | Q | CONCEPT_ONLY | Entscheidungsmatrix, Originalquellenprüfung | fremde Standardkonfiguration | M/P0 |

## Umsetzungskontrolle

Der initiale Stand bleibt als Auditbasis erhalten. Nachstehend der endgültige Stand.
`IMPLEMENTED_AND_TESTED` gilt nur für den bezeichneten Softwarevertrag;
`MOCK_ONLY` kennzeichnet modellabhängige Ausführung ohne echte Inferenz.
Nicht installierte Frameworks erhalten keinen Integrations- oder Inferenznachweis.

| Vorschlags-IDs | Endstatus | Tatsächlicher Nachweis / verbleibende Grenze |
|---|---|---|
| K07, K09, K10, P-D, P-E, E08, E10, W01, W02, W04, W06, W07 | IMPLEMENTED_AND_TESTED | bestehende Server-/Snapshot-/Entscheidungs-/Reportverträge im vollständigen aktuellen Testlauf; keine produktive Identitäts-/Archivabnahme |
| K04, L02, L05, W03 | MOCK_ONLY | Pflichtcoverage, Rollen, Gegenprüfung und unabhängige KI über kontrollierte Provider getestet; keine echte Modellgüte |
| K01, K03, K05, K08, L01, L03, L04, L06, L08, L10, L11, L12, L13, L14, F01, F02, F03, F05, F07, F08, F10, P-A, P-B, P-C, E01, E02, E03, E04, E05, E06, E07, E09, E11, E12, E13, W05 | PARTIALLY_IMPLEMENTED | technische Bausteine/gezielte Regressionen vorhanden; offizielle/fachliche Freigaben, echte Inferenz, unabhängige Referenzen oder Kandidatenintegration offen, wie je Zeile oben und in den Fachdokumenten erläutert |
| K02, K06, L07, L09, F11, W08 | IMPLEMENTED_NOT_VERIFIED | Originalquellen-/Entscheidungsanalyse dokumentiert; keine eigene empirische Replikation beziehungsweise vollständige Fremdframework-Abnahme |
| K11, F04, F06 | BLOCKED_BY_EXTERNAL_REQUIREMENTS | private/prüfungsrelevante Freigaben; ReviewBench-Code-/Datensatzrechte; OpenReviewer-Artefakt-/Modell-/Hardwarefreigabe fehlen |
| F09 | NOT_APPLICABLE | fremder Claude-Skill wird nicht installiert; konzeptioneller Vergleich und Lizenzprüfung dokumentiert, keine ungeprüfte Text-/Dependencyübernahme |

### Bereits erfüllt und erhalten

Unabhängige Erstbewertung, KI-Schnittstelle ohne Humanreviewargument, serverseitiges
Freigabegate, vollständige Kriterienabdeckung, lokale Gateway-/Belegprüfung, fachliche
Entscheidungen, ausdrückliche Ablehnung aller KI-Befunde, unveränderlicher Erst-Snapshot,
deterministischer Entwurf und menschliche Finalisierung wurden über bestehende Tests
und den neuen eingebetteten Ablauf geprüft. Das Diagramm auf Seite 9 benötigt keinen
neuen Orchestrator. Reale Gesamtnotenberechnung nach amtlich freigegebenem Katalog,
Produktiv-SSO und revisionssichere Akte bleiben externe Aufgaben.

### Neu implementiert

- `rubric_understanding.py`: Schema, arbeitsunabhängige Vorbereitung, Freigaberecht,
  persistente versionierte PUBLIC-Kontexte, Hash-/Katalog-/Studiengang-/Jahrgangbindung,
  keine Übernahme unbestätigter Ergänzungen. APPROVED-Katalog ohne Fachkontext gesperrt.
- `assessment_workflow.py`, `record.py`, `integrity.py`, `provenance.py` und
  `review_responses.py`: Kontext beim bestehenden Anlage-/Analysepfad eingefroren,
  in Integritätsprüfung und freigegebene Provenienz aufgenommen.
- `api/assessments.py`: Vorbereitung und autorisierte Fachfreigabe; Demo darf keine
  Freigabe erteilen. Keine neue Modell-/Dokumentberechtigung.
- `ai_review.py`: freigegebener Kontext je Kriterium in vorhandenen primären/adaptiven
  Beobachtungspfad, Promptversion v4 und Kontextprovenienz. Budgetkontrollen erhalten.
- `scientific_consistency.py`, `schemas.py`, `document_intelligence.py`:
  Problemstellung/Durchführung und Originalspannen ergänzen vorhandene Content-/Flowanalyse.
- `evaluation/academic_calibration.py`, `lab.py`, `metrics.py`: qualitative freigegebene
  Anker mit echten Beispiel-/Quellhashfeldern, eingefrorene disjunkte Splits, getrennte
  Methodikbedingungen, unabhängige Mehrfachreferenzen, nominales/gewichtetes Kappa,
  nominales Alpha und begrenzte Kappa-Bootstrapintervalle; getrennte Komplementaritätslabels.

Methoden aus RubiSCoT/AutoRubric/ReviewGrounder wurden adaptiert, **kein Fremdcode
oder Frameworkpaket übernommen**. [Entscheidungsmatrix](../research/framework_comparison.md)
begründet verworfene Vollintegrationen und [Security Review](../security/external_framework_review.md)
die ausgeschlossenen Netzwerk-/Cloud-/TLS-/Codepfade. Alle Originalquellen sind im
[Literaturreview](../research/literature_review.md) verlinkt; Kapitel-3.3-Adaption separat
in [rubiscot_analysis](../research/rubiscot_analysis.md).

### Tatsächlich ausgeführte Tests und Messgrenzen

Die folgende Messung gehört zum ersten Integrationsstand dieses Tages. Der anschließende
[Use-Case-Abgleich](../project_status.md) ergänzt die sichere Kriterienansicht,
Beurteilbarkeit, Entwurfswiederherstellung und strengere Kontextgrenzen. Dabei kam die
Dokumentationsprüfung im bestehenden CI-Code-Quality-Job hinzu. Die endgültigen
Gesamttestzahlen dieses Folgestands stehen in der [Validierung](../validation.md);
die folgenden historischen Zahlen und Aussagen zu unveränderten CI-Dateien beziehen
sich ausschließlich auf den ersten Integrationsstand.

Abschlusslauf am 10.12.2026 mit Python 3.12.6 auf Windows:

```powershell
$env:PATH = '<vorhandener Git-cmd-Pfad>;' + $env:PATH
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider -W error --cov --cov-report=json:reports/professor-brainstorming-2026-12-10/coverage-final.json --cov-report= --junitxml=reports/professor-brainstorming-2026-12-10/junit-final.xml --tb=short
```

**1462 bestanden, 0 Fehler/Fehlschläge, 7 Linux-spezifische Skips, 167,87 Sekunden.**
Kombinierte Zeilen-/Branch-Coverage **85,2623 %**, unveränderte Mindestgrenze **80 %**.
Das verpflichtende `thesishounds-ci-gate` und die CI-Dateien wurden nicht verändert.
Remote-CI und Linux-/Zielhostnachweis wurden nicht ausgeführt.

Neue Testdateien: `tests/unit/test_rubric_understanding.py`,
`tests/unit/test_academic_calibration.py`, `tests/integration/test_academic_context.py`
(zusammen 21 synthetische Testfälle). Sie prüfen Scope-/Katalog-/Versionsänderungen,
unautorisierte Freigabe, nicht bestätigte Interpretation, Anker-/Splitintegrität,
Statistik-Rechenfälle, unabhängige Adjudikation und den vollständigen eingebetteten
Review-/Ablehnungs-/Entwurfs-/Finalisierungspfad. Größere Modellkontexte im neuen
Integrationstest sind ausdrücklich synthetische Fähigkeiten, keine Modellmessung.

Vorheriger Vollversuch: 1458 bestanden, 4 Fehlschläge, 7 Skips; ein fehlendes Git im
Prozess-PATH und drei Promptbudgetregressionen wurden korrigiert, 92 gezielte Fälle
anschließend bestanden. Ein früher Versuch innerhalb der Sandbox scheiterte am
Windows-Tempzugriff; Tempablage im Repository wird zusätzlich bewusst vom Programm
verweigert. Abschließender Lauf außerhalb der Sandbox mit externem pytest-Tempbereich.

Weitere ausgeführte Prüfungen: Ruff/Lint und Format (308 Python-Dateien), compileall,
pip check, Bandit ohne Medium-/High-Fund und ohne Scannerfehler, indizierter Repository-
Datenschutzscan ohne verbotene Pfade sowie neuer Artefakt-Canaryscan bestanden.
Vorhandene Bandit-Kommentarwarnungen wurden nicht als neue Fehler umgedeutet.
Lokale Dokumentlinks geprüft; keine Diagramm-Neurenderings behauptet.

Eigenständige CLI: A/B/D × zwei Wiederholungen, **6 vollständige Mockläufe / 16 Modellaufrufe**,
PUBLIC-synthetische Eingaben. Precision/Recall blieben korrekt `null`, keine Fachreferenzen.
Der neue Methodikvergleich catalog/rubiscot/anchors wurde mit synthetisch freigegebener
Konfiguration in der Integration geprüft. Keine echten LLM-, GPU-, Parservergleichs-
oder Experten-Nutzenmessergebnisse. Docling-Paket nicht installiert; bestehender Parser
bleibt vorläufig primär, ohne behauptete Qualitätsrangfolge.

Maschinenlesbarer lokaler Nachweis und vollständige Dateiliste:
`reports/professor-brainstorming-2026-12-10/final-summary.json`; dazu JUnit, Coverage,
Bandit und `mock-core-comparison/evaluation.json`. Reports enthalten ausschließlich
synthetische Prüfartefakte/Metadaten. Die temporären Originaltext-/Bildextraktionen
des Brainstormings wurden nach Analyse entfernt.

### Geänderte Dateien

Backend: `api/assessments.py`; `assessments/{ai_review,integrity,provenance,record,
review_responses,rubric_understanding,schemas,scientific_consistency}.py`;
`evaluation/{academic_calibration,lab,metrics}.py`; `services/document_intelligence.py`;
`workflows/assessment_workflow.py` (alle unter `backend/app/`).
Konfiguration: `config/institutions/dhbw/mosbach/academic_context/README.md`.
Tests: die drei oben genannten neuen Dateien. Dokumentation: diese Matrix, die zehn
angeforderten Fachdokumente einschließlich dieser Matrix, das öffentliche
`framework_source_manifest.json`, `docs/requirements/traceability.md` und `docs/validation.md`.
Keine Modell-/Abhängigkeits-/CI-/Noten-/Gewichtungsänderungen.

### Externe Blocker und Risiken

Original-PowerPoint und fehlende Audittexte nachreichen; rekonstruierte Vorgaben nicht
als offizielle Projektanforderungen behandeln. Amtliche Kataloge/Erwartungen/Anspruchsniveaus,
Fachfreigabeberechtigte und echte qualitative Anker fehlen. Unabhängige deutschsprachige
Mehrgutachterdaten, Studienprotokoll und Nutzenstudie fehlen. Modellmanifest-/Lizenz-/
Host-/Egressfreigaben, dauerhafte Akte und SSO bleiben offen. Fremdframework-Netzwerk-/
Telemetrieprüfung ist selektiv und keine vollständige Produktionsabnahme. Hashes schützen
Anwendungsintegrität, nicht gegen privilegierte Manipulation der Operatorablage.
