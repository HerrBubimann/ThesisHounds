# Evaluation: Verfahren und Aussagegrenzen

Stand: 13.12.2026. Vorhandene Ergebnisse sind Softwareprüfungen mit synthetischen
Daten und Mocks. Sie belegen keine reale wissenschaftliche Modellqualität,
Zeitersparnis oder Biasfreiheit. Aktuelle ausgeführte Nachweise stehen in
[validation.md](validation.md); Studienvorschläge im [Evaluationsplan](evaluation/evaluation_plan.md).

## Verfügbare Werkzeuge

| Werkzeug | Umfang |
|---|---|
| `app.evaluation.lab` | Kriteriumsbezogene A–E-Versuche, Varianten, Wiederholungen und Ablationen mit `AISecondReviewer` |
| `app.evaluation.model_benchmark` | Technische Capability-Probes, Engine-/Artefaktherkunft, begrenzte Dispatchparallelität und optionale Fragmentzeiten |
| `app.evaluation.academic_benchmark` | Deterministische synthetische Quellen-/Formalienfälle |
| `app.evaluation.injection_benchmark`, `privacy_lab` | Technische Injection-/Privacy-Fixtures und vorhandene Kontrollablationen |
| `app.evaluation.status_benchmark` | API-Statuslatenz ohne Inferenz auf synthetischen großen Dokumenten |
| `evaluation/metrics.py`, `datasets.py` | Explizite menschliche Referenzen, Metriken und Datensatz-/Splitgrenzen |

```powershell
$env:PYTHONPATH='backend'
.\.venv\Scripts\python.exe -m app.evaluation.lab --provider mock --repeats 1 --output-dir reports/evaluation
```

Unter POSIX `PYTHONPATH=backend .venv/bin/python -m app.evaluation.lab …` verwenden.
Das Kriterienlabor unterstützt `mock` und `ollama`; der Modellbenchmark zusätzlich
`vllm`. Reale lokale Läufe benötigen unabhängig bestätigte Artefakte, Pilotprofil
und zugelassene Dokumente. Ein installierter Modelltag ist keine Freigabe.

## Getrennte Vergleichswege

Das Kriterienlabor verwendet dieselben Dokument-/Katalogdaten und den bestehenden
Reviewer. A–E, Varianten und Ablationen sind im Manifest getrennte Bedingungen.
Die Legacy-Runs A–D hinter `/api/v1/runs` haben einen anderen Aufbau und andere
Aufruf-/Kontrollunterschiede. Sie werden nicht als identische Experimente oder
isolierter Effekt einzelner Komponenten zusammengefasst.

Das Lab protokolliert gemeinsame Graphversion und V1–V5-Projektion. Sicherheits-,
Scope- und Budgetkontrollen gelten weiterhin. Eine getrennte Graph-/Panelablation
ist nicht bereits durch die bestehenden Ablationen geliefert.

## Datensätze und menschliche Referenzen

Das Kriterienlabor zählt unter `software_execution` nicht ausgeführte Prüfungen,
Kontextbegrenzungen, ungeprüfte Belege und Konflikte. Das sind mechanische
Ausführungsdaten, keine Qualitätskennzahlen. Zeilen mit nicht ausgeführten
Prüfungen erhalten `ANALYSIS_INCOMPLETE`; unvollständige Spezialistenläufe werden
als `PLANNING_INCOMPLETE` ausgewiesen. Diese Zeilen gehen nicht als erfolgreiche
Wiederholungen in Konsistenzmetriken ein. Fachliche Scores bleiben ohne passende
menschliche Referenzen weiterhin `null`.

`DatasetManifest` bindet Inhalte mit Hashes, trennt Entwicklungs-/Kalibrierungs-/
Testgruppen und verlangt einen eingefrorenen Testdigest. Manifestgebundene
`run_experiment(..., dataset_manifest=...)`-Aufrufe akzeptieren nur passende
Baseline-Inhalte; Testdaten sind für Tuning/Kalibrierung abgewiesen. Dieser
Softwarevertrag verhindert keine manuelle Kopie außerhalb des Systems.

Fachliche Precision/Recall, unberechtigte Kritik und semantische Evidenzqualität
benötigen dokument-/kataloggebundene menschliche Adjudikationen. Ein exakter
Zitatfund, ein korrektes Schema oder Modellkonsens ist kein Goldlabel. Ohne
passende Referenzen bleiben fachliche Qualitäts- und Zeitersparnismetriken `null`.

## Grenzen der Messungen

Provider-Tokens, Clientlaufzeiten, OS-CPU/RAM und Backend-RSS sind nicht automatisch
isolierte Inferenzhost-/Containerpeaks. Erste Inhaltsfragmentzeit ist keine exakte
TTFT. Sitzungszeit ist weder Aufmerksamkeit noch gemessene Zeitersparnis.
Kriterienabdeckung und Job-Disposition belegen keine fachliche Vollständigkeit.

Die Oberfläche besitzt keine Evaluations-Report-HTTP-Schnittstelle. Sie zeigt nur
vorhandene, eindeutig eingeordnete Modell-/Engine-Daten oder einen leeren Zustand.
Die Capability-Matrix enthält ohne geprüfte Messungen keine erfundenen Scores.

[Metriken und Benchmarkbefehle](evaluation/benchmark_metrics.md) ·
[Enginevergleich](evaluation/inference_engine_comparison.md) ·
[Human–AI-Studienprotokoll](evaluation/human_ai_reliance.md) ·
[Feedback](evaluation/human_feedback.md).
