# Setup, Betrieb, Model Serving & HPC-Cluster

> **Dokumentstatus:** Kanonisches Betriebs- und Deployment-Runbook (**IST-Stand 17.12.2026**, v0.2.0).
> Standardbetrieb: `SECURITY_MODE=DEVELOPMENT` mit `INFERENCE_MODE=mock` (keine Modellgewichte, kein externer DB-Server, kein Broker). Vertrauliche Arbeiten und `UNIVERSITY_SECURE` bleiben gesperrt; `compose.university.yaml` ist **keine** Startfreigabe.
> Verwandte Dokumente: [Architektur & Verträge](architektur_und_vertraege.md) · [Gesamtkonzept](gesamtkonzept.md) · [Sicherheit & Datenschutz](sicherheit_und_datenschutz.md) · [Entwicklung & CI](entwicklung_und_ci.md) · [Status & Validierung](status_und_validierung.md) · [Entscheidungen & Offene Fragen](entscheidungen_und_offene_fragen.md).

Dieses Runbook konsolidiert Erstinstallation, Hash-Locks, alle 9 Docker-Compose-Varianten, unterstützte Inferenz-Backends (Mock, Ollama, vLLM, Magnitude), Model Routing & Provisioning, Hardware-Sizing (IST vs. SCRUM-21 SOLL), Hochschul-Deployment, den DHBW HPC-Cluster Batch-Workflow sowie Fehlerbehebung und Recovery.

---

## 1. Voraussetzungen, Erstinstallation & Hash-Locks

### 1.1 Betriebssystem-Voraussetzungen & Laufzeitgrenzen

- **Einzelprozess-Pflicht:** Es darf **genau ein Backend-Uvicorn-Worker** laufen (kein Multi-Worker-/Replikatbetrieb), da Registry, Abbruchsteuerung, ACL und Human-Freigaben im Prozessspeicher liegen. SQLite wendet `backend/app/assessments/migrations/001_evidence.sql` im flüchtigen `:memory:`-Store an; keine Einstellung aktiviert dauerhafte Gutachtenhaltung.
- **Externe Speicherpflicht (`backend/app/config.py`):** `DOCUMENT_STORE_DIR`, `PUBLIC_METADATA_DIR`, `LOCAL_EMBEDDING_MANIFEST_DIR`, `CITATION_STYLE_DIR`, `PILOT_DOCUMENT_DIR`, `VLLM_ARTIFACT_DIR` und `MAGNITUDE_ARTIFACT_DIR` werden beim Start strikt abgewiesen, falls sie innerhalb des Quellrepositorys liegen.
- **Python & Plattformen:**
  - **Python:** `>=3.12,<3.13` (Container & CI pinnen **3.12.16**; lokale Windows-Prüfläufe auf 3.12.6).
  - **Docker Compose:** muss die Merge-Tags `!reset` / `!override` unterstützen.
  - **Windows:** Python 3.12 + Git für native Entwicklung; Docker Desktop mit Linux-Containern, WSL2-Backend und Virtualisierung für Container (`py -3.12 --version`, `docker version`, `docker compose version`). In WSL eine eigene Linux-`.venv` verwenden, nicht die Windows-`.venv`. Windows ist kein nativer vLLM-GPU-Host.
  - **Linux:** Python 3.12 inkl. `venv`, Git, Docker Engine und Compose-Plugin (Achtung: Docker-Socket/-Gruppe verleiht weitreichende Hostrechte).
  - **macOS:** Python 3.12, Git, Docker Desktop. Unter Apple Silicon laufen Linux-arm64-Container mit CPU-Inferenz; `compose.gpu.yaml` (NVIDIA) ist nicht geeignet.
- **Gepinnte Kernabhängigkeiten & ADR-012-Bereinigung:** `fastapi==0.165.0`, `uvicorn==0.54.0`, `streamlit==1.67.0`, `streamlit-pdf==2.1.0`, `httpx==0.28.1`, `pydantic==2.14.4`, `pydantic-settings==2.16.3`, `pypdf==7.2.0`, `PyYAML==6.0.4`, `psutil==7.2.2`, `defusedxml==0.7.1`, `bandit==1.9.4`, `pip-audit==2.10.1`. Seit ADR-012 (12.12.2026) sind `langgraph`, `langgraph-sdk`, `langsmith` und `orjson 3.13.0` entfernt; bestehende Umgebungen sollten sauber aus den aktuellen Hash-Locks neu aufgebaut werden.

### 1.2 Erstinstallation (Windows & Linux/macOS)

Alle Befehle aus dem Repository-Stamm ausführen. `.env` einmalig aus [`.env.example`](../.env.example) kopieren (bei bestehendem Checkout erhalten und neue Variablen bei Bedarf ergänzen):

**Windows (PowerShell):**
```powershell
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item .env.example .env }
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.lock
docker compose build
docker compose up -d --no-build --pull never --wait --wait-timeout 180
.\.venv\Scripts\python.exe infrastructure/scripts/smoke.py --analysis --mode D
```

**Linux / macOS:**
```bash
test -f .env || cp .env.example .env
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-dev.lock
docker compose build
docker compose up -d --no-build --pull never --wait --wait-timeout 180
.venv/bin/python infrastructure/scripts/smoke.py --analysis --mode D
```

### 1.3 Hash-Locks mit `uv==0.13.10` neu erzeugen

Änderungen erfolgen kontrolliert über direkte Pins (`backend/requirements.txt`, `frontend/requirements.txt`, `requirements-dev.txt`, `requirements-security.txt`) und werden in 4 universelle Hash-Locks kompiliert (`requirements-security.lock` isoliert Bandit/pip-audit strikt von der Anwendungsumgebung):

```bash
uv pip compile backend/requirements.txt --python-version 3.12 --universal --generate-hashes --output-file backend/requirements.lock
uv pip compile frontend/requirements.txt --python-version 3.12 --universal --generate-hashes --output-file frontend/requirements.lock
uv pip compile requirements-dev.txt --python-version 3.12 --universal --generate-hashes --output-file requirements-dev.lock
uv pip compile requirements-security.txt --python-version 3.12 --universal --generate-hashes --output-file requirements-security.lock
```

Danach `.venv`, Tests, Images und Smoke-Tests aktualisieren (siehe [Entwicklung & CI](entwicklung_und_ci.md)).

### 1.4 Native Entwicklung (`run_dev.py` & manueller Start)

Nur für synthetische oder unabhängig geprüfte öffentliche Testdaten (native Prozesse haben **keine** Docker-Netzisolation). Im Mock-Standard sind weder Ollama noch Modellgewichte nötig; der Standard-Dokumentstore liegt unter `tempfile.gettempdir()/thesishounds-demo/documents`.

- **Ein-Befehl-Starter (`infrastructure/scripts/run_dev.py`):** Startet FastAPI (`127.0.0.1:8000`, `--no-access-log`) und Streamlit (`127.0.0.1:8501`, `--server.headless=true`) erzwungenermaßen mit `SECURITY_MODE=DEVELOPMENT` und `INFERENCE_MODE=mock` (unabhängig von `.env`), prüft `/health` und `/_stcore/health`, bricht bei belegten Ports mit Exit-Code `2` ab und beendet beim Stopp (`Strg+C`) beide Prozessbäume sauber:
  ```powershell
  # Windows (Linux/macOS: .venv/bin/python infrastructure/scripts/run_dev.py --open)
  .\.venv\Scripts\python.exe infrastructure/scripts/run_dev.py --open
  ```
  Optionen: `--reload`, `--frontend-port 8502`, `--timeout 120`. Der Backend-Port bleibt fest `8000` (gepinnter `PinnedBackendTransport` in `frontend/egress.py`).
- **Manueller Start in zwei Terminals (PowerShell):**
  ```powershell
  # Terminal 1 (Backend, OpenAPI unter http://localhost:8000/docs)
  $env:SECURITY_MODE='DEVELOPMENT'; $env:INFERENCE_MODE='mock'; $env:OLLAMA_BASE_URL='http://localhost:11434'
  .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload --no-access-log

  # Terminal 2 (Frontend, Theme in frontend/.streamlit/config.toml)
  $env:PYTHONPATH = (Get-Location).Path; $env:BACKEND_URL='http://localhost:8000'
  Push-Location frontend; ..\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1; Pop-Location
  ```
  Unter Linux/macOS analog mit `.venv/bin/python` und vorangestellten Umgebungsvariablen.

---

## 2. Docker Compose & Alle 9 validierten Varianten

Alle **9** Compose-Varianten werden ohne laufenden Daemon/GPU statisch durch `infrastructure/scripts/validate_docker.py` geprüft (`docker compose config --format json`). Jeder Laufzeit-Container erzwingt `read_only: true`, `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`, Non-Root-UID, `pids_limit`, explizite CPU-/RAM-Limits, Healthchecks und **keine Host-Ports außer dem Frontend auf `127.0.0.1`**.

| # | Variante | Compose-Datei(en) | Projektname | Dienste | Frontend-Port | Netze & Subnetze | Zweck & Härtung |
|---:|---|---|---|---|---|---|---|
| 1 | `cpu` | `compose.yaml` | `thesishounds` | `frontend`, `backend`, `ollama` | `127.0.0.1:8501` (`FRONTEND_PORT`) | `frontend_api` (`172.30.10.0/24`, internal), `inference` (`172.30.20.0/24`, internal) | Standard-Stack (`INFERENCE_MODE=mock`; reicht **keine** Ollama-Pilotvariablen durch). `dns: [127.0.0.1]`, feste `extra_hosts`, `OLLAMA_NO_CLOUD=1`, `HF_HUB_OFFLINE=1`, `OTEL_SDK_DISABLED=true`. |
| 2 | `gpu` | `compose.yaml` + `compose.gpu.yaml` | `thesishounds` | `frontend`, `backend`, `ollama` | `127.0.0.1:8501` | Wie `cpu` | Ergänzt 1 NVIDIA-GPU-Reservierung für `ollama` (`driver: nvidia`, `count: 1`). Prüfung: `exec ollama ollama ps` + `smoke.py --gpu --analysis --mode D`. |
| 3 | `provision` | `compose.provision.yaml` | `thesishounds-provisioning` | `model-provisioner` | keiner | `provisioning` (`internal: false`, eigene Online-Zone) | Offline-Zonen-Downloader via `provision.py`; mountet nur externes `ollama_models`-Volume (keine Bind-Mounts, `logging: none`, UID `10001`). Verweigert genutzte Volumes & `DEVELOPMENT_ONLY`. |
| 4 | `ci-mock` | `compose.yaml` + `compose.ci.yaml` | `thesishounds` | `frontend`, `backend`, `ollama` (Mock) | `127.0.0.1:8501` | Wie `cpu` | Ersetzt `ollama` durch `python -m tests.fixtures.mock_ollama` (1 CPU / 512 MiB). Schnelle Vorschau ohne Ollama-Imagebau (`docker compose build backend frontend`). |
| 5 | `university` | `compose.university.yaml` | `thesishounds-university` | `frontend`, `backend` | `127.0.0.1:8501` | `frontend_api` (internal), `university_inference` (external, Uni-Firewall) | Setzt `DEPLOYMENT_MODE=university` + `SECURITY_MODE=UNIVERSITY_SECURE`. **Verweigert Start absichtlich**, bis Produktionsadapter (SSO/Netz/Archive) geliefert sind. |
| 6 | `grobid` | `compose.yaml` + `compose.grobid.yaml` | `thesishounds` | `frontend`, `backend`, `ollama`, `grobid` (Profil `local-parser`) | `127.0.0.1:8501` | Zusätzlich `document_processing` (`172.30.30.0/24`, internal) | Optionales PUBLIC-/Synthetik-Parser-Experiment; gepinntes `grobid/grobid@sha256:...`, `pull_policy: never`, UID `10001`, 2 CPU / 4 GiB, blockt Crossref/OpenAlex auf `127.0.0.1`, `logging: none`. |
| 7 | `scientific-sync` | `compose.scientific-sync.yaml` | `thesishounds-public-scientific-sync` | `public-sync` | keiner | `public_scientific_sync` (`internal: false`) | Isolierter Downloader für öffentliche Metadaten-Snapshots (`sync_scientific.py` + `public_metadata_staging`, UID `10001`, 1 CPU / 256 MiB, `logging: none`, 0 Secrets). |
| 8 | `vllm` | `compose.vllm.yaml` | `thesishounds-vllm` | `frontend`, `backend`, `vllm` | `127.0.0.1:8502` (`VLLM_FRONTEND_PORT`) | `frontend_api` (`172.30.10.0/24`, **überlappt Base!**), `vllm_inference` (`172.30.40.0/24`, internal) | Eigenständiger PUBLIC-vLLM-0.34.0-Pilot (Base-Stack vorher stoppen!). UID `2000:0`, 8 CPU / 16 GiB / `shm_size: 1g`, `/tmp` 1 GiB + `/cache` 4 GiB tmpfs, `logging: none`, 1 NVIDIA-Device, read-only externe Mounts. |
| 9 | `magnitude` | `compose.magnitude.yaml` | `thesishounds-magnitude` | `frontend`, `backend`, `magnitude` | `127.0.0.1:8503` (`MAGNITUDE_FRONTEND_PORT`) | `frontend_api` (`172.30.10.0/24`, **überlappt Base!**), `magnitude_inference` (`172.30.50.0/24`, internal) | Eigenständiger PUBLIC-Magnitude-0.3.8-Pilot (Base-Stack vorher stoppen!). UID `1000:1000`, 4 CPU / 12 GiB, `NVIDIA_VISIBLE_DEVICES: void`, `/data` 1 GiB + `/tmp` 1 GiB tmpfs, `logging: none`, 1 GGUF + `/seed/config.json`. |

### 2.1 Häufige Startkommandos, Ressourcen & Timeouts

- **Kleine Mock-Vorschau ohne Ollama-Build:**
  ```powershell
  docker compose build backend frontend
  docker compose -f compose.yaml -f compose.ci.yaml up -d --no-build --pull never --wait --wait-timeout 180
  ```
  Beenden mit denselben `-f`-Dateien und `down` (bei bestehendem Projekt `thesishounds-frontend-preview` zusätzlich `-p thesishounds-frontend-preview` angeben). Niemals zwei Stacks mit überlappendem Port oder Netz `172.30.10.0/24` parallel starten.
- **NVIDIA-GPU-Stack (Linux mit NVIDIA Container Toolkit oder Windows WSL2):**
  ```bash
  docker compose -f compose.yaml -f compose.gpu.yaml up -d --no-build --pull never --wait --wait-timeout 180
  docker compose -f compose.yaml -f compose.gpu.yaml exec ollama ollama ps
  ```
- **Container-Ressourcen & CPU-schonende Defaults (`.env` / `config/`):**
  - Standardlimits: `FRONTEND_CPUS=1` / `FRONTEND_MEMORY=1g`, `BACKEND_CPUS=2` / `BACKEND_MEMORY=1g`, `OLLAMA_CPUS=4` / `OLLAMA_MEMORY=12g`.
  - CPU-sicher: `sequential_model_loading: true`, `max_parallel_model_calls: 1`, `OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`.
  - HTTP-Timeouts: `LLM_CONNECT_TIMEOUT=5`, `LLM_STATUS_TIMEOUT=10`, `LLM_CHAT_TIMEOUT=300`, `FRONTEND_REQUEST_TIMEOUT=320` (muss Status + Chat übersteigen). Asynchrone Analysen liefern HTTP `202` und unterliegen zusätzlich `asyncio.timeout` (`execution.yaml`).
  - Kontext: `context_length` pro Modell in `models.yaml`; `LLM_CONTEXT_LENGTH` ist allgemeiner Ollama-Default; Einzelchat nutzt `LLM_MAX_TOKENS`, Agenten nutzen `max_output_tokens` (`2048`).
  - **Änderungsübernahme:** `config/` ist read-only gemountet — YAML-Änderungen benötigen `docker compose restart backend` (verliert laufende flüchtige Fälle), Compose-Env-Änderungen `docker compose up -d`, Codeänderungen `docker compose build` + `up -d`.
- **Offline-Abnahmeprotokoll:** Bereitstellung vollständig abschließen → `docker compose down` → Internetverbindung trennen → mit `--no-build --pull never --wait` starten → `smoke.py --analysis --mode D` und Browser-Netzwerkrequests (0 externe Ziele) prüfen → Container neu erstellen, Modell-Digests vergleichen und Analyse wiederholen. *Hinweis:* Der Mock-Standard beweist keine reale Inferenz; diese ist getrennt über die Pilot-Voraussetzungen nachzuweisen.

---

## 3. Unterstützte Inferenz-Backends & Model Serving

**Grundprinzip:** Hersteller/Modellfamilie (`Alibaba/Qwen`, `Mistral AI/Mistral`, `Meta/Llama`) und Inferenz-Engine (`Ollama`, `vLLM`, `Magnitude`, `Mock`) werden strikt getrennt geführt. Dieselben Gewichte über zwei verschiedene Engines ersetzen **keine** herstellerunabhängige Gegenprüfung.

### 3.1 Strenge PUBLIC-Pilot-Voraussetzungen (`INFERENCE_MODE=local_pilot`)

Das Aktivieren eines Modus erteilt niemals Artefakt- oder Hochschulfreigaben. Jeder lokale Real-Pilot verlangt `DEPLOYMENT_MODE=local`, ein unabhängig bestätigtes `PA1`-`EXPERIMENT`-`PUBLIC`-Profil, vollständige Modell-/Lizenz-/Sicherheitsfreigabe samt Digest (`ModelRegistry.require_pilot_artifacts`) sowie außerhalb des Repos registrierte `PUBLIC`-PDFs (`PilotApproval`: `kind: SYNTHETIC|REVIEWED_PUBLIC`, `reviewed_by`, `reviewed_at`, `provenance`; aktive Inhalte/Sperrvermerke werden abgewiesen):

```powershell
$env:PYTHONPATH='backend'
.venv\Scripts\python.exe -m app.services.document_store C:\ReviewedPublicData\sample.pdf --store C:\ApprovedPublicPilot --approval C:\ReviewedPublicData\approval.json
```

Nativ erfordert ein Ollama-Pilot `INFERENCE_MODE=local_pilot`, `PILOT_MODEL_ID`, `PILOT_PROFILE_ID`, `PILOT_DOCUMENT_DIR`, Loopback-`OLLAMA_BASE_URL` und `PILOT_ARCHITECTURE=A|E` (`E` zusätzlich `PILOT_VERIFIER_MODEL_ID`). Legacy-`/runs` sind im Pilot gesperrt. **Die ausgelieferte Basis-`compose.yaml` reicht Pilotvariablen nicht durch.** Vertrauliche Arbeiten bleiben stets gesperrt.

### 3.2 Vergleichsmatrix aller 4 Backends

| Merkmal | Mock (Default) | Ollama (Standard-Infra) | vLLM (Optionaler PUBLIC-Pilot) | Magnitude (Optionaler PUBLIC-Pilot) |
|---|---|---|---|---|
| **Provider** | `DemoProvider` (`mock`) | `OllamaProvider` (`ollama`) | `VLLMProvider` (`vllm`) | `MagnitudeProvider` (`magnitude`) |
| **Gepinnte Version / Image** | In-Process Python (`in-process://demo`) | `ollama/ollama:0.40.18` (Wrapper `infrastructure/ollama/Dockerfile`, UID `10001`) | `vllm/vllm-openai:v0.34.0@sha256:20fdb089...d1ce1` (`amd64` `sha256:cf5b2fdd...c484`, Commit `62d4bc3c...82ca`) | Betreiber-`magnitudedev/magnitude@sha256:...`, CLI `0.3.8` beim Start geprüft (Commit `38c49115...fddc`) |
| **Zulässige Endpunkte** | – | Lokal HTTP `ollama`/`localhost`/`127.0.0.1`/`::1`:11434; Uni-HTTPS nur per Allowlist (blockiert bis `UNIVERSITY_SECURE`) | Docker `http://vllm:8000`; nativ Linux Loopback `:8001` (muss Root `/models` melden) | Docker `http://magnitude:10100`; nativ Loopback `:10100` (**Root-URL ohne `/inference/v1`**) |
| **Erlaubte HTTP-Pfade** | – | `/api/tags`, `/api/ps`, `/api/chat` | 5 Pfade: `GET /v1/models`, `POST /v1/chat/completions`, `GET /health`, `GET /version` (`0.34.0`), `GET /metrics` (3 Gauges); `/v1/completions` aus | 3 Pfade: `GET /health`, `GET /inference/v1/models`, `POST /inference/v1/chat/completions` (Cloud-Proxy/Download/UI gesperrt) |
| **Auth & Egress** | keine | Optional Bearer + CA nur über geprüftes HTTPS | `VLLM_AUTH_TOKEN` ≥ 16 Zeichen Bearer, DNS-IP-Pinning, `trust_env=False`, keine Redirects, 8 MB | `MAGNITUDE_AUTH_TOKEN` (`[!-~]{16,512}`) Bearer, DNS-IP-Pinning, `trust_env=False`, keine Redirects, 8 MB |
| **Artefakt- & Manifestvertrag** | keiner | `expected_digest` (64-Hex) + optional `HuggingFaceArtifact` (3 Review-Flags, `approval: APPROVED`, `ollama_compatible: true`) | `ServingArtifact`: kompletter **FP16-Safetensors**-Snapshot (`format: safetensors`, `dtype: float16`, `quantization: none`, ≥ 3 Dateien inkl. `config.json`/Shards/Tokenizer/Template, kanonischer JSON-SHA-256, 3 Flags). Kein GGUF/FP8/AWQ/GPTQ/LoRA/Remote-Code/Multimodal. | `MagnitudeArtifact`: **genau 1 einzelne `.gguf`-Datei** (eingebetteter Tokenizer/Template, `GGUF`-Magic, 64-Hex-SHA-256, 3 Flags; keine Multi-Part/Symlinks/Sidecars/Drafter). *Lokaler Digest ≠ Fernattestierung.* |
| **Pilot-Architektur & Parallelität** | Alle synthetischen Modi | `A` oder `E` (`sequential_model_loading: true`, `max_parallel_model_calls: 1`) | **Nur Arch A**, resident (`sequential_model_loading: false`), `max_parallel_model_calls: 2`, `unload=True` abgewiesen | **Nur Arch A**, resident (`sequential_model_loading: false`), **strikt `max_parallel_model_calls: 1`**, `unload=True` abgewiesen |
| **Cache-, Stream- & Schema-Kontrollen** | Mock | Internes Streaming, Pydantic-Validierung, `OLLAMA_NO_CLOUD=1`, `OLLAMA_NOHISTORY=1`, `OLLAMA_KEEP_ALIVE=5m` | Internes SSE-Buffering, `response_format` JSON-Schema (kein `guided_json`), **`enable-prefix-caching: false`** + Per-Request-Salt, Pydantic-Prüfung, Reject Tools/Refusal/Truncation | Internes SSE-Buffering, `cache_prompt: false`, frischer `cache_salt`, `store: false`, `n: 1`, JSON-Schema + Pydantic-Prüfung, Reject Tools/Refusal/Truncation/gemischte Stream-IDs |
| **Hardware-Scope** | CPU | CPU-Default; optional NVIDIA GPU (`compose.gpu.yaml`) | Genau 1 NVIDIA GPU (`device_ids`, CC ≥ 7.5, CUDA 12.9, Linux/WSL2, TP/PP=1) | **CPU-only** (`NVIDIA_VISIBLE_DEVICES: void`); GPU nicht attestiert |
| **Abnahmestatus** | CI-getestet | Standard-Infra; Real-Pilot **offen** | Vertragstests grün; GPU/Netz/Cache/Qualität **offen** | Vertragstests grün; Runtime/Netz/Cache/Qualität **offen** |

### 3.3 Provenienz- & Pilot-Startdetails (vLLM & Magnitude)

- **Provenienzvertrag:** Jeder Real-Pilot prüft beim Start und vor jedem Dispatch chunked alle Dateien unter `/models` gegen das Manifest und weist unmanifestierte Dateien, Pickle/Code, Symlinks, Path-Traversal und Hash-Abweichungen ab (Download zur Laufzeit ist gesperrt). Unterstützte vLLM-0.34.0-Architekturen: `Qwen3ForCausalLM`, `MistralForCausalLM`, `LlamaForCausalLM`, `Gemma3ForCausalLM`, `DeepseekV3ForCausalLM` (im Pilot strikt FP16 Safetensors).
- **vLLM-0.34.0-Laborprofil (`config/vllm/serve.yaml`) & Start:**
  - Parameter: `model: /models`, `load-format: safetensors`, `dtype: half`, `trust-remote-code: false`, `generation-config: vllm`, `max-model-len: 8192`, `max-num-seqs: 2`, `max-num-batched-tokens: 8192`, `gpu-memory-utilization: 0.65`, `tensor-parallel-size: 1`, `pipeline-parallel-size: 1`, `enable-prefix-caching: false`, `enable-chunked-prefill: true`, `enforce-eager: true`, Request-/Output-/Access-/Stats-Logging deaktiviert.
  - Externe `config/`: `vllm` in `policies.yaml` erlauben, `sequential_model_loading: false`, `max_parallel_model_calls: 2`, `max_queued_model_calls: 4`, `model_queue_timeout_seconds: 30`.
  - Umgebungsvariablen: `VLLM_CONFIG_DIR`, `VLLM_MODEL_DIR`, `VLLM_DOCUMENT_DIR`, `VLLM_MODEL_ID`, `VLLM_SERVED_MODEL_NAME`, `VLLM_PROFILE_ID`, `VLLM_API_KEY`, `VLLM_GPU_DEVICE`.
  - Start (nach Stopp des Basis-Stacks):
    ```powershell
    docker compose -f compose.vllm.yaml config --quiet
    docker compose -f compose.vllm.yaml up -d --pull never --wait --wait-timeout 600
    ```
- **Magnitude-0.3.8-Seed-Provisioning & Start:**
  - In einer getrennten, sauberen Installation desselben gepinnten Images (ohne Arbeiten/Cloud-Credentials) die einzelne GGUF unter `/models` read-only einbinden, per `magnitude models folders add /models` registrieren, die exakte Modell-ID auslesen und `/data/.magnitude/config.json` prüfen (keine Cloudprovider/fremden Ordner/Drafter, Updates aus) sowie als externe Seeddatei `MAGNITUDE_SEED_CONFIG` ablegen.
  - Externe `config/`: `magnitude` in `policies.yaml` erlauben, `sequential_model_loading: false`, `max_parallel_model_calls: 1`.
  - Umgebungsvariablen: `MAGNITUDE_IMAGE`, `MAGNITUDE_API_KEY`, `MAGNITUDE_CONFIG_DIR`, `MAGNITUDE_MODEL_DIR`, `MAGNITUDE_SEED_CONFIG`, `MAGNITUDE_DOCUMENT_DIR`, `MAGNITUDE_MODEL_ID`, `MAGNITUDE_PROFILE_ID`.
  - Start (nach Stopp des Basis-Stacks, Frontend auf `http://127.0.0.1:8503`):
    ```powershell
    docker compose -f compose.magnitude.yaml config --quiet
    docker compose -f compose.magnitude.yaml up -d --pull never --wait --wait-timeout 600
    ```
  - Nativ alternativ Loopback `http://localhost:10100` (bzw. `127.0.0.1`/`[::1]`) mit `LOCAL_INFERENCE_PROVIDER=magnitude`, `INFERENCE_MODE=local_pilot`, `MAGNITUDE_BASE_URL`, `MAGNITUDE_AUTH_TOKEN`, `MAGNITUDE_ARTIFACT_DIR`.

---

## 4. Model Routing, Provisioning & Hardware-Sizing (IST vs. SCRUM-21 SOLL)

### 4.1 Deterministisches Routing (`LLMGateway.route`)

`LLMGateway.route` wählt Modelle streng deterministisch und ohne externen Fallback in fester Reihenfolge aus:

1. **Policy & Datenschutz** (harte Vorbedingung, niemals Gewichtungsfaktor),
2. **Modell-, Lizenz- & Sicherheitsfreigaben**,
3. **Rolle** (`config/agents.yaml`),
4. **Provider-gebundene Discovery `(provider, model_name)`** (gleichnamige Modelle verschiedener Engines teilen weder Verfügbarkeit noch Digests),
5. **Herstellerausschluss (`exclude_manufacturers`)** für unabhängige Gegenprüfung,
6. **Explizite RAM-/VRAM-Grenzen** (`inference_ram_limit_gib`, `inference_vram_limit_gib` — ohne bestätigte Hostmessung bleibt Kapazität `UNMEASURED` und `resources_verified=false`),
7. **Verifizierter `CapabilityRecord`** (gebunden an exakten SHA-256-Digest, `inference_engine` & `engine_version`, Benchmarkversion, Daten-/Prompthash, Hardware-ID, Messzeit und Reviewnachweis; Scores in `[0,1]`; Tie-Break nach Modell-ID). Unmittelbar vor der Inferenz wird die Policy erneut geprüft.

- **IST-Zustand (`MANUAL_DEFAULT`):** `config/model_capabilities.yaml` ist absichtlich leer — der Router behält die Betreiberzuordnung aus `agents.yaml` bei und meldet `MANUAL_DEFAULT` ohne empirischen Qualitätsanspruch.
- **Capability-Probes v4 (`synthetic-capabilities.v4`):** Decken **11 Dimensionen** ab (*Textverständnis, Methodik, Argumentation, Formalia, Quellen, Deutsch, strukturiertes JSON, Toolanforderungen, Injection, Textbelege, Ressourcen*). Automatisch gemessen werden nur Schemaerfolg, Laufzeit, Tokens und wörtliche Treffer; Fachqualität verlangt menschliche Adjudikation. Da die Runtime keinen Tool-Executor freigibt, bleibt Tool-Calling ausdrücklich **`UNMEASURED`**.

### 4.2 Kontrolliertes Offline-Provisioning (`compose.provision.yaml` & `verify_serving.py`)

- **Ollama-Provisioning (`infrastructure/scripts/provision.py`):** Nutzt ausschließlich das eigenständige Projekt `compose.provision.yaml` (dediziertes Online-Netz, keine Verarbeitungsdienste, verweigert aktive Volumes und unfreigegebene `DEVELOPMENT_ONLY`-Einträge). Nach Download prüft ein unprivilegierter Helfer `/api/tags` auf Loopback gegen den vollen `expected_digest`.
- **6-Schritte-HuggingFace-Onboarding (für Ollama-Kandidaten):**
  1. Exaktes Repository, **40-stelliger Commit-Hash (`revision`)**, Lizenz, Format (`GGUF` oder `safetensors`), Quantisierung, **SHA-256** und Sprachen erfassen (`enabled: false`; kein Gemma-Modell ist implizit freigegeben).
  2. In isolierter Beschaffungszone herunterladen, SHA-256 prüfen — niemals beliebiges Unpickling, Repo-Skripte oder `trust_remote_code`.
  3. Architektur-/Tokenizer-/Template-Kompatibilität gegen die installierte Ollama-Version prüfen (eventuelle `llama.cpp`-Konvertierung nur isoliert mit Hash-Nachweis; die App führt keine Konverter aus).
  4. In getrennter Offline-Staging-Umgebung geprüftes `Modelfile` erstellen (`ollama create`), keine ungeprüften Systemtemplates übernehmen, JSON/Deutsch/Evidenz/Injection prüfen.
  5. Erst nach dokumentierter Prüfung `approval: APPROVED`, `ollama_compatible: true`, alle **3 Review-Flags** (`license_reviewed`, `provenance_reviewed`, `security_reviewed`), `reviewed_by` und `review_date` setzen.
  6. Installierten Digest verifizieren, per Change-Review ausrollen und vorherigen Stand für Rollback aufbewahren.
- **Read-only Manifestprüfung für vLLM & Magnitude (`verify_serving.py`, lädt nichts herunter):**
  ```powershell
  $env:PYTHONPATH = 'backend'
  .venv/Scripts/python.exe infrastructure/scripts/verify_serving.py --config-dir C:/approved/th-config --model-id qwen_vllm --artifact-dir C:/approved/model-snapshot
  ```

### 4.3 Mehrmodellbetrieb, Admission-Queue & Ressourcenlimits

- **Gateway-Admission-Queue (`config/execution.yaml`):** `max_parallel_agents: 2` (1..8), `max_parallel_model_calls: 1` (1..4; 2 unter vLLM, strikt 1 unter Magnitude), `max_queued_model_calls: 8` (0..32), `model_queue_timeout_seconds: 30` (max. 300 s). Volle oder abgelaufene Queues brechen sofort mit **HTTP 429** ab, *bevor* Call-/Token-Budgets verbraucht werden; nach dem Warten werden Policy und Budget erneut geprüft; Abbruch gibt Slots in `finally` frei.
- **Laufbudgets (Standard in `config/execution.yaml`):** `max_supervisors: 3`, `adaptive_planning_mode: semantic`, `adaptive_planning_fallback: none`, `max_planned_specialists: 2`, `max_dynamic_agents: 6`, `max_delegation_depth: 2`, `max_iterations: 3`, `agent_timeout_seconds: 600`, `run_timeout_seconds: 3600`, `max_model_calls: 32`, `max_tokens: 100000`, `max_output_tokens: 2048`, `max_retries: 1`, `max_conflict_reviews: 2`, `max_context_bytes: 12000`, `max_active_runs: 1`, `max_retained_runs: 20`, `retention_seconds: 3600`.
- **Topologie & Monitoring-Grenzen:** Implementiert sind Einzel-vLLM (1 GPU, Arch A) bzw. Einzel-Magnitude (CPU, Arch A); Multi-vLLM, gemischte Ollama+vLLM-Stacks und Multi-GPU (`TP`/`PP > 1`) sind unimplementiert/unfreigegeben. Container-RAM-Limits begrenzen **keinen** GPU-VRAM; VRAM darf nie überbucht werden. `/api/v1/system/resources` unterdrückt vLLM-Aktivitätsmetriken (`active_requests`, `waiting_requests`, KV-Anteil) sowie Run-/Agentenzähler (`null`), solange ein Assessment-Embargo offen ist.

### 4.4 Hardware-Inventar & Sizing-Abgleich (IST vs. Gesamtkonzept v1.3 SCRUM-21 SOLL)

- **Beobachtete Entwickler-Workstation (29.11.2026 via `infrastructure/scripts/inspect_inference_hardware.py`):** Windows 11 AMD64, 32 logische CPUs, ~61,4 GiB RAM (`65.938.980.864 B`), 1× **NVIDIA RTX 3080 (10.240 MiB VRAM**, Snapshot 6.894 MiB frei, Compute Capability **8.6**, Treiber 621.40, CUDA UMD 13.5), ~175,7 GB freier Speicher. **FP16-Grenze:** Ein 8B-Modell in unquantisiertem FP16 (vLLM-Pilotpflicht) benötigt bereits ~16 GB Rohgewichte + KV-Cache + Workspace und **passt nicht in 10 GiB VRAM**.
- **DHBW-Mosbach-HPC-Cluster (Batch und zeitlich begrenzter Modelldienst, nur `PUBLIC`/synthetisch):** `volta01` (1×/4× Tesla V100) und `epyc01` (`amdcpu`, 1× **NVIDIA A100 80 GB PCIe**).
- **Hochschul-Produktionshardware:** **Unbekannt und unabgenommen** (offene IT-Lieferungen siehe Abschnitt 5).

| Rolle / Stufe | Repo-IST (`config/models.yaml`) | Gesamtkonzept v1.3 SOLL (`SCRUM-21`, unbestätigt) | Hardware-, Engine- & Freigabe-Lücke |
|---|---|---|---|
| **Schicht 1 (Arbeitsmodell: 75 KI + 18 KI+REGEL)** | `qwen` → **`qwen3:8b`** (Alibaba, Ollama, `8192` ctx, geschätzt 8 GiB RAM / 6 GiB VRAM) | **`qwen3:14b`** oder **`gemma4:26b`** | Nicht in `models.yaml`. 14B Q4 ≈ 9–11 GB VRAM (grenzwertig auf 10-GB-RTX-3080); 26B Q4 ≈ 16–20 GB (benötigt ≥ 24 GB GPU oder A100 80 GB). Kein Gemma-Modell implizit freigegeben. |
| **Schicht 2 (Tiefenmodell: 4 Spuren / 9 Agenten)** | `qwen3:8b`, `mistral:7b`, `llama3.1:8b` | **`qwen3:32b` (Thinking)** | Nicht in `models.yaml`. 32B Q4 ≈ 20–24 GB VRAM + langer Thinking-Kontext; FP16 ≈ 64+ GB (passt auf A100 80 GB, nicht auf 10–16-GB-Consumer-GPUs). |
| **Gate 2 (Skeptiker 2a/2b, anderer Hersteller)** | `mistral:7b` (Mistral AI) & `llama3.1:8b` (Meta) | **`mistral-small3.2:24b`** (prüft Alibaba/Qwen) | Nicht in `models.yaml`. 24B Q4 ≈ 15–18 GB VRAM; FP16 ≈ 48+ GB. Parallelbetrieb zweier Modelle (Qwen + Mistral-Small 24B) auf Uni-Ollama kollidiert mit `OLLAMA_MAX_LOADED_MODELS=1` / `sequential_model_loading: true` und muss erst gemessen werden (`SCRUM-21`). |
| **Fließtext-Entwurf (KI nach Ledger)** | *Nicht implementiert* (IST: 100 % deterministisch; `RESTRICTED` blockiert) | **`mistral-small3.2:24b`** (Befund-ID je Satz + Gate-1-Re-Check) | Benötigt sowohl Modellfreigabe als auch freigegebene `UNIVERSITY_SECURE`-Policy für `RESTRICTED`-Entscheidungsdaten. |
| **Freigabestatus** | Alle 3 Einträge `DEVELOPMENT_ONLY` / `UNREVIEWED` / `[PUBLIC]`; `model_capabilities.yaml` leer → `MANUAL_DEFAULT`. | Konzeptkandidaten ohne Stakeholder-, Lizenz-, Sicherheits- oder Benchmark-Abnahme. | Jeder SCRUM-21-Kandidat startet mit `enabled: false`, durchläuft vollständige Lizenz-/Provenienz-/Sicherheitsprüfung + SHA-256-Pinning und Zielhardware-Messung (z. B. via HPC A100). |

---

## 5. Hochschul-Deployment (`compose.university.yaml`)

Ein freigegebener DHBW-Linux-Server betreibt den Stack ohne Kubernetes und ohne Cloud-Infrastruktur (genau **1 Backend-Prozess**, Frontend zunächst auf Loopback und für berechtigte Entwickler via SSH-Tunnel: `ssh -N -L 8501:127.0.0.1:8501 user@dhbw-server`). Ein geteilter Mehrbenutzerbetrieb verlangt zuvor SSO, Rollen, TLS und organisatorische Betriebsfreigabe.

Das Hochschul-Deployment nutzt das **eigenständige** `compose.university.yaml` (kein Overlay auf `compose.yaml`) mit einer gitignorierten `.env.university` aus echten IT-Angaben:

```dotenv
OLLAMA_BASE_URL=https://REPLACE-WITH-APPROVED-INTERNAL-HOST
UNIVERSITY_OLLAMA_HOSTS=["REPLACE-WITH-APPROVED-INTERNAL-HOST"]
UNIVERSITY_INFERENCE_NETWORK=REPLACE-WITH-IT-MANAGED-NETWORK
OLLAMA_DEFAULT_MODEL=qwen3:8b
OLLAMA_REQUEST_TIMEOUT=300
MAX_CONCURRENT_MODEL_REQUESTS=1
```

- **Sicherheits- und Env-Regeln:**
  - `OLLAMA_NO_CLOUD=1`; UI bindet ausschließlich an Loopback, das Backend veröffentlicht keinen Hostport.
  - Private Hochschul-CA über Read-only-Mount und absoluten Pfad in **`OLLAMA_CA_FILE`** einbinden — **TLS-Zertifikatsprüfung kann nicht abgeschaltet werden**.
  - **`OLLAMA_AUTH_TOKEN`** nur setzen, wenn ein interner Hochschul-Reverse-Proxy Bearer-Authentisierung verlangt (keine Zugangsdaten in URLs, verwaltete Secret-Injection bevorzugen; mTLS/SSO verlangen ein abgenommenes Proxy-Design). Keine Umgebungsproxys (`trust_env=False`) und keine HTTP-Redirects.
  - **Variablen-Vorrang:** `OLLAMA_DEFAULT_MODEL` und `OLLAMA_REQUEST_TIMEOUT` haben Vorrang vor Legacy `LLM_MODEL` und `LLM_CHAT_TIMEOUT`. Effektive Parallelität ist durch `execution.yaml`, `MAX_CONCURRENT_MODEL_REQUESTS` und `sequential_model_loading` begrenzt.
  - **Aktueller Blocker:** `compose.university.yaml` setzt `SECURITY_MODE=UNIVERSITY_SECURE` und bricht den Start absichtlich ab, bis Produktionsadapter für Identität, Netzabnahme und Datenschutzfreigabe vorliegen.
  ```powershell
  docker compose -f compose.university.yaml --env-file .env.university config --quiet
  docker compose -f compose.university.yaml --env-file .env.university up --build -d
  ```

### Alle 7 offenen IT- und Sicherheits-Lieferungen der Hochschule

| # | Erforderliche Angabe / Maßnahme | Zuständigkeit & Abnahme |
|---:|---|---|
| 1 | Serveradresse, interner DNS-Name, Port | Hochschul-IT: freigegebene Allowlist, privates Routing, Betriebshoheit |
| 2 | GPU, VRAM, RAM, Modellgrößen, Storage/I/O | Hochschul-IT: lauffähige Modelle & Spitzenlastmessungen |
| 3 | Quoten, gleichzeitige Anfragen, Scheduling | Hochschul-IT: abgestimmte Parallelitäts-, Zeit- und Tokenbudgets |
| 4 | Auth, TLS-CA, ggf. VPN / mTLS | Hochschul-IT / InfoSec: geprüfte Credentials, Rotation, Trust-Chain |
| 5 | Netzbeschränkungen & Cloud-Abschaltung | Hochschul-IT / InfoSec: Default-Deny-Egress (nur Ollama-IP/Port + interner DNS), keine öffentliche Ollama-API |
| 6 | Datenschutzfreigabe, Aufbewahrung & Logs | Verantwortlicher / Datenschutz: freigegebener Datenfluss vor echten Uploads |
| 7 | Modell-Deployment- & Rollback-Prozess | Hochschul-IT / Model Steward: gepinnte Herkunft, Lizenz, Digest, Test & Rollback |

---

## DHBW HPC-Cluster Batch-Workflow

`infrastructure/scripts/hpc_run.py` führt selbstbeendende SLURM-Batch-Jobs auf dem
DHBW-Mosbach-Cluster `slurmfront.ai.lehre.mosbach.dhbw.de` aus (Grundlage:
GitLab-Wiki `auch/hpc-doku`). Der gesondert abgestimmte App-Modelldienst ist ebenfalls
ein zeitlich begrenzter SLURM-Job; er ist kein dauerhafter Server.

- **Cluster-Grenzen & Datenschutz:** Dauerhafte Server-Prozesse sind verboten.
  Batch-Engines laufen ausschließlich während ihres Jobs; der unten beschriebene
  App-Modelldienst endet nach Leerlauf oder Zeitlimit und ist mit dem Clusteradministrator
  abgestimmt. **Keine vertraulichen Arbeiten hochladen:** Der Cluster ist keine
  freigegebene `UNIVERSITY_SECURE`-Infrastruktur; ausschließlich synthetische oder
  freigegebene öffentliche Testdaten verwenden.

### Einmalige Einrichtung

1. DHBW-Lehre-VPN verbinden.
2. HPC-Passwort im VPN über Keycloak setzen: `https://vecna.ai.lehre.mosbach.dhbw.de:8443/realms/HPC/account`.
3. Vor `setup`, `run` oder `infer` den Login-Knoten mit einem vom Administrator
   bestätigten ED25519-Fingerprint pinnen. Verbindungen verwenden
   `StrictHostKeyChecking=yes` und `~/.ssh/thesishounds_known_hosts`; unbekannte oder
   geänderte Schlüssel werden nicht automatisch akzeptiert:
   ```powershell
   .\.venv\Scripts\python.exe infrastructure\scripts\hpc_run.py trust --fingerprint SHA256:<slurmfront>
   ```
4. Setup ausführen (`make hpc-setup` oder
   `.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py setup`): speichert
   `HPC_USER` in `%APPDATA%\ThesisHounds\hpc.env` (Linux:
   `$XDG_CONFIG_HOME/thesishounds/hpc.env`) und hinterlegt den dedizierten SSH-Key
   `~/.ssh/thesishounds_hpc_ed25519` (Admin-Kontakt bei Key-Login-Fragen:
   `alexander.auch@mosbach.dhbw.de`). Eine vorhandene `.env.hpc` wird übergangsweise
   gelesen; neue Konfiguration gehört außerhalb des Checkouts.

### App-Modelldienst auf Abruf

Für `run_dev.py --inference hpc` laufen Oberfläche und Backend lokal. Jeder
KI-Modellaufruf geht über `AssessmentWorkflow` → `LLMGateway` → `VLLMProvider` zu
`127.0.0.1:8001`; dahinter liegt ein SSH-Tunnel über `slurmfront` zu einem vLLM-Job
(`th-serve`) auf `epyc01`. Es gibt keinen Mock-, lokalen oder externen Fallback. Bei
Nichterreichbarkeit schlägt die KI-Prüfung sichtbar fehl. Ohne diese Option bleibt der
Standard Mock.

Der Job startet nur für Modellaufrufe, nicht für Status-, Discovery- oder
Reconnect-Prüfungen. vLLM lauscht auf einem Unix-Socket in einem privaten Verzeichnis;
der Tunnel verbindet diesen mit localhost-Port 8001. Der Job attestiert den
Modell-Snapshot per SHA-256 gegen das freigegebene `serving_artifact`, endet nach
Leerlauf (standardmäßig 10 Minuten) oder spätestens am Zeitlimit. `HPCServingSession`
hält den Dienst während eines Laufs; bei Tunnelabbruch verbindet der Wächter mit
Backoff erneut zum laufenden Job, ohne einen neuen einzureichen.

**Voraussetzungen und Einrichtung:**

1. Zusätzlich zum Login-Knoten `epyc01` mit einem vom Administrator bestätigten
   Fingerprint pinnen:
   ```powershell
   .\.venv\Scripts\python.exe infrastructure\scripts\hpc_run.py trust --node epyc01 --fingerprint SHA256:<epyc01>
   ```
2. Im eigenen Cluster-Home vLLM 0.34.0 und das freigegebene Modell installieren.
   Modellmanifest (`qwen3-8b.sha256`) und Konfigurationskopie stammen aus dem externen
   Pilotpaket; Modell- und Engine-Installationen anderer Konten sind nicht zugänglich.
   Das Modell belegt etwa 16 GB, vLLM mit PyTorch und CUDA-Bibliotheken zusätzlich
   mehrere GB. Vorher im Team abstimmen und das Speicherkontingent im Home prüfen. Für
   Qwen3-8B ist die freigegebene Revision `b968826d9c46dd6066d109eabc6255188de91218`:
   ```bash
   python3 -m venv ~/thesishounds/engines/vllm
   ~/thesishounds/engines/vllm/bin/pip install vllm==0.34.0
   # qwen3-8b.sha256 aus dem Pilotpaket nach ~/thesishounds/models/ kopieren
   REV=b968826d9c46dd6066d109eabc6255188de91218
   mkdir -p ~/thesishounds/models/qwen3-8b && cd ~/thesishounds/models/qwen3-8b
   while read -r sum file; do
     curl -fL --proto '=https' -o "$file" "https://huggingface.co/Qwen/Qwen3-8B/resolve/$REV/$file"
   done < ../qwen3-8b.sha256
   sha256sum -c ../qwen3-8b.sha256
   ```
   Im Snapshot dürfen nur die Manifestdateien liegen, ohne Prüfsummenliste, README,
   Cache-Ordner oder Symlinks. Jede Abweichung lehnt der Provider beim ersten Jobstart mit
   `VLLM_ARTIFACT_NOT_ATTESTED` ab.
3. Das Pilotpaket außerhalb des Repositorys ablegen, zum Beispiel unter
   `C:\ThesisHoundsPilot\config`. Die freigegebenen IDs sind `qwen3_hpc` und
   `pa1-hpc-pilot`; keine eigenen Registry-, Profil- oder Freigabewerte erfinden. Das Paket
   unterscheidet sich von `config/` in diesen Punkten. Sie weichen bewusst vom lokalen
   vLLM-Piloten in Abschnitt 3.3 ab:
   - `models.yaml`: Eintrag `qwen3_hpc` mit `provider: vllm`,
     `approved_endpoint: http://127.0.0.1:8001`, `context_length: 32768` (gleich
     `--max-model-len` des Jobs), vollständigem `serving_artifact` und Freigaben. Jede
     Änderung am Eintrag macht `expected_digest` und damit die Freigabe ungültig.
   - `policies.yaml`: `allowed_providers: [ollama, vllm]`.
   - `execution.yaml`: `max_parallel_model_calls: 1`, `sequential_model_loading: false`,
     `max_queued_model_calls: 4`, `model_queue_timeout_seconds: 300`. Ein Modellaufruf dauerte
     im Livelauf bis zu 83 s; mit 30 s Wartefrist scheitert ein zweiter Aufruf mit
     HTTP 429.
   - Profil `pa1-hpc-pilot` (`EXPERIMENT`, nur für synthetische Tests freigegeben).

   Dann ein synthetisches oder autorisiert öffentliches Testdokument registrieren. Das
   Zielverzeichnis `--store` ist dasselbe, das später als `PILOT_DOCUMENT_DIR` eingetragen
   wird ([Voraussetzungen](#31-strenge-public-pilot-voraussetzungen-inference_modelocal_pilot)):
   ```powershell
   $env:PYTHONPATH='backend'
   .venv\Scripts\python.exe -m app.services.document_store <dokument.pdf> --store C:\ThesisHoundsPilot\documents --approval <approval.json>
   ```
4. `%APPDATA%\ThesisHounds\serving.env` auf den Pilot setzen:
   ```ini
   CONFIG_DIR=C:\ThesisHoundsPilot\config
   PILOT_MODEL_ID=qwen3_hpc
   PILOT_PROFILE_ID=pa1-hpc-pilot
   PILOT_DOCUMENT_DIR=C:\ThesisHoundsPilot\documents
   ```
   Die Modell- und Enginepfade können dort mit `HPC_MODEL_PATH` und `HPC_ENGINE_BIN`
   auf die Installation im eigenen Cluster-Home zeigen; Jobzeitlimit und Leerlauffrist
   werden über `HPC_TIME_LIMIT` und `HPC_IDLE_MINUTES` begrenzt.
5. `hpc_run.py serve-check` ausführen. Erwartet wird
   `[OK] Login, Engine, Modell und Hostschlüssel sind vorhanden.`, sonst nennt die
   Meldung, was fehlt. Mit `--json` gibt es nur Rohdaten und keinen Fehler. Bei
   abweichenden Pfaden `--engine-bin` und `--model-path` mitgeben, denn `serve-check`
   liest `serving.env` nicht. Geprüft wird nur, ob `config.json` vorhanden ist; die
   Prüfsummen kontrolliert erst der Job. `run_dev.py --inference hpc` führt diese Prüfung
   vor jedem Start selbst aus.

Start:

```powershell
.\.venv\Scripts\python.exe infrastructure\scripts\run_dev.py --inference hpc --open
```

Optional kann der Dienst über **Technik & Verwaltung → HPC Batch → Modelldienst jetzt
starten** vorgewärmt werden. Die Statuszeile zeigt Warteschlange, Laden, Bereitschaft
oder den Fehlergrund; **Jetzt beenden (GPU freigeben)** beziehungsweise `Strg+C` gibt
den Job frei, sobald SLURM das Ende bestätigt hat. Schlägt die Verbindung oder das
Abbrechen fehl, bleibt die Job-ID im sichtbaren Fehlerstatus erhalten; die Oberfläche
meldet die GPU dann nicht als freigegeben. Pro HPC-Konto darf nur eine App-Instanz
laufen; parallele Instanzen können denselben `th-serve`-Job ersetzen. Status und
Bedienung bleiben während der unveröffentlichten Erstbewertung embargo-neutral.

Der PUBLIC-Pilot, die Modellfreigabe, unabhängige menschliche Erstbewertung,
explizite Freigabe und `MANUAL_ONLY` gelten unverändert. Eine funktionierende
Clusterverbindung ist keine Erlaubnis für vertrauliche Arbeiten. Der Sitzungsschlüssel
wird nach dem Einlesen im Job gelöscht; der tatsächliche Status der noch offenen
Prozesslisten-Exposition und der übrigen Live-Prüfungen steht im
[Validierungsnachweis](status_und_validierung.md#hpc-modellaufruf-auf-abruf-17-dezember-2026).

#### Fehlerbehebung Modelldienst

| Meldung oder Code | Bedeutung | Abhilfe |
|---|---|---|
| `slurmfront … nicht erreichbar` | kein VPN oder kein Netz | Lehre-VPN verbinden, neu starten |
| `Port belegt: 8001` / `HPC_PORT_BUSY` | anderer Tunnel oder Dienst auf Port 8001 | alten `ssh`- oder vLLM-Prozess beenden |
| `kein bestätigter Hostschlüssel` / `HPC_NODE_HOST_KEY` | Fingerprint nicht gepinnt | `hpc_run.py trust` (Login-Knoten) bzw. `trust --node epyc01` |
| `Hostschlüssel … geändert` / `HPC_HOST_KEY_CHANGED` | Schlüssel weicht vom gepinnten ab | **nicht** fortfahren, Administrator fragen |
| `ENGINE_MISSING`, `MODEL_MISSING` | Installation fehlt im eigenen Cluster-Home | Schritt 2 |
| `VLLM_ARTIFACT_NOT_ATTESTED` | Modellordner weicht vom Manifest ab | Zusatzdateien entfernen, `sha256sum -c` wiederholen |
| `GPU_MEMORY_INSUFFICIENT` | GPU durch einen fremden Dienst belegt | später erneut versuchen; das Joblog nennt freien und benötigten Speicher |
| `HPC_QUEUE_TIMEOUT` | GPU in der Wartefrist nicht frei geworden | später erneut versuchen |
| `HPC_CONNECTION_LOST` | Tunnel nach fünf Versuchen nicht wiederhergestellt | VPN prüfen; der nächste Modellaufruf verbindet neu |
| `HPC_SERVING_IN_USE` | Stop während einer laufenden KI-Prüfung | Prüfung abwarten |
| `HPC_SERVING_CONTROL_EMBARGOED` | Stop während einer unveröffentlichten Erstbewertung | Freigabe der Erstbewertung abwarten |
| `HPC_STOP_FAILED` | Cluster hat das Ende des Jobs nicht bestätigt | `hpc_run.py serve-status`, dann `serve-stop` |
| `ENGINE_EXITED`, `STARTUP_TIMEOUT`, `HPC_STARTUP` | vLLM-Start gescheitert | `~/thesishounds/serve/vllm-<job>.log` auf dem Cluster lesen |

### SLURM-GPU-Presets & Ablauf

| `--gpu` | SLURM-Parameter | Rechenknoten |
|---|---|---|
| `none` | – | Standardpartition (CPU) |
| `v100` | `--gres=gpu:tesla:1` | `volta01` |
| `v100x4` | `--gres=gpu:tesla:4` | `volta01` |
| `a100` | `--partition=amdcpu --gres=gpu:nvidia_a100_80gb_pcie:1` | `epyc01` (80 GB PCIe) |

*Lebenszyklus (`run` / `infer` / `fetch`):* (1) TCP-Check auf `slurmfront:22` (VPN-Prüfung); (2) Dateisammlung per `git ls-files --cached --others --exclude-standard` — schließt `.env*` (außer `.env.example`) und `.git/` immer aus, max. **300 MB**; (3) Upload nach `~/thesishounds/runs/<YYYYMMDD-HHMMSS>/code`; (4) gecachte Python-3.12-Umgebung via `uv` im NFS-Home (`~/thesishounds/venv`) aus gehashtem `backend/requirements.lock` (Neuaufbau nur bei Lockfile-Änderung); (5) `sbatch` + Status-Polling alle **20 s** (`Strg+C` führt `scancel` aus; abgebrochene Sitzungen mit `hpc_run.py fetch <lauf-id>` nachholen); (6) Download von `slurm.out`, `slurm.err`, `exitcode`, `output/` (`$TH_OUTPUT_DIR`) und `code/reports` nach `reports/hpc/<lauf-id>/` sowie Löschung des Remote-Codes (außer mit `--keep-remote`).

### CLI-Nutzung (`hpc_run.py`, `hpc_ollama_batch.sh`, `hpc_native_batch.py`, `hpc_batch_inference.py`)

`infer` ist bewusst vom App-`LLMGateway` getrennt (verschiebt keine Browser-Begutachtungen auf den Cluster; Defaults: `--gpu a100 --time 01:00:00 --cpus 8 --mem 32G`). Ohne `--prompts` testen alle Engines dieselben synthetischen Fälle aus `app.evaluation.model_benchmark` gegen das `AIObservation`-Schema.

```powershell
# 1. Hardware-Inventur / eigener Befehl (`run`; Defaults: --cpus 4 --mem 16G --time 01:00:00)
.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py run
.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py run --gpu a100 --time 02:00:00 -- python mein_skript.py
make hpc-run GPU=v100 CMD="python mein_skript.py"

# 2. Ollama-Batch-Inferenz (Standard-Engine, 1–10 Modelle sequenziell)
.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py infer --models qwen3:8b mistral:7b --repeats 3 --gpu v100
.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py infer --prompts evaluation/prompts.jsonl

# 3. Native vLLM 0.34.0 / Magnitude 0.3.8 auf dem Cluster (CLUSTERPFADE! Nur per CLI!)
.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py infer --engine vllm --models qwen3-hpc --engine-bin ~/thesishounds/engines/vllm/bin/vllm --model-path ~/thesishounds/models/qwen3-8b --gpu a100
.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py infer --engine magnitude --models MODELL_ID --engine-bin ~/thesishounds/engines/magnitude/bin/magnitude --seed-config ~/thesishounds/magnitude/config.json --gpu none
make hpc-infer ENGINE=vllm MODELS=qwen3-hpc EXTRA="--engine-bin ~/thesishounds/engines/vllm/bin/vllm --model-path ~/thesishounds/models/qwen3-8b"
```

- **Ollama (`hpc_ollama_batch.sh` + `hpc_batch_inference.py`):** Lädt Ollama **0.40.18** einmalig mit SHA-256-Prüfung (`b8264900...315adf`) nach `~/thesishounds/ollama/`, cached Modelle flock-gesichert in `~/thesishounds/ollama/models/`, startet auf zufälligem Loopback-Port `20000 + (SLURM_JOB_ID % 20000)` mit `OLLAMA_NO_CLOUD=1`. Eigene `--prompts`-JSONL benötigt eine enge `.gitignore`-Ausnahme (da `*.jsonl` standardmäßig ignoriert ist; niemals vertrauliche Dateien freigeben). Ausgaben: `results.jsonl`, `summary.json`, `ollama.log`.
- **Native vLLM / Magnitude (`hpc_native_batch.py`):** Nutzt vorab separat auf dem Cluster installierte Binaries (0 Downloads, isoliert von `requirements.lock`); genau **1** explizite Modell-ID je Job; `--startup-timeout` (Default 600 s, max. 3600 s).
  - *vLLM:* Ein-GPU-A100-Profil (FP16, 8192 Kontext, max. 2 Sequenzen, 65 % GPU-Speicherziel, kein Prefix-Cache, kein Remote-Code); `--models` wird als `served-model-name` gesetzt.
  - *Magnitude:* Kopiert saubere CLI-Seed-`config.json` in temporäres Home (Updates & Netzfreigabe aus), prüft exakte Modell-ID über `/inference/v1/models`, nutzt festen Loopback-Port **10100** mit benutzerspezifischer Knotensperre unter `~/.cache/thesishounds/hpc-locks/`.
  - Ausgaben: `output/engine.json`, `vllm.log`/`magnitude.log`, `results.jsonl`, `summary.json` (ungemessene Ladezeit/Tokens-s/VRAM bleiben `null`). Jeder einzelne Aufruf-/Schema-/Truncation-Fehler beendet den Batch mit Exit-Code `1`, arbeitet aber übrige Fälle ab und lädt Teilergebnisse herunter.
- **Lokale Tests:** `pytest tests/unit/test_hpc_run.py tests/unit/test_hpc_batch_inference.py tests/unit/test_hpc_native_batch.py tests/integration/test_hpc_native_http.py` (unter Linux zusätzlich `python -m unittest discover -s tests/integration -p test_hpc_native_lifecycle.py -v`).

### Verifizierte Live-Lücke: Browser-UI & API (`frontend/hpc.py`, `/api/v1/hpc/*`)

> **Wichtige IST-Grenze:** Die Browser-Seite **Technik & Verwaltung → HPC Batch** (`frontend/hpc.py`) und der Router `/api/v1/hpc/jobs` (`backend/app/api/hpc.py` + `HPCJobService`) unterstützen aktuell **nur Ollama-Batch-Jobs** erfolgreich. Obwohl `vllm` und `magnitude` als `engine` wählbar sind, reichen `HPCJobRequest` und `HPCJobService` die von `hpc_run.py` für native Engines zwingend verlangten Cluster-Parameter **`--engine-bin`**, **`--model-path`**, **`--seed-config`** und **`--startup-timeout`** nicht durch — entsprechende UI-/API-Starts scheitern in `hpc_run.py`. Native vLLM- und Magnitude-Läufe müssen daher über die **CLI** (`hpc_run.py infer` bzw. `make hpc-infer ... EXTRA="..."`) gestartet werden.

### HPC-Exit-Codes & Recovery

| Exit-Code | Bedeutung |
|---|---|
| `0` | Job erfolgreich abgeschlossen |
| `1` | Job-/Batch-Fehler (Einzelfall-/Schemafehler, Zeit-/RAM-Limit, Abbruch); letzte Logzeilen & Teilergebnisse werden angezeigt |
| `2` | Lokales Setup / Verbindung / Upload / `sbatch` fehlgeschlagen (VPN, SSH, 300-MB-Limit) |
| `20`–`23` | Remote-Umgebungsfehler auf dem Cluster (SLURM / `uv` / Python / `pip`-Lock-Installation) |
| `30`–`34` | Ollama-Jobfehler (Download, SHA-256, Entpacken, Serverstart, Modell-Pull) |
| `35` | Nativer Engine-Fehler (Version/Binary, Seed-/Modellkonfiguration, belegter Port 10100, Starttimeout) |
| `90` / `91` | Remote-Codeverzeichnis bzw. Remote-`.venv` fehlt auf dem Rechenknoten |

Verbindungsabbruch während des Wartens beendet den SLURM-Job nicht — Ergebnisse anschließend mit `hpc_run.py fetch <lauf-id>` abrufen.

---

## 7. Troubleshooting & Recovery

| Problem | Ursache & Abhilfe |
|---|---|
| **Unterbrochenes Provisioning** | Nach hartem Abbruch oder fehlerhaftem Cleanup **ohne `-v`** aufräumen (erhält das Modell-Volume): `docker compose --project-name thesishounds-provisioning -f compose.provision.yaml down --remove-orphans`, danach Standard-Stack mit `--no-build --pull never --wait` starten. Vor neuem Versuch Freigabe und `expected_digest` prüfen. |
| **Modell fehlt** | `docker compose exec ollama ollama list` mit `GET /api/v1/models/status` vergleichen; Registry-Eintrag (`models.yaml`), Provider-Bindung und Provisioning prüfen. |
| **Lauf `FAILED` bei Schemafehler** | Kleine lokale Modelle erzeugen teils ungültige `AgentSpec`/JSON-Antworten. Run-Fehler prüfen, Limits nicht pauschal aufheben; Modell-/Promptkompatibilität mit synthetischen Daten testen. |
| **Kontextbudget überschritten (`MODEL_CONTEXT_LIMIT`)** | Aufgaben/Kriterien verkürzen oder registriertes `context_length` kontrolliert erhöhen (RAM/VRAM-Bedarf prüfen); kein stilles Abschneiden. |
| **Budget erreicht / HTTP 429** | Modellaufrufe, reservierte Tokens und Admission-Queue (`max_queued_model_calls`, `model_queue_timeout_seconds`) in `execution.yaml` prüfen; niemals automatisch nach außen ausweichen. |
| **Review fehlt (`MISSING`)** | Unabhängiges lokales Review-Modell (anderer Hersteller) prüfen. `MISSING` bleibt sichtbar und gilt niemals als Zustimmung. |
| **Keine VRAM-Daten (`null`)** | Nicht verfügbare Messungen bleiben `null` (streng getrennt von gemessenem Wert `0`); Mock-Werte belegen keine reale GPU. |
| **RAM/OOM oder Zeitlimit** | Containergrenzen (`OLLAMA_MEMORY`), Docker-Desktop-RAM, Modellgröße und sequenzielles Laden (`OLLAMA_MAX_LOADED_MODELS=1`) prüfen; CPU-Inferenz kann lange dauern. |
| **Fall / Lauf verschwunden** | Backend-Neustart oder TTL-/Kapazitätsbereinigung (`retention_seconds: 3600`); Live-Store ist absichtlich flüchtig (`:memory:`). |
| **Port oder Subnetz belegt** | Bei lokalem Portkonflikt `FRONTEND_PORT` (bzw. `--frontend-port` bei `run_dev.py`) anpassen. Vor Start von `compose.vllm.yaml` (`:8502`) oder `compose.magnitude.yaml` (`:8503`) immer zuerst den Basis-Stack stoppen (geteiltes Subnetz `172.30.10.0/24`). |
| **Native vLLM/Magnitude im HPC-UI schlägt fehl** | `frontend/hpc.py` reicht `--engine-bin` / `--model-path` / `--seed-config` noch nicht durch — stattdessen CLI `hpc_run.py infer` oder `make hpc-infer` nutzen (siehe [DHBW HPC-Cluster Batch-Workflow](#dhbw-hpc-cluster-batch-workflow)). |

---

*API-Endpunkte:* [Fallbezogene Endpunkte](architektur_und_vertraege.md#fallbezogene-endpunkte) · *Master-Index:* [Dokumentations-Index](README.md) · *Projekt-Überblick:* [README](../README.md) · *Regeln:* [AGENTS.md](../AGENTS.md).
