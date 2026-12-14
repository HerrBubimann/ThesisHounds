# HPC-Cluster der DHBW Mosbach (Batch-Jobs)

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Betriebshinweis: Die aktuellen Kriterien-/Formularverbesserungen ändern keine Engine-, GPU- oder Clusterfreigabe. Die unten dokumentierte Konfiguration bleibt von echter Zielhost- und Modellabnahme getrennt.
<!-- /documentation-review -->

Stand **02.12.2026**. `infrastructure/scripts/hpc_run.py` führt Batch-Jobs auf dem
SLURM-Cluster aus. Grundlage ist die HPC-Doku (GitLab-Wiki `auch/hpc-doku`).
Der Cluster verbietet dauerhaft laufende Server-Prozesse. Das Werkzeug startet nur
Jobs, die sich selbst beenden (Benchmarks, Auswertungen, Inferenz-Batches). Bei
`infer` läuft eine Engine ausschließlich während des Jobs auf Loopback. Auch diese
temporären Server benötigen eine Absprache mit dem Clusteradministrator; ein
App-Server oder dauerhaft erreichbarer Inferenzdienst wird nicht eingerichtet.

## App-Oberfläche (empfohlen)

Jobs können direkt im Browser eingereicht und verfolgt werden:
**Technik & Verwaltung → HPC Batch**.

Das Backend verwaltet jeden Job als asynchronen Task (`HPCJobService`). Status,
Log-Tail und geparste Ergebnisse (`results.jsonl`, `summary.json`) sind live
abrufbar. Die REST-API unter `/api/v1/hpc/jobs` ist über die Swagger-UI
(`/docs`) dokumentiert.

**Voraussetzung:** Einmalig `hpc_run.py setup` ausführen (siehe unten), damit
`.env.hpc` mit Benutzername und SSH-Key angelegt ist. Ohne diese Datei zeigt
die Seite eine Einrichtungswarnung statt des Formulars.

**Jobzustände:** `PENDING → CONNECTING → UPLOADING → SUBMITTED → RUNNING → COMPLETED`
(bei Fehler: `FAILED`, bei Abbruch: `CANCELLED`).

## Einmalig von Hand

1. Lehre-VPN einrichten ([Anleitung](https://www.mosbach.dhbw.de/mosbach/it-service/neuer-vpn-zugang/)).
2. HPC-Passwort setzen: <https://vecna.ai.lehre.mosbach.dhbw.de:8443/realms/HPC/account>
   (im VPN, ggf. „Passwort vergessen?“).
3. `make hpc-setup` bzw. ohne make:
   `.\.venv\Scripts\python.exe infrastructure/scripts/hpc_run.py setup`
   fragt Benutzername (gespeichert in `.env.hpc`, nicht in Git) und **einmal** das
   Passwort ab. Danach ist ein eigener SSH-Key (`~/.ssh/thesishounds_hpc_ed25519`)
   hinterlegt.

Schritt 3 erledigt `run` bei Bedarf auch selbst, wenn es in einem Terminal läuft.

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
- Podman-Jobs und Server-Prozesse brauchen eine Absprache mit dem Administrator.
- Ob SSH-Key-Login dort erlaubt ist, steht nicht im Wiki; `setup` meldet es eindeutig,
  falls nicht.
