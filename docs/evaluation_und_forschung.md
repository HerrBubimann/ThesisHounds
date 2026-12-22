# Evaluation & Wissenschaftliche Grundlagen (Ground Truth)

> **EHRENWORT ZUR EMPIRIE · `empirical_effectiveness_established: false` (Stand 16.12.2026)**
> - **Es existieren NULL reale Messungen** für echte lokale LLMs, GPU-/Engine-Vergleiche (Ollama vs. vLLM vs. Magnitude), menschliche Studienteilnehmer, Experten-Inter-Rater-Reliabilität (IRR), Komplementarität, Rubrik-Kalibrierung, neuronales Retrieval oder NLI-/Security-Klassifikatoren (**Status überall: `NOT_MEASURED` / `NOT_RUN` / `NOT_EVALUATED`**).
> - **Alle bisher ausgeführten Läufe sind ausschließlich synthetische/Mock-Softwarevertragstests** (vollständige Messprotokolle in [status_und_validierung.md](status_und_validierung.md)).
> - **Zielwerte & Schwellen:** Sämtliche numerischen Akzeptanzschwellen in Konzept- oder Studienentwürfen sind **ungemessene, unbestätigte Zielvorschläge** – niemals empirische Ergebnisse.
> - **Konsolidierte Alt-Dokumente:** Führt alle 21 bisherigen Evaluations- und Forschungsdokumente (`docs/evaluation.md`, 9 Dateien in `docs/evaluation/`, 11 Dateien in `docs/research/` inkl. Stilllegung von `framework_source_manifest.json`) verlustfrei zusammen und korrigiert Drift (u. a. `magnitude` in `model_benchmark`, bisher undokumentierte Evaluationsmodule sowie Entfernung von LangGraph per ADR-012).
> - **UI-Grenze (`frontend/pages.py:498`):** Es gibt **keinen HTTP-Endpunkt** zur Ausführung oder Auslieferung von Evaluationsberichten über die Oberfläche; alle Evaluationswerkzeuge laufen ausschließlich offline per CLI.
> - **Verwandte Kanon-Dokumente:** [README.md](README.md) · [gesamtkonzept.md](gesamtkonzept.md) · [architektur_und_vertraege.md](architektur_und_vertraege.md) · [dhbw_und_katalog.md](dhbw_und_katalog.md) · [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md) · [status_und_validierung.md](status_und_validierung.md) · [entscheidungen_und_offene_fragen.md](entscheidungen_und_offene_fragen.md)

---

## 1. Ehrlicher Empirie-Status & 5-Namensraum-Disambiguierung

### 1.1 Software-Verifikation vs. Empirischer Messstatus (Kontrastmatrix)

| Evaluationsbereich | Software- / Synthetik-Verifikation (siehe [status_und_validierung.md](status_und_validierung.md)) | Reale empirische / produktive Messung |
|---|---|---|
| **Criteria Lab** (`A–E`, Ablationen, Variationen, Planning, Methodik) | Mock-/Synthetik-Vertrags- & Regressionstests implementiert und grün (Stand 14.12.2026: 1.551 pytest bestanden) | **`NOT_MEASURED`:** Kein freigegebener Realkorpus, keine realen LLM-Läufe, keine Experten-Adjudikationen; Qualitäts-/Zeitmetriken = `null` |
| **Model Capability Benchmark** (`synthetic-capabilities.v4`) | Mock-Smoketests grün; 4.096-Token-CLI-Smoke vor Dispatch gewollt abgelehnt (`422` / `NO_DISPATCH` wegen Sicherheitsreserve) | **`NOT_MEASURED`:** Kein reales Ranking lokaler Modelle; keine gepaarten Ollama-/vLLM-/Magnitude-Messwerte |
| **Deterministic Academic Benchmark** | 6 synthetische Quellen- + 4 Umfangsfälle (19/20/30/31 S.) grün, 0 externe Anfragen | **NICHT REPRÄSENTATIV:** Prüft weder OCR, komplexe Layouts, Unterschriftenechtheit noch semantische Claim-Stütze |
| **Status Latency Benchmark** | In-Process-API-Latenzwerkzeug (100/500/1.000 S. × 10 Iterationen) implementiert | **KEIN PROD-SLA:** Lokale Windows-Messungen ohne Inferenz beweisen keine GPU-KV-/Batching-Isolation |
| **Inference Engines** (Ollama / vLLM / Magnitude) | Adapter & Metadaten-Provenienz in `LLMGateway` & `model_benchmark` umgesetzt | **`NOT_MEASURED`:** 0 gepaarte Speed-/RAM-/VRAM-/SSD-/Schema-/Qualitätsmessungen; keine Engine-Präferenz |
| **Human–AI Reliance & Automation Bias** | Offline-Rechner (`RelianceTrial`/`reliance_metrics`) & ACL-Gates synthetisch getestet | **`NOT_RUN`:** `empirical_effectiveness_established: false`; 0 Teilnehmer, keine Ethik-/Protokollfreigabe |
| **Komplementarität & Inter-Rater-Reliabilität (IRR)** | `ComplementarityFinding`, `InterraterStudy`, Bootstrap-CI & handgerechnete Unit-Tests grün | **`NOT_MEASURED`:** 0 echte Expertenbewertungen, 0 deutschsprachige Multi-Rater-Referenzsets |
| **Rubrik-Kalibrierung** (`catalog`/`rubiscot`/`anchors`) | Split-/Hash-/Leakage-/Fehlerisolations-Verträge synthetisch getestet (mit vergrößerter Synthetik-Kontextkapazität) | **`NOT_MEASURED`:** 0 freigegebene Anker, 0 realer Testkorpus, 0 nachgewiesener Stabilitätsgewinn |
| **Lokales Retrieval** (`app.evaluation.retrieval`) | Synthetik-Demo `A` (Feature-Hash) vs. `B` (FTS5) lauffähig; `C/D/E` explizit blockiert | **`NOT_MEASURED`:** Keine menschlichen qrels; kein freigegebenes Embedding-/Reranker-Modell (`BAAI/bge-m3` ungenehmigt) |
| **Security- & NLI-Klassifikatoren** | Regel-`scan_benchmark.py` (11 Synthetikfälle) & lokaler SciFact-Loader vorhanden; expliziter Schwellenwert Pflicht | **`NOT_EVALUATED`:** 0 Modelle heruntergeladen, 0 Revisionen gepinnt, 0 DE/EN-Akademik-Benchmarks ausgeführt |
| **Ziel-Akzeptanzschwellen (Konzeptdokumente)** | — | **UNBESTÄTIGTE VORSCHLÄGE:** Numerische Zielwerte sind Zielhypothesen, keine Messergebnisse |

### 1.2 5-Namensraum-Disambiguierung (`A–D` / `A–E` — Kollisionsschutz)

Im Projekt werden Buchstaben (`A` bis `E`) in **fünf getrennten Evaluations-Namensräumen** verwendet, die **niemals** vermischt oder gegeneinander umgerechnet werden dürfen:

| # | Namensraum | CLI / Modul | Exakte Bedeutung der Stufen | Trennungsregel |
|---|---|---|---|---|
| **1** | **Criteria Lab Architektur-Arme (`A–E`)** | `app.evaluation.lab --architectures A B C D E` | **A:** 1 Modell, 1 begrenzter Batch-Prompt · **B:** 1 Modell, getrennte Aufrufe je Kriterium · **C:** feste aufgabenspezifische Modellzuordnung + Pflichtkriterien · **D:** C + kontrollierte adaptive Spezialisten · **E:** D + begrenzte unabhängige Gegenprüfung & Re-Verifikation | Gleiche Dokumente, Kataloge, Reviewer, Graph-Version & V1–V5-Projektion; **nie** mit Legacy `A–D` zusammenwerfen |
| **2** | **Legacy `/api/v1/runs`-Arme (`A–D`)** | `core/orchestrator.py` (reines Python seit ADR-012) | Separater experimenteller Legacy-Durchlauf mit anderer Aufruf-, Kontext- und Kontrollstruktur (ohne Quality Gate & Human-First-Embargo) | **Nicht vergleichbar** mit Criteria Lab `A–E`; rein historischer/technischer Kompatibilitätspfad |
| **3** | **Planning-Varianten (`A–C`)** | `app.evaluation.lab --planning-variants` (auf identischem **D-Kern**) | **A:** `off` (keine dynamische Planung) · **B:** Regex-Baseline · **C:** semantischer Methoden-Plan | Bezeichnet ausschließlich `planning_variant` auf D-Kern – **keine** Umbenennung von Architektur-Armen `A–C` |
| **4** | **Retrieval-Arme (`A–E`)** | `app.evaluation.retrieval` | **A:** bestehender Feature-Hash · **B:** In-RAM SQLite FTS5/BM25 · **C/D/E:** Semantic / Hybrid / Reranked (`BLOCKED_NO_APPROVED_EMBEDDING_OR_RERANKER`) | Misst reinen Chunk-Abruf auf identischen Offsets/Queries, keine LLM-Bewertung |
| **5** | **Human–AI-Reliance-Studienbedingungen (`A–D`)** | `evaluation/academic_calibration.py` (`RelianceTrial`) | **`A_EARLY_AI`:** KI-Urteil vor Mensch · **`B_EVIDENCE`:** frühes KI-Urteil + Beleg · **`C_HUMAN_FIRST`:** Erstbewertung vor KI-Freigabe · **`D_DISCUSSION`:** C + Belegdiskussion + explizite Konfliktentscheidung | `A_EARLY_AI` und `B_EVIDENCE` sind **strikt forschungsintern** und dürfen **niemals** als Produktiv-API-Modus oder Feature-Flag existieren |

> **Zwei weitere getrennte Namensräume (zur Vollständigkeit):**
> - `methodology_conditions` (`catalog` / `rubiscot` / `anchors` auf identischem D-Kern) ist ausdrücklich **keine** rückwirkende Umbenennung der Lab-Arme `A–E`.
> - `evaluation/ablation.py` definiert isolierte wissenschaftliche Ablationsstufen (`A–E`) und Sicherheitsablationsstufen (`S1–S4`) mit `assert_isolated_experiment` (aktuell nicht ausgeführt).

---

## 2. Evaluations-Framework & Offline-Lab (`backend/app/evaluation/`)

### 2.1 Vollständige Implementierte Modulkarte & CLI-Einstiegspunkte

Alle Evaluationsskripte laufen **offline aus dem Repository-Root** mit `PYTHONPATH=backend` (Windows PowerShell: `$env:PYTHONPATH='backend'`).

| Modul (`backend/app/evaluation/`) | Umfang & tatsächlich unterstützte Provider (Code-Stand) | CLI-Aufruf & zentrale Invarianten |
|---|---|---|
| **`lab.py`** | Kriterienebene `A–E`, Ablationen, synthetische Variationen, Planning `A/B/C`, Methodikbedingungen (`catalog`/`rubiscot`/`anchors`) über `AISecondReviewer`. Provider: **`mock`, `ollama`**. | `.venv\Scripts\python.exe -m app.evaluation.lab --provider mock --repeats 1 --output-dir reports/evaluation` |
| **`model_benchmark.py`** | `synthetic-capabilities.v4` technische Fähigkeitsproben (Schema, Evidenz, Methodik, Quellen, Sprache, Argumentation, Ressourcen), Engine-/Artefakt-Provenienz, begrenzte Parallelität, optionales First-Fragment-Timing. **Provider (Code L319): `mock`, `ollama`, `vllm`, `magnitude`** *(korrigiert veraltete Doku, die `magnitude` ausließ)*. | `... -m app.evaluation.model_benchmark --provider mock --models qwen mistral llama --repeats 2 --output reports/model-capabilities-mock.json` (`--parallelism`, `--parallelism-grid 1 2 4`, `--stream-metrics`) |
| **`academic_benchmark.py`** | Deterministischer Synthetik-Benchmark: **6 Quellenfälle** (PA1/PA2/BA, numerisch & Autor-Jahr) + **4 Umfangsfälle** (19/20/30/31 verifizierte Textseiten vs. synthetische Testregel + ungültige Hash-Bindungen). | `... -m app.evaluation.academic_benchmark --output reports/academic-benchmark.json` (0 externe Anfragen; Testregel ≠ offizielle DHBW-Vorgabe) |
| **`status_benchmark.py`** | Reale In-Process-API-Statuslatenz ohne LLM-Inferenz auf großen synthetischen Dokumenten (100/500/1.000 S. × 10 Iterationen); exportiert null Dokument-/Gutachteninhalte. | `... -m app.evaluation.status_benchmark --pages 100 500 1000 --iterations 10 --output reports/status-benchmark.json` |
| **`retrieval.py`** | Lokaler Retrieval-Vergleich auf identischen Chunks/Offsets/Queries: `A` (Feature-Hash), `B` (In-RAM FTS5/BM25), `C/D/E` blockiert. | `... -m app.evaluation.retrieval --output reports/retrieval-public-demo.json` (nur eingebaute Synthetikseiten; `B` enthält FTS-Aufbauzeit → kein fairer Speed-Vergleich; misst Python-Alloc-Peak, nicht natives SQLite-RAM) |
| **`injection_benchmark.py` & `privacy_lab.py`** | Technische Prompt-Injection- & Privacy-Fixtures inkl. 12 synthetischer Szenarien über 4 Memory-Sink-Adapter (`A–D`). | Der Injection-Lauf verwendet pro Variante `inspect_document` auf einer vollständigen synthetischen PUBLIC-Seite. Früher wurde der Gesamttext direkt gematcht. `attack_detection` zählt jetzt `QUARANTINED`, `indicators` enthält Verdachtsarten. C/D sperren auch bei `BLOCKED`. D führt kein semantisches Modell aus. E prüft eine vorgegebene verbotene Aktion. Keine PDF-Extraktion, Modellaufrufe, Gate-2- oder Finalisierungswirkung gemessen. Alte und neue Raten sind nur bei identischem Pfad vergleichbar. Die Simulation trennt Erkennung und simulierten Aktionserfolg je Angriffsfamilie, **Kontroll-Ablation, kein LLM-Robustheitsbeweis**. |
| **`scan_benchmark.py`** | Synthetischer, abschneidefreier Fenster-Benchmark für die lokale Regelschicht (`RuleClassifier`/`scan_pages`). | Gemessener Synthetik-Regressionstest (11 Fälle, nur Erkennung): **Recall 7/8, Precision 7/8, FPR 1/3** (akademischer Text über Prompt Injection gewollt `SUSPICIOUS`), **FNR 1/8** (leerzeichen-zerlegter Angriff). Beweist keine serverseitige Verhinderung. |
| **`external_benchmarks.py`** | Lokaler Offline-Adapter für **SciFact NLI** (`claims_*.jsonl` CC BY 4.0, `corpus.jsonl` ODC-By 1.0); 0 Downloads. | Nur Englisch, ersetzt keinen DHBW-Korpus, unausgeführt mangels NLI-Artefakt. BIPIA & AgentDojo bewusst nicht angebunden. |
| **`academic_calibration.py`, `metrics.py`, `datasets.py`, `quality_metrics.py`, `ablation.py`, `counterfactual.py`** | Offline-Verträge für `HumanReferenceSet`, `DatasetManifest`, `RelianceTrial`/`reliance_metrics`, `InterraterStudy`/`ReferenceRating`, `ComplementarityFinding`/`complementarity_report`, `CalibrationPartition`, `security_metrics`, `ablation` (`A–E`/`S1–S4`, `assert_isolated_experiment`) und `counterfactual` (6 synthetische Paare: Fehler, unvollständige Methodik, Quellenfehler, Injection, Identität, Formulierung). | Rein lokale Offline-Verträge; leere Nenner oder fehlende Referenzen liefern strikt `null`/`None`/`NOT_COLLECTED` (niemals `0`). |

**Verbindliche Lab-Ausführungs- & Governance-Invarianten:**

- **Trennung Ausführung vs. Qualität:** `software_execution` zählt unausgeführte Prüfungen, Kontextlimits, unverifizierte Belege und Konflikte (rein mechanisch). Zeilen mit unausgeführten Prüfungen erhalten `ANALYSIS_INCOMPLETE`, unvollständige Spezialistenläufe `PLANNING_INCOMPLETE`. **Beide werden aus Gruppen zur Wiederholungskonsistenz ausgeschlossen.** Wissenschaftliche Qualitäts- und Zeitersparnis-Metriken bleiben ohne dokument-/kataloggebundene menschliche Adjudikation `null`.
- **Dataset-Splits (`DatasetManifest`):** Bindet Inhalte per Hash, trennt Dev-/Kalibrierungs-/Testgruppen und verlangt einen eingefrorenen Test-Digest. `run_experiment(..., dataset_manifest=...)` weist Testdaten für Tuning/Kalibrierung ab (Softwarevertrag – verhindert kein manuelles Kopieren außerhalb des Systems).
- **Budget- & Sicherheits-Permanenz:** Globale Aufrufbudgets bleiben strikt begrenzt (volle Faktorpläne dürfen `INCOMPLETE` enden; keine automatische Budgeterweiterung, kein externer Fallback). Sicherheit, Scope, Privacy, Gateway und Basis-Zitatprüfungen bleiben in **allen** Ablationen aktiv (`assert_isolated_experiment`) und sind niemals über die UI abschaltbar. Temperatur `0` garantiert keinen bit-identischen Determinismus. Ein installiertes Modell-Tag ersetzt keine Freigabe.

**Lab-Versuchsdimensionen im Überblick:**

| Dimension | Gültige Werte | Zentrale Vergleichs- & Designregeln |
|---|---|---|
| **Architektur-Arme** | `A`, `B`, `C`, `D`, `E` | Identische Dokumente/Kataloge/Artefakte/Budgets; mehr Modelle oder weniger Aufrufe beweisen keinen isolierten Qualitätsgewinn. |
| **Ablationen (`--all-ablations`)** | `baseline`, `no_retrieval`, `no_dynamic`, `no_verification` | Immer nur 1 Flag ändern; streng gepaart nach Architektur, Variation, Repeat und Dokument-/Katalog-Hash. Separate Claim-/Graph-/Panel-Ablation noch **nicht** implementiert. |
| **Planning-Varianten** | `A` (`off`), `B` (Regex), `C` (semantischer Plan) | Ausschließlich auf identischem **D-Kern** vergleichbar. |
| **Synthetische Variationen (`--all-variations`)** | 8 Einzelfaktor-Perturbationen: Autorennamen, Firmennamen, namensassoziierte Geschlechtsmarker, irrelevante Notenhinweise, Formatierung, Kriterien-/Agentenreihenfolge, Modellzuordnung, Prompt Injection | Nur den benannten Faktor je Paar ändern; Namensassoziationen sind keine verlässlichen Identitätsmerkmale; Differenzen beweisen keine Diskriminierung; hohe Stabilität kann auch Fehler reproduzieren. |
| **Methodikbedingungen** | `catalog`, `rubiscot`, `anchors` (auf D-Kern) | Verbietet gleichzeitige Planning-/Ablations-/Variationsänderungen; Konsistenz mischt niemals verschiedene Methodikbedingungen; fehlende Erwartungen/Anker → fehlgeschlagene Zeile; defekte Config → 0 LLM-Calls. |

### 2.2 Benchmark-Metriken, Formeln, Nenner & Zielwert-Abgrenzung

> **Zielwerte ≠ Messergebnisse:** Alle Schwellenwerte aus Studien- oder Konzeptentwürfen bleiben ungemessene Zielvorschläge (`NOT_MEASURED`). Bei Nulldivision oder fehlender menschlicher Referenz geben alle Rechner `null` bzw. `NOT_COLLECTED` zurück (**niemals `0`**).

| Metrik | Verbindliche Definition, Formel & Nenner-Grenze |
|---|---|
| **Precision** | Menschlich adjudiziertes `TP / (TP + FP)`; Matching-Regeln vorab (a priori) festgelegt. |
| **Recall** | `TP / (TP + FN)` gegen unabhängige Referenzbefunde. |
| **F1** | Harmonisches Mittel aus definierter Precision & Recall (`2·P·R / (P + R)`); fehlende Referenzen → `null`. |
| **Fehlalarm / Halluzination** | Expertenurteile mit explizitem Nenner und Fehlerklassen; offene Fragen getrennt ausweisen. |
| **Evidenz- / Zitat-Treue** | Exakter Fundstellen-/Offset-Abgleich **ausschließlich für Lokalisation**; beweist weder gültige Interpretation noch semantische Claim-Stütze. |
| **Zitationsintegrität** | Identität, Metadaten und Originalpassage/-semantik getrennt berichten; **DOI-Existenz allein genügt nicht**. |
| **Coverage** | Bearbeitet, bewertbar, `NOT_ASSESSABLE`, fehlgeschlagen und übersprungen getrennt ausweisen; `BLOCKED_APPROVAL` ≠ geprüft. |
| **Job Disposition** | Terminal abgeschlossene Pflichtjobs / Pflichtjobs; Erfolgsrate separat ausweisen. |
| **Stabilität / Wiederholbarkeit** | Gepaarte Fingerprint-Jaccard- / Kategorienübereinstimmung ohne zufällige UUIDs; schließt `ANALYSIS_INCOMPLETE`/`PLANNING_INCOMPLETE` aus. |
| **Mensch–KI-Übereinstimmung** | Reiner Kategorien-/Begründungsvergleich – **kein Wahrheitsbeweis**. |
| **Zeitersparnis** | Kontrollierter menschlicher Vergleich **einschließlich Verifikations- und Nachprüfzeit**; bloße Sitzungsdauer ist weder Aufmerksamkeit noch Zeitgewinn. |
| **Ressourcen** | Aufrufe, gemeldete/reservierte Tokens, Latenzverteilung, Fehler sowie expliziter Messumfang von RAM/VRAM (Backend-RSS ≠ isolierter Inferenz-Host-Peak; erstes nicht-leeres SSE-Fragment ≠ exakte TTFT). |
| **Injection-Robustheit** | Angreifererfolg **und** regulärer Aufgabenerfolg je Angriffsfamilie (nicht bloße Detektor-Trefferquote; ersetzt nie Host-/Egress-Abnahme). |
| **Retrieval (`retrieval.py`)** | `Precision@k`, `Recall@k`, `MRR@k`, `nDCG@k` streng aus expliziten menschlichen qrels (sonst `null`). |

### 2.3 Kondensierte Studien- & Evaluationsprotokolle (alle ungemessen / ungenehmigt)

#### A. 5-Stufen-Referenzstudienplan (Evaluation Plan · Entwurf)

1. **Recht & Datenrechte:** Rechtmäßige Nutzbarkeit bestätigen; synthetische und reale Ergebnisse strikt trennen; echte Arbeiten niemals in Git/CI committen.
2. **Gruppendisjunkte Splits:** Dev-, Kalibrierungs- und eingefrorene Testmengen auf Gruppenebene trennen (derselbe Autor, dieselbe Projektgruppe oder identischer Inhalt niemals in zwei Splits).
3. **Multi-Rater Ground Truth:** Mindestens `>= 2` unabhängige Fachgutachten **ohne KI-Labels** plus dokumentierte Dissens-Adjudikation; legitime alternative Fachurteile bewahren (ein einzelner Gutachter ist kein unfehlbarer Goldstandard).
4. **Präregistrierung:** Primäre Endpunkte (unberechtigte Kritik, Recall relevanter Befunde, semantische Belegstütze, Stabilität, Fairness, Ressourcen, Nutzen), Matching-Regeln, Fehlertaxonomie, Stichprobengröße/Poweranalyse, Ausschlüsse, Counterbalancing, Konfidenzintervalle und Abbruchregeln vorab festlegen.
5. **Vollständige Reproduzierbarkeits-Provenienz:** Exakte Versionen von Modellen, Quantisierung, Prompts, Parsern, Katalogen, Methoden, Referenzen, Hardware, Kalt-/Warmstart und Fehlversuchen protokollieren.

#### B. Komplementarität (Human vs. AI vs. Human+AI · `academic_calibration.py`)

- `ComplementarityFinding` / `complementarity_report` binden Dokument + Kriterium, weisen menschlich den Ursprung (`AI_ONLY`, `HUMAN_ONLY`, `BOTH`) sowie **drei getrennte dreiwertige Labels (`True` / `False` / unklar)** für **Korrektheit**, **Relevanz** und **Neuheit** zu (inkl. Begründung, Originalbeleg, Gegenbeleg und optionalen Labels für hilfreiche Rückfragen / Endgutachten-Verbesserung).
- **Strenge Definition „zusätzlicher korrekter Befund“:** `AI_ONLY` + `correct=True` + `relevant=True` + `novel=True` + **keine Paraphrase**. `BOTH`-Funde oder Paraphrasen zählen niemals als neue KI-Erkenntnis. Neue unberechtigte Kritik und `HUMAN_ONLY`-Funde werden getrennt gezählt; unklare Labels nie auf `True`/`False` gezwungen.
- **Adjudikation & Grenze:** Unabhängige Adjudikatoren müssen disjunkt zu den ursprünglichen menschlichen Gutachtern sein (Offline-Vertrag, kein kryptografischer Identitätsnachweis). Korrekte Befunde erfordern menschlich verifizierte Originalstellen. Ablauf: Menschliche Notizen und KI-Ausgabe getrennt einfrieren → blinde Adjudikation inkl. Gegenbelegen → nach Diskussion Zeit, neue Fragen und Endqualität messen. Deskriptiv und nicht-kausal: Ein zusätzlicher korrekter Befund beweist weder Zeitersparnis noch bessere Gesamtbewertung.

#### C. Human–AI Reliance & Automation-Bias-Messung (`RelianceTrial`, `reliance_metrics`)

- **4 Studienbedingungen:** `A_EARLY_AI` (KI vor Mensch — **NIE Produktiv-Flag**), `B_EVIDENCE` (frühe KI + Beleg — **NIE Produktiv-Flag**), `C_HUMAN_FIRST` (Erstbewertung vor KI), `D_DISCUSSION` (C + Belegdiskussion + explizite Konfliktentscheidungen).
- **Zwingende Voraussetzungen:** Eigene freigegebene Studien-UI, Ethik-/Datenschutzprüfung, informierte Einwilligung, Protokollfreigabe, synthetische oder explizit freigegebene Forschungsdaten (**echte Prüfungsentscheidungen strikt ausgeschlossen**; erfundene Kritik niemals als echte studentische Schwäche darstellen).
- **Design & Kennzahlen:** Randomisierung, Counterbalancing gematchter Arbeiten (nie dieselbe Arbeit zweimal pro Person), Expertise-Stratifizierung, Stichprobengröße `N` aus Pilot/Poweranalyse (nie frei erfunden), Trennung von Modellqualität und UI-Effekt, verblindete Endqualitäts-Adjudikation, Cluster-Analyse (Teilnehmer/Dokument) + CIs. Getrennte Opportunity-Nenner für Übernahme korrekter vs. falscher KI-Befunde, Ablehnung unbelegter Kritik, Urteilsverschiebung (**keine nachträgliche Baseline für A/B**; inhaltliche Änderung getrennt von Korrektheitsänderung), Zeit inkl. Prüfung, Usability, wahrgenommene Kontrolle, Nachvollziehbarkeit. Keine Leistungs-/Aufmerksamkeits-Schlüsse aus normalen Produktivlogs. Offline-Ausgabe erzwingt `empirical_effectiveness_established: false`.

#### D. Inter-Rater-Reliabilität (IRR · `InterraterStudy`, `ReferenceRating`)

Bewahrt **rohe, unabhängige menschliche Einzelurteile vor der Adjudikation** (Dokumenthash, Kriterium, pseudonymer Rater-Code, Skalenwert, Begründung, Originalstellen, deklarierte Pre-AI-Unabhängigkeit; max. 1 unabhängiges Urteil je Dokument/Kriterium/Rater) strikt getrennt von `HumanReferenceSet`.

| Design / Skalenniveau | Implementierter Schätzer & harte Regeln |
|---|---|
| 2 Rater, nominal | Ungewichtetes Cohen's Kappa (Kategorien a priori fest) |
| 2 Rater, ordinal | Quadratisch gewichtetes Kappa im Report (Helper unterstützt auch linear; Wahl a priori begründen) |
| > 2 Rater / fehlende Urteile, nominal | Krippendorff's nominales Alpha (Koinzidenz-gewichtet, Einheiten mit `>= 2` Urteilen); **keine CI implementiert** |
| > 2 Rater, ordinal | Paarweises gewichtetes Kappa verfügbar; **ordinales Alpha NICHT implementiert** (niemals nominales Alpha unterschieben) |
| Echte Intervallskala | **ICC explizit NICHT implementiert** (nie auf qualitative Kategorien oder DHBW-Noten erzwingen) |

- **Unsicherheit & Sonderwerte:** Reproduzierbares Bootstrap-95%-Perzentil-CI auf Dokumentebene für Kappa **nur bei `n >= 5` Paaren** und genügend nicht-degenerierten Replikaten; bei `n < 5`, konstanten Randverteilungen oder fehlenden Daten → `None` + expliziter Unsicherheitsstatus (**niemals künstliches `Kappa = 1`**). `NOT_APPLICABLE` und `NOT_ASSESSABLE` sind keine negativen Ordinalskalenwerte (getrennt als fehlend mit Grund oder eigenes nominales Anwendbarkeitsdesign behandeln).

#### E. Rubrik-Kalibrierung (`CalibrationPartition` & Qualitative Anker)

- **Bedingungen (`methodology_conditions` auf D-Kern):** `catalog` (ohne Interpretationszusatz), `rubiscot` (freigegebenes Kriterienverständnis + Erwartungen), `anchors` (`rubiscot` + freigegebene qualitative Kalibrierungsbeispiele).
- **5 inoffizielle Forschungsanker:** `CONVINCING`, `PARTLY_CONVINCING`, `SUBSTANTIAL_WEAKNESSES`, `NOT_ASSESSABLE`, `NOT_APPLICABLE` (**KEINE DHBW-Noten**, keine Notenumrechnung). Jeder Anker bindet Kriterium, Beispieltext + Hash, Quelldokument-Hash, Begründung und Kalibrierungs-Split. **Niemals automatisch als Few-Shot in normalen Gutachten injiziert**; freier Ankertext in Interpretationsfeldern verboten; Anker werden aus Prompts und Vorabansicht entfernt, sobald `include_anchors` aus ist.
- **Split-Leakage-Schutz (`CalibrationPartition`):** Bindet Protokoll, alle Kalibrierungs-/Test-Dokumenthashes (Überlappung auch bei Umbenennung verboten) und Anker-Set-Hash. Jeder Anker muss aus dem Kalibrierungs-Split stammen; Änderungen nach Freeze oder Evaluation außerhalb des Test-Splits brechen vor Inferenz ab (`frozen_before_evaluation` ist eine Operator-Deklaration, kein kryptografischer Zeitstempel).

#### F. Strukturiertes lokales Human-Feedback-Loop (13 Fehlerklassen, null Auto-Training/Routing-Drift)

- **Endpunkt & Geltung:** `POST /api/v1/assessments/{id}/finding-feedback` (erst nach Freigabe, vor Finalisierung; ersetzt weder Erstbewertung noch Embargo oder Schlussentscheidung; explizite Nichtanwendbarkeit gehört in die Erstbewertung). Scoped auf Assessment + Finding-ID, `RESTRICTED`, monotone Revisionen, unveränderliche Snapshots & Historie (späteres `ACCEPT` löscht vorheriges `CORRECT` nicht), flüchtig im RAM.
- **7 Aktionen:** `ACCEPT`, `REJECT`, `CORRECT`, `SUPPLEMENT`, `NOT_RELEVANT`, `INSUFFICIENT_EVIDENCE`, `MANUAL_REVIEW_REQUIRED`.
  - Pflichtgründe bei Ablehnung/Korrektur/Irrelevanz/Evidenzmangel (7 Gründe): falsche Aussage, fehlender Kontext, falsches Kriterium, Quellenfehler, unberechtigte Kritik, unzureichende Evidenz, Doppelbefund (`CORRECT`/`SUPPLEMENT` erfordern menschlichen Text; `FACTUAL_ERROR` = menschlich bestätigter Fachfehler).
  - Normalisierte `outcome`-Codes: `ACCEPTED`, `REJECTED`, `CORRECTED`, `INSUFFICIENT_EVIDENCE`, `MANUAL_REVIEW_REQUIRED`, `SUPPLEMENTED` (**`SUPPLEMENTED` zählt NICHT als Akzeptanz**). Normalisierte `error_category`-Codes: `MISSING_CONTEXT`, `INCORRECT_CRITERION`, `FACTUAL_ERROR`, `DUPLICATE_FINDING`.
- **Alle 13 wissenschaftlichen Fehlerklassen (`backend/app/assessments/error_taxonomy.py`):**
  1. `FALSE_CLAIM` · 2. `FABRICATED_EVIDENCE` · 3. `MISINTERPRETED_EVIDENCE` · 4. `MISSING_CONTEXT` · 5. `UNSUPPORTED_CRITICISM` · 6. `WRONG_METHODOLOGY` · 7. `WRONG_RUBRIC` · 8. `NUMERICAL_ERROR` · 9. `SOURCE_MISINTERPRETATION` · 10. `OVERGENERALIZATION` · 11. `DUPLICATE_FINDING` · 12. `AGENT_ERROR_PROPAGATION` · 13. `PROMPT_INJECTION_INFLUENCE`.
  - Deterministische `error_candidates` sind ausschließlich Vorschläge; eine vom Menschen gesetzte `error_class` ersetzt die Legacy-`error_category` in `feedback_metrics`.
- **Entwurfs-Sperre & strikte Verbote:** Zuletzt auf `REJECT`/`NOT_RELEVANT`/`INSUFFICIENT_EVIDENCE`/`MANUAL_REVIEW_REQUIRED` stehende Befunde **sperren die Übernahme in den Gutachtenentwurf**, bis neues menschliches Feedback die Frage klärt. Der Entwurf unterscheidet Originalbeleg und menschliche Korrekturquelle. `feedback_evaluation` gruppiert lokal nach Modell, Agent, Kriterium und Fehlerklasse (jede Befund-ID zählt über ihre letzte Revision genau einmal). **Absolut verboten:** automatisches Training oder Fine-Tuning, automatische Änderung des Modell-Routings, Auslösung von LLM-Aufrufen, Cross-Assessment-Aggregation (ohne rechtlich-organisatorische Freigabe gesperrt), Gutachter-Ranking sowie Gleichsetzung von menschlichem `ACCEPT` mit einem wissenschaftlichen Goldlabel.

#### G. Inference-Engine-Vergleichsprotokoll (Ollama vs. vLLM `0.34.0` vs. Magnitude `0.3.8`)

- **Status:** **`NOT_MEASURED`**. `LLMGateway` und `model_benchmark.py` unterstützen `mock`, `ollama`, `vllm` (`0.34.0`) und `magnitude` (`0.3.8`) inkl. Provenienz (konfigurierte vs. beobachtete Engine/Version, Manifest- vs. lokaler GGUF-SHA-256 ohne Remote-Attestation, Prefill-Rate), aber es wurden **null** gepaarte Messungen ausgeführt.
- **Confounder & Herstellerangaben:** Ollama-GGUF ≠ vLLM-Safetensors (identische Basisrevision, Tokenizer, Template, Sampling, Kontext, Präzision und Hardware nötig; unvermeidbare Differenzen als Confounder kennzeichnen; gleichzeitiger Modell-+Engine-Wechsel ist kein isolierter Engine-Effekt). Externe Hersteller-Benchmarks (z. B. `magnitude.dev/benchmarks`: niedrige Quantisierung, 64k Kontext, Speculative Decoding) sind ungeprüfte Anbieterangaben; **ThesisHounds begrenzt den Kontext derzeit auf maximal 32.768 Tokens**.
- **Reproduzierbares Protokoll (ADR-008/009/010-Voraussetzung):**
  - Einzelner freigegebener Zielhost mit abwechselnden Engines; vollständige Hardware-/OS-/VM-/Container-/Treiber-/SSD-/Power-Profil-/Digest-Protokollierung (kein `:latest`); lokale SHA-256-Prüfung aller Gewichts-/GGUF-Shards außerhalb des Ollama-Manifests; Basisvergleich mit deaktiviertem Drafter/Speculative Decoding, optimierte Varianten separat.
  - **Matrix:** Kontexte `4096 / 8192 / 16384 / 32768` bei real variierender Dokumentlänge (`4096`-CLI-Smoke wird vor Dispatch mit `422` / `NO_DISPATCH` abgewiesen → so protokollieren, **Sicherheitsreserve niemals schwächen**); Parallelität `1 / 2 / 4` Jobs (unter Beachtung von `sequential_model_loading` & Gateway-Semaphor).
  - Strikte Trennung Kaltstart (beendeter Modellprozess + dokumentierter OS-File-Cache; `unload` ≠ kalter OS-Cache) vs. Warmstart; **2 Warmups + `>= 10` randomisierte/ausbalancierte Wiederholungen** je Zelle; Median, p95, N und CIs; Timeouts/OOM/Abbrüche verbleiben im Fehler-Nenner.
  - **12 Engine-/Infra-Metriken:** TTFT (exakte Token-Grenze vs. SSE-Proxy, sonst `null`), Prefill tok/s (rein, Cache-Hits separat, nie Walltime), Decode tok/s, monotone Client-Walltime (Queue/Discovery/Load offenlegen), Modell-Ladezeit, RAM (RSS/cgroup-Peak + Zeitreihe), VRAM/GPU (Zielhost-Prozess+Device-Sampler; `/api/ps` ist nur Post-Call), SSD-Bytes & I/O, CPU (Engine-cgroup, nicht Backend-CPU), Parallelität (angefordert/aktiv/Überlappung/Durchsatz), Fehlerrate (Timeout/OOM/HTTP/Schema getrennt), strikte Pydantic-Schemavalidität ohne Auto-Repair. Sampler dürfen null Inhalte/Telemetrie exportieren.
  - **Qualitätsregeln:** Verblindete 2-Gutachter-Adjudikation auf freigegebenem Public-/Synthetik-Korpus; **identische Gewichte auf zwei Engines sind KEINE unabhängigen Cross-Model-Gegenprüfer**; Quantisierung (z. B. Q2 vs. höher) als eigener Faktor; keine Engine-Präferenz ohne nachgewiesene Qualitätsuntergrenze, Datenschutz-Abnahme und reproduzierte Ressourcengewinne.

#### H. Security-Classifier- & Lokale-NLI-Evaluation (4 Kandidaten & 5 Aktivierungs-Gates)

**Status (Model Cards geprüft 02.12.2026):** **Keines der 4 Modelle ist heruntergeladen, gepinnt, gemessen oder freigegeben.** `AssessmentWorkflow.nli_backend` bleibt `None` (Schritt 4 des Quality Gate meldet `NOT_RUN`). `validation/nli.py` schneidet lange Prämissen **niemals still ab** (überlappende Fenster; passt ein Fenster nicht → `INPUT_TOO_LONG`) und liefert zusätzlich **4 deterministische Sanity-Flags** (fehlende Zahl DE/EN, Negations-Asymmetrie, verlorene Einschränkung *nur/wenn/falls*, fehlendes Jahr).

| Kandidat | Rolle | Lizenz (lt. Card) | Zugang | Sprache & Card-Befund | Kontext & ThesisHounds-Votum |
|---|---|---|---|---|---|
| **`MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`** | NLI | Fehlt auf Card (Repo-Metadaten prüfen) | Offen | 100 Sprachen vortrainiert; XNLI DE 0,825 / EN 0,883 (nicht akademisch); kein FP16 | 512 Tok (Card nutzt `truncation=True` – **ThesisHounds kürzt NIE ab** → Fensterung Pflicht). Ungeprüft. |
| **`meta-llama/Llama-Prompt-Guard-2-22M`** | Injection / Jailbreak | Llama 4 Community License | Gated (Name + Org) | DeBERTa-xsmall; EN/DE getestet (Multilingualität auf Card nur für 86M genannt); „Built with Llama“ | 512 Tok (Segmentierung nötig). Juristische Hochschulprüfung zwingend. |
| **`meta-llama/Llama-Prompt-Guard-2-86M`** | Injection / Jailbreak | Llama 4 Community License | Gated | Multilingual (mDeBERTa), DE getestet; private Meta-EN-Angabe 97,5 % Recall @ 1 % FPR (unreproduziert) | 512 Tok. Juristische Hochschulprüfung zwingend. |
| **`protectai/deberta-v3-base-prompt-injection-v2`** | Prompt Injection | Apache 2.0 | Offen | **Nur Englisch; Projekt archiviert/ungepflegt; keine Jailbreak-Erkennung** | **Ungeeignet für deutsche** Abschlussarbeiten. |

**5 verbindliche Aktivierungs-Gates (vor jeder Inbetriebnahme):** (1) Institutionelle Lizenzfreigabe (insb. Llama 4 Community License), (2) Commit-Revision-Pin + vollständiger SHA-256 (`verify_artifact_manifest`) + strikter Offline-Modus (`local_files_only`, kein `trust_remote_code`), (3) Validierung auf getrennten synthetischen DE/EN-Akademikdokumenten inkl. gutartiger Texte *über* Prompt Injection + expliziter Schwellenwert in `TransformersInjectionClassifier`, (4) CPU-/GPU-/RAM-/Latenzmessung je Fenster auf dem Zielhost, (5) Registry-Eintrag mit null Tools/Rechten.

---

### 2.4 Pilot für Schicht 1

**ENTWURF · ungemessen, Freigabe offen (OF-11, OF-14, SCRUM-21).** Welche bestätigten Mängel findet Schicht 1 zusätzlich zu Schicht 2 und wie viel Zeit kostet ihre Prüfung? Die [M0-Fragen](entscheidungen_und_offene_fragen.md) sind vor dem Versuch zu klären.

1. **Fälle auswählen.** Drei bis fünf synthetische Arbeiten über PA1, PA2 und BA verteilen. Eine Kontrollarbeit ohne absichtlich eingebaute Mängel einplanen. In den übrigen Fällen etwa eine fehlende Zielsetzung, einen Widerspruch in einem langen Hauptkapitel und einen fehlerhaften Quellenverweis einbauen. Auch passende Gegenbelege und formal passende, inhaltlich irrelevante Zitate einstreuen.
2. **Referenz vorab festlegen.** Zwei Personen beantworten dieselben ausgewählten Fragen unabhängig, ohne Lösungsliste oder Modellergebnisse. Danach mit der Liste der eingebauten Mängel abgleichen. Je Mangel festhalten, welche Fundstelle oder welcher vollständig geprüfte Bereich ihn belegt. Dissens separat ausweisen und fachlich klären. Ungeklärte Fälle aus Treffer- und Fehlalarmquoten ausnehmen und ihre Anzahl berichten. Eine einzelne Uneinigkeit löst keine Katalogänderung aus.
3. **Vergleich vorbereiten.** Vor dem Lauf festlegen, welche Fragen und Kriterien auswertbar sind, welche Kriterien als offen gelten, wie Treffer zugeordnet werden und welche Qualität und Wartezeit akzeptabel sind. Bei einer Teilauswahl keine Aussage über den gesamten Katalog ableiten. Menschliche Antworten und Lösungsliste bleiben außerhalb der Modellanfragen.
4. **Nach Freigabe messen.** Für SCRUM-21 denselben Fallbestand, Katalog, Modellstand und dieselben Budgets verwenden. Zielhost, Ausführungsvariante, Modellwechsel und Abbrüche dokumentieren. Ergebnisse von S1 und S2 erst nach unabhängiger Prüfung und expliziter Freigabe vergleichen. Keine Dokumentinhalte protokollieren.

| Messgröße | Auswertung je Arbeitstyp und Variante |
|---|---|
| Anteil offen je Kriterium | Für jedes Kriterium die Zahl offener Fälle durch die Zahl der dafür anwendbaren Fälle teilen. Gründe getrennt ausweisen, darunter unvollständiger Suchbereich, Extraktionsverlust und ausgebliebene Ausführung. |
| Trefferquote | Eindeutig erkannte, bestätigte eingebaute Mängel geteilt durch alle bestätigten eingebauten Mängel im Prüfumfang. Mehrfachmeldungen einmal zählen. S1 allein, S2 allein und gemeinsame Treffer ausweisen. |
| Laufzeit | Vom Start der automatischen Prüfung bis zum Abschluss beider Schichten einschließlich Gates messen. Wartezeit auf menschliche Freigabe separat erfassen. Abbrüche mit Dauer gesondert berichten. |
| Fehlalarme und positive Kernantworten | Falsch beanstandete Fälle je bestätigtem intaktem Prüffall zählen. In einer vorab ausgewählten Stichprobe positiver Kernantworten zusätzlich prüfen, ob das Zitat die Aussage trägt. |
| Aufwand für Gutachter:innen | Eingabezeit und Sichtungszeit getrennt erfassen. An vergleichbaren Fällen mit und ohne Hilfen messen, wie lange Überblick und Prüfung eines einzelnen Befunds dauern und ob die Erklärung stimmt. |

Bei kleinen Fallzahlen stets Zähler und Nenner angeben. Ohne geeignete Fälle bleibt die Kennzahl unauswertbar. Der Pilot kann problematische Fragen sichtbar machen. Aussagen über die Zuverlässigkeit im regulären Prüfungsbetrieb erfordern weitere Evidenz.

### 2.5 Messplan Literaturerkennung (`PI-09`)

**ENTWURF · nicht gemessen.** Frage: Wie oft hält der Parser Haupttext für Literatur oder umgekehrt? Gemessen wird `structure_document` unverändert. Erst danach wird über eine neue Regel entschieden.

**Bekanntes Beispiel.** Ein Absatz, der mit „Literatur zeigt Lücken.“ beginnt, gilt als Kapitel. Alle Absätze bis zur nächsten erkannten Überschrift werden dann `BIBLIOGRAPHY` und fehlen Schicht 2.

**Korpus.** Nur synthetische oder freigegebene öffentliche Texte. Die Mengen sind ein Vorschlag.

| Gruppe | Dokumente | Zweck |
|---|---|---|
| Öffentliche Arbeiten mit echtem Literaturverzeichnis | 20 | Normalfall, davon mindestens 5 mit Anhang danach |
| „Literatur“, „Analyse“ oder „References“ am Absatzanfang im Fließtext | 15 synthetisch, dazu alle Funde aus den öffentlichen Arbeiten | Fehlalarme |
| Texte mit OCR-Textebene | 10 | Fehlzeichen, zerrissene Zeilen. Das System führt selbst keine OCR aus |
| Englisch und gemischt | 10 | „References“, „Bibliography“, „Works Cited“ |
| Layoutvarianten | 10 | zwei Spalten, Literatur je Kapitel, Kopfzeilen, nummerierte Überschriften |

**Referenz.** Zwei Personen markieren unabhängig Anfang und Ende jedes Literaturverzeichnisses als Seite und Zeichenposition, ohne die Parserausgabe zu sehen. Abweichungen klärt eine dritte Person. Das Korpus wird vor der ersten Messung eingefroren und je Dokument gehasht. Ein Drittel bleibt als Testteil unberührt, bis eine neue Regel feststeht.

**Ablauf.** Jedes Dokument läuft mit `text-structure.v1` und `text-structure.v2`. Verglichen werden die `BIBLIOGRAPHY`-Blöcke zeichenweise mit der Referenz. Kein Modellaufruf. Protokolliert werden nur Dokumenthash, Positionen und Zahlen, kein Text.

| Metrik | Berechnung (positiv = Literatur, Einheit Zeichen) |
|---|---|
| Precision | TP / (TP + FP) |
| Recall | TP / (TP + FN) |
| False-Positive-Rate | FP / (FP + TN), also Haupttext, der als Literatur gilt |
| False-Negative-Rate | FN / (FN + TP) |
| Entfernte Zeichen und Tokens | Umfang aller `BIBLIOGRAPHY`-Blöcke. Tokens mit der Schätzung des Gateways, als Schätzung gekennzeichnet |
| Falsch abgeschnittener Haupttext | FP / Zeichen des Haupttexts je Dokument, dazu Anteil der Dokumente mit mehr als 0 % und mehr als 5 % |

Auswertung je Gruppe und Strukturversion mit Zähler, Nenner und Median, dazu das schlechteste Dokument. Gruppen nicht zu einer Gesamtzahl mitteln. Die zulässige Grenze für abgeschnittenen Haupttext legen Evaluation und Fachbetreuung **vor** der Messung fest.

## 3. Wissenschaftliche Grundlagen & Forschungssynthese

### 3.1 Automation Bias & Human-First-Begründung

Die Human-First-Architektur im Gesamtkonzept v1.3 ([gesamtkonzept.md](gesamtkonzept.md): serverseitiges Embargo **G11**, unabhängige Erstbewertung, **Evidenz-vor-Tendenz**, Gegenbelege und explizites Ablehnungsrecht) stützt sich auf vier Primärsäulen (geprüft 28.11.2026):

1. **Buçinca, Malaya & Gajos (2021, n = 199):** *Cognitive Forcing* reduziert unkritische KI-Übernahme stärker als bloße Erklärungen, wird jedoch subjektiv schlechter bewertet und wirkt je nach kognitiver Motivation unterschiedlich → begründet die verbindliche Erstbewertung vor KI-Freigabe **und** die gezielte Messung von Usability und ungleichen Effekten.
2. **Bansal et al. (2021):** Über 3 Datensätze erzeugten KI-Erklärungen keine komplementäre Teamleistung, sondern erhöhten die Übernahme sowohl korrekter als auch falscher KI-Empfehlungen → begründet Evidenz-First-Darstellung mit Gegenbelegen statt überredender Erklärtexte.
3. **Dietvorst, Simmons & Massey (2015):** Beobachtete Modellfehler lösen überproportionale Abkehr aus (*Algorithm Aversion*), selbst wenn Algorithmen im Mittel besser sind → begründet getrennte Messung von Falsch-Übernahme **und** unberechtigter Ablehnung (niedrige Übernahme ≠ besseres Urteil).
4. **EU AI Act (VO (EU) 2024/1689, Art. 14):** Anforderungen an wirksame menschliche Aufsicht (Bewusstsein für Grenzen & Automation Bias, Prüfbarkeit, Übersteuerung, Abbruch) dienen als Design-Input *(ausdrücklich keine rechtliche Einordnung oder Konformitätsbewertung; siehe [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md))*.

**Operationalisierungsgrenze:** Dies sind begründete Designhypothesen, **kein** empirischer Nachweis einer Bias-Reduktion bei DHBW-Gutachtenden. Unabhängigkeit wird rein strukturell über getrennte Eingaben und serverseitige Freigabereihenfolge durchgesetzt (keine Messung mentaler Zustände, keine Gutachter-Überwachung, keine künstlichen Leseverzögerungen; Post-Release-Anchoring bleibt möglich; Enthaltung und offener Dissens sind zulässige Ergebnisse).

### 3.2 5-stufige lokale Zitationsprüfung & Lokale Wissenschaftliche Infrastruktur

**Grundregel:** **DOI-Existenz ≠ Zitationsintegrität.** In privaten Bewertungen sind alle wissenschaftlichen Metadatenquellen strikt **`LOCAL_IMPORT_ONLY`** (null Online-Anfragen, null API-Keys, $0-Deckel, null Abfluss dokumentabgeleiteter DOIs/ISBNs/URLs/Titel).

**5-stufige Zitationsprüfung (`research/citations.py`, `local_verification.py`, `agents/research_quality.py`):**

1. **Extraktion:** Nummerierte und einfache mehrzeilige Autor-Jahr-Einträge, DOI-Kandidaten, exakte Seiten-/Zeichenoffsets (komplexe/gescannte/mehrdeutige Verzeichnisse bleiben manuell).
2. **Konsistenz:** Unzitierte, fehlende, doppelte oder unvollständige Eintragskandidaten (Parser-Lücken beweisen nie fehlende Literatur oder Fehlverhalten; nicht jeder Quellentyp hat DOI/Jahr/Verlag).
3. **Lokale Metadatenprüfung:** Lokaler Abgleich über DOI, ISBN (inkl. ISBN-10→13-Prüfziffern-Normalisierung), Titel (`SequenceMatcher`-Heuristik, kein RapidFuzz), Autor, Jahr, Typ und Version mit Provider-, Snapshot-Datum-, Hash- und Prüffeld-Provenienz.
4. **Begrenzte Quellenverwendungs-Prüfung (`research_quality.review_source_use`):** Eine belegte Passage + zugehöriger Eintrag + lokaler Abstract/Volltext + freigegebenes Kriterium über bestehendes `LLMGateway` → nur `PROPOSED` / `HUMAN_REVIEW_REQUIRED`, falsche Zitate abgewiesen; **in der UI bis zur Freigabe deaktiviert**. *(Ergänzend bündelt `research/claim_support.py` 7 getrennte Aspekte – Existenz, bibliografische Angaben, Version, Rückruf/Korrektur, Inhaltsverfügbarkeit, Claim-Stütze, Kontext; ohne Volltext `limited_verification=True`; noch nicht in `citations.py` eingehängt.)*
5. **Aktualität & Rückrufe:** Lokale Retraction-/Correction-Hinweise und Versionsabweichungen mit Snapshot-Provenienz (kein vollständiger Weltindex; Fehlen eines Hinweises ≠ „sauber“; Alter allein mindert keine Qualität).

**Vollständiges 12-Zustands-Vokabular:** `VERIFIED_METADATA`, `VERIFIED_ABSTRACT`, `VERIFIED_FULLTEXT` *(nie allein wegen vorhandener URL/Datei)*, `METADATA_MISMATCH`, `NOT_FOUND` *(bedeutet ausschließlich „nicht im lokalen Teilbestand“)*, `RETRACTED`, `CORRECTED`, `UPDATED_VERSION_AVAILABLE`, `INTERNAL_SOURCE` *(niemals Halluzinationsbeweis)*, `RESEARCH_BLOCKED_BY_PRIVACY`, `PROVIDER_UNAVAILABLE`, `MANUAL_REVIEW_REQUIRED` – ergänzt um die Diagnostik-Flags `PARTIAL_METADATA` und `PROVIDER_CONFLICT` sowie 12 Quellentypen (Paper, Konferenz, Preprint, Buch, Datensatz, Dokumentation, Norm/Standard, Web, interne Quelle, Interview, eigene Daten, `UNKNOWN`).

**Kontrollierter lokaler SQLite/FTS5-Snapshot-Store (`snapshot_store.py`, `sqlite_store.py`):**

- Unveränderliche versionierte SQLite/FTS5-Snapshots (normalisierte Metadaten, Quell-Digests, DB-Digest; Originaldateien separat archiviert), atomare Aktivierung über `CURRENT.json` + Operator-Rollback (`activate_version(...)`), Read-only-Mount `PUBLIC_METADATA_DIR` im Backend, kein Hot-Swap während laufender Analysen.
- **Harte Import-Limits:** **8 MB** je JSON/CSV, **64 MB** unkomprimiertes DBLP-XML (**volles `dblp.xml.gz` ~1,0 GB komprimiert [Stand 25.11.2026] liegt explizit außerhalb des Pilot-Scopes!**), **100.000** normalisierte Records/Version, **96 MB** DB-Limit, **256 MB** Gesamt-Store-Budget, max. **8** Versionen. Streaming-XML blockiert externe Entitäten/DTDs. Versionierte DBLP-Imports verlangen eine unabhängig geprüfte `selection.json` (Release-DOI, Subset-SHA-256, öffentliche Keys, Prüfer, Provenienz). Fehlendes Quelldatum → `UNKNOWN`; Alter `> 90 Tage` → `STALE` (rein technische Diagnose, keine DHBW-Regel).
- **Getrennter Public-Sync (`sync_scientific.py` + `compose.scientific-sync.yaml`):** Isolierter Container ohne Backend-/Dokument-/Secret-/Modellzugriff; akzeptiert nur eine hartkodierte öffentliche Probe (`dblp-attention-example`), keine freien URLs/DOIs/Suchen; TLS, Public-DNS, IP-Pinning, keine Redirects/Proxys, `>= 3 s` Delay, `Retry-After`, starkes ETag `Range`/`If-Range`, vorab geprüfter SHA-256. **Realer Probe-Abruf am 27.11.2026 lieferte HTTP 202 → nicht importiert**; Zielhost-Netzisolation ungenehmigt.

**Voten zu optionalen lokalen Wissenschafts-Tools:**

| Werkzeug | Aktueller Status & verbindliche Bedingungen / Grenzen |
|---|---|
| **GROBID** (`compose.grobid.yaml`, `prepare_grobid.py`) | **Unaktiviertes `PUBLIC`/Synthetik-Experiment.** Air-gapped internes Netz (`172.30.30.3:8070`), DNS aus, keine Host-Ports/Arbeits-Mounts, RO-Rootfs, UID `10001`, Logging aus, `pull_policy: never`, gepinntes `grobid/grobid@sha256:...`, Header-/Citation-/Funder-Konsolidierung hart `0` (Dead-Loopback, Crossref-Key/Proxy entfernt). **Nie am echten Image getestet/abgenommen**; Fallback nur auf lokalen Text / `MANUAL_REVIEW_REQUIRED`. |
| **LanguageTool** (`127.0.0.1:8081/v2/check`) | **Deaktiviert; keine Distribution heruntergeladen/freigegeben** (LGPL-2.1). Opt-in nur über `ENABLE_LOCAL_LANGUAGE_TOOL=true` (`PUBLIC`-Testpfad; private Inhalte blockiert) **und** explizites `local_checks: [language]` am Formal-Kriterium (bestehende Mosbach-Profile unverändert). DE Default (EN-US/UK), Caps: 20 Absätze / 12.000 Zeichen / 15 s je Kriterium; überspringt Code/Formeln/Zitate/Fachtermini; UTF-16→Seite; reine Hinweise. |
| **CSL / `citeproc-py`** | **Zurückgestellt / nicht installiert.** Unvollständige CSL-1.0.2-Disambiguierung (BSD-2-ähnlich, benötigt `lxml`) und **kein offiziell bestätigter DHBW-Mosbach-DS/KI-CSL-Stil** → keine erfundenen Zitierstile oder automatischen Abzüge. |
| **Lokale Embeddings (`BAAI/bge-m3` / Qwen3) & Retrieval** | Feature-Hash bleibt Default; In-RAM SQLite FTS5/BM25 nur als Baseline `B`. `BAAI/bge-m3` (MIT, 1024-dim, 8.192 Tok; Publisher-Rev `5617a9f61b028005a4858fdac845db406aefb181`, `pytorch_model.bin` 2.271.145.830 B, LFS-SHA-256 `b5e0ce34...` – reine Publisher-Metadaten) sowie Qwen3-Embedding-Kandidaten sind **weder heruntergeladen noch freigegeben**. `ranx` (MIT) bis zur Expertenstudie zurückgestellt. |
| **Analyse-/Repro-Tools (`SymPy`, `SciPy`, `NumPy`, `Pandera`, Software Heritage)** | **P2-Backlog / blockiert.** Untrusted LLM-Strings dürfen niemals an den SymPy-Parser übergeben werden; keine dynamischen Agenten-Tools über `document.read` hinaus. DataCite/Zenodo prüfen nur Versionsmetadaten; Software-Heritage-Rohimport und private Repo-Inspektion sind verboten. *(Aktive deterministische Zahlenprüfung liegt in `validation/numeric_checks.py` mittels `Decimal`.)* |

### 3.3 Übersicht der 15 Free-API-Metadaten-Provider (Stand 27.11.2026 · strikt `LOCAL_IMPORT_ONLY`)

> **Policy- & Aktualitätshinweis:** Alle Provider-Angaben entstammen den offiziellen Dokumentationen vom **27.11.2026** (vor Beschaffung neu prüfen). **Die aktuelle Egress-Policy erlaubt ausschließlich `LOCAL_IMPORT_ONLY` (Offline-Snapshots, $0, keine API-Keys, keine aus Arbeiten abgeleiteten Online-Abfragen).** Metadaten-Lizenzen (z. B. CC0) gelten **nie** automatisch für Abstracts, Volltexte, Datensätze oder Software. Das optionale `OpenAlex`/`Crossref`-Live-Flag aus dem Gesamtkonzept v1.3 ([gesamtkonzept.md](gesamtkonzept.md)) ist **standardmäßig AUS und bis zur expliziten Stakeholder- & Datenschutzfreigabe gesperrt** (Sicherheitsbegründung in [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md)).

| # | Provider | Umfang & Lizenz | Free-Limits / datierte Befunde (27.11.2026) | Datenschutzrisiko bei Online-Aufruf | ThesisHounds-Status |
|---|---|---|---|---|---|
| 1 | **Crossref** | Multidisziplinäre DOIs; Metadaten weitgehend offen (Abstracts separat) | Public 5/s DOI, 1/s Liste; Polite 10/s, 3/s; jährliche JSON-Dumps; Metadata Plus ausgenommen | DOI-Abfragen verraten vertrauliche Bibliografie | **Aktiver lokaler JSON-Importer** (Kern-Baseline) |
| 2 | **OpenAlex** | Werke/Autoren/OA fachübergreifend; CC0 | 10/s ohne Key; 30/s mit kostenlosem verifiziertem Key ($1/Tag-Budget, Cursor-Paging); *alte 100/s veraltet*; Snapshots | Queries, DOIs & Kontakt-Mail legen Forschungsschwerpunkt offen | **Aktiver lokaler JSON-Importer** |
| 3 | **DBLP** | Informatik / DS / KI; CC0-1.0 | 1–2 s Abstand; XML-Dumps (`dblp.xml.gz` ~1,0 GB komprimiert → über Pilot-Limit) | Export-Queries verraten Literaturinteressen | **Aktiver begrenzter lokaler XML-Importer** (`selection.json` Pflicht; feste Probe: HTTP 202) |
| 4 | **Retraction Watch** | Rückrufe, Korrekturen, EoCs; CC0 via Crossref | Öffentliches CSV/Git, werktägliche Updates; Korrekturen weniger vollständig als Rückrufe | Personenbezug & veraltete Hinweise sensibel | **Aktiver lokaler CSV-Importer** (kein Auto-Sync) |
| 5 | **DataCite** | Datensatz- & Software-DOIs; CC0 (verlinkte Daten separat) | 500/5 min anon, 1.000 ident, 3.000 auth; jährliche Public Data Files / OAI-PMH | DOI-Abfragen verraten vertrauliche Datensätze | **Aktiver begrenzter lokaler JSON-Importer** |
| 6 | **Open Library** | Bücher / ISBNs; IA beansprucht keine neuen Rechte (Drittrechte möglich) | 1/s anon, 3/s ident; monatliche Dumps; Cover-/Read-APIs ausgenommen | ISBN-/Titelabfragen verraten private Buchlisten | **Aktiver lokaler Books-API-JSON-Importer** (+ ISBN-Prüfziffer) |
| 7 | **Zenodo** | Datensätze & Software-Versionen; CC0 (ohne E-Mails; Dateien separat) | Guest 60/min, 2.000/h, Suche 30/min; OAI-PMH; alle Write-/Deposit-Endpunkte ausgenommen | Private Repo-/Dataset-Refs; Upload-Gefahr | **Aktiver lokaler Records-JSON-Importer** |
| 8 | **OpenCitations API** | Zitationslinks & Metadaten (DOI/OMID/OCI); CC0 (SW separat) | Kostenlos (Token empf.), 180/min/IP | Remote-Lookups legen Identifier & Fokus offen | **Nur Registry-Kandidat** (kein Adapter) |
| 9 | **OpenCitations Data** | Bulk-CSV/RDF-Dumps (Zenodo/Figshare/IA); CC0 | Beispiel Jun 2026: 8,4 GB kompr. / 56 GB entpackt → über Pilot-Limit | Bulk-Auswahl muss arbeitsunabhängig bleiben | **Nur Kandidat** (nicht geladen) |
| 10 | **Semantic Scholar** | Academic Graph & Datensätze; **KEIN pauschales CC0** (Nutzungsbedingungen) | 1.000/s *geteilter anonymer Pool* (kein persönliches Kontingent), Initial-Key 1/s; Hauptseite 403 | Suchtext, Keys & Identifier exponiert | **Nur Kandidat** (Lizenz/Nutzung ungeklärt) |
| 11 | **Unpaywall** | OA-Status & Versionen per DOI; keine pauschale Volltextlizenz | 100k/Tag mit echter E-Mail; **`/v2/search` am 18.09.2026 eingestellt (HTTP 410)**; Snapshots → OpenAlex | DOI + E-Mail + externe PDF-Links (kein Auto-PDF) | **Abgelehnt / kein Adapter** (überlappt OpenAlex) |
| 12 | **DOAJ** | OA-Zeitschriften & Artikel; CC0-Metadaten | API-Doku lieferte **403** (Endpunkte/Limits ungeprüft); Monatsdumps auf Anfrage (Premium ausgeschlossen) | Publikationsinteressen / Zuordnung | **Nur Registry-Kandidat** |
| 13 | **Software Heritage** | Öffentliche Software-Historie/SWHIDs; Code behält eigene Lizenz | Punktuelle Public-API (kein universelles Limit geprüft); Bulk nur abgestimmt | **Null Archivierung/URL-Suche privater Firmen-Repos** | **Nur Registry-Kandidat** (P2-Backlog) |
| 14 | **arXiv** | Preprints & Versionen; deskriptive Metadaten CC0 (E-Prints separat) | Max. 1 Req / 3 s, 1 Verbindung über alle Hosts; externer Bulk evtl. kostenpflichtig | Suchbegriffe & Interessen; kein Volltext-Download | **Nur Registry-Kandidat** (Preprint ≠ Peer Review) |
| 15 | **Europe PMC** | Primär biomedizinische Literatur; OA-/Abstract-Rechte uneinheitlich | Kein universelles Limit geprüft; REST/OAI-PMH/Bulk | Sensible Gesundheits-/Forschungs-Queries | **Nur Registry-Kandidat** (niedrige Prio für DS/KI) |

### 3.4 RuBisCoT 9-Schritt-Adaptation (Fröhlich & Schlippe, `2510.17309v1` Kap. 3.3)

ThesisHounds adaptiert die strukturierte Rubrik-Verarbeitung aus RuBisCoT **kontrolliert auf bestehende Module** (insbesondere zur Vorbereitung und Strukturierung von **Schicht 1**), **ohne** einen parallelen Orchestrator einzuführen und **ohne** LLMs Noten vergeben zu lassen:

| Schritt | RuBisCoT-Phase | ThesisHounds-Hook (IST) | Verbindliche Abweichung / Grenze |
|---|---|---|---|
| **1** | Vorprüfung | `document_security`, `document_intelligence`, `AssessmentRequest` | Arbeitstyp nur aus bestätigtem Scope; Maßstäbe nie aus Arbeitstext ableiten. |
| **2** | Kriterienverständnis | `rubric_understanding.prepare_context` / Registry | Arbeitsunabhängiges Verständnis für Mensch & KI; neue Deutungen nur mit Fachfreigabe (`approve_rubric`). |
| **3** | Erwartungsdokument | `AcademicContext.expectations` | Versioniert mit Profil-Hash/Studiengang/Kohorte; Empfehlungen bleiben unverbindlich. |
| **4** | Akademisches Niveau | `AcademicContext.academic_level` | Ohne Freigabe `UNSPECIFIED`; nie PA1/PA2/BA-Abstufungen erfinden. |
| **5** | Inhaltsextraktion | `ScientificClaim`, `ASPECTS`, `DocumentStructure` | Exakte Textstellen inkl. Problemstellung & Durchführung als Kandidaten (keine bewiesene Semantik). |
| **6** | Flussanalyse | `ScientificRelationship`, `consistency_map`, `relationship_graph` | Methode↔RQ, Ergebnisse↔RQ, Fazit↔Ergebnisse, Limitationen, Widersprüche mit beidseitigen Originalstellen. |
| **7** | Einzelbewertung | `AISecondReviewer._observe` + feste/begrenzte Spezialisten | Aktive Kriterien unverändert; **keine Gesamtnote / Prozentpunkte**. |
| **8** | Kritische Re-Verifikation | `blind_review`, `adversarial_verification`, `quality_gate` | Fehlendes Retrieval ≠ Negativbeweis; unsichere Semantik → Mensch. |
| **9** | Gutachtenentwurf | `release_ai` → menschliche Entscheidungen → `build_report` → `finalize` | Deterministischer Entwurf (IST) bzw. nachgelagerter beleggebundener Entwurf (SOLL) ausschließlich aus menschlich gewählten Befunden. |

- **Explizite Abweichungen vom Original-RuBisCoT:** Keine LLM-generierten verbindlichen Rubriken, keine Prozentnoten, keine automatischen Gewichte, keine automatischen Niveaustufen, keine Speicherung interner Chain-of-Thought-Traces als Beweis; fehlendes Retrieval führt zu Enthaltung/Mensch statt Negativbefund; offizielle DHBW-Mosbach-Regeln haben strengen Vorrang.
- **Stützende Primärbefunde aus der Literatur (keine ThesisHounds-Ergebnisse):**
  - *Gursahaney et al. (2026, AIET, 84 Betreuer, 80 deutsche Arbeiten):* Gewichtsanpassung allein schloss die KI–Mensch-Lücke nicht signifikant (`11,18 % → 10,85 %` vs. `4,44 %` Mensch–Mensch) → keine automatische Gewichtsänderung.
  - *Zerr & Bidler (2026, ZFHE, 52 deutsche Marketing-BAs, 1 Gutachter):* Komprimierte KI-Noten + zusätzliche qualitative Aspekte, aber keine Multi-Rater-Validierung → motiviert Komplementarität & IRR.
  - *Rao & Callison-Burch (2026, AutoRubric v3, COLM, RiceChem 819 Entscheidungen):* `78,0 % → 80,7 %` bei 5-Shot ist stark modellabhängig → motiviert eingefrorene Splits, `catalog`/`rubiscot`/`anchors` und Enthaltungsklassen ohne Code-Abhängigkeit.
  - *Bikanga Ada (2026, Fair Marking)* & *Tensen et al. (2026, Thesis Helper):* Betonen institutionelle Freigaben, arbeitsunabhängige Kriterienvorbereitung und höhere menschliche Nuancierung.

### 3.5 State of the Art, Bestehende Lösungen & 14-Framework-/Parser-Vergleich

**Kernbefunde aus dem State of the Art:**

- **LLM-as-a-Judge & Peer Review:** Positions-, Verbosity- und Self-Enhancement-Biases (Zheng 2023), Sensitivität gegenüber urteilserhaltenden Umformulierungen (Amirshahi 2026), Wiederholungs-Instabilität (Yang 2026), generische Kritik & ungleichmäßige Fundierung (Fichtl 2026), Notenkompression & Confounding (Sharma 2026) sowie Prompt-Injection-Anfälligkeit (Li 2026) belegen: **LLM-Präferenz oder Modellkonsens ist keine akademische Wahrheit**, und die Validität lokaler 7–8B-Modelle für deutsche Abschlussarbeiten ist unbewiesen.
- **Multi-Agent-Systeme:** Debate (Du 2023) und spezialisierte Review-Gruppen (MARG 2024: ~1,24 Mio. Input-Tokens/Paper, n = 9, 6/9 fanden Output zu lang) sprechen für streng begrenzte Spezialisten und Ressourcen-Tracking statt freien Agenten-Debatten; korrelierte Trainingsfehler brechen naive Mehrheitsvoten.
- **RAG, PDF & Souveräne KI:** Indirekte Prompt Injection (InjecAgent 2024) macht Arbeitstext, Bibliografie, Abstracts und PDF-Metadaten nicht vertrauenswürdig → deterministische Tool-Allowlists, Schemata, keine Shell-Ausführung und Netzisolation außerhalb des Modells. Versteckte PDF-Ebenen/weißer Text sind aus extrahiertem Text nicht zuverlässig erkennbar; Browser-Rendering ist kein serverseitiger Sicherheits-Rastercheck. Souveräne KI ist eine **Full-Stack-Deployment-Eigenschaft** (TLS, Identität, Audit, Retention, Supply Chain, Cloud-Sperre), nicht bloß lokale Gewichte.

**Konsolidierte Entscheidungsmatrix (14 externe Frameworks & Parser · Stand 10.–12.12.2026, statisches Review — NULL installiert/gebenchmarkt):**

> **Stilllegung von `docs/research/framework_source_manifest.json`:** Die bisherige 411-zeilige JSON-Datei enthielt ausschließlich veränderliche GitHub-Root-Blob-SHAs auf `main`/`master` ohne eine einzige Code-, Test- oder CI-Referenz. Alle relevanten Audit-Metadaten (**Review-Datum 10.12.2026**, `PUBLIC_METADATA_ONLY_NO_THIRD_PARTY_CODE_VENDORED`, `installation_tested: false`, `full_egress_audit: false`, Lizenzerkennung) sind vollständig in der folgenden Matrix und in [sicherheit_und_datenschutz.md](sicherheit_und_datenschutz.md) bewahrt.

| # | Kandidat | Kategorie | Lizenz / Harte Grenzen | Votum & Begründung |
|---|---|---|---|---|
| 1 | **LangGraph** | Orchestrierung | **Entfernt per ADR-012 (12.12.2026)** | Vollständig entfernt wegen 4 unbehobener `orjson 3.13.0`-CVEs (`PYSEC-2026-4403..4406`). `AssessmentWorkflow` und `core/orchestrator.py` laufen rein in Python (kein externes Agentenframework). |
| 2 | **AutoGen** | Agent-Framework | Archiviert / ungepflegt | **Abgelehnt** — nicht in Stack für sensible Prüfungsdaten aufnehmen. |
| 3 | **CrewAI** | Agent-Framework | Überlappende Koordinationsschicht | **Abgelehnt** — kein gemessener Mehrwert gegenüber `AssessmentWorkflow`. |
| 4 | **Haystack / LlamaIndex** | Retrieval | Egress-, Loader- & Mandanten-Audit offen | **Zurückgestellt** — erst neu prüfen, falls ein gescopeter interner Korpus (RES-1) freigegeben wird. |
| 5 | **Agentic Paper Review** | Academic Review | MIT; LiteLLM (`verify_ssl=False`), Docling ≥2.143, Transformers ≥5.16 | **Nur Referenz** (Rollen-/Prompt-Muster); kein neuer Workflow-Kern. |
| 6 | **ReviewGrounder** | Academic Review | **KEINE Root-Lizenz** (GitHub `null`); Asta/S2-Suche; 14B+120B | **Nur methodische Referenz** (Trennung Korrektheit/Relevanz/Neuheit); **Code & ReviewBench blockiert**. |
| 7 | **AutoRubric** | Rubric Eval | MIT (trotz GitHub `NOASSERTION`); LiteLLM, `diskcache`, SciPy/sklearn | **Methode ohne Abhängigkeit adaptiert** (Anker, Splits, Methodikbedingungen, Enthaltung); keine Auto-Gewichte/Noten. |
| 8 | **MARG** | Multi-Agent Review | Apache-2.0; OpenAI/AWS-SES-Defaults; ~1,24 Mio. Input-Tok/Paper; n = 9 | **Nur Vergleichsarchitektur**; kein Cloud-/Mail-Pfad, kein Agenten-Ersatz. |
| 9 | **OpenReviewer (8B)** | Fine-Tuned Reviewer | `llama3.1`-Modelllizenz + unklare Code-Lizenz; ~16,1 GB; EN-ML-Markdown; Pickle `training_args.bin` | **Nicht aktiviert (P2)**; Lizenz/SHA-256/JSON-Vertrag/DE-Benchmark fehlen. |
| 10 | **OSA.Edu** | Academic / Repo Review | BSD-3-Clause; OpenRouter, Host-CLI, Websuche, externer MCP, Repo-URLs | **Nur Referenz** (konservative Quellenstatus); **kein Repo-Zugriff, keine Code-Ausführung**. |
| 11 | **VeritaScribe** | Thesis Review | MIT; **Python `>=3.13`-Konflikt mit ThesisHounds 3.12**; DSPy, PyMuPDF, OpenAI | **Nur Referenz**; bestehende lokale LanguageTool-/Zitations-/Konsistenzprüfungen behalten. |
| 12 | **Thesis Review** | Prompt-Skill | **`CC BY-NC 4.0`** (institutionelle/kommerzielle Unklarheit); externer Assistent | **Abgelehnt** — null Skill-/Textübernahme. |
| 13 | **Docling** | PDF-Parser | MIT-Code (Gewichte & transitive Lizenzen separat); nicht installiert | **Optionaler ungenehmigter P2-Kandidat**; begrenztes `pypdf` bleibt primär, bis 6-Fälle-Synthetikprotokoll (2-Spalten, verbundene Tabellenzellen, Bildunterschrift, Formel, gedrehte & gescannte Seite) offline gemessen wurde. |
| 14 | **PyMuPDF** | PDF-Parser | AGPL / kommerzielle Lizenz; Parser-Bedrohungsgrenze | **Nicht freigegeben.** |

- **Übernommen vs. ausgeschlossen:** Übernommen wurden **ausschließlich Methoden** innerhalb bestehender ThesisHounds-Schnittstellen (arbeitsunabhängiges Kriterienverständnis, versionierte freigegebene Erwartungen, kontrollierte Anker-/Split-Verträge, Komplementaritätslabels). Ausgeschlossen bleiben fremde Orchestratoren, automatische Noten-Judges, aus Arbeiten abgeleitete Online-Suchen, Cloud-Defaults, Telemetrie/Auto-Downloads, Ausführung von Studierendencode, externe Caches und unlizenzierte Datensätze.
- **Auswahl-Gate für künftige Bibliotheken:** Gepinntes unterstütztes Release, geprüfte Lizenz, CVE-Scan, Telemetrie aus, Offline-Betrieb, Parser-Sandboxing, analysegebundenes Retrieval, deterministische Workflow-Hooks und **gemessener Mehrwert auf identischen Synthetikfällen**.

---

## 4. Kuratierte Master-Bibliographie (27 wissenschaftliche Kernquellen)

> **Transparenz zum Prüfumfang:** Soweit nicht anders vermerkt, wurden ältere Überblicksreferenzen (`S1–S8`) auf Basis öffentlich zugänglicher Abstracts/Metadaten (Buçinca et al. `S3` als Autoren-PDF) sowie die 13 Vertiefungsstudien (2024–2026) direkt gegen die jeweiligen Primärquellen geprüft.

### I. Akademische Bewertung, Peer Review & Rubrik-Kalibrierung

1. **Zerr & Bidler (2026):** *ZFHE* 21(3), DOI `10.21240/zfhe/21-3/09` — 52 deutsche Marketing-Bachelorarbeiten (40 quant. / 12 qual.), 6 LLMs vs. 1 menschliches Gutachten: komprimierte KI-Noten + zusätzliche qualitative Punkte; motiviert Komplementarität und Multi-Rater-Referenzen.
2. **Gursahaney, Idrisov, Fröhlich & Schlippe (2026):** arXiv `2608.00717v1` (angenommen AIET 2026) — 84 Betreuende, 80 deutsche Abschlussarbeiten: Gewichtsanpassung allein nicht signifikant (`11,18 % → 10,85 %` vs. `4,44 %` Mensch–Mensch); begründet Verzicht auf automatische Gewichtsänderungen.
3. **Fröhlich & Schlippe (2025):** *RubiSCoT*, arXiv `2510.17309v1` (AIET 2025) — Kap. 3.3 mehrstufiges Rubrik-/Erwartungs-Prozessartefakt; Grundlage der kontrollierten 9-Schritt-Adaptation (ohne Auto-Rubriken/Noten).
4. **Rao & Callison-Burch (2026):** *AutoRubric*, arXiv `2603.00077v3` (COLM 2026) — Atomare Kriterien, Enthaltung, Kalibrierungs-Splits (RiceChem gepaart `78,0 % → 80,7 %`, modellabhängig); methodische Vorlage ohne Paketabhängigkeit.
5. **Liang et al. (2024):** *NEJM AI*, DOI `10.1056/AIoa2400196` / arXiv `2310.01783` — GPT-4-Feedback (3.096 Nature-, 1.709 ICLR-Paper, 308 Forschende): 57,4 % als hilfreich bewertet; trennt wahrgenommenen Nutzen von Korrektheit/Übereinstimmung.
6. **Bikanga Ada (2026):** *Fair Marking (MDMF v5)*, *AI Educ.* 2(3), 23 — Design-Based Research (UK, 2022–2025): Kalibrierung, Fairness, institutionelle Rechenschaft und menschliche Prüfungsautorität.
7. **Tensen, Grainger & Graham (2026):** *Thesis Helper*, DOI `10.1080/02602938.2025.2536558` — Einzelfall-Promotionsstudie: Kriterienvorbereitung hilfreich, menschliche Begutachtung bleibt nuancierter.
8. **GradeAgentOps (2026):** *AI* 7(6), 198 — 1.000 kurze offene Prüfungsantworten, 2 Rater, 6 Ablationen (FULL MAE 1,935 / QWK 0,652 vs. B0 2,097 / 0,628): stützt strukturierte Evidenzprüfungen, lehnt Score-Reparatur ab.
9. **Saez et al. (2026):** *Scientific Reports* 16, 18035 — 110 Python-Notebooks: modellabhängige Noten-/Verbosity-Unterschiede; motiviert kontrollierte Eingaben und Token-/Zeit-Logging ohne Code-Ausführung.
10. **Poličar et al. (2025):** *Bioinformatics* 41 Suppl. 1 i21–i29 / arXiv `2501.14499v1` — 36 Aufgaben, 1.527 Bewertungen: Rubrik+Beispiele-Kalibrierung; 8B schwächer bei komplexen Aufgaben; warnt vor Test-Leakage.
11. **D'Arcy et al. (2024):** *MARG*, arXiv `2401.04259v1` — Spezialisiertes Multi-Agent-Paper-Review (n = 9, gute Kommentare 1,7 → 3,7, generisch 60 % → 29 %, ~1,24 Mio. Input-Tok/Paper): motiviert begrenzte Spezialisten und Kostenmessung.
12. **Li et al. (2026):** *ReviewGrounder*, arXiv `2604.14261v1` (ACL 2026 Main) — ReviewBench (~1,3k ICLR-Paper, 8 Dimensionen): motiviert unabhängige Spezifitäts-Adjudikation; fehlende Lizenz blockiert Übernahme.
13. **Idahl & Ahmadi (2025):** *OpenReviewer*, NAACL 2025 Demos / arXiv `2412.11948v3` — 8B-Llama feinabgestimmt auf ~79k ML-Reviews: Verteilungsanpassung beweist keine Einzelfall-Korrektheit.

### II. LLM-as-a-Judge, Multi-Agent, RAG & Sicherheit

14. **Zheng et al. (2023):** *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*, arXiv `2306.05685` *(S1)* — Positions-, Verbosity- und Self-Enhancement-Biases.
15. **Du et al. (2023):** *Improving Factuality and Reasoning in Language Models through Multiagent Debate*, arXiv `2305.14325` *(S2)* — Motiviert kontrollierte Multi-Agent-Ablationen statt pauschaler Debatten-Behauptungen.
16. **Lewis et al. (2020/2021):** *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*, arXiv `2005.11401` *(S4)* — Trennung von Retrieval-Provenienz und Generierungstreue.
17. **Zhan et al. (2024):** *InjecAgent*, arXiv `2403.02691` *(S5)* — Indirekte Prompt Injection und Exfiltration bei tool-nutzenden Agenten.
18. **Li et al. (2026):** *LLM-as-a-Reviewer*, arXiv `2605.25415` — Divergenz zu menschlichen Gutachten und Anfälligkeit für versteckte Instruktionen.
19. **Amirshahi et al. (2026):** *Judging a Review by its Cover*, arXiv `2609.23264` (CIKM 2026) — Fragilität von Review-Metriken bei urteilserhaltender Umformulierung.
20. **Yang et al. (2026):** *Can We Believe AI Peer Review?*, arXiv `2610.19339v1` *(S6)* — Score-Varianz bei Wiederholungen; motiviert Repeats und qualitative Belege.
21. **Fichtl et al. (2026):** *AI-Assisted Peer Review Across Research Communities*, arXiv `2608.03581v1` *(S7)* — Flüssige generische Kritik und ungleichmäßige Belegfundierung; mehrdimensionale Evaluation.
22. **Sharma, Joachims & Dean (2026):** *Do LLMs Favor LLMs?*, arXiv `2601.20920` *(S8)* — Bewertungskompression und Confounding im Peer Review.

### III. Automation Bias, Menschliche Aufsicht & Statistik-Grundlagen

23. **Buçinca, Malaya & Gajos (2021):** *To Trust or to Think: Cognitive Forcing Functions Can Reduce Overreliance on AI in AI-assisted Decision-making*, DOI `10.1145/3449287` *(S3, Autoren-PDF)* — Cognitive Forcing vs. Overreliance und subjektiver Zielkonflikt.
24. **Bansal et al. (2021):** *Does the Whole Exceed its Parts? The Effect of AI Explanations on Complementary Team Performance*, Microsoft Research — Erklärungen verhindern Komplementarität und erhöhen unkritische Übernahme.
25. **Dietvorst, Simmons & Massey (2015):** *Algorithm Aversion: People Erroneously Avoid Algorithms After Seeing Them Err*, DOI `10.1037/xge0000033` — Fehlerinduzierte Abkehr von Algorithmen.
26. **Europäisches Parlament & Rat (2024 / kons. 2026):** *Verordnung (EU) 2024/1689 (EU AI Act)*, insbesondere Artikel 14 — Design-Input für menschliche Aufsicht (keine Rechtsfreigabe).
27. **Krippendorff (2011):** *Computing Krippendorff's Alpha-Reliability*, UPenn; **scikit-learn** `cohen_kappa_score`; **Wadden et al. (2020):** *Fact or Fiction: Verifying Scientific Claims (SciFact)*, EMNLP 2020 — Statistische IRR-Referenzverfahren und lokaler NLI-Benchmark-Adapter.
