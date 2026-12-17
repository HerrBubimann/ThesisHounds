# Einrichtung und Serverbetrieb

Stand: 15.12.2026. Standard ist `SECURITY_MODE=DEVELOPMENT` mit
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
[Magnitude](infrastructure/magnitude.md). Offline-Daten und Zusatzdienste:
[lokale wissenschaftliche Infrastruktur](research/local_scientific_infrastructure.md).

## PDF-Upload für freigegebene Testdateien

Der Anlegeassistent unterstützt PA1/PA2/BA im Mock-Entwicklungsbetrieb. Ein echter
`local_pilot` bleibt auf das konfigurierte PA1-Experimentprofil und den freigegebenen
Studiengang begrenzt. Keine Einstellung erlaubt vertrauliche Uploads.

Vor dem Upload muss ein verantwortlicher Betreiber die **exakten Bytes** anhand
der vorhandenen `PilotApproval`-Metadaten als `SYNTHETIC` oder `REVIEWED_PUBLIC`
freigeben. `PILOT_DOCUMENT_DIR` zeigt auf eine geprüfte Ablage außerhalb des
Repositorys. Die bestehende Offline-CLI kann ausschließlich den Dateihash
freigeben, ohne vorab Text zu extrahieren oder das Original abzulegen:

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m app.services.document_store C:\ApprovedTests\synthetic.pdf --store C:\ApprovedTests\catalog --approval C:\ApprovedTests\approval.json --approve-upload-only
$env:PILOT_DOCUMENT_DIR = "C:\ApprovedTests\catalog"
```

Die UTF-8-Freigabedatei hat das bestehende Schema, beispielsweise für selbst
generiertes Testmaterial:

```json
{"kind":"SYNTHETIC","reviewed_by":"accountable-test-operator","reviewed_at":"2026-12-15T10:00:00Z","provenance":"locally generated test PDF; no real thesis"}
```

Die CLI schreibt exklusiv `upload-approvals/<sha256>.json`. Sie erklärt weder die
PDF für technisch sicher noch die Extraktion für erfolgreich. Bereits registrierte
PUBLIC-Pilotdateien behalten ihre bestehenden Freigaben. Der Upload prüft den
Digest vor Parserstart und die Freigabe nochmals vor Fallanlage; ein UI-Häkchen
allein genügt nicht. Die Freigabe verändert keine Katalog-/Methodenfreigaben.

`PDF_IMPORT_MAX_BYTES` (Standard und Maximum 30.000.000 Bytes = 30 MB), `PDF_IMPORT_MAX_PAGES` (200) und
`PDF_IMPORT_TIMEOUT_SECONDS` (20) sind absenkbar, ihre vorhandenen technischen
Obergrenzen werden nicht erhöht. Weitere harte Grenzen: 2 MB extrahierter
UTF-8-Text, 4096 Textblöcke/Analyseabschnitte, bestehende CPU-/RAM-Grenzen.
Überschreitungen schlagen ausdrücklich fehl; es wird kein Präfix importiert.
Ein Backendprozess hält die Importjobs flüchtig. Abbruch beendet/reapt den
Unterprozess; Wiederholung verwendet dieselbe Datei, höchstens drei Versuche.
Neustart verliert Imports und Fälle; danach ist erneuter Upload nötig. Eine
automatische Crash-Recovery oder dauerhafte Datenbankmigration wird nicht aktiviert.
Unter Windows den PDF-Eingang ohne `--reload` starten: Der Reloadmodus von Uvicorn
verwendet einen Selector-Eventloop ohne asyncio-Unterprozessunterstützung.
Der normale lokale Start verwendet den geeigneten Proactor-Eventloop. Diese
Reloadkombination wurde nicht als funktionsfähiger Importbetrieb abgenommen.
Die Grenzen der Parserisolation und OCR stehen unter [PDF-Sicherheit](security/pdf_security.md).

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

Optionen: `--reload` (Backend bei Codeänderungen neu laden), `--frontend-port 8502`, `--timeout 120`. Das Skript setzt `SECURITY_MODE=DEVELOPMENT` und `INFERENCE_MODE=mock` unabhängig von `.env`; das Backend bleibt auf Port 8000, weil der gepinnte Frontendtransport nur diesen Port akzeptiert. Sind Ports belegt, startet es nichts. Linux/macOS: `.venv/bin/python infrastructure/scripts/run_dev.py`.

Der Launcher überschreibt für die lokale Oberfläche `server.fileWatcherType`
mit `poll`, sodass Streamlit Codeänderungen erkennt. Außerdem setzt er
`server.maxUploadSize=30`; der PDF-Import prüft weiterhin die genauere Grenze
von 30.000.000 Bytes. Die überschriebenen Optionen gelten nur für diesen
Start. Backendneustarts verlieren flüchtige Fälle; `--reload` deshalb nur ohne
aufzubewahrende Begutachtungen verwenden.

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
