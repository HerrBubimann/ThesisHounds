# Modellidentität und Serving

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Betriebshinweis: Die aktuellen Kriterien-/Formularverbesserungen ändern keine Engine-, GPU- oder Clusterfreigabe. Die unten dokumentierte Konfiguration bleibt von echter Zielhost- und Modellabnahme getrennt.
<!-- /documentation-review -->

Stand 29.11.2026. Hersteller/Familie und Engine sind getrennt: Alibaba/Qwen,
Mistral AI/Mistral und Meta/Llama beschreiben Herkunft; Ollama/vLLM führen Gewichte
aus. `provider` bestimmt den Adapter, `inference_engine` wird abgeleitet.
Eine aktive Mocksubstitution wird separat gemeldet.

| Provenance | Quelle |
|---|---|
| Registry-ID / Alias / Familie / Hersteller | `id`, `name`, `model_family`, `manufacturer` |
| Modellrevision | `version`, identisch zu `serving_artifact.revision` bei vLLM |
| Engineversion | `engine_version` plus `/version`, keine Fernattestierung |
| Vollständiges Artefakt | `serving_artifact.files`, alle Dateinamen und SHA-256 |
| Manifestidentität | SHA-256 des kanonischen sortierten JSON der gesamten ServingArtifact-Metadaten |
| Tokenizer / Template | `tokenizer_revision`, `chat_template_version`; Dateien im Manifest |
| Lizenz / dtype / Quantisierung | `serving_artifact.license`, `dtype`, `quantization` |
| Hardware | `hardware_requirements`, RAM-/VRAM-Schätzwerte; keine Live-Messung |
| Aufgaben / Schema / Streaming | `allowed_roles`, `capabilities`, `streaming_support` |
| Endpunkt / Freigabe | Deployment-/Netz-/Telemetryfelder, äußere Freigabestatus und Artefaktreviews |

Deploymentstatus kommt aus der Laufzeit. Ein API-Alias ist kein Gewichtsbeweis.
Der Adapter hasht alle lokalen Dateien beim Start und bindet genau einen Alias
an Root `/models`, Kontext und Version. Vor Dispatch werden Dateibestand und
Startfingerprints erneut geprüft. Backend/Server müssen denselben read-only
Snapshot mounten. Das ist keine kryptografische Attestierung eines kompromittierten
Servers; privilegierte Manipulation bei gleichen Metadaten bleibt außerhalb der Garantie.

Nicht manifestierte Dateien, Code/Pickle, Traversierung, Symlinks, fehlende Dateien
und falsche SHA-256 werden abgewiesen. Große Dateien werden blockweise gehasht.
Der Inspector lädt nichts aus Hugging Face. Die Ollama-Beschaffung bleibt erhalten;
vLLM ergänzt eine read-only Snapshotprüfung im bestehenden getrennten Prüfverfahren.

Die [Architekturliste von 0.34.0](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/models/supported_models.md)
enthält unter anderem `Qwen3ForCausalLM`, `MistralForCausalLM`, `LlamaForCausalLM`,
`Gemma3ForCausalLM` und `DeepseekV3ForCausalLM`. Das bestätigt nicht jeden Checkpoint,
Kontext oder Quantizer. Der aktuelle Pilot erlaubt nur vollständige FP16-Safetensors-
Snapshots ohne Quantisierung. GGUF, FP8, AWQ/GPTQ, Remote-Code, LoRA und Multimodalität
sind hier nicht freigegeben. Für jeden tatsächlichen Snapshot sind Lizenz,
Tokenizer/Template und wissenschaftliche Eignung zu prüfen; noch keiner ist freigegeben.
