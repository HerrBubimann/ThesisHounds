# Optionale vLLM-Integration

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Betriebshinweis: Die aktuellen Kriterien-/Formularverbesserungen ändern keine Engine-, GPU- oder Clusterfreigabe. Die unten dokumentierte Konfiguration bleibt von echter Zielhost- und Modellabnahme getrennt.
<!-- /documentation-review -->

Stand **29.11.2026**. P0 ist als experimenteller **PUBLIC-Pilot** implementiert.
Echte GPU-, Netzwerk- und Hochschulabnahme stehen aus. Ollama bleibt der vorgesehene
Standard; der Entwicklungsstandard bleibt MOCK. Magnitude ist inzwischen ebenfalls
als [optionaler PUBLIC-Pilot](magnitude.md) implementiert, ohne reale Abnahme.
Es wurden keine Modellgewichte oder Container heruntergeladen und kein GPU-Modellserver gestartet.

## Machbarkeit und Versionsnachweis

Die [Releaseabfrage](https://api.github.com/repos/vllm-project/vllm/releases/latest)
ergab **v0.34.0**, veröffentlicht am **16.11.2026**. Geprüfter Releasebaum:
`62d4bc3c7e33b1b6c906e233e6af2d3506c482ca`.
[API](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/serving/online_serving/openai_compatible_server.md),
[GPU-Anforderungen](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/getting_started/installation/gpu.cuda.inc.md),
[Security](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/usage/security.md) und
[Lizenz](https://github.com/vllm-project/vllm/blob/v0.34.0/LICENSE) wurden geprüft.
Apache-2.0 betrifft die Engine; Gewichte, Tokenizer, Templates und Containerabhängigkeiten
benötigen eigene Prüfungen. Öffentliche Verfügbarkeit erteilt keine Hochschulfreigabe.

Die Metadatenabfrage ohne Layerdownload:

```powershell
docker buildx imagetools inspect vllm/vllm-openai:v0.34.0
```

lieferte Index `sha256:20fdb089454afbb324efa4110a2c025ff7b27cc1a086e07aa580b18df8ad1ce1`;
linux/amd64 `sha256:cf5b2fdd087eb4f6d261736967cc5cde974bd22ff4df50365f8fa419b6b4c484`.
Compose fixiert Version, Indexdigest und `platform: linux/amd64`. Dies belegt die
Imageidentität, keinen Schwachstellen-, Lieferketten- oder GPU-Funktionstest.

Die erkannte RTX 3080 erfüllt nominell die Compute-Capability-Untergrenze. Windows
ist kein nativ unterstützter GPU-Host; Linux/WSL2/Docker-Zugriff muss praktisch
abgenommen werden. Der Docker-Daemon war nicht erreichbar. Ein Adapter ist dennoch
sinnvoll: Protokoll, Artefakte, Budgets und Privacy lassen sich unabhängig davon
testen. [Hardwareinventur und Grenzen](gpu_requirements.md).

## Audit und Änderungen

| Bereich | Bestand und Erweiterung |
|---|---|
| Provider / Gateway | `LLMProvider`, Ollama, Demo bestanden; `llm/providers/vllm.py` verwendet denselben Gateway |
| Registry | `ServingArtifact` ergänzt vollständiges Manifest, Revisionen, dtype, Template und Reviews; Hersteller und Engine bleiben getrennt |
| Router | Discovery an `(provider, model_name)` gebunden; vLLM-Evidenz zusätzlich an Engineversion; MANUAL_DEFAULT ohne Evidenz |
| Policy / Egress | PUBLIC-Pilot bleibt Pflicht; explizite Modell-/Endpunktbindung und feste Host-/IP-/Port-/Pfadgrenzen |
| Core / Agents | Ollama-feste Discovery-/Provenancezugriffe im wissenschaftlichen Review verallgemeinert; bestehende Kriterien-/Agentengrenzen erhalten |
| Admission | Vorhandene Semaphore plus begrenzte wartende Aufrufe, Queue-Deadline und Abbruchbereinigung |
| Human-First | Streaming bleibt intern; unabhängige Erstbewertung und serverseitige Ergebnisfreigabe unverändert |
| Evaluation | Vorhandener Modellbenchmark unterstützt vLLM, Parallelitätsmatrix und Latenzperzentile; keine neue Batching-Engine |
| UI | Engine/Familie/Quantisierung/Version/Endpunkt sichtbar; neue Aktivitätsmetriken während Embargo unterdrückt |
| Compose / CI | Separater Standalone-Stack, achter statischer Composefall und Mock-Vertragstests; Gate und 80-%-Coverage erhalten |

Zunächst genau ein Modellserver, eine GPU und Pilotarchitektur A. Heterogene
Ollama-/Mock-Workflows bleiben erhalten; mehrere vLLM-Instanzen und Multi-GPU sind
nicht freigegeben. Ein zweites Serving derselben Gewichte ist keine unabhängige Modellgegenprüfung.

## Tatsächliche API-Funktionen

| Pfad | Verwendung und Grenze |
|---|---|
| `GET /v1/models` | Genau ein genehmigter Alias, Root `/models`, ausreichendes `max_model_len` |
| `POST /v1/chat/completions` | Chat, JSON-Schema über `response_format`, SSE und Usage; unabhängige Pydanticvalidierung bleibt Pflicht |
| `GET /health` | Dienstbereitschaft, keine fachliche Qualitätsaussage |
| `GET /version` | Exakt 0.34.0; Servermeldung, keine kryptografische Fernattestierung |
| `GET /metrics` | Ausschließlich drei aggregierte Gauges werden projiziert, keine Rohlabels |
| `/v1/completions` | Upstream vorhanden; im Adapter/Transport nicht aktiviert, da der vorhandene Vertrag Chat verwendet |

Nachweise: [Modellregistry](https://github.com/vllm-project/vllm/blob/v0.34.0/vllm/entrypoints/openai/models/serving.py),
[Chat-Protokoll](https://github.com/vllm-project/vllm/blob/v0.34.0/vllm/entrypoints/openai/chat_completion/protocol.py),
[Versionsroute](https://github.com/vllm-project/vllm/blob/v0.34.0/vllm/entrypoints/serve/instrumentator/basic.py),
[Metricsroute](https://github.com/vllm-project/vllm/blob/v0.34.0/vllm/entrypoints/serve/instrumentator/metrics.py).
Die [Structured-Outputs-Anleitung](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/features/structured_outputs.md)
beschreibt die Constraint-Backends; alte `guided_json`-Felder werden nicht verwendet.
Echte AgentSpec-/Finding-Generierung mit konkretem Modell ist noch abzunehmen.

SSE wird vollständig intern gepuffert. Modell/Stream-ID, Choice-Anzahl, Terminalzustand
und Usage werden geprüft. Trunkierung, Tools, Refusal, ungültige Schemas, Versionsabweichung,
Redirects und übergroße Antworten scheitern sanitisiert. Verbindungs-/Gesamtdeadlines
gelten auch beim Streaming. Cancel wird weitergereicht; kein Ersatzprovider wird gewählt.
vLLM hält das Modell resident: `unload=True` wird ausdrücklich abgewiesen, kein
Entladeendpunkt erfunden. Ladezeit, Prefill-/Decode-Dauer und Peaks bleiben ohne
Messquelle `null`; erstes SSE-Fragment ist keine exakte Tokenboundary.

## Kontrollierte Modellbereitstellung

In einer getrennten Beschaffungszone ohne Arbeiten einen geprüften vollständigen
Safetensors-Snapshot bereitstellen. Eigene externe Kopie von `config/` verwenden.
Ein Modell benötigt `provider: vllm`, Familie, Engineversion 0.34.0, Modellrevision,
vollständiges `serving_artifact`, `hardware_requirements`, Streaming-/Chat-/Schema-
fähigkeiten und die bestehenden Rollen/Endpunkt-/Privacyfelder. Die Dateiliste
enthält alle relativen Namen und SHA-256, einschließlich Tokenizer/Template/Shards.
`expected_digest` ist `ServingArtifact.digest`, kein Einzeldatei- oder Ollama-Manifesthash.

Zuerst `enabled: false` und fehlende Freigaben beibehalten. Den kanonischen Digest
mit `ModelRegistry.load(...).models[...].serving_artifact.digest` berechnen; das
ändert keine Freigabe. Lizenz-/Provenienz-/Sicherheitsreviews und äußere APPROVED-
Status erst nach realer Prüfung setzen. Es gibt keinen vorab freigegebenen Eintrag.

```powershell
$env:PYTHONPATH = 'backend'
.venv/Scripts/python.exe infrastructure/scripts/verify_serving.py --config-dir C:/approved/th-config --model-id qwen_vllm --artifact-dir C:/approved/model-snapshot
```

Pfade/ID sind vom Betreiber anzulegende Beispiele. Der Inspector lädt nichts
herunter und erteilt keine Freigabe. Keine synthetischen Testfreigaben übernehmen.

In der externen `execution.yaml` anfangs `sequential_model_loading: false`,
`max_parallel_model_calls: 2`, `max_queued_model_calls: 4` und
`model_queue_timeout_seconds: 30` setzen. `policies.yaml` muss vLLM explizit zusätzlich
erlauben. Das bestätigte PA1-EXPERIMENT-Profil und registrierte PUBLIC-Dokumente
werden nach dem bestehenden [Setup](../setup.md) vorbereitet; Architektur A bleibt Pflicht.

## Optionaler Start

Nach Lieferketten-/Netzwerkabnahme das gepinnte Image getrennt vorladen. In einer
geschützten lokalen Umgebung `VLLM_CONFIG_DIR`, `VLLM_MODEL_DIR`, `VLLM_DOCUMENT_DIR`,
`VLLM_MODEL_ID`, `VLLM_SERVED_MODEL_NAME`, `VLLM_PROFILE_ID` und einen eigenen
`VLLM_API_KEY` setzen. Alias muss exakt zur Registry passen.

```powershell
docker compose -f compose.vllm.yaml config --quiet
docker compose -f compose.vllm.yaml up -d --pull never --wait --wait-timeout 600
```

Der Stack braucht weder Ollama noch Magnitude und publiziert keinen vLLM-Port.
Frontend nur `127.0.0.1:8502`. Standardstack davor stoppen: Netzbereiche überlappen.
Der tatsächliche Start dieses Stacks wurde hier nicht bestätigt.
Nativ ist alternativ ein abgenommener Linux-Server auf explizitem Loopback-Port
8001 erlaubt; er muss `/models` als Root melden. Andere Hosts/Ports und standort-
übergreifendes HTTP sind gesperrt. TLS-/Authentisierungsadapter für Hochschulnetze fehlen.

Der [HPC-Modus](../setup.md#hpc-modus-modellaufrufe-auf-dem-dhbw-cluster)
(`VLLM_HPC_SERVING=true`) nutzt denselben Provider und Port 8001. Dahinter steht ein
SSH-Tunnel zu einem vLLM-Job auf dem DHBW-Cluster. Lokale Gewichte entfallen
(`VLLM_ARTIFACT_DIR` bleibt leer). Statt lokaler Hashes vergleicht der Provider die
im Job berechneten SHA-256 mit dem `serving_artifact` und erwartet den Clusterpfad
des Snapshots als Root. Der Job startet erst beim ersten Modellaufruf; Status- und
Modellabfragen starten keinen Job.

## Reproduktion und verbleibende Arbeit

```powershell
.venv/Scripts/python.exe -m ruff check .
.venv/Scripts/python.exe -m ruff format --check .
.venv/Scripts/python.exe -m pytest tests -q -p no:cacheprovider --cov --cov-report=xml:reports/coverage-vllm.xml --junitxml=reports/junit-vllm.xml
.venv/Scripts/python.exe infrastructure/scripts/validate_docker.py
```

[Prüfnachweise](../validation.md), [Security Review](../security/vllm_security_review.md),
[Performance](../evaluation/inference_engine_comparison.md), [ADR 009](../decisions/009-optional-vllm-serving.md).
Echte GPU-Inferenz, Image-/CLI-Start, Request-/Crashlogs, Egress, Cachebereinigung,
wissenschaftliche Qualität und institutionelle Freigaben bleiben offen.

## Dateiumfang dieser Integration

- Konfiguration/Deployment: `.env.example`, `compose.vllm.yaml`,
  `config/vllm/serve.yaml`, `.github/workflows/ci.yml`.
- Gateway/Registry/Transport: `backend/app/llm/artifacts.py`, `gateway.py`,
  `model_registry.py`, `model_router.py`, `providers/vllm.py`,
  `backend/app/security/egress_policy.py`, `policy_engine.py`, `document_security.py`.
- Laufzeit/API: `backend/app/config.py`, `main.py`, `core/configuration.py`,
  `core/runtime.py`, `api/control.py`, `services/llm_service.py`, `models/schemas.py`.
- Wissenschaftlicher Workflow: `backend/app/assessments/ai_review.py`,
  `adversarial_verification.py`, `backend/app/agents/adaptive_assessment.py`,
  `backend/app/workflows/assessment_workflow.py`. Auch Batchschemafehler werden
  jetzt nur begrenzt am gleichen Provider und unter dem gemeinsamen Budget wiederholt.
- Evaluation/UI: `backend/app/evaluation/model_benchmark.py`, `lab.py`,
  `frontend/pages.py`.
- Betriebshilfen: `infrastructure/scripts/verify_serving.py`,
  `inspect_inference_hardware.py`, `validate_docker.py`.
- HPC-Modus: `backend/app/services/hpc_serving.py`, `backend/app/api/hpc.py`,
  `infrastructure/scripts/hpc_serve.py`, `hpc_vllm_serve.sh`, `run_dev.py --inference hpc`,
  Tests `test_hpc_vllm_provider.py`, `test_hpc_serving_session.py`, `test_hpc_serve.py`,
  `test_hpc_serve_job.py`, `test_hpc_serving_api.py`.
- Tests: `tests/fixtures/vllm.py`, `tests/unit/test_vllm_provider.py`,
  `test_vllm_configuration.py`, `tests/security/test_vllm_boundaries.py`,
  `tests/integration/test_vllm_pilot.py`, `test_pilot_workflow.py`.
- Dokumentation: die elf angeforderten Infrastruktur-/Security-/Evaluationspfade,
  ADR 009, `docs/validation.md` und `README.md`. Vorherige Magnitude-Befunde bleiben erhalten.
