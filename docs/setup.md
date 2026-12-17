# Einrichtung und Serverbetrieb

Stand: 17.12.2026. Standard ist `SECURITY_MODE=DEVELOPMENT` mit
`INFERENCE_MODE=mock`. Die Demo benötigt keine Modellgewichte. Vertrauliche
Arbeiten bleiben gesperrt; `compose.university.yaml` ist keine Startfreigabe.

Es wird kein zusätzlicher Datenbankserver oder Broker benötigt. SQLite wendet
`backend/app/assessments/migrations/001_evidence.sql` im flüchtigen Store an.
Keine Einstellung aktiviert dauerhafte Gutachtenhaltung. Ein Backendworker;
kein Multiworker-/Replikatbetrieb. Öffentliche Dokument-/Modell-/Snapshotstores
müssen außerhalb des Quellrepositorys liegen.

[Überblick](../README.md) · [Bedienung](frontend/review_workflow.md) ·
[API](frontend/api_integration.md) · [Produktionsvoraussetzungen](security/production_readiness.md).
Optionale echte Piloten: [vLLM](infrastructure/vllm.md),
[Magnitude](infrastructure/magnitude.md), [HPC-Modus](#hpc-modus-modellaufrufe-auf-dem-dhbw-cluster). Offline-Daten und Zusatzdienste:
[lokale wissenschaftliche Infrastruktur](research/local_scientific_infrastructure.md).

## Betriebssysteme

Windows benötigt für native Entwicklung Python 3.12 und Git; der Containerbetrieb benötigt Docker Desktop mit Linux-Containern, WSL2-Backend und aktivierter Virtualisierung. Prüfen: `py -3.12 --version`, `docker version`, `docker compose version`. In einer WSL-Distribution eine eigene Linux-Umgebung verwenden, nicht die Windows-`.venv`.

Linux benötigt Python 3.12 inklusive venv-Unterstützung, Git, laufende Docker Engine und Compose-Plugin. Die Installation ist distributionsabhängig; die [offizielle Docker-Anleitung](https://docs.docker.com/engine/install/) verwenden. Docker-Socket- oder Docker-Gruppenzugriff verleiht weitreichende Hostrechte.

macOS benötigt Python 3.12, Git und Docker Desktop. Der Stack nutzt unter Apple Silicon Linux-arm64-Images; im vorliegenden Containeraufbau erfolgt Inferenz auf der CPU. Die NVIDIA-Konfiguration ist dafür nicht geeignet.

## Erste Installation und Aktualisierung eines bestehenden Checkouts

Compose muss die verwendeten
[`!reset`-/`!override`-Tags](https://docs.docker.com/reference/compose-file/merge/) unterstützen.
Python/CI-Basis: 3.12.16; unterstützte native Minorversion: 3.12. Direkte Pins stehen
in `backend/requirements.txt` und `frontend/requirements.txt`, aufgelöste Pakete in
vier Hash-Locks. Aktuell: FastAPI 0.165.0, Streamlit 1.67.0, streamlit-pdf 2.1.0,
HTTPX 0.28.1, Pydantic 2.14.4 und pypdf 7.2.0. Das zuvor verwendete LangGraph-Paket
entfällt; für eine bereinigte Umgebung aus den aktualisierten Hash-Locks neu aufbauen
([ADR 012](decisions/012-remove-unused-langgraph-json-dependencies.md)). Bestehende
Umgebungen wurden nicht zurückgesetzt und können ungenutzte Alt-Pakete enthalten.

Alle Befehle aus dem Repository-Stamm ausführen. `.env` einmal aus `.env.example` kopieren. Bei einer vorhandenen Foundation die Datei erhalten und die neuen Ressourcenvariablen bei Bedarf ergänzen; Compose besitzt Standardwerte.

Windows:

```powershell
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item .env.example .env }
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.lock
docker compose build
docker compose up -d --no-build --pull never --wait --wait-timeout 180
.\.venv\Scripts\python.exe infrastructure/scripts/smoke.py --analysis --mode D
```

Linux/macOS:

```bash
test -f .env || cp .env.example .env
python3.12 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-dev.lock
docker compose build
docker compose up -d --no-build --pull never --wait --wait-timeout 180
.venv/bin/python infrastructure/scripts/smoke.py --analysis --mode D
```

### Kleine Mock-Vorschau ohne Ollama-Imagebau

Alternativ nur die App-Images bauen und den vorhandenen CI-Mock einsetzen:

```powershell
docker compose build backend frontend
docker compose -f compose.yaml -f compose.ci.yaml up -d --no-build --pull never --wait --wait-timeout 180
```

Die Oberfläche startet im Dashboard unter `http://localhost:8501`. Begutachtungen
werden über den Assistenten angelegt; das Legacy-Control-Center liegt unter
**Technik & Verwaltung**. Beenden mit denselben `-f`-Dateien und `down`.
Ein bestehendes Projekt `thesishounds-frontend-preview` zusätzlich mit
`-p thesishounds-frontend-preview` adressieren. Nicht zwei Stacks mit demselben
Port und denselben festen Netzen gleichzeitig betreiben.

Die Mock-Demo benötigt keine Modellgewichte. Optionales Provisioning verweigert die
mitgelieferte DEVELOPMENT_ONLY-Registry: Lizenz-/Sicherheitsfreigabe, Modellversion,
Gewichtsherkunft und vollständiger `expected_digest` müssen vorher bestätigt werden.
Nach dokumentierter Freigabe verwendet `infrastructure/scripts/provision.py` nur
das eigenständige Projekt `compose.provision.yaml`. Ein aktives Modell-Volume wird
nicht geändert; die Anwendung wird nicht automatisch gestoppt. Der volle Digest
wird nach dem Download lokal geprüft. Keine automatische Volume-Migration.

### Unterbrochene Bereitstellung

Nach hartem Abbruch oder fehlgeschlagenem Cleanup:

```bash
docker compose --project-name thesishounds-provisioning -f compose.provision.yaml down --remove-orphans
docker compose up -d --no-build --pull never --wait --wait-timeout 180
```

Kein `-v` verwenden: Das Modell-Volume bleibt bestehen. Vor einem erneuten Versuch
Freigabe und Digest prüfen. Eine fehlgeschlagene Prüfung autorisiert keine Inferenz.
Die Provisioning-Datei ist kein Runtime-Override; Verarbeitungsnetze bleiben intern.

## Konfiguration und Ressourcen

`config/` wird nur lesbar eingebunden. Modelle und Rollen werden in `models.yaml` und `agents.yaml` konfiguriert. `context_length` gilt pro Modell; `LLM_CONTEXT_LENGTH` ist weiterhin Ollamas allgemeiner Default. Analyse- und Chat-Aufrufe verwenden den registrierten Modellkontext. Der Einzelchat verwendet `LLM_MAX_TOKENS`, Agenten verwenden `max_output_tokens` aus `execution.yaml`.

In `.env` lassen sich Frontend-/Backend-/Ollama-CPU und RAM mit `FRONTEND_CPUS`, `FRONTEND_MEMORY`, `BACKEND_CPUS`, `BACKEND_MEMORY`, `OLLAMA_CPUS`, `OLLAMA_MEMORY` begrenzen. Standard: 1 CPU/1 GiB, 2 CPUs/1 GiB, 4 CPUs/12 GiB. Docker Desktop insgesamt ausreichend Speicher zuweisen.

Für sparsame CPU-Nutzung `sequential_model_loading: true`, `max_parallel_model_calls: 1`, `OLLAMA_NUM_PARALLEL=1` und `OLLAMA_MAX_LOADED_MODELS=1` beibehalten. Bewusst größere Parallelität benötigt einen passenden Ollama- und Hardwareausbau; Registry-Ressourcenwerte sind Schätzungen, keine automatische Speicherzuteilung.

HTTP-Variablen: `LLM_CONNECT_TIMEOUT=5`, `LLM_STATUS_TIMEOUT=10`, `LLM_CHAT_TIMEOUT=300`, `FRONTEND_REQUEST_TIMEOUT=320`. Das Frontend muss für den Einzelchat länger als Statusprüfung plus Chat warten. Analyse-Starts sind asynchron und liefern HTTP 202; ihre Gesamtlaufzeit steht separat in `execution.yaml`. HTTPX begrenzt Netzwerkphasen, keine exakte Gesamtfrist. Das Run-/Agentenlimit verwendet zusätzlich `asyncio.timeout`.

YAML-Änderungen benötigen `docker compose restart backend`; laufende Analysen gehen dabei verloren. Geänderte Compose-Umgebungsvariablen mit `docker compose up -d` übernehmen. Codeänderungen benötigen `docker compose build` und anschließendes `up -d`.

## NVIDIA-GPU

Linux: unterstützte Treiber und [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) einrichten. Windows: GPU-fähiger WSL-Treiber und Docker Desktop. Auf dem Host `nvidia-smi` prüfen. Anschließend:

```bash
docker compose -f compose.yaml -f compose.gpu.yaml up -d --no-build --pull never --wait --wait-timeout 180
docker compose -f compose.yaml -f compose.gpu.yaml exec ollama ollama ps
```

Smoke-Test mit `--gpu --analysis --mode D` ausführen. Das gleiche Modell-Volume wird verwendet; der Download selbst braucht keine GPU. `ollama ps` zeigt die tatsächliche CPU-/GPU-Verteilung. GPU-Reservierung allein garantiert nicht, dass ein Modell vollständig in den Grafikspeicher passt.

## API-Verträge

Endpunkte, Payloadgrenzen, Fehlercodes und Revisionen stehen zentral in der
[API-Dokumentation](frontend/api_integration.md). Im nativen Entwicklungsmodus
liefert `http://localhost:8000/docs` die tatsächliche OpenAPI-Spezifikation.

### Assessment-API

Der bisherige Abschnitt ist in die
[fallbezogenen Endpunkte](frontend/api_integration.md#fallbezogene-endpunkte) integriert.

## Native Entwicklung

Nur für synthetische beziehungsweise unabhängig geprüfte öffentliche Testdaten; native Prozesse besitzen keine Docker-Netzisolation. Im Mockstandard sind weder ein laufender Ollama-Server noch Modellgewichte nötig.

Ein Befehl startet Backend und Frontend im Mock-Entwicklungsmodus auf `127.0.0.1`, wartet auf beide Healthchecks und beendet beim Abbruch mit Strg+C beide Prozessbäume:

```powershell
.\.venv\Scripts\python.exe infrastructure/scripts/run_dev.py --open
```

Optionen: `--reload` (Backend bei Codeänderungen neu laden), `--frontend-port 8502`, `--timeout 120`, `--inference hpc` (echte Modellaufrufe auf dem Cluster, siehe [HPC-Modus](#hpc-modus-modellaufrufe-auf-dem-dhbw-cluster)). Ohne `--inference hpc` setzt das Skript `SECURITY_MODE=DEVELOPMENT` und `INFERENCE_MODE=mock` unabhängig von `.env`; das Backend bleibt auf Port 8000, weil der gepinnte Frontendtransport nur diesen Port akzeptiert. Sind Ports belegt, startet es nichts. Linux/macOS: `.venv/bin/python infrastructure/scripts/run_dev.py`.

Gleichwertig von Hand in zwei Terminals im Repository-Stamm:

```powershell
$env:SECURITY_MODE='DEVELOPMENT'
$env:INFERENCE_MODE='mock'
$env:OLLAMA_BASE_URL='http://localhost:11434'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload --no-access-log
```

```powershell
$projectRoot = (Get-Location).Path
$env:PYTHONPATH = $projectRoot
$env:BACKEND_URL='http://localhost:8000'
Push-Location frontend
..\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1
Pop-Location
```

Linux/macOS verwenden `.venv/bin/python` und vorangestellte Umgebungsvariablen, etwa `OLLAMA_BASE_URL=http://localhost:11434 .venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload --no-access-log`. Der Standardstore liegt nativ unter `tempfile.gettempdir()/thesishounds-demo/documents`; ein Store im Quellrepository wird abgewiesen. Das vollständige Streamlit-Theme liegt in `frontend/.streamlit/config.toml`; Docker kopiert es an den Arbeitsort.

## HPC-Modus: Modellaufrufe auf dem DHBW-Cluster

Oberfläche und Backend laufen auf dem eigenen Rechner. **Jeder** Modellaufruf nimmt
unverändert den Weg `AssessmentWorkflow` → `LLMGateway` → `VLLMProvider` an
`http://127.0.0.1:8001`. Hinter diesem Port steht ein SSH-Tunnel über `slurmfront`
zu einem vLLM-Job `th-serve` auf `epyc01` (eine A100 80 GB). Es gibt keinen zweiten
Modelltransport und keinen Mock-, lokalen oder externen Fallback. Ist der Cluster
nicht erreichbar, scheitert die KI-Prüfung sichtbar mit `REVIEW_MODEL_UNAVAILABLE`,
und die Oberfläche nennt den Grund.

**Die Serververbindung erlaubt keine Verarbeitung vertraulicher Arbeiten.** Es gelten
unverändert die Grenzen des [kontrollierten PUBLIC-Piloten](#kontrollierter-public-pilot):
nur registrierte synthetische oder geprüfte öffentliche PDF, ein echt freigegebenes
Modell, Human-First, explizite Freigabe und MANUAL_ONLY. Der Cluster ist keine
freigegebene Infrastruktur für `UNIVERSITY_SECURE`.

### So funktioniert es

1. **Vor dem Start** prüft `run_dev.py --inference hpc` VPN, SSH-Login, die gepinnten
   Hostschlüssel, Engine, Modell, die GPU-Partition (`hpc_run.py serve-check`) und ob
   Port 8001 frei ist. Fehlt etwas, startet nichts, und die Meldung nennt den nächsten
   Schritt.
2. **Auf Abruf:** Der GPU-Job startet erst beim ersten Modellaufruf oder per Knopf in
   der Oberfläche. Ablauf: Warteschlange → Prüfungen im Job (vLLM-Version, freier
   GPU-Speicher) → Prüfsummen des Modells → Laden → Tunnel → bereit. Bei freier GPU
   dauert das etwa zwei Minuten.
3. **Leerlauf:** Solange die App den Dienst nutzt, erneuert das Backend jede Minute eine
   Nutzungsmarke. Ohne Nutzung beendet sich der Job nach `HPC_IDLE_MINUTES` (Standard
   10) selbst, spätestens beim SLURM-Zeitlimit und beim Beenden von `run_dev.py`. Auch
   nach einem Absturz des eigenen Rechners bleibt die GPU so nicht belegt.
4. **Verbindungsabbruch** (VPN, WLAN): Das Backend baut nur den Tunnel zum laufenden Job
   neu auf, mit Wartezeiten von 2, 4, 8, 16 und 30 s. Dabei reicht es nie einen neuen Job
   ein. Ein gerade laufender Aufruf scheitert mit 503 und wird nicht umgeleitet. Gelingt
   kein Neuaufbau, zeigt die Statusanzeige `HPC_CONNECTION_LOST` mit der letzten
   Ursache. Der nächste Modellaufruf verbindet sich wieder, solange der Job läuft.

Schutzmaßnahmen: Hostschlüssel werden nur nach Bestätigung gepinnt
(`StrictHostKeyChecking=yes`, keine Passwortabfrage). vLLM lauscht ausschließlich auf
einem Unix-Socket in einem privaten Verzeichnis `/tmp/th-serve-<uid>-<job>` (0700) und
verlangt einen Schlüssel, den `run_dev.py` pro Sitzung neu erzeugt. Der Schlüssel
gelangt nur über SSH-stdin zum Cluster und wird vom Job nach dem Lesen gelöscht.
Prompts und Antworten werden nicht protokolliert. Zugangsdaten und Pilotkonfiguration
liegen außerhalb des Repositorys. Jeder Job hasht den Modellsnapshot vor dem Laden, und
der Provider vergleicht das Ergebnis mit dem freigegebenen Manifest.

Der Cluster verbietet dauerhaft laufende Serverprozesse. Der Modelldienst auf Abruf ist
mit dem Clusteradministrator abgestimmt (Details: [HPC](infrastructure/hpc.md#modelldienst-auf-abruf)).
Die A100 auf `epyc01` ist die einzige ihrer Art im Cluster und wird geteilt. Den Dienst
nach der Arbeit freigeben und nicht vorsorglich laufen lassen.

### Was jede Person braucht

| Baustein | Woher | Hinweis |
|---|---|---|
| Lehre-VPN und HPC-Konto | eigene Zugangsdaten, Passwort über die Kontoverwaltung | jede Person nutzt ihr eigenes Konto |
| SSH-Schlüssel und `hpc.env` | `hpc_run.py setup` (Schritt 2) | liegt außerhalb des Repositorys |
| Bestätigte Fingerprints von `slurmfront` und `epyc01` | Clusteradministrator | Stand 17.12.2026 sind sie noch nicht vom Administrator bestätigt |
| vLLM 0.34.0 und Qwen3-8B im **eigenen** Cluster-Home | eigene Installation (Schritt 4) | Das Projektverzeichnis im Home ist privat (0700); Installationen anderer sind nicht nutzbar |
| Pilotpaket: Konfigurationskopie mit Registry-Eintrag `qwen3_hpc`, Profil `pa1-hpc-pilot` und `qwen3-8b.sha256` | Freigabeverantwortliche Person des Projekts | absichtlich nicht im Repository; keine eigenen Freigaben anlegen |
| Registriertes synthetisches oder öffentliches Testdokument | [PUBLIC-Pilot](#kontrollierter-public-pilot) | außerhalb des Repositorys |

### Einmalige Einrichtung

1. **Fingerprints besorgen und Login-Knoten pinnen.** Die beiden ED25519-Fingerprints
   von `slurmfront` und `epyc01` beim Clusteradministrator erfragen, nicht aus einer
   Fehlermeldung oder einem eigenen Scan übernehmen. Mit dem Lehre-VPN verbinden, dann:

   ```powershell
   .\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py trust --fingerprint SHA256:<slurmfront>
   ```

   Beim ersten Aufruf fragt das Skript den HPC-Benutzernamen ab. Gespeichert wird in
   `~/.ssh/thesishounds_known_hosts`. Weicht der angebotene Schlüssel ab, speichert
   `trust` nichts und bricht ab. Alle Verbindungen nutzen `StrictHostKeyChecking=yes`;
   ohne diesen Schritt scheitert `setup`.

2. **HPC-Zugang einrichten.**

   ```powershell
   .\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py setup
   ```

   Das Skript fragt einmalig das Passwort ab und hinterlegt den SSH-Schlüssel
   `~/.ssh/thesishounds_hpc_ed25519`; danach gibt es keine Passwortabfragen mehr. Die
   Einstellungen landen in `%APPDATA%\ThesisHounds\hpc.env` (Linux/macOS:
   `$XDG_CONFIG_HOME/thesishounds/hpc.env`, abweichend: `THESISHOUNDS_HPC_CONFIG`). Wer
   schon HPC-Batchjobs genutzt hat, liest vorher
   [Umstieg für bestehende Batch-Nutzer](infrastructure/hpc.md#umstieg-für-bestehende-batch-nutzer).

3. **Rechenknoten pinnen.** Den Knotenschlüssel scannt `trust` über die bereits geprüfte
   Verbindung zum Login-Knoten:

   ```powershell
   .\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py trust --node epyc01 --fingerprint SHA256:<epyc01>
   ```

4. **Engine und Modell im eigenen Cluster-Home installieren.** Das lädt rund 16 GB
   herunter und geschieht nur nach Absprache im Team. ThesisHounds lädt selbst nie etwas.
   Auf `slurmfront` anmelden:

   ```powershell
   ssh -i $HOME\.ssh\thesishounds_hpc_ed25519 -o UserKnownHostsFile=$HOME\.ssh\thesishounds_known_hosts -o StrictHostKeyChecking=yes <benutzer>@slurmfront.ai.lehre.mosbach.dhbw.de
   ```

   Dort zuerst die Engine (geprüfte Kombination: vLLM 0.34.0, torch 2.14.0, Python 3.13):

   ```bash
   python3 -m venv ~/thesishounds/engines/vllm
   ~/thesishounds/engines/vllm/bin/pip install vllm==0.34.0
   ```

   Danach das Modell `Qwen/Qwen3-8B` in genau der freigegebenen Revision. Die Datei
   `qwen3-8b.sha256` aus dem Pilotpaket nach `~/thesishounds/models/` kopieren. Sie
   enthält je Datei des `serving_artifact` eine Zeile `<sha256>  <dateiname>`.

   ```bash
   REV=b968826d9c46dd6066d109eabc6255188de91218
   mkdir -p ~/thesishounds/models/qwen3-8b && cd ~/thesishounds/models/qwen3-8b
   while read -r sum file; do
     curl -fL --proto '=https' -o "$file" "https://huggingface.co/Qwen/Qwen3-8B/resolve/$REV/$file"
   done < ../qwen3-8b.sha256
   sha256sum -c ../qwen3-8b.sha256
   ```

   Im Modellverzeichnis dürfen **nur** die Dateien des Manifests liegen, ohne
   Prüfsummenliste, README, Cache-Ordner oder Symlinks. Sonst lehnt der Provider den
   Job mit `VLLM_ARTIFACT_NOT_ATTESTED` ab. `vllm --version` scheitert auf dem
   Login-Knoten, weil dort keine GPU ist; geprüft wird im Job. Zurück auf dem eigenen
   Rechner meldet `hpc_run.py serve-check`, ob Engine, Modell, Partition und Knotenschlüssel
   passen.

5. **Pilotpaket ablegen.** Die Konfigurationskopie in ein Verzeichnis außerhalb des
   Repositorys legen, zum Beispiel `C:\ThesisHoundsPilot\config`. Sie unterscheidet sich
   von `config/` so:
   - `models.yaml`: Eintrag `qwen3_hpc` mit `provider: vllm`,
     `approved_endpoint: http://127.0.0.1:8001`, `context_length: 32768` (passend zu
     `--max-model-len` des Jobs), vollständigem `serving_artifact` und echten Freigaben.
   - `policies.yaml`: `allowed_providers: [ollama, vllm]`.
   - `execution.yaml`: `max_parallel_model_calls: 1`, `sequential_model_loading: false`,
     `max_queued_model_calls: 4`, `model_queue_timeout_seconds: 300`.
   - Profil `pa1-hpc-pilot` (`EXPERIMENT`, nur für synthetische Tests freigegeben).

   Freigegebene Felder nicht ändern. `expected_digest` schließt `reviewed_by` und
   `reviewed_at` ein, und jede Änderung am Eintrag macht die Freigabe ungültig. Da die
   Prüfsummen nur von der Modellrevision abhängen, passt derselbe Eintrag für alle, die
   genau diese Revision installiert haben. Ein Testdokument wie im
   [PUBLIC-Pilot](#kontrollierter-public-pilot) beschrieben registrieren, zum Beispiel
   nach `C:\ThesisHoundsPilot\documents`.

6. **`serving.env` anlegen** unter `%APPDATA%\ThesisHounds\serving.env` (Linux/macOS:
   `$XDG_CONFIG_HOME/thesishounds/serving.env`, abweichend: `THESISHOUNDS_SERVING_ENV`).
   Nur diese Schlüssel sind erlaubt; andere werden abgewiesen:

   ```ini
   CONFIG_DIR=C:\ThesisHoundsPilot\config
   PILOT_MODEL_ID=qwen3_hpc
   PILOT_PROFILE_ID=pa1-hpc-pilot
   PILOT_DOCUMENT_DIR=C:\ThesisHoundsPilot\documents
   # optional, mit Standardwerten
   HPC_MODEL_PATH=~/thesishounds/models/qwen3-8b
   HPC_ENGINE_BIN=~/thesishounds/engines/vllm/bin/vllm
   HPC_TIME_LIMIT=02:00:00
   HPC_IDLE_MINUTES=10
   HPC_QUEUE_TIMEOUT_SECONDS=900
   HPC_STARTUP_TIMEOUT_SECONDS=900
   ```

   `HPC_TIME_LIMIT` darf höchstens `10:00:00` sein (Maximum der Partition).

### Täglicher Start

1. Mit dem Lehre-VPN verbinden.
2. Starten:

   ```powershell
   .\.venv\Scripts\python.exe infrastructure/scripts/run_dev.py --inference hpc --open
   ```

3. Optional vorwärmen, damit die erste Analyse nicht zwei Minuten wartet:
   **Technik & Verwaltung → HPC Batch → Modelldienst jetzt starten**. Ohne diesen
   Schritt startet der Job mit der ersten KI-Analyse.
4. Arbeiten. Die Seitenleiste zeigt den Zustand im Klartext: aus, Verbindung,
   Warteschlange (mit SLURM-Grund), Prüfungen, Prüfsummen, Laden, Tunnel, bereit,
   Neuverbindung oder Fehler mit Grund. Scheitert eine KI-Prüfung mit „Modelldienst
   nicht verfügbar“ oder einer Zeitüberschreitung, nennt auch die Fallansicht den
   aktuellen Fehlergrund.
5. Beenden: **Jetzt beenden (GPU freigeben)** oder `Strg+C` im Terminal. Beides beendet den
   Clusterjob. Gelingt das wegen eines VPN-Abbruchs nicht, sagt `run_dev.py` das. Der
   Job endet dann nach der Leerlaufzeit selbst, oder sofort mit `hpc_run.py serve-stop`.

Human-First: Solange eine Erstbewertung nicht freigegeben ist, zeigt die Oberfläche keine
Phasen, Zeiten oder Steuerknöpfe des Modelldienstes, nur Fehler. Die API lehnt `stop`
in dieser Zeit immer gleich ab (`HPC_SERVING_CONTROL_EMBARGOED`). So verrät sie nicht,
ob gerade eine KI-Prüfung läuft.

### Grenzen

- **GPU-Speicher:** Der Job verlangt vor dem Laden mindestens max(20 000 MiB, 65 % der
  Karte) freien Speicher, auf der A100 also 53 248 MiB. Auf `epyc01` belegt zeitweise ein
  fremder Dienst außerhalb von SLURM rund 34 GB; dann endet der Job mit
  `GPU_MEMORY_INSUFFICIENT`. Später erneut versuchen; das Budget wird dafür nicht gesenkt.
- **Parallelität:** Das Gateway lässt `max_parallel_model_calls` (1) Aufrufe gleichzeitig
  zu, vLLM bedient höchstens zwei Sequenzen.
- **Ein Job pro HPC-Konto:** Ein `th-serve`-Job aus einer früheren Sitzung wird vor dem
  Start ersetzt. Zwei gleichzeitige ThesisHounds-Instanzen mit **demselben** HPC-Konto
  beenden sich deshalb gegenseitig die Jobs. Jede Person nutzt ihr eigenes Konto.
- **Zeitlimits:** Warteschlange `HPC_QUEUE_TIMEOUT_SECONDS`, Start und Laden
  `HPC_STARTUP_TIMEOUT_SECONDS`, Jobdauer `HPC_TIME_LIMIT`. Der Laufzeit-Timeout des
  Workflows (`run_timeout_seconds`, 3600 s) schließt die Startzeit des Jobs ein. Endet
  er während des Starts, zeigt der Status „Start abgebrochen“. Ein bereits angelaufener
  Job wird beim nächsten Aufruf weiterverwendet oder endet nach Leerlauf.
- **Ergebnisqualität:** Die Pipeline ist technisch abgenommen. Die fachliche Qualität der
  Befunde von Qwen3-8B ist nicht belegt (siehe [Validierung](validation.md)).

### Fehlerbehebung

| Meldung oder Code | Bedeutung | Abhilfe |
|---|---|---|
| `slurmfront ist nicht erreichbar` | kein VPN oder kein Netz | Lehre-VPN verbinden, neu starten |
| `Port belegt: 8001` / `HPC_PORT_BUSY` | anderer Tunnel oder Dienst auf 8001 | alten `ssh`- oder vLLM-Prozess beenden |
| `kein bestätigter Hostschlüssel` / `HPC_NODE_HOST_KEY` | Fingerprint nicht gepinnt | Schritt 1 bzw. 3 (`trust`, ggf. `--node epyc01`) |
| `Hostschlüssel … geändert` / `HPC_HOST_KEY_CHANGED` | Schlüssel weicht vom gepinnten ab | **nicht** fortfahren, Administrator fragen |
| `ENGINE_MISSING`, `MODEL_MISSING` | Installation fehlt im eigenen Home | Schritt 4 |
| `VLLM_ARTIFACT_NOT_ATTESTED` | Modellverzeichnis weicht vom Manifest ab | Zusatzdateien entfernen, `sha256sum -c` prüfen |
| `GPU_MEMORY_INSUFFICIENT` | GPU durch fremden Dienst belegt | später erneut versuchen, Joblog nennt die Werte |
| `HPC_QUEUE_TIMEOUT` | GPU in der Wartefrist nicht frei | später erneut versuchen |
| `HPC_CONNECTION_LOST` | Tunnel nach fünf Versuchen nicht wiederhergestellt | VPN prüfen; nächster Aufruf verbindet neu |
| `HPC_SERVING_IN_USE` | Stop während einer laufenden KI-Prüfung | Prüfung abwarten |
| `ENGINE_EXITED`, `STARTUP_TIMEOUT` | vLLM-Start gescheitert | `~/thesishounds/serve/vllm-<job>.log` auf dem Cluster lesen |

Einzelschritte von Hand (`--json` für maschinenlesbare Ausgabe): `hpc_run.py serve-check`,
`serve-status` und `serve-stop`. `serve-start` erwartet den Sitzungsschlüssel in
`TH_VLLM_API_KEY` und dient nur der Diagnose. Alle Befehle und Jobzustände:
[HPC: Modelldienst auf Abruf](infrastructure/hpc.md#modelldienst-auf-abruf).

## Kontrollierter PUBLIC-Pilot

Dies ist eine Testgrenze, keine Freigabe echter vertraulicher Arbeiten. Erforderlich:

1. Tatsächlich überprüftes PA1-/DS-KI-`EXPERIMENT`-Profil statt bloßer Umbenennung
   des Beispielkatalogs; Herkunft, Reviewer und Zeitpunkt müssen belegt sein.
2. Modellartefakte mit vollständigem `expected_digest`, tatsächlicher installierter
   Übereinstimmung und Modell-/Lizenz-/Sicherheitsfreigabe. Die ausgelieferte Registry
   erfüllt dies nicht. Keine fingierten Approvals übernehmen.
3. Öffentliche oder synthetische PDF außerhalb des Repositorys; unabhängiger
   Herkunftsbeleg als `PilotApproval` mit `kind` (`SYNTHETIC` oder `REVIEWED_PUBLIC`),
   `reviewed_by`, `reviewed_at` und `provenance`. Aktive Inhalte/Sperrvermerke werden abgewiesen.
4. Registrieren mit dem vorhandenen Offline-CLI; Pfade sind zu ersetzende lokale Beispiele:

```powershell
$env:PYTHONPATH='backend'
.venv\Scripts\python.exe -m app.services.document_store C:\ReviewedPublicData\sample.pdf --store C:\ApprovedPublicPilot --approval C:\ReviewedPublicData\approval.json
```

Nativ benötigt der bestehende Settings-Vertrag `INFERENCE_MODE=local_pilot`,
`PILOT_MODEL_ID`, `PILOT_PROFILE_ID`, `PILOT_DOCUMENT_DIR` und den passenden
Loopback-Ollama-Endpunkt. `PILOT_ARCHITECTURE=A` oder `E`; E braucht zusätzlich
`PILOT_VERIFIER_MODEL_ID`. Ein echter lokaler Ollama-Prozess muss dann laufen.
Nach Konfiguration in derselben Umgebung neu starten und ausschließlich die
registrierte Datei auswählen. Legacy-Runs sind in diesem Modus gesperrt.

**Die ausgelieferte Basis-Compose-Datei reicht diese Pilotvariablen nicht durch.**
Eine Änderung nur in der Host-`.env` aktiviert dort keinen Pilot. Für einen
Ollama-Containerpilot gibt es keinen ausgelieferten Override; er benötigt eine
überprüfte Betreiberkonfiguration einschließlich schreibgeschützter externer
Katalog-/PDF-Mounts. CLI-/Test-Erfolg ersetzt keine organisatorische Freigabe.

Der optionale vLLM-Pilot (`LOCAL_INFERENCE_PROVIDER=vllm`) ist dagegen als eigener
Stack `compose.vllm.yaml` ausgeliefert. Er setzt `local_pilot`, Architektur A und
schreibgeschützte externe Konfigurations-, Modell- und Dokumentverzeichnisse. Die
Konfigurationskopie muss vLLM in `policies.yaml` erlauben,
`sequential_model_loading: false` setzen und ein vollständig geprüftes
`serving_artifact` enthalten; die mitgelieferte `config/` erfüllt das absichtlich
nicht. Nativ sind nur `http://localhost:8001` bzw. `127.0.0.1`/`::1` auf Port 8001
zulässig; der Schlüssel `VLLM_AUTH_TOKEN` muss mindestens 16 Zeichen haben.
Anleitung und offene Abnahmen: [vLLM](infrastructure/vllm.md).

Der optionale Magnitude-Pilot (`LOCAL_INFERENCE_PROVIDER=magnitude`) wird separat
mit `compose.magnitude.yaml` gestartet. Er benötigt dieselben PUBLIC-/Profilgrenzen,
ein geprüftes einzelnes GGUF, exakte Modell-ID, gepinntes offizielles Image und
saubere vorab erzeugte Seedkonfiguration. Residentes Modell, Architektur A und
höchstens ein Modellaufruf gleichzeitig; zunächst CPU ohne GPU-Geräte. In der
externen Konfiguration `magnitude` ausdrücklich erlauben und sequenzielles Entladen
deaktivieren. Anleitung: [Magnitude](infrastructure/magnitude.md).

## Vorbereitung eines DHBW-Servers

Ein freigegebener Linux-Server kann denselben Stack mit konfigurierten CPU-/RAM- und optional GPU-Limits betreiben. Voraussetzung sind ein genehmigter Docker-Host, zugriffsbeschränktes Checkout, kontrollierte Modellbeschaffung und freigegebene Modelllizenzen. Anwendung und Modell-Volume auf dem Server bereitstellen; danach den normalen internen Stack ohne Build-/Pull-Zugriff starten. Kein Kubernetes und keine Cloud-Infrastruktur erforderlich.

Den Frontend-Port zunächst auf Server-Loopback belassen. Berechtigte Entwickler können einen SSH-Tunnel verwenden: `ssh -N -L 8501:127.0.0.1:8501 user@dhbw-server`. Ein geteilter Mehrbenutzerzugang benötigt vorher Authentifizierung, Rollen, TLS und eine fachlich-organisatorische Betriebsfreigabe; diese sind nicht vorgetäuscht implementiert.

**Genau einen Backend-Prozess verwenden.** Keine zusätzlichen Uvicorn-Worker oder Backend-Replikate starten: Registry, Abbruch und Human-Freigaben liegen nur im jeweiligen Prozess. Neustarts/Updates im Team abstimmen, weil flüchtige Ergebnisse verloren gehen. Ein institutioneller Betriebsdienst kann später Compose-Start/Stop übernehmen; externe Zugriffe dürfen dabei nicht ungeprüft geöffnet werden.

## Fehlerbehebung und Offline-Abnahme

| Problem | Abhilfe |
| --- | --- |
| Modell fehlt | `docker compose exec ollama ollama list` und `/models/status` vergleichen; Registry und Bereitstellung prüfen. |
| Lauf FAILED bei Schemafehler | Kleine lokale Modelle können ungültige AgentSpecs erzeugen. Run-Fehler prüfen; Limits nicht pauschal aufheben. Modell-/Promptkompatibilität mit synthetischen Daten testen. |
| Kontextbudget überschritten | Aufgaben/Kriterien verkürzen oder registrierten Modellkontext kontrolliert erhöhen; Speicherbedarf berücksichtigen. |
| Budget erreicht | Modellaufrufe und reservierte Tokens im Run prüfen. Bewusstes Anpassen in `execution.yaml`; nicht automatisch nach außen ausweichen. |
| Review fehlt | Unabhängiges lokales Review-Modell prüfen. `MISSING` bleibt sichtbar und darf nicht als Zustimmung interpretiert werden. |
| Keine VRAM-Daten | Nicht verfügbare Messungen bleiben unbekannt/null. Ein tatsächlich gemeldeter Wert 0 ist davon getrennt; Mockwerte belegen keine reale GPU. |
| RAM/OOM oder Zeitlimit | Containergrenzen, Docker-Desktop-RAM, Modellgröße und sequentielles Laden prüfen; CPU kann lange dauern. |
| Lauf verschwunden | Backend-Neustart oder Aufbewahrungs-/Kapazitätsbereinigung; diese Version hat keine dauerhafte Run-Datenbank. |
| Port belegt | `FRONTEND_PORT` anpassen, `up -d` ausführen und Browser-Port ändern. |

Offline-Abnahme: Bereitstellung vollständig abschließen, `docker compose down` ausführen, Internet trennen, mit `--no-build --pull never --wait` starten und `smoke.py --analysis --mode D` ausführen. Dashboard und Browser-Netzwerkrequests prüfen. Dann Container neu erstellen, Modell-Digests vergleichen und Analyse erneut ausführen. Der Mockstandard beweist dabei keine reale Inferenz. Diese muss nach den obigen Pilotvoraussetzungen gesondert mit dem freigegebenen lokalen Provider nachgewiesen werden. Backendbewertungen bleiben absichtlich flüchtig.

Abhängigkeiten kontrolliert über direkte Pins ändern und mit `uv==0.13.10` auflösen:

```bash
uv pip compile backend/requirements.txt --python-version 3.12 --universal --generate-hashes --output-file backend/requirements.lock
uv pip compile frontend/requirements.txt --python-version 3.12 --universal --generate-hashes --output-file frontend/requirements.lock
uv pip compile requirements-dev.txt --python-version 3.12 --universal --generate-hashes --output-file requirements-dev.lock
uv pip compile requirements-security.txt --python-version 3.12 --universal --generate-hashes --output-file requirements-security.lock
```

`requirements-security.lock` enthält nur die CI-Scanner (Bandit, pip-audit) und bleibt
bewusst getrennt von der geprüften Anwendungsumgebung.

Danach Entwicklungsinstallation, Tests, Images und echte Smoke-Tests aktualisieren. Dockerbasisimages verwenden konkrete Tags; Drittanbieter-Actions im Workflow sind dagegen auf Commit-SHAs gepinnt. Release-/Paketversionen ersetzen keine Herkunfts- und Freigabeprüfung.
