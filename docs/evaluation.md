# Wissenschaftliche Evaluation: Verfahren und Grenzen

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](project_status.md) · [Aktuelle Prüfnachweise](validation.md).
> Architektur A–E, Planungsvarianten und Kalibrierungsbedingungen getrennt vergleichen. Gleiche freigegebene Eingaben und unabhängige Referenzen sind Voraussetzung für fachliche Schlussfolgerungen.
<!-- /documentation-review -->

Stand: 29.11.2026. Es gibt zwei getrennte Vergleichswege:
Legacy-Runs A–D und das kriteriumsbezogene CLI-Labor A–E. Sie dürfen nicht als
identische Experimente zusammengefasst werden. Vorhandene Resultate sind
technische Mock-/Synthetiknachweise, keine bestätigte fachliche Modellqualität.

## Gemeinsames Kriterienlabor A–E

`backend/app/evaluation/lab.py` verwendet dieselben Dokument-/Katalogdaten und
den vorhandenen `AISecondReviewer`. Architektur, Variation, Wiederholung und
Ablation bleiben im Ergebnis unterscheidbar.

| Architektur | Vergleichsbedingung |
|---|---|
| A | ein begrenzter Batchprompt |
| B | spezialisierter Ablauf mit einem Modell |
| C | feste Zuordnung mehrerer lokaler Modelle |
| D | zusätzliche kontrollierte adaptive Spezialisten |
| E | adaptiver Ablauf mit evidenz-/befundabhängiger unabhängiger Gegenprüfung |

Gemeinsame Privacy-, Budget-, Kontext- und Belegkontrollen bleiben erhalten.
`baseline`, `no_retrieval`, `no_dynamic` und `no_verification` sind explizite
Laborbedingungen, keine Sicherheitsschalter der Benutzeroberfläche.

```powershell
$env:PYTHONPATH='backend'
.venv\Scripts\python.exe -m app.evaluation.lab --provider mock --repeats 1 --output-dir reports/evaluation
```

Unter POSIX `PYTHONPATH=backend .venv/bin/python -m app.evaluation.lab …` verwenden.
Reports enthalten tatsächliche Aufrufe, Fehler, Laufzeit, Tokenmetadaten und
verfügbare Ressourcen-/Evidenzdaten. Das globale Aufrufbudget bleibt begrenzt.
Anleitung: [Ablationen](evaluation/ablation_studies.md),
[Experimentdesign](evaluation/experiment_design.md).

## Legacy-Runs A–D

Der separate LangGraph-Orchestrator hinter `/api/v1/runs` besitzt einen anderen
Versuchsaufbau: A einfacher Prompt, B homogene feste Hierarchie, C heterogene
Hierarchie mit Modellreview, D dynamische AgentSpecs mit Review und Belegprüfung.
Supervisorzahl, Aufrufzahl und aktivierte Prüfungen unterscheiden sich.
Diese Unterschiede isolieren keinen einzelnen kausalen Einflussfaktor.

`validated_count` zählt dort mechanisch bestätigte Zitate, keine fachlich korrekten
Urteile. `unsupported_count` kombiniert ablehnende Beleg-/Modellprüfungen und ist
keine unabhängig erhobene Halluzinationsrate.

## Tatsächlich verfügbare Messungen

- Gateway-Aufrufversuche, begrenzte Wiederholungen und reservierte Tokenbudgets.
- Vom Provider gemeldete Tokens und Dauern; fehlende Werte bleiben unbekannt.
- OS-CPU/RAM, Backend-RSS und gegebenenfalls Ollama-Modell-VRAM-Snapshots.
  Sie sind keine vollständig isolierten Modell-/Containerpeaks.
- Originalbelegzustände, Kriterienabdeckung und offene Konflikt-/Prüfkandidaten.
- Modell-/Prompt-/Dokument-/Katalogherkunft, Routing und Agentenbeziehungen.
- Modellbenchmark `synthetic-capabilities.v4` (Mock, Ollama oder vLLM): begrenzte
  Dispatchparallelität, optionale Parallelitätsmatrix mit Median/P95/P99, optionale
  Streamingmessung, Tokenrate, Engine-/Versions-/Artefaktherkunft und Zeit bis zum
  ersten nicht leeren Inhaltsfragment. Diese Fragmentzeit ist **keine exakte TTFT**.
  Das Kriterienlabor A–E unterstützt nur `mock` und `ollama`.
- Gutachterwerkzeuge: mechanische Kandidaten-/Gruppenzahlen und Qualitätsmetriken
  ausschließlich bei passenden menschlichen Adjudikationen. Explizite Sitzungszeit
  ist kein Nachweis von Aufmerksamkeit oder Zeitersparnis.

Die Oberfläche **Evaluation Lab** besitzt noch keine Report-HTTP-Schnittstelle.
Sie zeigt deshalb keine erfundenen Benchmarks. Der Bereich „Inference Engines und
Quantisierung“ zeigt nur vorhandene `engine_results` aus `/api/v1/models/capabilities`;
ohne Datensätze bleibt er ausdrücklich leer. Modellfähigkeitseinträge bleiben
leer, solange keine überprüften, digestgebundenen Messungen vorliegen.

## Menschliche Referenzbewertungen

Precision, Recall, F1, unberechtigte Kritik und fachliche Evidenzqualität benötigen
explizite, dokument-/kataloggebundene Referenzurteile mit festgelegten Matchingregeln.
Ein Zitat, eine Modellmehrheit oder ein korrektes JSON-Schema ist kein Goldlabel.
Mindestens zwei unabhängige Fachbewertungen und dokumentierte Konfliktadjudikation
sind im Studienprotokoll vorgesehen, aber nicht als durchgeführte Studie belegt.

Warm-/Cold-Start, Modellrevision/Digest, Quantisierung, Kontext, Hardware, Datensatz,
Prompts und Fehlversuche sind bei echten Vergleichen zu kontrollieren.
Ohne passende Referenzen bleiben Qualitäts- und Zeitersparnismetriken `null`.

## Statuslatenz bei großen synthetischen Dokumenten

Der reproduzierbare lokale Benchmark ruft die echte Status-API über den
In-Process-HTTP-Testserver auf, einschließlich Integritätsprüfung,
Antwortvalidierung und Serialisierung. Er erzeugt ausschließlich synthetische
Falldaten und führt keine Modellaufrufe aus. Dokumente und Bewertungen werden
nicht in den Messreport exportiert.

```powershell
$env:PYTHONPATH='backend'
.\.venv\Scripts\python.exe -m app.evaluation.status_benchmark --pages 100 500 1000 --iterations 10 --output reports/status-benchmark.json
```

Messung vom 29.11.2026 unter Windows mit Python 3.12.6: je Größe und Freigabephase
zehn sequenzielle Anfragen nach zwei Aufwärmaufrufen. Jede Seite enthält 3000
synthetische Zeichen; die Größen betragen insgesamt 0,304 / 1,52 / 3,04 MB UTF-8.
Verglichen werden der vorherige Stand und die Optimierung der Unicode-Verarbeitung
in der Sperrvermerkprüfung mit den vervollständigten Antwortverträgen.

| Seiten | Phase | Median vorher (ms) | Median danach (ms) | P95 vorher (ms) | P95 danach (ms) |
| --- | --- | ---: | ---: | ---: | ---: |
| 100 | Embargo | 28,0 | 15,1 | 28,9 | 49,9 |
| 100 | Freigegeben | 28,8 | 16,1 | 30,0 | 17,0 |
| 500 | Embargo | 163,2 | 74,2 | 185,5 | 86,2 |
| 500 | Freigegeben | 195,1 | 91,7 | 210,8 | 98,0 |
| 1000 | Embargo | 366,6 | 168,0 | 381,4 | 182,0 |
| 1000 | Freigegeben | 374,3 | 175,9 | 411,5 | 192,5 |

P95 verwendet den aufgerundeten Rang `ceil(0,95 × n)`; bei zehn
Anfragen ist dies der Maximalwert. Die Stichprobe enthält entsprechend sichtbare
Ausreißer, insbesondere bei 100 Seiten unter Embargo. Das sind lokale
Statusmessungen, keine Inferenz-, Parallelitäts- oder Produktions-Latenzzusagen.
Alle Stichproben meldeten null Modellaufrufe. Rohbelege liegen lokal in
`reports/status-benchmark-before.json` und `reports/status-benchmark-after.json`.

[Modellbenchmarks](evaluation/model_benchmarks.md) ·
[Gutachterwerkzeuge](research/reviewer_productivity_tools_2026-11-28.md) ·
[Letzter vorhandener Prüfnachweis](validation.md)
