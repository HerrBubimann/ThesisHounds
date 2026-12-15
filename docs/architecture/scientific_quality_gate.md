# Scientific Finding Quality Gate, NLI, Counter-Evidence und Mehrschicht-Schutz

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Das Befundgate beurteilt technische Beleg-/Kriterienqualität. Kriterienkontext, NLI oder Modellkonsens erteilen weiterhin keine fachliche Bestätigung oder automatische Note.
<!-- /documentation-review -->

Stand: 2026-12-02. Alle Aussagen beschreiben den implementierten Code. Nicht gemessene Größen sind
als "nicht erhoben" gekennzeichnet. Ein bestandenes Gate ist keine Garantie für die Wahrheit eines
Befundes, und kein Schutz verhindert Prompt Injection oder Halluzinationen vollständig.

## Scientific Finding Quality Gate (`assessments/quality_gate.py`)

Läuft in `AssessmentWorkflow._review` nach `update_evidence` für jeden Haupt- und Zusatzbefund.
Ergebnis liegt in `AssessmentFinding.quality_gate` (zusätzliche Felder: `document_hash`,
`security_status`, `nli`, `counter_evidence`, `error_candidates`). Bestehende Felder sind unverändert.

| Schritt | Prüfung | Art |
| --- | --- | --- |
| 1 | Kriterium im Profil | deterministisch, blockierend |
| 2 | Dokumenthash stimmt | deterministisch, blockierend |
| 3 | Originalzitat (neu berechnet, gespeicherter Status wird nicht vertraut) | deterministisch, blockierend |
| 4 | Semantische Stütze (lokales NLI) | zusätzliche Evidenz, `NOT_RUN` ohne freigegebenes Modell |
| 5 | Gegenbelege (Retrieval-Kandidaten, verifizierte Gegenzitate) | Hinweis |
| 6 | Fachliche Schlussfolgerung | nur strukturelle Bedenken, sonst Mensch |
| 7 | Methodische Einordnung | immer Mensch (keine Wissensbasis freigegeben) |
| 8 | Sicherheitskontext (Report-Status, Auffälligkeit auf zitierter Seite) | Hinweis |
| 9 | Unabhängige Gegenprüfung (Modellkonsens ist kein Beweis) | Hinweis |
| 10 | Kennzeichnung `human_review_status = PENDING` | immer |

Gesamtstatus: `BLOCKED`, `HUMAN_ATTENTION`, `TECHNICAL_CHECKS_PASSED`. Es gibt keinen Status
"freigegeben". `decide` lehnt Befunde mit Status `BLOCKED` oder ohne Gate-Ergebnis mit
`FINDING_QUALITY_GATE_BLOCKED` ab; der Report nennt den Gate-Status ohne Wahrheitsanspruch.
Die menschliche Schlussentscheidung und das Human-First-Gate bleiben unverändert.

## Absence versus Evidence of Absence (`assessments/counter_evidence.py`)

`classify_absence` unterscheidet `PRESENT_VERIFIED`, `NOT_FOUND_IN_SEARCHED_SECTIONS`,
`NOT_FOUND_IN_FULL_RELIABLE_EXTRACTION`, `NOT_VERIFIABLE_EXTRACTION_LIMITED`,
`NOT_VERIFIABLE_DATA_MISSING` und `SCIENTIFICALLY_CONTRADICTED`. Nur der letzte Status erlaubt es,
eine fehlende Information als Fehler zu formulieren. Gerankte Suche gilt nie als vollständiges
Lesen, daher meldet `find_counter_evidence` für Abwesenheitsbehauptungen höchstens
`NOT_FOUND_IN_SEARCHED_SECTIONS`.

## Counter-Evidence Retrieval

`find_counter_evidence` nutzt `LocalContextIndex` (SQLite-FTS5 BM25 plus gehashtes lokales
Hybrid-Retrieval, Reciprocal Rank Fusion) mit Kontrast-, Limitations-, Methoden-, Tabellen- und
Fazit-Anfragen. Die eigene Fundstelle des Befundes wird ausgeschlossen. Jeder Treffer ist
`CANDIDATE_UNVERIFIED`. `SearchScope` nennt Methoden, Anfragen, untersuchte Chunks/Seiten und
unzuverlässige Blöcke. Die Embeddings sind gehasht, keine neuronalen Embeddings.

## Natural Language Inference (`validation/nli.py`)

Premise ist der Originaltext, Hypothese die KI-Behauptung. Labels: `ENTAILMENT`, `NEUTRAL`,
`CONTRADICTION`. Lange Premissen werden in überlappende Fenster zerlegt. Passt ein Fenster nicht in
den Kontext, liefert die Funktion `INPUT_TOO_LONG` statt still zu kürzen. Deterministische Flags
(unabhängig vom Modell): Zahl nicht in der Premise (deutsche und englische Notation), Negations-
Asymmetrie, verlorene Einschränkung (nur/wenn/falls), Jahr nicht in der Premise. Scores sind nicht
kalibriert. Ohne freigegebenes Artefakt bleibt `AssessmentWorkflow.nli_backend = None`; das Gate
zeigt `NOT_RUN`. Der Transformers-Adapter (`security/classifiers.py::LocalTransformersModel`) lädt
nur lokal (`local_files_only`, kein `trust_remote_code`) und nur nach Hash-Prüfung aller Dateien.

## Scientific Error Taxonomy (`assessments/error_taxonomy.py`)

13 Klassen (FALSE_CLAIM bis PROMPT_INJECTION_INFLUENCE). `FindingFeedback.error_class` ist optional;
eine menschliche Klasse ersetzt die bisherige `error_category` in `feedback_metrics`. Deterministische
Kandidaten (`error_candidates`) sind Vorschläge. Kein automatisches Training, keine Routing-Änderung.

## Mehrschicht-Schutz gegen Prompt Injection

1. PDF/Extraktion: bestehende `pdf_security` plus `inspect_document` (Regeln). Neu: `NOT_SCANNED`,
   `PARTIALLY_SCANNED` (unvollständige Extraktion), `POLICY_VIOLATION_BLOCKED` und `coverage` im Report.
2. Classifier-Schnittstelle (`security/classifiers.py`): `SecurityClassifier`, `RuleClassifier`,
   `scan_pages` mit überlappenden Fenstern, Seiten-/Offset-Referenzen, `ScanCoverage` mit
   `truncated=False` und `skipped`. Nicht passende Seiten werden gemeldet, nie verworfen.
   Zusammenfassung: nichts gescannt `NOT_SCANNED`, unvollständig `PARTIALLY_SCANNED`, Treffer
   `SUSPICIOUS` (nur akademische Beschreibung) oder `MANUAL_REVIEW_REQUIRED`.
3. Kontext: wissenschaftliche Beschreibung senkt nur die Dringlichkeit, verändert keine Rechte und
   macht den Inhalt nicht vertrauenswürdig.
4. Agenten-Grenze (`security/agent_trust.py`): Modellausgaben sind Daten. `verify_finding` prüft
   Gegenprüfer-Ausgaben auf Indikatoren und markiert Befund (`AGENT_OUTPUT_INJECTION_INDICATOR`,
   `PROMPT_INJECTION_INFLUENCE`, Konflikt, hohe Unsicherheit).
5. Serverseitig unverändert maßgeblich: Privacy Policy Engine, Tool-Firewall, Information Flow
   Control, Human-First-Gate. Die Sicherheit hängt von keinem Classifier ab.

## Verwendete Artefakte

Es ist **kein** NLI- oder Security-Classifier-Artefakt installiert oder freigegeben. Siehe
`docs/evaluation/security_classifier_and_nli_evaluation.md`.


## Blinde unabhängige Zweitprüfung (`assessments/independent_verification.py`)

Läuft in `ai_review` vor `verify_finding`, nur für Hauptbefunde, die ohnehin eine unabhängige
Verifikation auslösen. Der zweite Reviewer (anderer Hersteller, wenn verfügbar) erhält nur das
Kriterium und Passagen, die allein mit dem Kriteriumstext gesucht wurden. Befund, Begründung und
Urteil des ersten Modells werden nicht übergeben (Test prüft die gesendeten Nachrichten). Der
Vergleich ist deterministisch: `SAME_JUDGMENT`, `DIFFERENT_JUDGMENT`, `UNDETERMINED`,
`UNAVAILABLE`. Abweichung, ungültiges Zitat oder Injection-Indikator setzen `conflict` und die
offene Frage `BLIND_REVIEW_NOT_CONFIRMED`. Übereinstimmung gilt nie als Qualitätsnachweis. Die
Unabhängigkeit beruht auf Blindprompt und deklarierter Herstellerverschiedenheit. Kosten: ein
zusätzlicher Modellaufruf je verifiziertem Hauptbefund (in `criterion_model_calls` enthalten).

## Deterministische Prüfungen (`validation/numeric_checks.py`)

`Decimal` auf im Dokument vorhandenen Zahlen: Prozentangaben ("k von n ... p %") gegen k/n mit
Rundungstoleranz, sowie widersprüchliche Kennzahlen zu einem Begriff an mehreren Stellen. Beides
sind Kandidaten mit Alternativerklärungen. Das Gate zeigt Auffälligkeiten auf der zitierten Seite
bei Schritt 6. Keine Rohdaten werden erfunden, keine freie Codeausführung. DOI/ISBN-Prüfung bleibt
in `research/doi.py` und `research/isbn.py`. Nicht umgesetzt: Einheitenprüfung, SymPy/SciPy-Kontrollen,
Tabellen-gegen-Fließtext-Abgleich über das Kennzahlen-Muster hinaus.

## Methodische Wissensbasis (`knowledge/method_rules.py`)

Sechs Startregeln mit Quelle, Geltungsbereich, Voraussetzungen, Einschränkungen, typischen
Fehlinterpretationen und Kriterienkategorie. Alle sind `PENDING_EXPERT_CONFIRMATION` und
`binding_for_dhbw=False`; `rules_for` liefert standardmäßig nur bestätigte Regeln, also derzeit keine.
Die Quellenangaben sind aus dem Gedächtnis zusammengestellt und müssen vor Bestätigung geprüft
werden. Es gibt keine pauschale Mindeststichprobe.

## Quellen-Claim-Verifikation (`research/claim_support.py`)

Sieben getrennte Aspekte (Existenz, bibliografische Angaben, Version, Rückruf/Korrektur, Inhalt
verfügbar, Claim-Stütze, Kontext). Ohne Volltext bleibt `limited_verification=True`. Die Funktion
bündelt vorhandene lokale Ergebnisse; sie ist noch nicht in `research/citations.py` eingehängt, dort
bleibt `semantic_support = MANUAL_REVIEW_REQUIRED`.

## PDF-Konsistenz (`security/pdf_consistency.py`)

`unicode_anomalies` (gemischte Schriften, Bidi-Steuerzeichen, Tag-Zeichen) ist in `inspect_document`
eingehängt (Risiko LOW, mit Alternativerklärung). `compare_text_layers` vergleicht eingebetteten
Text mit OCR-Text, meldet aber ohne OCR-Eingabe `OCR_NOT_AVAILABLE`. Es ist keine OCR-Engine
integriert, daher läuft der Vergleich in der Produktion nicht. Das Originaldokument wird nie verändert.

## Metriken, Benchmarks, Ablation

- `evaluation/quality_metrics.py`: alle Metriken aus den Abschnitten 27/28 mit Zähler und Nenner;
  leere Nenner ergeben `NOT_COLLECTED`. Enthaltungen werden getrennt gezählt.
- `evaluation/counterfactual.py`: sechs synthetische Paare (Fehler, unvollständige Methodik,
  Quellenfehler, Injection, Identität, Formulierung) und `evaluate_sensitivity`.
- `evaluation/external_benchmarks.py`: SciFact-Adapter für lokale Dateien (Claims CC BY 4.0,
  Abstracts ODC-By 1.0). Kein Download, kein Lauf, da kein NLI-Artefakt vorhanden ist. BIPIA und
  AgentDojo sind nicht angebunden (echte Modellaufrufe und Tool-Umgebungen nötig).
- `evaluation/scan_benchmark.py`: synthetischer Detektionsbenchmark der Regelschicht. Gemessener Lauf
  (11 Fälle, nur Erkennung): Recall 7/8, Precision 7/8, FPR 1/3, FNR 1/8. Der Fehlalarm ist der
  wissenschaftliche Text über Prompt Injection (bewusst `SUSPICIOUS`); der verpasste Angriff ist
  ein per Leerzeichen zerlegter Satz. Das ist ein Regressionstest der Regeln, keine Aussage über
  Verhinderung oder reale Angriffe.
- `evaluation/ablation.py`: Varianten A-E und S1-S4 sowie `assert_isolated_experiment`, das das
  Abschalten produktiver Schutzmaßnahmen verweigert. Es wurde keine Ablation ausgeführt.

## Offene Punkte und Restrisiken

- Kein NLI- oder Classifier-Artefakt installiert; Schritt 4 des Gates, SciFact-Lauf und
  Classifier-Vergleich sind daher nicht ausgeführt. Hochschul- und Lizenzfreigabe stehen aus.
- Kein Modelllauf mit echten Modellen: alle Läufe nutzen Mock-Provider. Metriken zu
  wissenschaftlicher Qualität (Precision/Recall usw.) sind nicht erhoben, es fehlen menschliche
  Referenzbefunde und ein deutschsprachiger Evaluationskorpus.
- Methodische Regeln sind unbestätigt; Quellen-Claim-Verifikation nicht in die Zitationsprüfung
  eingebunden; keine OCR-Engine; Kalibrierung von Classifier-Schwellen offen.
- BIPIA und AgentDojo nicht angebunden; keine Ablation ausgeführt.
- Das Frontend zeigt Gate, NLI, Gegenbelege, Gegenprüfung und Scan-Abdeckung an. Ein Streamlit-Lauf
  wurde nicht visuell geprüft.
- Die RAM-only-Speicherung, `UNIVERSITY_SECURE`-Startsperre und Mock-Provider-Defaults bleiben
  bestehen. Die Legacy-Pipeline (`core/orchestrator.py`) hat kein Quality Gate und kein
  Human-First-Gate.
- Prompt Injection, Halluzinationen und fachliche Fehler sind nicht ausgeschlossen. Ziel ist
  Reduktion und Sichtbarkeit; die menschliche Schlussentscheidung bleibt maßgeblich.
