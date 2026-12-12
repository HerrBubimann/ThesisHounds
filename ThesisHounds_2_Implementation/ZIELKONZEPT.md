# ThesisHounds 2.0 | Architektur- und Implementierungskonzept

Stand 12.12.2026 · Zielbild, nicht stakeholder-freigegeben

## 1. Ausgangslage und Entscheidungen
Basis: bereitgestelltes HTML-Gesamtkonzept vom 11.12.2026 und Anforderungstext 2.0. Repository, Original-Gutachtenbogen, YAML-Katalog, Tests und Laufzeitmessungen liegen nicht vor. Dateipfade sind ausschließlich Zuordnungskandidaten aus dem Alt-Konzept. Kein Implementierungsstatus ist verifiziert. Die dort genannten 0 Validierungsfehler, 1.512 Kombinationen und A100-Zeiten werden nicht als nachgewiesene Ergebnisse übernommen.

Statuslegende: B = im bisherigen Konzept beschrieben (Codebestand ungeprüft); A = beschriebener Baustein anzupassen; N = neu zu entwickeln; O = optional; F = fachliche/organisatorische Freigabe erforderlich. F kann jeden technischen Status ergänzen. Ein Status „implementiert“ darf erst nach Codeinspektion und Testnachweis gesetzt werden.

Human-First, Embargo, MANUAL_ONLY, lokale Verarbeitung, menschliche Notenhoheit, zwei Schichten und Ledger bleiben invariant. Der bisherige Textindex ist eine gute Grundlage, aber allein keine gemeinsame Semantik. Getrennte Claim-Extraktionen, starre Agentenketten und bloße Zitatvalidierung erzeugen Redundanz und Scheinsicherheit. Die fünf neuen Verifikationsstufen sind logische Verantwortlichkeiten, keine Pflicht zu fünf LLM-Aufrufen. Der bestehende Methodik-Planner wird erweitert statt durch einen zweiten Planner ersetzt. Panel nur bei begründetem Mehrwert. Keine standardmäßige Tendenz, keine KI-Note, kein automatisches K.o.-Urteil. Delta erst nach neutraler Evidenzansicht.

## 2. Zielarchitektur und End-to-End-Prozess
Modularer Monolith: vorhandene Streamlit/FastAPI/Python-Struktur als Kandidat, lokaler LLM-Gateway, vorhandene Persistenz prüfen; bei Bedarf relationale SQL-Datenbank. Keine Graphdatenbank, kein zusätzlicher Message Broker und kein Agentenframework ohne nachgewiesenen Bedarf. Worker mit persistierter Job-Tabelle, begrenzter Parallelität und fallisoliertem Storage. Wissenschaftliche Referenzen getrennt vom Dokumentbestand. Evaluation in gesonderter Umgebung ohne produktive personenbezogene Daten.

| Schritt | Status | Eingabe | Ausgabe / Verantwortung |
|---|---|---|---|
| Intake | A/F | PDF, Profil, Modus, Freigabe | Fall-Snapshot, Hashes, Versionen |
| Mensch | B | Original, 18 Kriterien, 13 MENSCH-Fragen | eingefrorener HUMAN_INITIAL_REVIEW |
| Quarantäne | A | Original-PDF | sichere Repräsentation, Sicherheitsprotokoll |
| Extraktion | A | sichere Repräsentation | Seiten, Blöcke, Tabellen, Qualitätsreport |
| Evidenzgraph | N | Extraktion | typisierte Entitäten, Relationen, Belege |
| Profil/Plan | A | Graph, Katalog, Budget | Pflicht- und adaptive Jobs |
| Schicht 1 | A/F | Katalog, Graph | 126 dispositionierte Prüffragen, Befunde |
| Schicht 2 | A | Graph, Methodenprofile | wissenschaftliche Tiefenbefunde |
| Verifikation V1–V5 | A/N | Befunde | geprüfte Befunde, Konflikte, Synthese |
| Embargo | A | KI-Snapshot, menschlicher Snapshot, Freigabe | autorisierter Vergleich |
| Cockpit/Ledger | A | freigegebene Evidenz | menschliche Entscheidungen, Entwurf |
| Evaluation | N/F | freigegebene Testfälle, Runs | Metriken, Release-Entscheidung |

Ablauf: Intake → paralleler Mensch- und KI-Zweig; KI: Quarantäne → Extraktion → Graph → Plan → S1/S2 → V1–V5 → versiegelter Snapshot. Mensch: eigene Bewertung → Freeze → explizite Freigabe. Beide treffen am serverseitigen Gate zusammen. MANUAL_ONLY startet keine KI-Jobs und führt über Freeze direkt zum menschlichen Ledger. Kein KI-Feedback an den Menschen vor Gate, keine menschlichen Bewertungsdaten an KI. Sicherheitsadministrator kann separat Quarantäne behandeln, ohne Bewertungsinhalte offenzulegen.

## 3. Scientific Evidence Graph (N)
Relationaler Start: document_version, source_span, entity, relation, extraction_run, reference_version, finding, finding_evidence, verification_event, coverage, review_job, decision_event. Entitäten: Problem, Forschungsfrage, Hypothese, Methode, Datensatz, Untersuchungsschritt, Claim, Ergebnis, Tabelle, Abbildung, Formel, Quelle, Limitation, Diskussion, Fazit, Kriterium. Kanten z.B. ADDRESSES, USES, PRODUCES, SUPPORTS, CONTRADICTS, CITES, LIMITS, MAPS_TO. Jede Kante referenziert Fundstellen und Extraktionsversion; eine hypothetische Relation bleibt als INFERRED markiert, nicht als Tatsache. Kein Agent überschreibt Originaltext. Fundstelle: Dokument-Hash, PDF-Seite, gedruckte Seitenbezeichnung (optional), Zeichenoffset in versioniertem Text, Bounding Box, wörtlicher Text oder visueller Ausschnitt-Hash. Externe Quelle getrennt mit Lizenz, DOI/URL und Version. SQL-Fremdschlüssel plus Indizes auf Fall, Typ und Kantenenden genügen für zunächst begrenzte Traversierung. Graphdatenbank erst nach Benchmark realer Abfragen. Anonymisierte Ansichten sind fallisoliert; Redaktionsmapping nur für Berechtigte. Extraktionsqualität pro Seite und Objekt messen, OCR-Fallback lokal, unlesbare Seiten markieren. Korrekturen erzeugen neue Version, invalidieren abhängige Jobs, nie stille Mutation.

## 4. Schicht 1: DHBW-Kriterienframework (A/F)
Aus Alt-Konzept: Block 1 Problemstellung/Themenerfassung/Gliederung/Aktualität und Praxisrelevanz (4); Block 2 Begriffe/Methodik/Argumentation/Lösungsmuster/Eigenständigkeit/Reflexion (6); Block 3 wissenschaftliche Quellen/Praxisinfos/kritische Distanz (3); Block 4 äußere Form/Verzeichnisse/Sprache und Stil/Umfang/Zitiertechnik (5). Gewichte 20/40/30/10 und Typ-Niveau-Zuordnungen sind zu bestätigen. 20 REGEL + 18 KI+REGEL + 75 KI + 13 MENSCH = 126. Keine eigenmächtige Erweiterung oder Umnummerierung. Existenz/Qualität/Konsistenz als Subdimensionen je bestehender Frage, nicht neue offizielle Kriterien. Schema: question_id, profile_version, dimension, applicability, answer, search_scope, extraction_quality, absence_reason, evidence_ids, rule_version. Zustände: FULFILLED, PARTIAL, NOT_FULFILLED, CONTRADICTORY, UNCLEAR, NOT_APPLICABLE, NOT_VERIFIABLE. NOT_FULFILLED nur bei nachvollziehbar ausreichender Abdeckung und begründeter negativer Feststellung; fehlender Beleg allein → UNCLEAR; beschädigte Extraktion oder nicht verfügbare Quelle → NOT_VERIFIABLE; N/A mit dokumentierter Regel und Grund. MENSCH-Fragen bleiben außerhalb der KI-Ausführung, im Coverage-Plan HUMAN_REQUIRED. Eigenständigkeit nicht durch KI beurteilen. Regeln versioniert, Schwellenwerte erst nach Freigabe, sonst Messwert ohne normative Einstufung. Alte Ja/Nein/Unklar-Werte migrationsfähig, alte Aggregation nicht still weiterverwenden; neue 7-Zustands-Logik explizit testen. S2 kann ergänzen, nicht S1 überschreiben.

## 5. Adaptive Review Orchestrator (A/N)
Deterministischer Planer zuerst: Pflichtfragen nach Profil, Methodenmodule nach belegter Anwendbarkeit, Abhängigkeiten als DAG; keine autonome Bewertung. Methodenstatus MENTIONED, PLANNED, APPLIED, PARTIAL, COMBINED, IMPLICIT; unsichere Erkennung löst begrenzte Nachprüfung aus. Pflichtmodule nicht wegen Budget als bestanden behandeln. Job-Zustände QUEUED/RUNNING/SUCCEEDED/FAILED/SKIPPED/NOT_APPLICABLE; begründeter Skip, Coverage-Matrix. Idempotenzschlüssel = Fall + Dokument/Katalog/Modell/Prompt/Profilversion + Modul + Eingabehash. Retry nur bei transienten Fehlern, begrenzte Versuche, Deadline, persistierte Checkpoints; Budgetgrenzen pro Fall und Modul. Bei Konflikt gezielt Kontext erweitern, höchstens konfiguriertes Nachprüfbudget, anschließend UNRESOLVED. Bei Pflichtausfall Snapshot als PARTIAL versiegeln; keine automatische Vollständigkeitsbehauptung. Gate für Teilfreigabe gesondert bestätigen lassen.

## 6. Schicht 2: vier Spuren, gemeinsame Fähigkeiten (A/N)
| Spur | Bestehende Rollen laut Konzept | Zielmodule / Ergebnis |
|---|---|---|
| Argumentation | Claim-Tracing, roter Faden, sachliche Analyse | gemeinsames Claim-Netz, Research Alignment, Beitrag und Reflexion; Belegketten und Gegenbelege |
| Methodik | Planner, Advocatus Diaboli | Profilaktivierung, Auswahl/Anwendung/Interpretation, Reproduzierbarkeit, interne/externe Validität, Bias und Alternativen |
| Literatur | Pflichtliteratur, Aktualität, Gegenpositionen | Referenzabgleich, Citation Integrity, Relevanz, tatsächliche Verwendung und Gegenpositionen; Originalquelle nur wenn verfügbar |
| Qualität/Balance | Zahlenkonsistenz, Stärken-Agent | Python-Nachrechnung, Stärken/Schwächen, multimodale Kandidaten, Cross-Finding-Checks |

Alle lesen denselben Graph und liefern Unified Findings. Multimodal (O): lokale visuelle Modelle nur bei relevanten Tabellen/Diagrammen/Formeln, Ausschnittbelege und Einheitenprüfung; bei Unsicherheit menschliche Prüfung. Keine Interpretation nicht sichtbarer Daten. Cross-Finding-Konsistenz zentral in V4, nicht in jedem Agenten. Stärken ebenso verifizieren wie Kritik. Wissenschaftlicher Beitrag wird relativ zu Ziel und dokumentiertem Forschungsstand diskutiert, keine globale Neuheitsbehauptung ohne Recherche.

## 7. Methodenprofile (A/N/F)
Schema pro Profil: id/version, Erkennungsmerkmale und Ausschlüsse, Voraussetzungen, Qualitätsmerkmale, typische Fehler, benötigte Belege, Ausnahmen, anwendbare Arbeitstypen, Kriterien-Mapping, Referenz-IDs, Testfälle. Fachliche Referenzen sind Kandidaten zur Kuratierung, keine nachgewiesene Freigabe oder allgemeingültige Pflicht.

| Profil | Prüfmerkmale / typische Fehler | Belege und Ausnahmen | Referenzkandidat |
|---|---|---|---|
| ML/DS | Leakage, Split, Baseline, Metriken, Generalisierung | Pipeline, Split, Ergebnisse; explorative Ziele beachten | Hastie/Tibshirani/Friedman |
| Experteninterviews | Auswahl, Leitfaden, Auswertung, Reflexivität | Sampling, Leitfaden, Kodierung; Datenschutz beachten | Bogner/Littig/Menz |
| Quantitative Umfrage | Operationalisierung, Stichprobe, Nonresponse, Statistik | Instrument, Rekrutierung, Analyse; keine Repräsentativität unterstellen | Dillman et al. |
| Qualitative Inhaltsanalyse | Kategorien, Codierregeln, Audit Trail | Codebuch, Textbeispiele; Gütekriterien ans Verfahren anpassen | Mayring; Kuckartz |
| Systematischer Review | Suchstrategie, Screening, Bias | Suchstrings, Datenbanken, Ausschlüsse; Scoping getrennt | PRISMA 2020 als Reporting-Kandidat |
| Design Science | Problem, Artefakt, Evaluation, Beitrag | Anforderungen, Designzyklen, Evaluation; Artefakttyp beachten | Hevner et al.; Peffers et al. |
| Fallstudie | Fallauswahl, Kontext, Triangulation | Fallprotokoll, Datenquellen; analytische statt statistische Generalisierung | Yin |
| Experiment | Kontrolle, Zuteilung, Störvariablen, Effekt | Protokoll, Messung, Analyse; Quasi-Experiment unterscheiden | Shadish/Cook/Campbell |
| Nutzwertanalyse | Kriterien, Gewichtung, Sensitivität | Matrix, Gewichtungsbegründung; subjektive Präferenzen offenlegen | Keeney/Raiffa |
| Software/Prototyp | Anforderungen, Architektur, Tests, Evaluation | Traceability, Testfälle, Nutzungsgrenzen; Prototyp ≠ Produktreife | ISO/IEC 25010 als Kandidat |
| Mixed Methods | Design, Integration, widersprüchliche Ergebnisse | Integrationstabelle, Sequenz, Begründung; keine erzwungene Übereinstimmung | Creswell/Plano Clark |

Bei mehreren Methoden gemeinsame Checks deduplizieren, methodenspezifische Anforderungen getrennt anwenden. Profile erst nach Fachreview aktivieren; keine pauschalen Mindeststichproben.

## 8. Unified Finding Contract (N)
```json
{
  "finding_id":"F-001", "case_id":"synthetic-ds", "criterion_ids":["2.2"],
  "layer":"S2", "module":"method.ml.leakage", "description":"Vorverarbeitung möglicherweise vor Datensplit",
  "evidence_ids":["E21"], "counter_evidence_ids":["E23"],
  "rationale":"Fit-Reihenfolge könnte Testinformationen in Training einbringen",
  "potential_impact":"Optimistische Leistungsabschätzung", "relevance":"HIGH",
  "evidence_certainty":"LOW", "uncertainties":["Reihenfolge im Code nicht verfügbar"],
  "applicability":"APPLICABLE", "verification_status":"UNRESOLVED",
  "related_findings":[], "versions":{"document":"sha256:example","catalog":"draft","model":"example","prompt":"v1","method_profile":"draft","reference_library":"draft","extractor":"v1"},
  "colloquium_question":"Wann wurden die Transformationsparameter gelernt?"
}
```
Beispiel synthetisch, keine realen Hashes. Validierung: nichtleere IDs, referenzielle Integrität, Beleg/Counter-Beleg gleiche Fallversion, externe Referenz separat; Belegsicherheit ordinal mit Begründung, keine unkalibrierte Prozentzahl. Relevanz unabhängig; HIGH+LOW = wichtige offene Frage, nicht gesicherter Fehler. Befundtyp Stärke/Kritik/Frage/Beobachtung ergänzen. VerificationEvents append-only mit Prüfer, Version, Inputhash, Ergebnis und Grund. Beziehungen DUPLICATES/CONTRADICTS/REFINES/SUPPORTS. Dedup erhält alle Provenienzen.

## 9. Fünfstufige Verifikation (A/N)
V1 deterministisch: Zitat, Seitenanker, Identität, Rechnung, Einheit; falsch → INVALID, fehlende Extraktion → NOT_VERIFIABLE; keine Semantikbehauptung. V2 semantisch: stützt die Passage genau diese Interpretation, inkl. Kontext und Einschränkungen? SUPPORTED/CHALLENGED/UNRESOLVED; neue Belege zurück zu V1. V3 adversarial: kritische, unsichere oder konfliktbehaftete Befunde gezielt prüfen, unabhängiger Kontext, möglichst anderes geeignetes Modell; bei fehlendem Modell Einschränkung dokumentieren. Nicht gefundener Gegenbeleg ist kein Wahrheitsnachweis. V4 Relevanz/Konflikt/Redundanz: gleiche Ursachen gruppieren, Gegenbelege erhalten, keine Mehrheitsentscheidung; Relevanz getrennt von Sicherheit. V5 Synthese: geprüfte Befunde und offene Fragen nach Kriterien zusammenstellen, Panel optional bei echter Perspektivendifferenz, faire Kolloquiumsfragen (5–10 als Richtwert, nicht Pflicht). Keine neuen unvalidierten Tatsachen aus Synthese; neue Claims zurück zu V1/V2 oder als Frage. INVALID nur im geschützten Prüfprotokoll, nicht als wissenschaftlicher Befund; UNRESOLVED sichtbar und neutral. Alle Stufen protokollieren auch NOT_APPLICABLE/SKIPPED samt Grund. Keine automatische Notenberechnung.

## 10. Scientific Reference Library (N/F; externe Recherche O/F)
Lokale kuratierte Metadaten/Volltexte nur mit Nutzungsrecht, Fachfreigabe, Version, Geltungsbereich, Lizenz, Prüftermin und Referenz-ID. Trennung von Hochschulnorm, Methodenstandard und fachlicher Hintergrundliteratur; keine externe Aussage als Textbefund ausgeben. Citation Integrity prüft Originalpassage und Kontext, wenn zugänglich; DOI-Existenz allein genügt nicht. Externe Anfragen default deny, explizite Freigabe und Allowlist, nur minimale bibliografische Metadaten, keine PDF-Inhalte, Namen oder Forschungsfragen. Strikt offline bleibt funktionsfähig; nicht verfügbare Quellen als nicht prüfbar dokumentieren. Aktualität abhängig von Forschungsfeld und Quellenfunktion, keine pauschale Altersquote.

## 11. Cockpit und Human Decision Ledger (A)
Nach Gate zuerst neutrale Übersicht: Abdeckung, Extraktionslücken, Belege/Gegenbelege, offene Fragen; Filter nach 4 Blöcken, Methode, Relevanz und Sicherheit. PDF-Viewer mit Originalmarkierung, Seitenwechsel, barrierearme Textalternative; Graph-/Argumentationskarten optional. Danach Delta-Ansicht als bewusste Auswahl, nicht automatisch dominante KI-Warnungen. Spezialtabs Literatur, Methoden, Kolloquium, Stärken/Schwächen, Protokoll. Entscheidungen ADOPT_AI/MERGE/CORRECT_AI/REJECT_AI plus rein menschliche Einträge; expected_revision, Akteur, Zeitpunkt, Begründung, Vorgängerhash, referenzierte Befundversion. Freeze unveränderlich; Korrektur neuer menschlicher Revision, Freigabe neu prüfen. Entwurf nur aus autorisierten menschlichen Entscheidungen, keine neue KI beim Export. Finalisierung und Note ausschließlich menschlich; MANUAL_ONLY gleichwertig.

## 12. Schnittstellen und Sicherheit (A/N/F)
API-Kandidaten, nicht geprüfte Endpunkte: POST /api/v1/assessments (Profil, Modus, Dokumentreferenz) → case_id; POST /human-review → immutable snapshot; POST /release → Prüfung Rollen, Freeze, Hashes, explizite Zustimmung; GET /comparison, /findings/{id}/evidence, /coverage, /provenance → ausschließlich nach Freigabe; POST /decisions mit expected_revision → Revision oder 409; GET /draft; POST /finalize. Interne Interfaces extract(document_version)→ExtractionBundle; build_graph(bundle)→GraphVersion; plan(graph,profile,budget)→JobPlan; run(module,context)→FindingBundle; verify(bundle)→VerificationEvents; seal(run)→Snapshot. Versionierte Pydantic/JSON-Schemas, keine direkten LLM-Ausgaben in DB ohne Validierung.

Zustände: CREATED → QUARANTINED/READY → RUNNING → COMPLETED_EMBARGOED oder PARTIAL_EMBARGOED; Mensch DRAFT→FROZEN; RELEASE nur wenn beide zulässigen Snapshots, Hashmatch, Rolle, explizite Zustimmung und keine Sicherheitssperre; COMPARISON_UNLOCKED→FINALIZED. Neustart lädt persistierte autorisierte Zustände, niemals implicit release. Neue Dokument-/Katalogversion erfordert neuen Fall oder neue gebundene Revision und erneute Freigabe. MANUAL_ONLY ohne KI-Run. Zugriff pro Fall und Rolle: Gutachter, Admin ohne fachliche Inhalte soweit möglich, Worker-Service, Evaluator getrennt. Serverseitige ACL auch auf Logs, Zähler, Cache, Websocket, Exporte, Fehlertexte, Download-URLs, Backups; neutraler Status vor Gate. TLS, verschlüsselte Speicherung, Schlüsselverwaltung, minimale personenbezogene Daten, Löschfristen inkl. Backups nach freigegebenem Konzept. Untrusted PDF in Sandbox, kein aktiver Inhalt, Ressourcenlimits, Injection als Daten behandeln, keine Toolausführung aus Dokumenttext. Gateway ohne unautorisierte Egress-Route; Audit Logs ohne Rohtext, Modell-/Prompt-Hashes. Monitoring technisch getrennt, Recovery/Retry/Idempotenz testen. Datenschutz- und Rechtsfreigabe durch zuständige Hochschule erforderlich.

## 13. Repository-Mapping (alle Pfade aus Alt-Konzept, nicht verifiziert)
| Bereich | Kandidat für Anpassung | Neu vorgeschlagen (Pfad erst nach Audit) |
|---|---|---|
| API/Workflow | backend/app/api/assessments.py; workflows/assessment_workflow.py; assessments/state.py | Coverage- und Job-Schnittstellen |
| Extraktion/Sicherheit | services/document_intelligence.py; context_management.py; security/injection_detection.py; document_security.py; egress_policy.py | Evidence Store, Extraktionsqualität |
| Katalog | Prüffragen/thesishounds_kriterienkatalog.yaml; validate_katalog.py; config/institutions/dhbw/…; assessments/routine_checks.py | Migration der Antwortzustände |
| Agenten | assessments/ai_review.py; agents/adaptive_assessment.py; assessments/scientific_consistency.py; llm/gateway.py | Orchestrator, Methodenregistry, Finding Contract |
| Verifikation | validation/evidence_validator.py; assessments/adversarial_verification.py; escalation.py | semantische Prüfung, Konfliktregistry |
| Literatur | research/citations.py; security/egress_policy.py | Reference Library |
| Cockpit | assessments/comparison_view.py; evidence_view.py; provenance_view.py; revisions.py; report.py; human_import.py; integrity.py | PDF-Anker, Abdeckungsansicht |
| Evaluation | kein Nachweis | separate Tests/Evaluationspipeline und Datensatzmanifest |

Pfade ab backend/app/ abgekürzt. Zuerst Repository-Audit: tatsächliche Modelle, API-Verträge, State Machine, Datenbankmigrationen, Tests und Commit-ID inventarisieren; Build und Tests in isolierter Umgebung; anschließend Mapping bestätigen. Kein paralleler Neubau vorhandener Funktionen.

## 14. Wissenschaftliche Evaluation (N/F)
Referenzdatensatz: freigegebene PA1/PA2/BA aus DS/KI und WI, verschiedene Methoden, Qualitätsstufen, Dokumentlayouts und Sprachen soweit vorgesehen. Startvorschlag 30–60 Arbeiten für Pilot, keine statistische Angemessenheit behauptet; Stichprobengröße nach Pilotvarianz/Power und Subgruppenbedarf bestimmen. Zwei unabhängige Fachgutachter annotieren Fragen, Belegspannen, Befunde, Gegenbelege und Relevanz; Dissens erhalten, dritte Person adjudiziert bei Bedarf. Autor-/Projektgruppen getrennt in Entwicklung, Kalibrierung, eingefrorenen Test; keine Testdaten im Prompt-Tuning. Synthetische minimal pairs: Leakage vs korrektes Split, Zahlenwiderspruch vs Rundung, Zitat falsch vs korrekt, fehlende Limitation vs OCR-Ausfall, Injection, irrelevante Methoden-Erwähnung, Interview ohne/transparente Kodierung. Reale und synthetische Ergebnisse getrennt berichten.

Metriken: Precision=TP/(TP+FP), Recall=TP/(TP+FN), F1; adjudiziertes Matching nach Kriterium, Aussage und Fundstelle; FP/FN nach Schwere; Beleggenauigkeit (exakter Anker), semantische Genauigkeit (Expertenurteil), Abdeckung=terminal dispositionierte Pflichtjobs / Pflichtjobs (erfolgreiche Prüfabdeckung separat), Tiefe anhand vorab definierter fachlicher Fehlerklassen, Stabilität über Wiederholungen (Jaccard und Statuswechsel), Interrater-Agreement (z.B. Krippendorff Alpha für geeignete Skalen), Fairness nach Methode/Arbeitstyp und synthetischen Namensvarianten, Zeit inkl. Nachprüfung, Token/GPU-Zeit/p95-Latenz und Fehlerrate. Unsicherheitsintervalle auf Dokumentebene und nach Subgruppe berichten; keine Gleichsetzung von Gutachterkonsens und Wahrheit.

Vergleich: Alt-Workflow vs 2.0 auf gleichem Testset, Ablation Graph/Orchestrator/V2/V3/Panel; manuelle Gutachterstudie randomisiert und balanciert, alle mit unabhängiger Erstbewertung, Intervention erst danach; absichtlich fehlerhafte KI-Hinweise in freigegebenem Studiensetting zur Messung unangemessener Übernahmen, Nachbesprechung. Zeitersparnis und Qualität gemeinsam auswerten. Kein Echtbetrieb bei ungeklärtem Bias.

Vorgeschlagene, noch zu kalibrierende Release-Gates: 0 beobachtete Embargo-Leaks und unautorisierte Egress-Fälle in definiertem Security-Testset; 100% Pflichtjobs dispositioniert, keine stillen Skips; ≥99% korrekte Fundstellen bei angezeigten Textzitaten; ≥90% Precision schwerwiegender als gestützt angezeigter Befunde; ≥80% Recall definierter schwerwiegender Fehler; ≥90% semantische Belegstützung; keine KI-Note; mindestens 20% mediane Zeitersparnis ohne relevante Qualitätsverschlechterung (Nichtunterlegenheitsgrenze vor Studienbeginn festlegen). Zielwerte sind Vorschläge, keine Messwerte. Kleine Stichproben erlauben keine robusten Freigaben; Konfidenzintervalle, Subgruppen und Sicherheitsbefunde berücksichtigen. Regression bei Modell-, Prompt-, Katalog-, Profil-, Parser- und Regeländerung; Testmanifest und Versionshash speichern.

## 15. Priorisierte Roadmap und Entscheidungen
P0 Audit & Freigaben: Codeinventar, Katalogabgleich, Bedrohungsmodell, Testdatenrechte. Exit: nachgewiesene Bestandsmatrix und freigegebener Pilotumfang. P1 Sicherheits- und Datenfundament: Embargo-Tests, Extraktionsqualität, Finding Contract, relationale Evidenzbasis, Migration ohne Verlust. Exit: End-to-End synthetischer Fall inkl. MANUAL_ONLY und Retry. P2 Framework/Orchestrator: 7 Zustände, Coverage, ML und Interviews als zwei Pilotprofile, V1/V2 und gezielte V3/V4; Exit: evaluierbarer vollständiger Run. P3 Cockpit/Referenzen/V5: PDF-Anker, menschliches Ledger, lokale Referenzen, Synthese; Exit: kontrollierter Gutachterpilot. P4 Evaluation und Ausbau: weitere Profile nur bei Bedarf, Ablationen, Bias-Studie, Release-Gates. O: multimodal, Online-Literatur, Graph-DB, zusätzliche Modelle erst nach messbarem Mehrwert und Freigabe. Keine Laufzeit- oder Aufwandsschätzungen ohne Repository-Audit.

Offene Entscheidungen: gültiger DHBW-Bogen 2020/2023, PA1/PA2/BA-Niveaus, Gewichtung und K.o.-Definition, Textteil und Formatgrenzen, Quellenregeln, MENSCH-Fragen (insbesondere 2.5), optionaler Tendenzmodus (Empfehlung aus), erlaubte externe Abfragen und Lizenzen, Datenschutz/Löschung, Teilfreigabe, Methodikprofile und Expertenzuständigkeit, Evaluationsschwellen und Pilotdesign. OF- und CT-IDs aus Alt-Konzept im Audit vollständig auflösen, nicht als abgeschlossen behandeln.

Risiken/Trade-offs: Graph-Fehler propagieren → spanbasierte Provenienz und Korrekturversionen; adaptive Ausführung übersieht Fehler → Pflichtcoverage und Tests; mehr Verifikation erhöht Kosten → risikobasiertes Routing und Ablation; Panel erzeugt Autoritätseffekt → optional, Dissens sichtbar; Referenzwissen veraltet → Kuratierung; lokale Modelle schwächer → Benchmark statt Hardwareversprechen; PDF/OCR-Verlust → NOT_VERIFIABLE; Bias durch UI → Evidenz zuerst; Datenschutz vs Zitierintegrität → offline und minimale freigegebene Metadaten. Architekturentscheidung immer mit Alternativen, Begründung, Messkriterium und Revisionsauslöser im ADR dokumentieren.

Leitsatz: Wissenschaftliche Qualität vor Agentenanzahl. Evidenz vor KI-Konsens. Nachvollziehbarkeit vor Automatisierung. Menschliche Entscheidungshoheit vor algorithmischer Bewertung.
