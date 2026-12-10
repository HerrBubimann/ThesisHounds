# Ressourcenmanagement

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Betriebshinweis: Die aktuellen Kriterien-/Formularverbesserungen ändern keine Engine-, GPU- oder Clusterfreigabe. Die unten dokumentierte Konfiguration bleibt von echter Zielhost- und Modellabnahme getrennt.
<!-- /documentation-review -->

Stand 29.11.2026. Token-, Call-, Kontext-, Agenten-, Retry- und Laufzeitlimits
bleiben erhalten. vLLM übernimmt das Scheduling paralleler Requests; eine zweite
Batching-Engine wird nicht eingeführt. Ein tatsächlicher Vorteil ist nicht gemessen.

Die Gateway-Semaphore erhält `max_queued_model_calls` (Standard 8, maximal 32)
und `model_queue_timeout_seconds` (Standard 30, maximal 300). Volle/abgelaufene
Queues scheitern mit 429 vor einem weiteren Modellbudgetverbrauch. Cancel bereinigt
Wartende und gibt aktive Slots im `finally` frei. Nach dem Warten werden Policy
und Budget erneut geprüft. Der globale Run-Timeout bleibt bestehen.

| Laborparameter | Startwert / Begründung |
|---|---|
| `max-model-len` | 8192, begrenzte Kontext-/KV-Last |
| `max-num-seqs` | 2, erste parallele Stufe |
| `max-num-batched-tokens` | 8192, begrenztes Prefillbudget |
| `gpu-memory-utilization` | 0.65, explizites Budget bei weiterer Desktoplast |
| `dtype` / `load-format` | half / safetensors, einzige freigegebene Kombination |
| Tensor-/Pipelineparallelität | jeweils 1 |
| Prefix Cache / Chunked Prefill | aus / an |
| `enforce-eager` | an, keine zugesagte CUDA-Graph-Optimierung |

Parameter sind anhand des [Releasecodes](https://github.com/vllm-project/vllm/blob/v0.34.0/vllm/engine/arg_utils.py)
geprüft. Das [0.34.0-Release](https://github.com/vllm-project/vllm/releases/tag/v0.34.0)
ändert die automatische KV-Planung. 0.65 ist deshalb eine konservative
Versuchseinstellung und kein allgemeiner Bestwert. Gewichte, KV, Aktivierungen,
Workspace und andere Prozesse müssen gemeinsam passen; OOM-Freiheit wird nicht garantiert.

Compose begrenzt CPU/RAM/PIDs/Shared Memory, nutzt private IPC, read-only Modelle
und begrenzten lokalen Scratch. RAM-Limits sind keine VRAM-Limits. vLLM bleibt
resident; sequenzielles Ollama-Entladen ist nicht übertragbar. Ressourcenfehler
werden sanitisiert; bestehende Wiederholungen bleiben im selben autorisierten
Provider und globalen Budget. Pflichtkriterien werden nie still übersprungen.

Monitoring projiziert nur aktive/wartende Requests und KV-Nutzungsfraktion als
Serveraggregate. GPU-Auslastung, physischer Modell-RAM, Peaks, individuelle
Queuezeiten und SSD-I/O benötigen einen Zielhostsampler. Vor dem Human-First-
Release sind neue vLLM-Metriken sowie Run-/Agentenzähler im Ressourcenendpoint
unterdrückt. Konfigurationsänderungen erfolgen serverseitig, nicht im Gutachter-UI.
