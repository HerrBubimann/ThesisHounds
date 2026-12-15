# Metriken und reproduzierbare Benchmarks

Stand: 13.12.2026. Fachliche und mechanische Messungen werden getrennt berichtet.

## Definitionen und Nenner

| Metrik | Definition und Grenze |
|---|---|
| Precision | Menschlich adjudizierte TP / (TP + FP); Matching vorab festlegen |
| Recall | TP / (TP + FN) gegen unabhängige Referenzbefunde |
| F1 | Harmonisches Mittel aus definierter Precision/Recall; fehlende Referenzen nicht als 0 werten |
| Falsche Kritik / Halluzination | Expertenurteile mit explizitem Nenner und Fehlerklassen; offene Fragen getrennt halten |
| Beleggenauigkeit | Exakter Anker; keine bestätigte Interpretation |
| Citation Integrity | Identität, Metadaten und Originalpassagen/Semantik getrennt; DOI-Existenz reicht nicht |
| Coverage | Bearbeitet, fachlich beurteilbar, NOT_ASSESSABLE, fehlgeschlagen und übersprungen getrennt; BLOCKED_APPROVAL ist nicht geprüft |
| Job-Disposition | Terminal dispositionierte Pflichtjobs / Pflichtjobs; Erfolgsquote separat |
| Stabilität | Gepaarte Fingerprint-Jaccard-/Kategorienübereinstimmung; zufällige UUIDs ausschließen |
| Human–AI-Übereinstimmung | Kategorien-/Begründungsvergleich, kein Korrektheitsnachweis |
| Zeitersparnis | Kontrollierter menschlicher Vergleich inklusive Nachprüfung; Sitzungszeit allein genügt nicht |
| Ressourcen | Calls, gemeldete/reservierte Tokens, Latenzverteilung, Fehler und Scope der RAM-/VRAM-Messung |
| Injectionrobustheit | Angreifer- und autorisierter Aufgabenerfolg je Angriffsfamilie, nicht allein Detektion |

Nullnenner, fehlende Telemetrie und fehlende Adjudikation bleiben unbekannt bzw.
`null`, nicht künstlich 0. Fallzahlen, Versionen, Unsicherheiten und Dokumentcluster
mitberichten. Modellherstellerunterschied und Modellkonsens ersetzen keine Expertenreferenz.

## Technischer Modellbenchmark

`synthetic-capabilities.v4` protokolliert Schema-/Evidenz-/Methodik-/Quellen-/
Sprach-/Argumentations-/Ressourcenfälle mit Engine-, Modell- und Artefaktherkunft.
Provider: `mock`, `ollama` oder `vllm`; Engines in getrennten Läufen vergleichen.
Es gibt keine real belegte Rangfolge der ausgelieferten Modellkonfigurationen.

```powershell
$env:PYTHONPATH='backend'
.\.venv\Scripts\python.exe -m app.evaluation.model_benchmark --provider mock --models qwen mistral llama --repeats 2 --output reports/model-capabilities-mock.json
```

`--parallelism` und `--parallelism-grid 1 2 4` steuern begrenzte Dispatchjobs,
erhöhen keine Gateway-/Hostlimits. `--stream-metrics` misst optional die Zeit bis
zum ersten nicht leeren Inhaltsfragment, keine exakte TTFT. Ressourcenpeaks sind
ohne separate Hosttelemetrie nicht isoliert gemessen.
[Vergleichsprotokoll](inference_engine_comparison.md),
[Pilotvoraussetzungen](../setup.md#kontrollierter-public-pilot).

## Deterministische Quellen-/Formalienfälle

```powershell
$env:PYTHONPATH='backend'
.\.venv\Scripts\python.exe -m app.evaluation.academic_benchmark --output reports/academic-benchmark.json
```

Sechs synthetische Quellenfälle kombinieren PA1/PA2/BA mit numerischen und einfachen
Autor-Jahr-Zitaten. Bekannte Sollmengen prüfen Extraktion, Metadatenabweichung,
fehlende Referenzen und interne Quellen. Vier Umfangsfälle prüfen 19/20/30/31
überprüfte Inhaltsseiten gegen eine ausdrücklich synthetische Testregel und
ungültige Dokumenthashbindungen. Die Regel ist keine Hochschulfreigabe.

OCR, komplexe Layouts, Unterschriftsauthentizität und fachliche Aussagenstützung
sind dadurch nicht repräsentativ gemessen. Aktuelle beobachtete Ergebnisse stehen
in [validation.md](../validation.md).

## Statuslatenz und Last

```powershell
$env:PYTHONPATH='backend'
.\.venv\Scripts\python.exe -m app.evaluation.status_benchmark --pages 100 500 1000 --iterations 10 --output reports/status-benchmark.json
```

Der Statusbenchmark nutzt die echte In-Process-API ohne Modellaufrufe und exportiert
keine Dokument-/Bewertungsinhalte. Warmup, Seitengröße, Fallphase, Stichprobe und
Perzentildefinition mitführen; lokale Windows-Messungen sind keine Inferenz- oder
Produktionslatenzzusage. Bei Last zusätzlich tatsächliche Dispatches, Queuezeit,
Budgets, Abbruch/Timeout und Scope-Canaries prüfen. HTTP-Mock-Überlappung belegt
keine GPU-KV- oder Continuous-Batching-Isolation.
