# Konzept und Funktionsweise der Teilsysteme

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Die vorhandene Architektur erhält Kriterienvorbereitung und eine lesende Standardsansicht. Die HTML-/Mermaid-Ansichten bleiben vereinfachte Erklärungen und sind keine neuen Laufzeitkomponenten.
<!-- /documentation-review -->

Stand: 02.12.2026. Dieses Dokument erklärt, wie die Teile von ThesisHounds zusammenspielen. Es
beschreibt den implementierten Code. Wo etwas nur vorbereitet oder nicht ausgeführt ist, steht das
ausdrücklich dabei. Die Diagramme verwenden Mermaid und werden auf GitHub direkt dargestellt.

Für die lokale Ansicht im Browser (komplett offline, ohne externe Skripte) gibt es zusätzlich zwei
interaktive HTML-Ansichten:
[Architektur-Übersicht](overview_interactive.html) ·
[Interaktives Flowchart](flowchart_interactive.html).

Das Konzept für die geplante qualitative Agentenschicht (zehn KI-Agenten, Entwurf, noch nicht
implementiert) liegt in [agent_concept/](agent_concept/README.md).

## 1. Leitidee

ThesisHounds ist ein lokales **KI-Zweitgutachtersystem**. Es unterstützt eine menschliche
Gutachterin oder einen Gutachter, ersetzt sie aber nie. Vier Prinzipien tragen die Architektur:

1. **Human first.** Die menschliche Erstbewertung entsteht unabhängig und vor jeder KI-Sicht. Die
   Schlussentscheidung trifft immer ein Mensch. Es gibt keine KI-Gesamtnote.
2. **Nichts ist vertrauenswürdig außer deterministischen Prüfungen und menschlichen Entscheidungen.**
   Dokumenttext, Modellantworten und Agentenausgaben sind Daten, nie Anweisungen.
3. **Sicherheit durch den Server, nicht durch Erkennung.** Policy Engine, Tool-Firewall und
   Information Flow Control gelten auch dann, wenn kein Classifier einen Angriff erkennt.
4. **Technische Prüfung ist keine Wahrheit.** Ein bestandenes Quality Gate, ein passendes Zitat oder
   Modellkonsens beweisen keine fachliche Richtigkeit. Fehlende Treffer beweisen keine fehlenden Inhalte.

## 2. Gesamtübersicht

```mermaid
flowchart TB
    User["Gutachter:in"] --> UI["Streamlit-Oberfläche"]
    UI --> API["FastAPI: Zugriff, Datenschutz,<br/>Freigaben, Antwortverträge"]
    API --> WF["AssessmentWorkflow"]
    WF --> Sec["Dokumentsicherheit<br/>Scan, Quarantäne, Coverage"]
    WF --> Rev["KI-Zweitprüfung<br/>ai_review"]
    WF --> Gate["Quality Gate<br/>je Befund"]
    WF --> HF["Human-First-Gate<br/>Vergleich, Entscheidung, Bericht"]
    Rev --> GW["LLMGateway<br/>Routing, Budget, Policy"]
    GW --> Prov["Mock-Standard oder freigegebene<br/>lokale Provider"]
    Rev --> Ret["Lokaler Kontextindex<br/>FTS5 plus gehashtes Hybrid-Retrieval"]
    Gate --> Ret
    Gate --> NLI["Lokales NLI<br/>nur mit freigegebenem Artefakt"]
    HF --> Report["Deterministischer Gutachtenentwurf<br/>nur menschlich gewählte Befunde"]
    Pol["Privacy Policy Engine,<br/>Tool-Firewall, Information Flow"] -.erzwingt.-> GW
    Pol -.erzwingt.-> WF
```

## 3. Human-First-Ablauf

Die KI-Ergebnisse bleiben verborgen, bis die menschliche Erstbewertung eingereicht ist und beide
Bewertungen vollständig sind. Erst dann gibt der Mensch den Vergleich frei.

```mermaid
sequenceDiagram
    participant H as Mensch
    participant W as Workflow
    participant K as KI-Prüfung
    H->>W: Erstbewertung je Kriterium einreichen
    W->>W: Snapshot mit Hash sichern
    W->>K: KI-Prüfung starten, ohne menschliche Bewertung
    K-->>W: Befunde, Quality Gate, Gegenprüfung
    Note over W: KI-Ergebnisse bleiben gesperrt
    H->>W: Vergleich ausdrücklich freigeben
    W-->>H: Neutraler Vergleich mit Belegen
    H->>W: Entscheidung je Kriterium
    W->>W: Befund mit Gate-Status BLOCKED wird abgelehnt
    H->>W: Entwurf prüfen, ausdrücklich abschließen
```

Ein Sicherheitsverdacht (`QUARANTINED`, `MANUAL_REVIEW_REQUIRED`, `BLOCKED`) sperrt die KI-Verarbeitung,
bis ein Mensch die Hinweise geprüft hat. Er führt nie automatisch zu einer Abwertung.

## 4. Lebenszyklus eines Befundes

```mermaid
flowchart TB
    A["Reviewer-Modell erzeugt Befundvorschlag"] --> B["Zitat deterministisch gegen<br/>Originaltext geprüft"]
    B --> C["Claims, Gegenzitate,<br/>Relationen geprüft"]
    C --> D{"Verifikation nötig?"}
    D -->|ja| E["Blinde unabhängige Prüfung"]
    E --> F["Gegenprüfer-Runde<br/>sucht Gegenargumente"]
    D -->|nein| G
    F --> G["Gegenbelegsuche und optional NLI"]
    G --> H["Quality Gate: 10 Schritte"]
    H --> I{"Gate-Status"}
    I -->|BLOCKED| J["Nicht übernehmbar"]
    I -->|HUMAN_ATTENTION| K["Anzeige mit Hinweisen"]
    I -->|TECHNICAL_CHECKS_PASSED| K
    K --> L["Menschliche Prüfung und Entscheidung"]
    L --> M["Gutachtenentwurf"]
```

Jeder Befund unterscheidet Tatsachenbehauptung, Interpretation, Empfehlung und offene Frage über
`kind`, `claim_type`, `scientific_claims` und `open_questions`. Herkunft und Prüfstatus bleiben an
jedem Feld erkennbar (`information_origins`).

## 5. Quality Gate

Das Gate (`assessments/quality_gate.py`) läuft für jeden Haupt- und Zusatzbefund. Blockierend sind
nur drei deterministische Fehler. Alles andere ist ein Hinweis für den Menschen.

```mermaid
flowchart LR
    S1["1 Kriterium im Profil"] --> S2["2 Dokumenthash"]
    S2 --> S3["3 Originalzitat"]
    S3 --> S4["4 NLI Stütze"]
    S4 --> S5["5 Gegenbelege"]
    S5 --> S6["6 Schlussfolgerung<br/>und Zahlen"]
    S6 --> S7["7 Methodik"]
    S7 --> S8["8 Sicherheitskontext"]
    S8 --> S9["9 Unabhängige Prüfung"]
    S9 --> S10["10 Mensch erforderlich"]
    S1 -. FAIL .-> X["BLOCKED"]
    S2 -. FAIL .-> X
    S3 -. FAIL .-> X
```

| Schritt | Art | Ohne Voraussetzung |
|---|---|---|
| 1 bis 3 | deterministisch, blockierend | n. a. |
| 4 | zusätzliche Evidenz | `NOT_RUN`, solange kein NLI-Modell freigegeben ist |
| 5, 8, 9 | Hinweis | `NOT_RUN` beziehungsweise Warnung |
| 6 | Claim-Bedenken und Zahlenkandidaten | sonst menschliche Prüfung |
| 7 | immer menschlich | keine bestätigte Wissensbasis |
| 10 | Kennzeichnung | `human_review_status = PENDING` |

`scientific_truth_verified` ist immer `False`. Es gibt keinen Status "freigegeben".

## 6. Fehlende Evidenz und Gegenbelegsuche

Die Gegenbelegsuche (`assessments/counter_evidence.py`) sucht gezielt nach Passagen, die einen Befund
einschränken, ergänzen oder widerlegen könnten: Kontrastwörter, Limitationen, Methoden, Tabellen,
Anhänge, Fazit. Treffer sind `CANDIDATE_UNVERIFIED`. Der Suchumfang wird immer mit ausgewiesen.

```mermaid
stateDiagram-v2
    [*] --> Geprueft
    Geprueft --> PRESENT_VERIFIED: Treffer vorhanden
    Geprueft --> NOT_VERIFIABLE_DATA_MISSING: Daten fehlen
    Geprueft --> NOT_VERIFIABLE_EXTRACTION_LIMITED: Extraktion unvollständig
    Geprueft --> NOT_FOUND_IN_SEARCHED_SECTIONS: nur Teile durchsucht
    Geprueft --> NOT_FOUND_IN_FULL_RELIABLE_EXTRACTION: alles zuverlässig durchsucht
    Geprueft --> SCIENTIFICALLY_CONTRADICTED: Widerspruch belegt
    SCIENTIFICALLY_CONTRADICTED --> Fehlerformulierung_erlaubt
    NOT_FOUND_IN_FULL_RELIABLE_EXTRACTION --> Nur_Hinweis
    NOT_FOUND_IN_SEARCHED_SECTIONS --> Nur_Hinweis
```

Nur `SCIENTIFICALLY_CONTRADICTED` erlaubt, fehlende Information als Fehler zu formulieren. Gerankte
Suche gilt nicht als vollständiges Lesen, deshalb meldet sie bei Abwesenheitsbehauptungen höchstens
`NOT_FOUND_IN_SEARCHED_SECTIONS`.

## 7. Natural Language Inference

```mermaid
flowchart TB
    P["Premise: Originaltext<br/>mit Seite und Offset"] --> W["Überlappende Fenster"]
    H["Hypothese: KI-Behauptung"] --> C
    W --> C{"Passt in Modellkontext?"}
    C -->|nein| R["INPUT_TOO_LONG<br/>nie still gekürzt"]
    C -->|ja| M["Lokales Modell<br/>ENTAILMENT, NEUTRAL, CONTRADICTION"]
    P --> D["Deterministische Flags:<br/>Zahl, Negation, Einschränkung, Jahr"]
    M --> O["NLI-Ergebnis<br/>unkalibriert, zusätzliche Evidenz"]
    D --> O
```

Ohne freigegebenes Artefakt bleibt `AssessmentWorkflow.nli_backend = None`. Das Modell wird nur offline
aus einem hashgeprüften lokalen Verzeichnis geladen (`local_files_only`, kein `trust_remote_code`).
Kandidaten und Lizenzfragen: [Classifier- und NLI-Evaluation](../evaluation/security_classifier_and_nli_evaluation.md).

## 8. Blinde unabhängige Prüfung

```mermaid
sequenceDiagram
    participant R1 as Reviewer 1
    participant S as System
    participant R2 as Reviewer 2
    participant G as Gegenprüfer
    R1->>S: Befund
    S->>R2: nur Kriterium und neutral gesuchte Passagen
    R2-->>S: eigene Einschätzung mit Zitat
    S->>S: deterministischer Vergleich
    Note over S: SAME_JUDGMENT, DIFFERENT_JUDGMENT,<br/>UNDETERMINED oder UNAVAILABLE
    S->>G: Befund plus bisherige Ergebnisse
    G-->>S: Gegenargumente und Gegenzitat
    S->>S: Gegenzitat prüfen, Konflikt bewahren
```

Reviewer 2 sieht den ersten Befund nicht (ein Test prüft die gesendeten Nachrichten). Abweichung oder
ungültiges Zitat setzt `conflict` und `BLIND_REVIEW_NOT_CONFIRMED`. Übereinstimmung ist kein Beweis.
Kosten: ein zusätzlicher Modellaufruf je verifiziertem Hauptbefund.

## 9. Mehrschichtiger Schutz gegen Prompt Injection

```mermaid
flowchart TB
    PDF["PDF-Eingang"] --> L1["Schicht 1: PDF-Preflight<br/>aktive Inhalte, versteckter Text"]
    L1 --> L2["Schicht 2: Extraktion und<br/>Unicode-Anomalien"]
    L2 --> L3["Schicht 3: Fensterscan<br/>Regeln, optional Classifier"]
    L3 --> L4["Schicht 4: Kontext<br/>wissenschaftliche Beschreibung"]
    L4 --> St["Sicherheitsstatus mit Coverage"]
    St --> L5["Schicht 5: Agentengrenze<br/>Ausgaben sind Daten"]
    L5 --> L6["Schicht 6: Server-Policy<br/>Tool-Firewall, Egress, Information Flow"]
    L6 --> Human["Menschliche Sicherheitsprüfung"]
```

Schichten 1 bis 5 sind **Erkennung**. Schicht 6 ist **Verhinderung** und hängt von keinem Classifier ab.
Ein nicht erkannter Angriff kann durch Schicht 6 trotzdem blockiert sein. Ein erkannter Angriff kann
eine Modellantwort bereits beeinflusst haben. Beides wird getrennt berichtet.

### Sicherheitszustände

```mermaid
stateDiagram-v2
    [*] --> NOT_SCANNED
    NOT_SCANNED --> PARTIALLY_SCANNED: Extraktion unvollständig
    NOT_SCANNED --> NO_INDICATOR_FOUND: vollständig, kein Hinweis
    PARTIALLY_SCANNED --> SUSPICIOUS: Hinweis
    NO_INDICATOR_FOUND --> SUSPICIOUS: Hinweis
    SUSPICIOUS --> MANUAL_REVIEW_REQUIRED: nicht wissenschaftlich erklärbar
    MANUAL_REVIEW_REQUIRED --> QUARANTINED: Pausierung nötig
    QUARANTINED --> HUMAN_REVIEWED: Mensch entscheidet
    MANUAL_REVIEW_REQUIRED --> HUMAN_REVIEWED: Mensch entscheidet
    QUARANTINED --> POLICY_VIOLATION_BLOCKED: Policy verbietet Freigabe
```

Fehlende Indikatoren beweisen keine Angriffsfreiheit. `NO_INDICATOR_FOUND` gilt nur für den
tatsächlich untersuchten Text; der Report nennt `coverage` mit Seiten, Zeichen und Extraktionsstatus.

### Langer Text und Classifier-Kontext

```mermaid
flowchart LR
    Page["Seitentext"] --> Fit["Fenstergröße so wählen, dass<br/>jedes Fenster in den Kontext passt"]
    Fit --> Win["Überlappende Fenster<br/>mit Seite und Offset"]
    Win --> Cls["Classifier je Fenster<br/>RuleClassifier oder lokales Modell"]
    Cls --> Agg["Aggregation und ScanCoverage<br/>truncated = false"]
    Fit -. passt nie .-> Skip["Seite als übersprungen gemeldet"]
```

## 10. Vertrauensgrenzen zwischen Agenten

```mermaid
flowchart TB
    subgraph Vertrauensstufen
        D["Originaldokument"]
        DC["Deterministisch bestätigt"]
        M["Modellinterpretation"]
        U["Ungeprüfter Befund"]
        HC["Menschlich bestätigt"]
    end
    Out["Agentenausgabe"] --> Scan["Injection-Indikatoren prüfen"]
    Scan -->|Treffer| Flag["Befund markiert:<br/>Konflikt, hohe Unsicherheit,<br/>PROMPT_INJECTION_INFLUENCE"]
    Scan -->|kein Treffer| Next["Nächster Agent erhält Daten,<br/>keine Systemanweisung"]
    Flag --> Next
    Plan["Planender LLM-Agent"] --> Spec["nur strukturierte AgentSpecs"]
    Spec --> Srv["Server legt Rechte, Tools,<br/>Budget und Tiefe fest"]
```

Klassifizierung und Berechtigungen werden über die gesamte Kette vererbt und nie herabgestuft
(`InformationLabel`). Agenten erzeugen keinen ausführbaren Code und erweitern ihre Rechte nicht selbst.

## 11. Fehlerkatalog und Feedback

```mermaid
flowchart LR
    F["Befund"] --> Det["Deterministische Kandidaten<br/>error_candidates"]
    F --> Hum["Menschliche Rückmeldung<br/>FindingFeedback"]
    Hum --> Cls["error_class aus 13 Klassen"]
    Det --> Eval["Lokale Auswertung<br/>feedback_metrics"]
    Cls --> Eval
    Eval --> No["Kein Training,<br/>keine Routing-Änderung,<br/>kein Export"]
```

Klassen: FALSE_CLAIM, FABRICATED_EVIDENCE, MISINTERPRETED_EVIDENCE, MISSING_CONTEXT,
UNSUPPORTED_CRITICISM, WRONG_METHODOLOGY, WRONG_RUBRIC, NUMERICAL_ERROR, SOURCE_MISINTERPRETATION,
OVERGENERALIZATION, DUPLICATE_FINDING, AGENT_ERROR_PROPAGATION, PROMPT_INJECTION_INFLUENCE.

## 12. Weitere Prüfwerkzeuge

| Werkzeug | Datei | Aufgabe |
|---|---|---|
| Zahlenprüfung | `validation/numeric_checks.py` | `Decimal`: Prozentangaben gegen k/n, widersprüchliche Kennzahlen |
| Methodenregeln | `knowledge/method_rules.py` | Empfehlungen mit Quelle, alle unbestätigt, nie DHBW-verbindlich |
| Quellenprüfung | `research/claim_support.py` | sieben getrennte Aspekte, eingeschränkter Status bleibt sichtbar |
| PDF-Konsistenz | `security/pdf_consistency.py` | Unicode-Anomalien, Textschicht gegen OCR (OCR nicht integriert) |

## 13. Evaluation

```mermaid
flowchart TB
    Syn["Synthetische Dokumente<br/>und freigegebene öffentliche Daten"] --> Ex["Isolierte Experimente<br/>Mock-Werkzeuge, kein Netzwerk"]
    Ex --> Abl["Ablation: A bis E wissenschaftlich,<br/>S1 bis S4 Sicherheit"]
    Ex --> CF["Kontrafaktische Paare"]
    Ex --> Scan["Scan-Benchmark"]
    Ex --> SF["SciFact-Adapter für lokale Dateien"]
    Abl --> Met["quality_metrics:<br/>Zähler, Nenner, NOT_COLLECTED"]
    CF --> Met
    Scan --> Met
    SF --> Met
    Guard["assert_isolated_experiment:<br/>Schutzmaßnahmen nie abschaltbar"] -.prüft.-> Ex
```

Ablationsvarianten: A Reviewer, B plus deterministische Evidenz, C plus NLI, D plus Gegenbelegsuche,
E plus blinde Prüfung. Sicherheit: S1 Regeln, S2 plus lokaler Classifier, S3 plus Kontextprüfung,
S4 plus Agentengrenze und PDF-Konsistenz. Metriken berichten fehlende Referenzen als nicht erhoben
und trennen Enthaltung von Fehlbewertung sowie Erkennung von Verhinderung.

## 14. Modulübersicht

| Bereich | Pfad |
|---|---|
| Quality Gate | `backend/app/assessments/quality_gate.py` |
| Gegenbelege, Abwesenheit | `backend/app/assessments/counter_evidence.py` |
| Blinde Prüfung | `backend/app/assessments/independent_verification.py` |
| Gegenprüfung | `backend/app/assessments/adversarial_verification.py` |
| Fehlerkatalog | `backend/app/assessments/error_taxonomy.py` |
| NLI | `backend/app/validation/nli.py` |
| Classifier und Scan | `backend/app/security/classifiers.py` |
| Dokumentsicherheit | `backend/app/security/document_security.py` |
| Agentengrenze | `backend/app/security/agent_trust.py` |
| Metriken und Benchmarks | `backend/app/evaluation/` |
| Oberfläche | `frontend/evidence.py`, `frontend/assessment_review.py` |

## 15. Was bewusst nicht gilt

- Kein NLI- und kein Classifier-Modell ist installiert oder freigegeben; alle Modelläufe nutzen Mocks.
- Es existieren keine gemessenen Qualitätsmetriken. Der einzige Messwert ist ein synthetischer
  Regressionstest der Regelerkennung.
- Prompt Injection, Halluzinationen und fachliche Fehler lassen sich nicht ausschließen. Ziel ist
  Reduktion und Sichtbarkeit.
- Weitere Einzelheiten und offene Punkte: [Quality Gate](scientific_quality_gate.md).
