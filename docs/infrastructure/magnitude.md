# Magnitude: optionaler lokaler PUBLIC-Pilot

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Betriebshinweis: Die aktuellen Kriterien-/Formularverbesserungen ändern keine Engine-, GPU- oder Clusterfreigabe. Die unten dokumentierte Konfiguration bleibt von echter Zielhost- und Modellabnahme getrennt.
<!-- /documentation-review -->

Stand **29.11.2026**: `MagnitudeProvider`, Pilotbindung, HTTP-/SSE-Vertragstests und
`compose.magnitude.yaml` sind implementiert. Ollama bleibt Standardinfrastruktur,
Mock der Entwicklungsstandard. Realer Engine-/GPU-Betrieb, Engine-Egress,
Cachelöschung und wissenschaftliche Qualität sind **nicht abgenommen**.
[ADR 010](../decisions/010-magnitude-public-pilot.md) ersetzt die ursprüngliche
Zurückstellung der technischen Integration aus [ADR 008](../decisions/008-inference-engine-selection.md).

## Vertrag und Grenzen

Geprüft wurden CLI **0.3.8**, Quellstand
`38c49115ba8d628113010d0032cbb4d1e1cdfddc`,
[Endpunktreferenz](https://docs.magnitude.dev/api/endpoints),
[API-Übersicht](https://docs.magnitude.dev/api/overview),
[Docker-Anleitung](https://docs.magnitude.dev/installation/docker) und
[Chat-Protokoll](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/inference/engine/serving/src/chat.rs).
Der Quellstand ist kein geprüfter Container-Digest; diesen liefert der Betreiber.

| Endpunkt | Verwendung |
|---|---|
| `GET /health` | Dienstbereitschaft; keine Modell-/Qualitätsattestierung |
| `GET /inference/v1/models` | Exakte genehmigte Modell-ID muss genau einmal vorkommen |
| `POST /inference/v1/chat/completions` | Chat, JSON-Schema, optional intern gepuffertes SSE |

Nur diese drei Pfade sind freigegeben. Basis-URL ist die **Root-URL**, etwa
`http://magnitude:10100`, ohne `/inference/v1`. DNS wird gegen feste IPs geprüft
und die Verbindung an die geprüfte IP gebunden. Bearer-Schlüssel, eigene Request-ID,
keine Umgebungsproxys oder Redirects. Cloudproxys, Responses, Downloads,
Modellverwaltung, UI und andere Hosts/Ports bleiben über den Backendtransport gesperrt.

```mermaid
flowchart LR
    UI["Streamlit: localhost:8503"] --> API["FastAPI: Pilot, ACL,<br/>PUBLIC und Human-First"]
    API --> Gateway["LLMGateway: Schema,<br/>Budget, ein Aufruf gleichzeitig"]
    Gateway --> Transport["DNS-Pinning<br/>drei erlaubte Pfade"]
    Transport --> Engine["Magnitude 0.3.8<br/>internes Netz, kein Hostport"]
    GGUF["Geprüfte einzelne GGUF<br/>read-only /models"] --> API
    GGUF --> Engine
    Seed["Saubere vorab erzeugte<br/>Konfiguration, read-only"] --> Engine
    Engine --> Scratch["State, Cache und Logs<br/>im flüchtigen tmpfs"]
```

Der Adapter sendet `cache_prompt: false`, neuen `cache_salt`, `store: false`,
`n: 1` und bei strukturierten Ausgaben ein JSON-Schema. Die unabhängige
Gatewayvalidierung bleibt maßgeblich: Best-effort-Constraints von Upstream sind
keine harte Schema- oder Qualitätsgarantie. Leere, abgeschnittene oder ungültige
Ausgaben, Tools, Refusals, gemischte Stream-IDs und ungültige Tokenzahlen scheitern
sanitisiert. Gesamtdeadline und 8-MB-Antwortgrenze gelten auch für SSE. Cancel
schließt den Stream und gibt den Gatewayplatz frei. Kein Ersatzprovider.

Erforderlich sind ein residentes Modell, Architektur A und höchstens ein
gleichzeitiger Modellaufruf. `unload=True` wird ausdrücklich abgewiesen.
Usage und gemeldete endliche Zeitwerte werden übernommen. Fehlende Usage wird
konservativ budgetiert; Version, Ladezeit, VRAM/RAM bleiben ohne Messquelle unbekannt.

## Artefakte und externe Konfiguration

Keine Modelle sind durch dieses Feature vorab genehmigt. Ein geeignetes GGUF mit
eingebettetem Tokenizer/Chat-Template separat beschaffen und unabhängig prüfen.
Das Snapshotverzeichnis enthält **genau eine Datei**, keine Symlinks, Sidecars,
weiteren Modelle oder externen Drafter. Mehrteilige GGUFs sind nicht unterstützt.

Eine externe Kopie von `config/` verwenden. Beim eigenen Eintrag in `models.yaml`
die vorhandenen Modell-/Rollen-/Privacyfelder beibehalten und ergänzen. Dieses
Fragment ist eine Vorlage, keine ausführbare Freigabe:

```yaml
provider: magnitude
name: "EXAKTE_ID_AUS_DER_LOKALEN_MODELLLISTE"
engine_version: "0.3.8"
version: "MODELLREPOSITORY_COMMIT_40_HEX"
expected_digest: "GGUF_SHA256_64_HEX"
approved_endpoint: "http://magnitude:10100"
streaming_support: true
magnitude_artifact:
  repository: "AUTOR/REPOSITORY"
  revision: "MODELLREPOSITORY_COMMIT_40_HEX"
  filename: "reviewed-model.gguf"
  sha256: "GGUF_SHA256_64_HEX"
  chat_template_version: "GEPRUEFTE_TEMPLATE_VERSION"
  license: "GEPRUEFTE_MODELLLIZENZ"
  quantization: "GEPRUEFTE_QUANTISIERUNG"
  reviewed_by: "VERANTWORTLICHE_PERSON"
  reviewed_at: "DATUM_DER_PRUEFUNG"
  license_reviewed: false
  provenance_reviewed: false
  security_reviewed: false
```

ID, Hersteller und Familie beschreiben das tatsächliche Modell; Ollama-Tags werden
nicht automatisch umgedeutet. Alle Artefaktprüfungen sowie die äußeren Lizenz-,
Sicherheits- und Freigabestatus müssen vor Aktivierung bestätigt sein. Modellrevision
muss dem Artefaktcommit entsprechen, `expected_digest` dem Einzeldatei-SHA-256.
Das Modell muss lokal, für PUBLIC, benötigte Rollen, Chat und strukturierte Ausgabe
zugelassen sein. Ungeprüfte Kandidaten deaktiviert lassen.

```powershell
$env:PYTHONPATH = 'backend'
.venv/Scripts/python.exe infrastructure/scripts/verify_serving.py --config-dir C:/approved/th-config --model-id magnitude_pilot --artifact-dir C:/approved/gguf
```

Der Inspector prüft lokale Dateiintegrität. Der Provider prüft zusätzlich Freigaben,
GGUF-Magic und vor/nach Inferenz die unveränderte Dateibindung. Der angezeigte Digest
ist **lokaler GGUF-Digest, keine Fernattestierung geladener Servergewichte**.
Der Betreiber muss die Magnitude-Modell-ID mit genau dieser Datei verbinden.

In externer `execution.yaml`: `sequential_model_loading: false` und
`max_parallel_model_calls: 1`. In `policies.yaml` `magnitude` ausdrücklich
in `allowed_providers` aufnehmen. Bestätigtes PA1-EXPERIMENT-Profil und registrierter
PUBLIC-Dokumentkatalog bleiben nach [Setup](../setup.md) Pflicht.

## Optionaler Containerstart

Ein geprüftes offizielles Image separat vorladen. `MAGNITUDE_IMAGE` benötigt
`magnitudedev/magnitude@sha256:…` oder einen entsprechend gepinnten Tag.
Kein automatischer Pull. CLI-Version wird vor Start gegen 0.3.8 geprüft.
SBOM-/Schwachstellenprüfung, Plattform und native Engineidentität separat abnehmen.

Eine **saubere getrennte Magnitude-Installation** desselben Images ohne Arbeiten
oder Cloudcredentials provisionieren. Das GGUF dort ebenfalls unter `/models`
read-only einbinden, mit `magnitude models folders add /models` registrieren und
exakte ID über die Modellliste ermitteln. Die entstandene
`/data/.magnitude/config.json` prüfen und als externe Seeddatei bereitstellen:
keine Cloudprovider, fremden Ordner/Modelle/Drafter, Updates deaktiviert.
Modellverwaltungskonfiguration nicht erfinden; das offizielle CLI verwaltet sie.
Siehe [Konfigurationsreferenz](https://docs.magnitude.dev/reference/configuration-file).
Keine HF-Anmeldung, Chatverläufe, Schlüsseldateien oder gesamten Home-Verzeichnisse
übernehmen. Der Betriebsschlüssel wird beim Start explizit gesetzt.

Variablen aus [`.env.example`](../../.env.example) in geschützter lokaler Umgebung setzen:

| Variable | Inhalt |
|---|---|
| `MAGNITUDE_IMAGE` | geprüfter unveränderlicher offizieller Imagedigest |
| `MAGNITUDE_API_KEY` | eigener zufälliger Schlüssel, 16–512 druckbare Zeichen ohne Leerzeichen |
| `MAGNITUDE_CONFIG_DIR` | externe geprüfte ThesisHounds-Konfiguration |
| `MAGNITUDE_MODEL_DIR` | externes Verzeichnis mit genau einem geprüften GGUF |
| `MAGNITUDE_SEED_CONFIG` | geprüfte vorab erzeugte Magnitude-`config.json` |
| `MAGNITUDE_DOCUMENT_DIR` | externer zugelassener PUBLIC-Pilotkatalog |
| `MAGNITUDE_MODEL_ID`, `MAGNITUDE_PROFILE_ID` | ThesisHounds-Registry-ID und bestätigte Profil-ID |

```powershell
docker compose -f compose.magnitude.yaml config --quiet
docker compose -f compose.magnitude.yaml up -d --pull never --wait --wait-timeout 600
```

Standardstack vorher stoppen: Netzbereiche überlappen. Frontend:
`http://127.0.0.1:8503`. Backend/Magnitude publizieren keine Hostports.
Magnitude besitzt nur das interne Netz `172.30.50.0/24`, deaktiviertes externes DNS,
UID 1000, Read-only-Rootfs, entfernte Capabilities und CPU-/RAM-/PID-Limits.
`/data` und `/tmp` sind begrenzte tmpfs-Bereiche; die Seeddatei wird bei jedem Start
neu kopiert. Containerlogs sind deaktiviert. Zunächst CPU-Profil ohne GPU-Geräte;
Limits sind keine Benchmarks.

Nativ sind alternativ nur `http://localhost:10100`, `127.0.0.1:10100` oder
`[::1]:10100` möglich. Dazu `LOCAL_INFERENCE_PROVIDER=magnitude`,
`INFERENCE_MODE=local_pilot`, `MAGNITUDE_BASE_URL`, `MAGNITUDE_AUTH_TOKEN`,
`MAGNITUDE_ARTIFACT_DIR` und bestehende Pilotvariablen setzen. Dokumente und
Artefakte liegen außerhalb des Repositories. Hostfirewall, Enginekonfiguration
und Dateibindung bleiben Betreiberaufgaben.

## Nachweise und offene Abnahme

Synthetische HTTP-Vertragstests prüfen JSON/SSE, Schemas, Usage, Fehler, Abbruch,
Modellbindung, Artefaktänderungen, DNS-Pinning und gesperrte Proxyziele.
Der vollständige PDF-/Human-First-/Freigabe-/Finalisierungsablauf verwendet den
tatsächlichen Adapter mit kontrolliertem HTTP. Das ist keine reale Modellinferenz.
Statische Composevalidierung benötigt weder GPU noch laufenden Docker-Daemon.
Ausgeführte Ergebnisse: [Validierung](../validation.md).

Vor Betrieb auf dem Zielhost prüfen: Containerstart unter den Rechte-/Scratchgrenzen,
exakte Modellzuordnung, Anwendungsschemas, fehlende Modelle ohne Downloads,
Start-/Fehler-/Shutdown-Egress, Cachetrennung und State-/Loglöschung. tmpfs garantiert
keine sichere Speicherüberschreibung oder ausgeschlossenen Hostswap. Interne
Docker-Netze ersetzen keine Firewallabnahme.
[Security Review](../security/magnitude_security_review.md) und
[Vergleichsprotokoll](../evaluation/inference_engine_comparison.md) beschreiben die
Versuche. Keine gemessene Enginepräferenz oder institutionelle Qualitätsfreigabe.
