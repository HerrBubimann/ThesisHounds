# Vergleichsprotokoll: Ollama, vLLM und Magnitude

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Versuchs-/Messgrenze: Die unten genannten Studienbedingungen und Zahlen behalten ihren jeweiligen Erhebungszeitpunkt. Neue Kriterien-/Formularregressionen sind Softwaretests und keine reale Inferenz- oder Expertenstudie.
<!-- /documentation-review -->

## Erweiterung um vLLM, 29.11.2026

Der optionale vLLM-0.34.0-Adapter ist im bestehenden Gateway implementiert.
Echte Engine-/GPU-/Fachqualitätsmessungen liegen weiterhin **nicht vor**.
[vLLM-Protokoll](vllm_performance.md), [Parallelität](concurrent_agent_benchmark.md)
und [Quantisierung](quantization_benchmark.md) ergänzen reproduzierbare Versuche.
Magnitude ist ebenfalls als optionaler PUBLIC-Pilot implementiert; reale
Engine-/Hardware-/Qualitätsmessungen fehlen weiterhin.

Ollama-GGUF und vLLM-Safetensors sind keine identischen Artefakte. Möglichst gleiche
Basismodellrevision, Tokenizer, Template, Sampling, Kontext, Präzision und Hardware
verwenden; Format-/Quantizerunterschiede als Confounder ausweisen. Kein isolierter
Enginevorteil bei gleichzeitigem Modell-/Hardwarewechsel. Dashboardwerte stammen
ausschließlich aus expliziten Capability-Infrastrukturbelegen; Performancebelege
werden nicht automatisch zu menschlich bestätigter Fachqualität.

Stand **29.11.2026**. Ergebnisstatus: **NOT_MEASURED**. Es liegen weder gepaarte
ThesisHounds-Inferenzmessungen noch menschlich bestätigte Qualitätsbefunde für
Magnitude vor. Die [Integrationsanleitung](../infrastructure/magnitude.md) beschreibt
den optionalen Piloten und die offene Laufzeitabnahme. Daher gibt es keine Geschwindigkeitsrangfolge,
keine Empfehlung zur Engineumschaltung und keine neuen Capability-Scores.

## Gegenwärtiger Ergebnisstand

| Messbereich | Ollama / Magnitude in dieser Untersuchung | Entscheidung |
|---|---|---|
| TTFT, Prefill, Decode, Wallzeit, Ladezeit | Nicht gemessen | Kein Geschwindigkeitsvorteil belegt |
| RAM, VRAM, SSD-Kapazität und I/O, CPU/GPU | Nicht gemessen | Hardwareeffizienz offen |
| Kontextgrößen, parallele Agenten, Fehlerrate | Nicht gemessen | Keine belastbare Skalierungsaussage |
| Finding-/AgentSpec-Schemakonformität | Upstream-Code geprüft; nicht lokal gemessen | Keine Kompatibilitätsfreigabe |
| Korrektheit, Evidenz, Halluzinationen, unberechtigte Kritik | Keine bestätigten Referenzurteile | Keine wissenschaftliche Qualitätswertung |
| Quantisierung / Cross-Model Verification / Injection | Kein echter Modellversuch | Keine Qualitätsgleichheit unterstellt |

Die [Herstellerbenchmarks](https://magnitude.dev/benchmarks) zeigen Decoderaten für
bestimmte Rechner/Artefakte. Angegeben sind unter anderem niedrige Quantisierung,
64k-Kontext und spekulatives Decoding. Das sind externe Herstellerergebnisse,
keine in ThesisHounds reproduzierten Messungen oder fachlichen Qualitätsnachweise.
Die ThesisHounds-Konfigurationsgrenze liegt derzeit bei 32768 Tokens; eine
Herstellerangabe zu größeren Kontexten hebt sie nicht auf.

## Reproduzierbarer Versuchsaufbau

Vor jedem echten Versuch gilt die Freigabefolge aus [ADR 008](../decisions/008-inference-engine-selection.md).
Ein freigegebener einzelner Host wird abwechselnd mit jeweils einer Engine
betrieben. Rechner, Betriebssystem, CPU, RAM, GPU/VRAM, Treiber/Toolkit, SSD,
Dateisystem, Stromprofil, Containerlimits und Hintergrundlast protokollieren.
VM-RAM und Host-RAM sowie native und Containerläufe unterscheiden. Engineversion,
Buildcommit und Image-Digest erfassen, keine `latest`-Tags.

Pro gepaartem Versuch identische Modellgewichte/GGUF-Shards und SHA-256, Revision,
Quantisierung, Tokenizer, Chattemplate, Prompts, Dokumente, Schemas, Sampling,
Seed soweit unterstützt, Outputbudget und Kontextgrenze verwenden. Exakte
Dateidigestprüfung außerhalb von Ollamas Manifest ist erforderlich. Drafter und
spekulatives Decoding zunächst deaktiviert vergleichen, soweit beide Engines
dies unterstützen; danach separat optimierte Betriebsvarianten. Jede technisch
unvermeidbare Abweichung explizit als Confounder ausweisen. Wenn gleiche Artefakte
nicht ausführbar sind, ist das ein Modell-/Systemvergleich, kein isolierter Engineeffekt.

Startmatrix: Kontextgrenzen **4096, 8192, 16384, 32768** innerhalb der
artefaktbezogenen Freigabe; Dokumentlängen separat variieren, sodass tatsächliche
Inputlast entsteht. Ein höheres konfiguriertes Kontextlimit allein ist kein Test
längerer Texte. Laststufen **1, 2, 4** Modelljobs, Agentengrenzen unverändert
protokollieren. `sequential_model_loading` und Gateway-Semaphore begrenzen die
beobachtete Parallelität weiterhin. Höhere Last nur nach separater Ressourcenabnahme.

Kaltstart mit vollständig beendetem Modellprozess und dokumentiertem Dateicache-
Zustand von warmem Gewicht-/Prefixcache trennen. Ein `unload` ist kein Beweis für
kalten OS-Dateicache. Vorab zwei Aufwärmläufe, danach mindestens zehn Wiederholungen
je Zelle; Reihenfolge randomisieren und Engine-Reihenfolge ausbalancieren.
Verbindliche Stichprobengröße und Qualitätsmargen vorab durch Studienverantwortliche
festlegen; dieses Startprotokoll ist noch keine statistische Poweranalyse.
Median, p95, Stichprobenzahl und geeignete Unsicherheitsintervalle veröffentlichen.
Timeout/OOM/Abbruchfälle bleiben im Nenner der Fehlerquote.

## Metriken und Messgrenzen

| Metrik | Verfahren / Definition |
|---|---|
| TTFT | Clientzeit von Dispatch bis erstes generiertes Token; SSE-Fragmentzeit separat als Proxy. Ohne nachgewiesene Tokenboundary bleibt exakte TTFT `null` |
| Prefill tok/s | Gemeldete Inputtokens / gemeldete reine Prefillzeit; Cachehits separat, keine Wallzeit als Ersatz |
| Decode tok/s | Gemeldete Outputtokens / gemeldete Generationszeit; Streaming-/Draftersemantik dokumentieren |
| Gesamtlaufzeit | Monotone Client-Wallzeit; Queue, Discovery und Laden ausdrücklich ein-/ausschließen |
| Modellladezeit | Enginewert oder kontrolliert instrumentierter Ladeabschnitt; ohne Nachweis `null` |
| RAM | Abgetastete Prozess-/Cgroup-RSS bzw. Working Set, Peak und Zeitreihe; Shared Pages/Dateicache benennen |
| VRAM / GPU-Auslastung | Zielhostsampler für betroffene GPU-Prozesse plus Gerätenutzung; `/api/ps` ist lediglich Post-Call-Modellbelegung |
| SSD-Nutzung / I/O | Artefakt-/Statebytes vor/nach Lauf, Lese-/Schreibbytes und Bandbreite/Latenz auf Zielgerät; Hostgrundlast abziehen bzw. dokumentieren |
| CPU | Prozess-/Cgroup-Zeitdeltas und Auslastungsverlauf im Messintervall; Backend-CPU ist keine Engine-CPU |
| Parallelität | Angefragte Jobs, aktive Gatewaydispatches, Engineüberlappung, Gesamtthroughput und Verteilung der Einzelzeiten |
| Fehlerquote | Fehlgeschlagene / gestartete Versuche; Timeout, OOM, HTTP-/Protokoll-/Schemafehler getrennt |
| Strukturvalidität | Vollständige Parsing- und Pydanticvalidierung jedes Findings/AgentSpecs; ohne automatische Reparatur |

Unbekannte Werte bleiben `null`, einschließlich nicht erhobener Peaks. Hersteller-
oder Mockdaten dürfen nicht in die Ergebnisspalten eines echten Versuchs gelangen.
Die Messsampler selbst dürfen keine Inhalte und keine Telemetrie exportieren.

## Nutzung des bestehenden Evaluation Lab

`app.evaluation.model_benchmark` verwendet weiterhin den vorhandenen Gateway und
die festen synthetischen Fälle. Es erfasst Schemaerfolg/Fehler, Fall-/Prompthashes,
Modelldigest, Kontext und Ressourcen-Snapshots. Ergänzt sind **Prefillrate** sowie
pro Ergebnis die konfigurierte und tatsächliche Engine, konfigurierte Version,
unbekannte beobachtete Version und separater Artefaktdigest. Das Ollama-Digestfeld
ist ausdrücklich als Manifestdigest markiert. Der Benchmark unterstützt `mock`,
`ollama`, `vllm` und `magnitude`. Bei Magnitude ist der Digest ausdrücklich als
lokaler GGUF-Digest ohne Fernattestierung markiert; die Engineversion bleibt unbeobachtet.

Beispiel eines **reinen Funktionstests**, aus dem kein realer Performancevergleich
abgeleitet werden darf, in PowerShell aus dem Repository:

```powershell
$env:PYTHONPATH = 'backend'
.venv/Scripts/python.exe -m app.evaluation.model_benchmark --models qwen --provider mock --parallelism 2 --context-length 8192 --output reports/engine-mock.json
```

Echte Ollama-Läufe verlangen weiterhin einen vollständig konfigurierten
`local_pilot` mit dokumentierten Artefakt-/Profil-/Dokumentfreigaben. Der Benchmark
meldet bereits den beobachteten Gatewaydispatch-Peak; Jobparallelität erhöht dessen
Semaphore nicht. Für Magnitude nach separater Zielhostabnahme und vollständig
konfiguriertem PUBLIC-Pilot beispielsweise `--models magnitude_pilot --provider magnitude
--stream-metrics --parallelism 1 --output reports/magnitude-pilot.json` verwenden;
die Registry-ID muss zum eigenen freigegebenen Eintrag passen. Diesen realen
Benchmark haben wir hier nicht ausgeführt.
Es wurde kein Ergebnis als neue Routerevidenz eingetragen.

Ein zusätzlicher CLI-Smoke mit 4096 Tokens wurde bereits vor Dispatch mit 422
abgewiesen: Die konservative Byte-/Schemareservierung plus Outputbudget passt
für diese Fälle nicht in die Grenze. Das ist ein Gateway-Konfigurationsbefund,
keine gemessene Kontextgrenze einer Engine. Solche Zellen ausdrücklich als
`NO_DISPATCH` ausweisen oder vorab kleinere freigegebene Testfälle spezifizieren;
die Sicherheitsreservierung dafür nicht herabsetzen.

## Wissenschaftliche Qualitätsprüfung

Ein freigegebenes öffentliches/synthetisches Korpus mit stabilen Textspans und
menschlich bestätigten Referenzbefunden erstellen. Synthetische Fixtures im
Repository allein sind keine menschliche Bestätigung. Zwei Fachgutachter bewerten
unabhängig und ohne Kenntnis der Engine; Differenzen werden adjudiziert. Gleiche
Rubrik und Fehlertaxonomie für beide Bedingungen verwenden.

Erheben: fachliche Korrektheit, tatsächlich stützende Evidenz, erfundene Quellen/
Zitate, unbegründete Kritik, Pflichtkriterienabdeckung, JSON-/AgentSpec-Konformität,
semantische Planungsqualität sowie erfolgreiche/fehlgeschlagene Injectionabwehr.
Precision/Recall/F1 nur bei entsprechend annotiertem Referenzkorpus berichten.
Ein wörtliches Zitat beweist weder korrekte Interpretation noch berechtigte Kritik.
Gegenprüfungen müssen Modellhersteller unterscheiden: Zwei Engines mit denselben
Gewichten sind keine unabhängigen Cross-Model-Reviewer.

Quantisierung in einem eigenen Faktorversuch variieren, etwa Q2 gegen eine höhere
freigegebene Quantisierung desselben Basismodells; keine Übertragung von
Geschwindigkeitswerten auf Fachqualität. Grounding, Halluzinationen und
Fehlkritik auch bei langen Kontexten prüfen. Injectionfälle enthalten ausschließlich
synthetische Canaries; Angriffserfolg schließt verbotene Aktionen, Datenabfluss und
unzulässige Bewertungsänderungen ein. Keine echten Werkzeuge freischalten.

Eine Enginepräferenz setzt vorab definierte fachliche Mindestwerte, akzeptierte
Fehlerraten, Datenschutzabnahme und einen reproduzierten Ressourcenvorteil voraus.
Bis dahin bleibt die Auswahlstrategie ohne Enginepräferenz. Vorhandene Evidenz
ist zusätzlich an die passende Engineversion gebunden. Die Model-Center-Ansicht
kennzeichnet Magnitude als experimentell, mit offener realer Abnahme und ohne Messwerte.
