# HPC-Cluster der DHBW Mosbach (Batch-Jobs)

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Betriebshinweis: Die aktuellen Kriterien-/Formularverbesserungen ändern keine Engine-, GPU- oder Clusterfreigabe. Die unten dokumentierte Konfiguration bleibt von echter Zielhost- und Modellabnahme getrennt.
<!-- /documentation-review -->

Stand **17.12.2026**. `infrastructure/scripts/hpc_run.py` führt Batch-Jobs auf dem
SLURM-Cluster aus. Grundlage ist die HPC-Doku (GitLab-Wiki `auch/hpc-doku`).
Der Cluster verbietet dauerhaft laufende Server-Prozesse. Das Werkzeug startet nur
Jobs, die sich selbst beenden (Benchmarks, Auswertungen, Inferenz-Batches). Bei
`infer` läuft eine Engine ausschließlich während des Jobs auf Loopback. Der
[Modelldienst auf Abruf](#modelldienst-auf-abruf) ist ein mit dem
Clusteradministrator abgestimmter, zeitlich begrenzter Job: Er startet beim ersten
Modellaufruf und endet nach Leerlauf oder Zeitlimit. Ein App-Server oder dauerhaft
erreichbarer Inferenzdienst wird nicht eingerichtet.

## App-Oberfläche (empfohlen)

Jobs können direkt im Browser eingereicht und verfolgt werden:
**Technik & Verwaltung → HPC Batch**.

Das Backend verwaltet jeden Job als asynchronen Task (`HPCJobService`). Status,
Log-Tail und geparste Ergebnisse (`results.jsonl`, `summary.json`) sind live
abrufbar. Die REST-API unter `/api/v1/hpc/jobs` ist über die Swagger-UI
(`/docs`) dokumentiert.

**Voraussetzung:** Einmalig `hpc_run.py setup` ausführen (siehe unten), damit
`hpc.env` mit Benutzername und SSH-Key außerhalb des Repositorys angelegt ist. Ohne diese Datei zeigt
die Seite eine Einrichtungswarnung statt des Formulars.

**Jobzustände:** `PENDING → CONNECTING → UPLOADING → SUBMITTED → RUNNING → COMPLETED`
(bei Fehler: `FAILED`, bei Abbruch: `CANCELLED`).

## Einmalig von Hand

1. Lehre-VPN einrichten ([Anleitung](https://www.mosbach.dhbw.de/mosbach/it-service/neuer-vpn-zugang/)).
2. HPC-Passwort setzen: <https://vecna.ai.lehre.mosbach.dhbw.de:8443/realms/HPC/account>
   (im VPN, ggf. „Passwort vergessen?“).
3. Login-Knoten pinnen, **bevor** `setup` läuft. Alle Verbindungen nutzen
   `StrictHostKeyChecking=yes`; ohne gepinnten Schlüssel bricht jede Verbindung ab. Den
   ED25519-Fingerprint vorher beim Administrator bestätigen lassen:
   `.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py trust --fingerprint SHA256:…`
   Gespeichert wird in `~/.ssh/thesishounds_known_hosts`. Ein abweichender Schlüssel
   wird abgewiesen, nichts wird still akzeptiert.
4. `make hpc-setup` bzw. ohne make:
   `.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py setup`
   fragt Benutzername (gespeichert in `%APPDATA%\ThesisHounds\hpc.env` bzw.
   `$XDG_CONFIG_HOME/thesishounds/hpc.env`, abweichend `THESISHOUNDS_HPC_CONFIG`)
   und **einmal** das Passwort ab. Danach ist ein eigener SSH-Key
   (`~/.ssh/thesishounds_hpc_ed25519`) hinterlegt.
5. Nur für den [Modelldienst auf Abruf](#modelldienst-auf-abruf): Rechenknoten pinnen,
   gescannt über den Login-Knoten:
   `hpc_run.py trust --node epyc01 --fingerprint SHA256:…`

Schritt 4 erledigt `run` bei Bedarf auch selbst, wenn es in einem Terminal läuft.

### Umstieg für bestehende Batch-Nutzer

Seit Einführung des HPC-Modus (Dezember 2026) gilt für alle, die `hpc_run.py` schon
vorher genutzt haben:

- **Hostschlüssel:** Früher wurde der Schlüssel von `slurmfront` beim ersten Kontakt
  still übernommen (`accept-new`, in `~/.ssh/known_hosts`). Jetzt nutzt das Werkzeug eine
  eigene Datei `~/.ssh/thesishounds_known_hosts` mit `StrictHostKeyChecking=yes`. Bis
  Schritt 3 ausgeführt ist, scheitern `run`, `infer` und `setup` mit dem Hinweis
  „kein bestätigter Hostschlüssel“.
- **Konfiguration:** `.env.hpc` im Checkout wird nur noch gelesen, solange die neue
  Datei fehlt. Zum Umziehen `HPC_USER` (und ggf. `HPC_HOST`, `HPC_REMOTE_DIR`,
  `HPC_SSH_KEY`) nach `%APPDATA%\ThesisHounds\hpc.env` übertragen und `.env.hpc`
  löschen. Schlüssel- und Hostschlüsseldateien im Repository werden abgewiesen.
- Der SSH-Key `~/.ssh/thesishounds_hpc_ed25519` bleibt gültig; `setup` muss nicht neu
  laufen.

## Job per CLI starten

```powershell
# Standard: Hardware-Inventur des Rechenknotens (Smoke-Test)
.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py run

# Eigener Befehl auf der A100, 2 Stunden
.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py run --gpu a100 --time 02:00:00 -- python mein_skript.py

# mit make
make hpc-run GPU=v100 CMD="python mein_skript.py"
```

| `--gpu` | SLURM-Parameter | Maschine |
|---|---|---|
| `none` | – | Standardpartition |
| `v100` | `--gres=gpu:tesla:1` | volta01 |
| `v100x4` | `--gres=gpu:tesla:4` | volta01 |
| `a100` | `--partition=amdcpu --gres=gpu:nvidia_a100_80gb_pcie:1` | epyc01 |

Weitere Optionen: `--cpus` (Standard 4), `--mem` (16G), `--time` (01:00:00),
`--keep-remote` (Code-Kopie auf dem Cluster behalten).

## KI-Batch-Inferenz (`infer`)

`--engine ollama|vllm|magnitude` wählt die Engine (Standard: Ollama). Diese CLI ist
vom App-Gateway getrennt: Sie verschiebt keine Browser-Bewertungen oder Embeddings
automatisch auf den Cluster. Ohne `--prompts` verwenden alle Engines dieselben
synthetischen Benchmarkfälle, den App-Systemprompt und das `AIObservation`-Schema.
Das macht die Eingaben vergleichbar, bestätigt aber keine inhaltliche Qualität.

### Ollama

```powershell
# Standard: qwen3:8b auf der A100, synthetische Fälle aus dem Modellbenchmark
python infrastructure/scripts/hpc_run.py infer

# Mehrere Modelle, 3 Wiederholungen, V100
python infrastructure/scripts/hpc_run.py infer --models qwen3:8b mistral:7b --repeats 3 --gpu v100

# Eigene Prompts (JSONL, nur synthetische oder öffentliche Texte)
python infrastructure/scripts/hpc_run.py infer --prompts evaluation/prompts.jsonl
```

Der Job (`infrastructure/scripts/hpc_ollama_batch.sh`) startet Ollama **nur für seine
Laufzeit** und nur auf `127.0.0.1` des Rechenknotens, arbeitet alle Prompts ab und beendet
Ollama danach. Es entsteht kein dauerhafter oder von außen erreichbarer Server.

- Ollama 0.40.18 (dieselbe Version wie im Docker-Stack) wird beim ersten Lauf nach
  `~/thesishounds/ollama/` geladen und per SHA-256 geprüft; Modelle landen in
  `~/thesishounds/ollama/models/`. Folgeläufe nutzen den Cache.
- Standard-Prompts sind die synthetischen Fälle aus `app.evaluation.model_benchmark`
  mit dem Systemprompt der App; Antworten werden gegen das `AIObservation`-Schema geprüft.
- Eigene Prompt-Datei: eine JSON-Zeile pro Prompt mit `id` und `prompt` (optional
  `system`) oder `messages`. Sie muss im Projekt liegen und darf nicht ignoriert sein.
  Achtung: `*.jsonl` ist standardmäßig ignoriert. Für ausschließlich öffentliche oder
  synthetische Fixtures eine enge Ausnahme wie `!evaluation/prompts.jsonl` in
  `.gitignore` ergänzen. Vertrauliche Dateien nicht freigeben.
- Ergebnisse in `reports/hpc/<lauf-id>/output/`: `results.jsonl` (jede Antwort mit
  Zeiten), `summary.json` (Fehler, Schema-Quote, Latenz, Tokens/s, VRAM je Modell) und
  `ollama.log` (zeigt, ob die GPU genutzt wurde).

Standard: `--gpu a100 --time 01:00:00 --cpus 8 --mem 32G`.

### vLLM und Magnitude (native Clusterinstallation)

`hpc_native_batch.py` nutzt eine **vorab separat installierte** Engine auf dem Cluster.
Es lädt keine Modelle, Container oder Enginepakete herunter und verändert nicht die
Backend-Umgebung aus `requirements.lock`. `--engine-bin`, `--model-path` und
`--seed-config` sind **Clusterpfade**, absolut oder mit `~/`, keine Windows-Pfade.
Diese Dateien werden nicht vom Arbeitsrechner hochgeladen. Beispielpfade und IDs
in den Befehlen müssen durch die tatsächliche Installation ersetzt werden.

```powershell
# vLLM: vorinstallierte Version 0.34.0, vollständiger geprüfter Safetensors-Snapshot
python infrastructure/scripts/hpc_run.py infer --engine vllm --models qwen3-hpc --engine-bin ~/thesishounds/engines/vllm/bin/vllm --model-path ~/thesishounds/models/qwen3-8b --gpu a100

# Magnitude: vorinstallierte Version 0.3.8, exakte ID aus der Modellliste
python infrastructure/scripts/hpc_run.py infer --engine magnitude --models MODELL_ID --engine-bin ~/thesishounds/engines/magnitude/bin/magnitude --seed-config ~/thesishounds/magnitude/config.json --gpu none

# make: dieselben Engineoptionen über EXTRA weitergeben
make hpc-infer ENGINE=vllm MODELS=qwen3-hpc EXTRA="--engine-bin ~/thesishounds/engines/vllm/bin/vllm --model-path ~/thesishounds/models/qwen3-8b"
```

- Native Engines benötigen genau eine explizite Modell-ID pro Job. Ollama kann
  weiterhin mehrere Modelle nacheinander ausführen. `--repeats`, `--prompts`,
  `--time`, `--cpus` und `--mem` gelten für alle Engines.
- vLLM verwendet ein begrenztes Ein-GPU-Profil auf der A100 (FP16, 8192 Kontext,
  maximal zwei Sequenzen, 65 % GPU-Speicherziel, kein Prefixcache, kein Remote-Code).
  Die Engineinstallation muss zur CUDA-/Treiberumgebung des Rechenknotens passen.
  Das Modellverzeichnis benötigt unter anderem `config.json`, Safetensors-Gewichte,
  Tokenizer und Chat-Template. Der Alias aus `--models` wird als `served-model-name` gesetzt.
- Magnitude benötigt eine saubere, über das offizielle CLI provisionierte
  `config.json`, deren Modellpfade auf tatsächlich vorhandene Clusterartefakte zeigen.
  Einrichtung und Modellregistrierung beschreibt [Magnitude](magnitude.md).
  Keine Cloudprovider, weiteren Modelle, externen Drafter oder Zugangsdaten übernehmen.
  Der Job kopiert nur diese Seeddatei in ein temporäres Home, deaktiviert Updates und
  Netzwerkfreigabe und prüft die exakte Modell-ID über `/inference/v1/models`.
  Modellverwaltung bleibt Aufgabe des offiziellen CLI; es wird kein Schema erfunden.
- Magnitude verwendet den festen Loopback-Port 10100. Ein belegter Port oder ein
  weiterer Magnitude-Batch desselben Nutzers auf demselben Knoten führt zu einem
  eindeutigen Fehler, statt einen fremden Dienst zu verwenden. `--gpu none` eignet
  sich für CPU-Tests. Mit `--gpu a100` wird die GPU zugewiesen; ob Magnitude sie nutzt,
  muss die native Engineinstallation samt Hardwarekonfiguration nachweisen. Der
  CPU-Docker-Stack aus `compose.magnitude.yaml` wird hierfür nicht verwendet.
  Die knotenbezogene Sperrdatei liegt im Benutzerverzeichnis unter
  `~/.cache/thesishounds/hpc-locks/`, nicht im gemeinsam beschreibbaren `/tmp`.
- `--startup-timeout` setzt für native Engines die Startfrist (Standard 600 s,
  maximal 3600 s). Nach Bereitschaft wird die Modell-ID geprüft, dann beginnt der
  Batch. Fehler, Abbruch und normale Beendigung räumen die Engine-Prozessgruppe auf.
  SLURM bleibt für die abschließende Jobbereinigung verantwortlich.
- `output/engine.json` nennt Engine, geprüfte CLI-Version, Modell und Loopback-URL.
  `output/vllm.log` bzw. `output/magnitude.log` helfen bei Startfehlern. Temporäre
  Zustandsdaten und Caches werden nach dem Job entfernt; Modellartefakte bleiben erhalten.
- `results.jsonl` und `summary.json` enthalten bei allen Engines das Feld `engine`.
  Ollama-Zeiten werden wie bisher normalisiert; native Usage und vorhandene Magnitude-
  Zeitwerte werden übernommen. Ladezeit, Tokens/s und VRAM bleiben ohne Messquelle
  `null`. Keine erfundenen GPU- oder Durchsatzmessungen.
- Ein einzelner Aufruffehler, Schemafehler oder eine abgeschnittene Antwort lässt den
  Batch mit Exit-Code 1 enden. Die übrigen Fälle werden weiter bearbeitet und die
  Teilergebnisse heruntergeladen. Eigene Prompts ohne Schema werden nicht gegen
  `AIObservation` geprüft.

Die Implementierung und HTTP-Verträge sind lokal testbar; **reale Engine-, GPU- und
Clusterabnahme bleiben offen**. Der HPC-Batch vergibt keine App-/Produktionsfreigaben.
API-Grundlagen: [vLLM-Chat-Protokoll 0.34.0](https://github.com/vllm-project/vllm/blob/v0.34.0/vllm/entrypoints/openai/chat_completion/protocol.py),
[Magnitude-Endpunkte](https://docs.magnitude.dev/api/endpoints),
[Magnitude-Konfiguration](https://docs.magnitude.dev/reference/configuration-file) und
[Magnitude-CLI](https://docs.magnitude.dev/reference).

Lokale Prüfungen: `pytest tests/unit/test_hpc_run.py tests/unit/test_hpc_batch_inference.py
tests/unit/test_hpc_native_batch.py tests/integration/test_hpc_native_http.py`.
Unter Linux prüft zusätzlich
`python -m unittest discover -s tests/integration -p test_hpc_native_lifecycle.py -v`
die tatsächliche Prozessbereinigung bei Erfolg, Fehler, Zeitüberschreitung und SIGTERM
sowie Magnitude-Portkonflikte mit synthetischen Engines, ohne Modelle oder GPU.

## Modelldienst auf Abruf

Für den [HPC-Modus](../setup.md#hpc-modus-modellaufrufe-auf-dem-dhbw-cluster) der App.
Das Backend steuert die Befehle selbst; von Hand dienen sie der Diagnose.

| Befehl | Wirkung |
|---|---|
| `serve-check` | Login, vLLM 0.34.0, Modellsnapshot, GPU-Partition und gepinnte Knoten prüfen |
| `serve-start --model-name <alias>` | Job `th-serve` einreichen (Schlüssel aus `TH_VLLM_API_KEY`), sofern keiner läuft |
| `serve-status` | Jobzustand, letzter Statuseintrag mit Grund und Prüfsummenergebnis |
| `serve-lease --job <id>` | Nutzung melden, verlängert die Leerlauffrist |
| `serve-stop` | eigene `th-serve`-Jobs per `scancel` beenden |
| `serve-tunnel --node <knoten> --socket <pfad>` | Tunnel `127.0.0.1:8001` → Socket im Vordergrund |

Ablauf im Job (`infrastructure/scripts/hpc_vllm_serve.sh`, `umask 077`):

1. Sitzungsschlüssel lesen und löschen; Engine, Modellpfad, `curl` und `python3` prüfen.
2. vLLM-Version exakt 0.34.0 und `--uds`-Unterstützung prüfen.
3. `nvidia-smi`: Mindestens max(`--min-free-mib`, 65 % der Karte) müssen frei sein.
   Freier, gesamter und benötigter Speicher stehen im Joblog `job-<job>.log`. Auf
   `epyc01` läuft zeitweise ein fremder Ollama-Dienst außerhalb von SLURM (am 16. und
   17.12.2026 33,8 GB belegt, 47 333 MiB frei); der Job endet dann mit
   `GPU_MEMORY_INSUFFICIENT`. Das Budget wird dafür nicht gesenkt; später erneut starten
   oder mit dem Administrator klären.
4. SHA-256 aller Snapshotdateien berechnen (Symlinks abgewiesen). Das Backend vergleicht
   das Ergebnis mit dem freigegebenen `serving_artifact`.
5. vLLM mit leerer Umgebung (`env -i`), dem Schlüssel nur über `VLLM_API_KEY` und dem
   Socket in `/tmp/th-serve-<uid>-<job>` (0700) starten; Bereitschaft über `/v1/models`.
   Profil wie bei `infer`, aber `--max-model-len 32768` (`hpc_serve.HPC_MAX_MODEL_LEN`,
   natives Fenster von Qwen3-8B): Das Gateway reserviert ein Token pro Promptbyte, und
   schon eine zweiseitige PA überschreitet 8192. Der Registry-Eintrag nutzt denselben Wert
   als `context_length`.
   `VLLM_USE_FLASHINFER_SAMPLER=0` verhindert Kernel-Kompilierung zur Laufzeit. Auf
   `epyc01` passen nvcc und CUDA-Header des Pakets nicht zusammen, und der Start scheiterte
   vorher mit `ENGINE_EXITED`.
6. Ein Wächter beendet den Job, wenn die Nutzungsmarke `HPC_IDLE_MINUTES` lang
   unverändert bleibt. Beim Ende werden Engine, Socketverzeichnis, Schlüssel und Marke
   entfernt.

Zustände und Gründe stehen in `~/thesishounds/serve/state-<job>.json`, das Engine-Log
liegt in `vllm-<job>.log` (beide 0600, nach einem Tag gelöscht). Mögliche Gründe:
`KEY_MISSING`, `ENGINE_MISSING`, `MODEL_PATH_INVALID`, `MODEL_MISSING`, `CURL_MISSING`,
`PYTHON_MISSING`, `RUN_DIR_FAILED`, `ENGINE_VERSION_MISMATCH`, `ENGINE_UDS_UNSUPPORTED`,
`GPU_NOT_VISIBLE`, `GPU_MEMORY_INSUFFICIENT`, `ATTESTATION_FAILED`, `ENGINE_EXITED`,
`STARTUP_TIMEOUT`, `IDLE_TIMEOUT`, `TIME_LIMIT_OR_CANCELLED`. Die Oberfläche zeigt
jeweils den deutschen Text aus `hpc_serve.REASONS`.

Verhalten des Backends (`backend/app/services/hpc_serving.py`):

- **Nutzungsmarke:** `serve-lease` jede Minute, solange ein Lauf den Dienst hält oder der
  letzte Aufruf jünger als `HPC_IDLE_MINUTES` ist. Danach `scancel`; ohne Backend endet
  der Job über die Marke selbst.
- **Neuverbindung:** Stirbt der Tunnel, öffnet der Wächter ihn zum **laufenden** Job neu
  (Wartezeiten 2, 4, 8, 16, 30 s) und reicht dabei nie einen neuen Job ein. Ist der Job
  inzwischen beendet, wechselt der Status mit dessen Grund auf „aus“. Nach fünf
  gescheiterten Versuchen: `HPC_CONNECTION_LOST` mit der letzten Ursache.
- **Abbruch beim Start:** Endet der Workflow-Timeout oder wird der Vorstart abgebrochen,
  während der Job wartet oder lädt, steht der Status auf „Start abgebrochen“. Der
  nächste Aufruf übernimmt den Job; sonst zieht der Wächter ihn nach der Leerlaufzeit
  zurück.
- **Stop aus der Oberfläche:** Zieht auch einen wartenden Vorstart zurück. Während einer
  laufenden KI-Prüfung: `HPC_SERVING_IN_USE`. Während einer unveröffentlichten
  Erstbewertung immer `HPC_SERVING_CONTROL_EMBARGOED`.
- **Ein Job pro Konto:** Ein fremder `th-serve`-Job desselben Kontos (frühere Sitzung,
  zweite Instanz) wird ersetzt. Zwei gleichzeitige Instanzen mit demselben HPC-Konto
  verdrängen sich gegenseitig.

`serve-tunnel` von Hand in PowerShell aufrufen, nicht in Git Bash: Git Bash schreibt das
Argument `--socket /tmp/...` in einen Windows-Pfad um, und der Befehl lehnt ihn ab. Das
Backend ist davon nicht betroffen.

## Ablauf

1. Erreichbarkeit von `slurmfront` prüfen (sonst Hinweis auf das VPN).
2. Dateien per `git ls-files --cached --others --exclude-standard` sammeln. `.gitignore`
   hält PDFs, Daten und Berichte fern; `.env*` außer `.env.example` wird zusätzlich
   immer ausgeschlossen. Grenze: 300 MB.
3. Hochladen nach `~/thesishounds/runs/<lauf-id>/code`.
4. Python 3.12 über `uv` im NFS-Home einrichten und `backend/requirements.lock`
   mit Hash-Prüfung installieren. Die Umgebung wird nur neu gebaut, wenn sich
   die Lock-Datei ändert.
5. `sbatch` abschicken und alle 20 s den Status abfragen.
6. Logs, `exitcode` und Ergebnisse nach `reports/hpc/<lauf-id>/` laden und die
   Code-Kopie auf dem Cluster löschen.

Im Job gilt: Arbeitsverzeichnis ist der Projektordner, Ergebnisse gehören nach
`$TH_OUTPUT_DIR` (oder `reports/`), beide werden heruntergeladen.

## Fehlermeldungen

Jeder Fehler endet mit `[FEHLER] …`, einem Hinweis, was zu tun ist, einer
Desktop-Benachrichtigung und einem Exit-Code ungleich 0:

| Exit-Code | Bedeutung |
|---|---|
| 0 | Job erfolgreich |
| 1 | Job fehlgeschlagen (Exit-Code, Zeitlimit, Speicher, Abbruch); letzte Log-Zeilen werden angezeigt |
| 2 | Einrichtung/Verbindung fehlgeschlagen (VPN, Login, Upload, Python-Umgebung, sbatch) |

Bei `infer` meldet der Job zusätzlich 30–34 (Ollama-Download, Prüfsumme, Entpacken,
Serverstart, Modell-Download); `hpc_run.py` übersetzt sie in eine Meldung mit Hinweis.
Code 35 bezeichnet eine fehlende/ungeeignete native Installation, ungültige
Modellkonfiguration, einen belegten Port oder einen fehlgeschlagenen Engine-Start.

Bricht die Verbindung während des Wartens ab, läuft der Job weiter. Ergebnisse holen:
`hpc_run.py fetch <lauf-id>`. `Strg+C` während des Wartens stoppt den Job per `scancel`.

## Grenzen

- Keine vertraulichen Arbeiten hochladen: Der Cluster ist keine freigegebene
  Infrastruktur für `UNIVERSITY_SECURE`.
- Podman-Jobs und Server-Prozesse brauchen eine Absprache mit dem Administrator. Für
  den Modelldienst auf Abruf liegt sie vor; andere dauerhafte Dienste sind nicht abgedeckt.
- Ob SSH-Key-Login dort erlaubt ist, steht nicht im Wiki; `setup` meldet es eindeutig,
  falls nicht.
