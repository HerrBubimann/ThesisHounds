# HPC-Cluster der DHBW Mosbach (Batch-Jobs)

Stand **30.11.2026**. `infrastructure/scripts/hpc_run.py` führt Batch-Jobs auf dem
SLURM-Cluster aus. Grundlage ist die HPC-Doku (GitLab-Wiki `auch/hpc-doku`).
Der Cluster verbietet dauerhaft laufende Server-Prozesse. Deshalb startet dieses
Werkzeug **keinen** Ollama-, vLLM- oder App-Server, sondern nur Jobs, die sich selbst
beenden (Benchmarks, Auswertungen, Inferenz-Batches).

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

## Job starten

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

Bricht die Verbindung während des Wartens ab, läuft der Job weiter. Ergebnisse holen:
`hpc_run.py fetch <lauf-id>`. `Strg+C` während des Wartens stoppt den Job per `scancel`.

## Grenzen

- Keine vertraulichen Arbeiten hochladen: Der Cluster ist keine freigegebene
  Infrastruktur für `UNIVERSITY_SECURE`.
- Podman-Jobs und Server-Prozesse brauchen eine Absprache mit dem Administrator.
- Ob SSH-Key-Login dort erlaubt ist, steht nicht im Wiki; `setup` meldet es eindeutig,
  falls nicht.
