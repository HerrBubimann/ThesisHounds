# vLLM-Performance: Protokoll und Ergebnisstand

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Versuchs-/Messgrenze: Die unten genannten Studienbedingungen und Zahlen behalten ihren jeweiligen Erhebungszeitpunkt. Neue Kriterien-/Formularregressionen sind Softwaretests und keine reale Inferenz- oder Expertenstudie.
<!-- /documentation-review -->

Stand 29.11.2026. **Keine echte vLLM-Inferenz-/GPU-Performance gemessen.**
Kein freigegebener Snapshot und kein erreichbarer Docker-Daemon standen bereit.
HTTP-Mockzeiten sind Softwaretests, keine Modelllade-/GPU-/Fachqualitätsmessungen.

`app.evaluation.model_benchmark` nutzt weiterhin Gateway, Policy, Pydantic und
globale Limits. Zusätzlich zu Mock/Ollama wird vLLM unterstützt. Echte Läufe
verlangen den vollständig konfigurierten PUBLIC-Pilot. Engine, konfigurierte/
beobachtete Version, Manifestdigest, Quantisierung, Fall-/Prompthashes, Kontext
und Usage werden erfasst. Versionen: `synthetic-capabilities.v4`,
`inference-parallelism-matrix.v1`.

```powershell
$env:PYTHONPATH = 'backend'
# Ausschließlich Funktionstest:
.venv/Scripts/python.exe -m app.evaluation.model_benchmark --provider mock --models qwen --parallelism-grid 1 2 4 --context-length 8192 --output reports/inference-mock-matrix.json
# Erst nach vollständiger Pilot-/Runtimefreigabe, eigene Registry-ID einsetzen:
.venv/Scripts/python.exe -m app.evaluation.model_benchmark --provider vllm --models qwen_vllm --parallelism-grid 1 2 4 --stream-metrics --repeats 10 --output reports/vllm-matrix.json
```

Die Matrix erhöht keine Gatewaykapazität. Sie meldet angefragte Parallelität,
Dispatch-Peak, Clientwallzeit und Median/P95/P99 der Fallzeiten. Perzentile bei
kleiner Stichprobe sind nur deskriptiv. Fehler bleiben im Nenner. TTFT bleibt
ohne nachgewiesene Tokenboundary `null`, erstes SSE-Fragment ist separat benannter
Proxy. Prefill-/Decode-Raten und Ladezeit bleiben ohne Enginezeitwerte `null`.
Queuegauge ist keine individuelle Wartezeit; Peaks/I/O benötigen einen Hostsampler.

Die [versionsgebundene Benchmark-CLI](https://github.com/vllm-project/vllm/blob/v0.34.0/vllm/benchmarks/serve.py)
unterstützt einen separaten synthetischen Servinglasttest. Nach Abnahme im isolierten
Testserver mit lokalem Tokenizer beispielsweise:

```bash
export VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export OPENAI_API_KEY="$VLLM_API_KEY"
vllm bench serve --backend openai-chat --base-url http://127.0.0.1:8000 \
  --endpoint /v1/chat/completions --model "$VLLM_SERVED_MODEL_NAME" \
  --tokenizer /models --dataset-name random --random-input-len 512 \
  --random-output-len 128 --num-prompts 32 --max-concurrency 2 \
  --percentile-metrics ttft,tpot,itl,e2el --metric-percentiles 50,95,99
```

Dieser Upstream-Test verwendet Zufallsdaten in einem eigenen Labor, keine
ThesisHounds-Dokumente. Er benötigt separate Netz-/Datenfreigabe und wurde hier
nicht mit einer Engine ausgeführt. Version, Alias und Tokenizer müssen zum
abgenommenen Container passen. Warmups, Kalt-/Warmläufe, Cachezustand, ausbalancierte
Reihenfolge und vollständige Modell-/Hardware-/Samplingmetadaten protokollieren.

| Ergebnisbereich | Stand |
|---|---|
| Durchsatz / TTFT / Perzentile / Queuezeit | Nicht erhoben |
| Prefill / Decode / Ladezeit | Nicht erhoben |
| VRAM / RAM / I/O / CPU-/GPU-Auslastung | Nicht erhoben |
| Echte Schema-/Fehler-/OOM-Raten | Nicht erhoben |
| Menschlich bestätigte Modellqualität | Nicht erhoben |

[Vergleich](inference_engine_comparison.md), [Parallelität](concurrent_agent_benchmark.md),
[Quantisierung](quantization_benchmark.md) definieren weitere Kontrollbedingungen.
