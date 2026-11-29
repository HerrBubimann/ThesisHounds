# Magnitude: Machbarkeit und Integrationsstand

Prüfstand: **29.11.2026**. Entscheidung: **technisch plausibel, Laufzeitintegration
zurückgestellt**. Ollama bleibt die vorgesehene Standardinfrastruktur für die DHBW
Mosbach. Der aktuelle Entwicklungsmodus verwendet weiterhin den In-Process-Mock.
Ein `MagnitudeProvider`, ein aktivierbarer Magnitude-Modus und ein Compose-Profil
werden erst nach den unten genannten Nachweisen geliefert. Dies ist das Ergebnis
der ausdrücklich bedingten Machbarkeitsprüfung, keine abgeschlossene Integration.

## Quellen und Beweisgrenzen

Geprüft wurden [Produktseite](https://magnitude.dev/),
[Modelle](https://magnitude.dev/models), [Herstellerbenchmarks](https://magnitude.dev/benchmarks),
[Dokumentation](https://docs.magnitude.dev/) und das
[offizielle Repository](https://github.com/magnitudedev/magnitude).
Die Quellcodeprüfung bezieht sich auf Commit
`38c49115ba8d628113010d0032cbb4d1e1cdfddc`; `main` ist kein Deployment-Pin.
Die [GitHub-Releaseabfrage](https://api.github.com/repos/magnitudedev/magnitude/releases/latest)
lieferte CLI **0.3.8**, veröffentlicht am 28.11.2026, Tag
`@magnitudedev/cli@0.3.8`. Das belegt weder einen lokal laufenden Engine-Build noch
einen geprüften Container-Digest. CLI-, Engine- und Containeridentität müssen beim
späteren Versuch separat erfasst werden.

Herstellerangaben zu Beschleunigung, Hardware und Datenschutz sind Hypothesen.
Es wurden keine Modelle oder Container heruntergeladen, keine Installationsskripte
ausgeführt und keine Dokumente an Magnitude geschickt. `magnitude` und `ollama`
waren nicht auf dem Ausführungspfad auffindbar. `docker ps` scheiterte am fehlenden
Docker-Desktop-Linux-Engine-Pipe. Damit waren Engine-Smoke, Paketmitschnitt,
GPU-Lasttest und ein echter Geschwindigkeitsvergleich hier nicht möglich.

## Audit des bestehenden Repositories

| Komponente | Vorhandener Vertrag / Grenze | Folgerung |
|---|---|---|
| `llm/providers/base.py` | `complete`, `discover`, `health`, `capabilities`, `resources`; Usage und optionale Zeitwerte | Ein späterer Adapter muss diesen Vertrag verwenden |
| `llm/providers/ollama.py` | `/api/tags`, `/api/chat`, `/api/show`, `/api/ps`; Digestkontrolle, begrenzte Antworten, Streaming, Deadlines | Funktionierender Ollama-Adapter bleibt erhalten |
| `llm/gateway.py` | Policy vor Dispatch, Schema-/Actor-/Dokumentscope, Tokenbudget, Semaphore, ContextVar | Kein direkter alternativer Aufrufpfad |
| `llm/model_registry.py` | Hersteller, Modellversion, Digest, HF-Artefakt, Rollen, Endpunkt und Freigaben | Engineidentität wird aus `provider` abgeleitet; `engine_version` ist optionale Operator-Metadaten |
| `llm/model_router.py` | Policy/Ressourcen vor bewerteten Aufgabenbefunden; manueller Standard ohne Evidenz | Keine neue Engine-Rangfolge ohne empirische Grundlage |
| `security/policy_engine.py` und `privacy_policy_engine.py` | LOCAL_ONLY, freigegebener Ollama-Pfad, PUBLIC im Entwicklungsmodus | Ein Allowlist-Eintrag allein schaltet Magnitude nicht frei |
| `security/egress_policy.py` | Feste Host-/IP-/Port-/Pfadgrenzen, DNS-Pinning, keine Redirects/Umgebungsproxys | Magnitude- und Cloud-Proxy-Pfade bleiben gesperrt |
| `main.py`, `core/configuration.py` | Mock oder geprüfter Ollama-Pilot; Modell-/Profil-/Dokumentbindung | Keine neue Umgebungsvariable zur Umgehung des Piloten |
| Compose / Provisioning | Interne Netze, explizit getrennte Beschaffung, Nicht-Root, Limits | Kein Magnitude-Download im Reviewstart |
| `evaluation/model_benchmark.py`, `evaluation/lab.py` | Synthetische Fälle, Prompt-/Datensatzhashes, Schema-/Fehlerraten und begrenzte Parallelität | Bestehende Auswertung weiterverwenden; Mock ist keine echte Messung |
| `config/model_capabilities.yaml` | Leere Evidenzmatrix | Keine reale Modellqualität oder Enginepräferenz nachgewiesen |
| `frontend/pages.py:models` | Schreibgeschützte Registry-/Capabilityansicht | Konfigurierte und aktive Engine, fehlende Version und Vergleichsfreigabe sichtbar |

## Tatsächliche API-Funktionen

Die [offizielle Endpunktreferenz](https://docs.magnitude.dev/api/endpoints)
dokumentiert den Basisdienst auf Port 10100. Verwendbar wären ausschließlich
serverseitig autorisierte lokale Ziele mit exakt begrenzten Pfaden:

| Funktion | Offizieller Nachweis | ThesisHounds-Status |
|---|---|---|
| Modellliste | `GET /inference/v1/models` | Nicht angebunden; Verfügbarkeit ist noch keine GGUF-Digestattestierung |
| Chat Completion | `POST /inference/v1/chat/completions` | Dokumentiert; kein lokaler Vertragstest gegen Engine erfolgt |
| Streaming | Chat mit `stream: true`, SSE | Dokumentiert; kein Ollama-NDJSON-Parser wiederverwendbar |
| Health | `GET /health` | Dienstbereitschaft, kein Beweis für Modell-/Schemafunktion |
| JSON-Schema | `response_format.type=json_schema` im Quellcode | Vorhanden; Einschränkungen unten |
| Tokenstatistik | `usage`, optional `stream_options.include_usage` im Quellcode | Nicht mit ThesisHounds gemessen |
| Timeout / Fehler | Client- und Gatewayverantwortung | Bestehende Deadlines, Größenlimits und sanitisierten Fehler beibehalten |
| Modellgröße / VRAM / Capabilityerkennung | Kein hier abgenommener Adaptervertrag | Unbekannt; keine erfundenen `/api/ps`- oder `/api/show`-Entsprechungen |
| Entladen nach Aufruf | Kein hier verifizierter API-Vertrag zum vorhandenen `unload`-Parameter | Offen; `unload=True` darf nicht stillschweigend ignoriert werden |

Die [API-Übersicht](https://docs.magnitude.dev/api/overview) verlangt genaue IDs aus
der Modellliste und beschreibt Laden beim ersten Aufruf. Download/Modellverwaltung
gehören nicht zur Inferenz-API. Modellliste, lokal vorhandene Datei und geladenes
Modell müssen deshalb getrennt geprüft werden.

### Schemafähige Findings und AgentSpecs

Im geprüften [Chat-Protokoll und Parser](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/inference/engine/serving/src/chat.rs)
sind `json_object`, `json_schema` mit `name`, `schema`, `strict` sowie `usage`
vorhanden. Entscheidend: Der Parser beschreibt die Constraint-Erzeugung als
**best effort**, unabhängig vom `strict`-Wert. Das Flag allein beweist keine harte
Schemagarantie. Die [Schemavalidierung](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/inference/engine/chat/src/schema.rs)
prüft Schema und Werte; externe Referenzen werden abgewiesen, Formate als
Annotationen behandelt. [Upstream-Schematests](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/inference/engine/chat/tests/schema_constraints.rs)
enthalten auch ausdrücklich erfasste Grammar-Relaxationen.

Vor einem Adapter sind die echten Pydantic-Schemas von Findings, `AIObservation`
und AgentSpecs mit `$defs`, internen `$ref`, Enums, Arrays, Bounds und verbotenen
Zusatzfeldern zu testen. Trunkierung, ungültiges JSON, leere Inhalte und unerbetene
Toolaufrufe müssen fehlschlagen. Die unabhängige Gatewayvalidierung bleibt zwingend;
keine Regex-Extraktion, schemalose Reparatur oder externe Wiederholung.

## Modelle, Artefakte und Lizenz

Die [Modellseite](https://magnitude.dev/models) nennt derzeit GGUF-Familien Qwen
3.5–3.8, Gemma 4, LFM 2.5/3, Nemotron 3/3.5, Muse Glimmer, DeepSeek V4.1 und
GLM-5.3 Flash. Beispiele sind Qwen3.5 4B und Qwen3.8 27B. Dies sind Herstellerangaben
zur Unterstützung, keine lokale Kompatibilitäts- oder Qualitätsmessung.
Die bestehenden Registrytags `qwen3:8b`, `mistral:7b` und `llama3.1:8b` sind durch
diese Liste nicht als identisch nutzbare Artefakte bestätigt. Kein automatisches
Mapping auf anders benannte neuere Modelle und keine neue Modellfreigabe.

Die [Projektlizenz](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/LICENSE)
ist Apache-2.0. Modellgewichte, Quants, Drafter und sonstige mitgelieferte Artefakte
benötigen jeweils ihre eigene Lizenz-/Provenienzprüfung; die Enginelizenz ersetzt
diese nicht. Hochschulfreigaben liegen nicht vor.

Die bestehende YAML-Registry bleibt die Quelle für Modell-ID, `manufacturer`,
Modell-`version`, `expected_digest`, `weights_origin`, Kontext, Endpunkt und
Sicherheitsstatus. HF-Metadaten führen Repository, Commitrevision, Format,
Quantisierung, Datei-SHA-256, Lizenz und Reviewangaben. Für einen späteren Versuch
muss das Beschaffungsmanifest zusätzlich den exakten GGUF-Dateinamen und alle
Shard-/Drafter-Digests aufführen. Ein Ollama-Manifestdigest ist **kein** Nachweis,
dass dieselben GGUF-Bytes in Magnitude liegen.

`provider: magnitude` lässt sich als Metadatum beschreiben; das erteilt keine
Ausführungsfreigabe. `inference_engine` leitet sich eindeutig aus `provider` ab
(`OLLAMA`, `MAGNITUDE`, `MOCK`, sonst `UNSUPPORTED`), ohne Hersteller umzubenennen.
`engine_version` ist eine optionale, konfigurierte Version, kein beobachteter Wert.
Die Status-API meldet die tatsächliche Mocksubstitution separat und lässt die
beobachtete Version `null`. Fremde Provider erhalten keine Ollama-Verfügbarkeit
oder Ollama-Digests durch zufällig gleiche Modellnamen.

## Docker- und Hardwaremachbarkeit

Die [Dockeranleitung](https://docs.magnitude.dev/installation/docker) beschreibt
`magnitudedev/magnitude`, x64/ARM64, CPU, CUDA und Vulkan, `/data` als persistentes
Verzeichnis sowie UID 1000. Linux-NVIDIA benötigt den Container Toolkit; CUDA
setzt dort Ampere oder neuer voraus. Windows-NVIDIA nutzt WSL2; Mac-Container haben
keinen Metal-Zugriff. Ein Speicherlimit wird für die Modellplatzierung berücksichtigt.
Das Image prüft weiterhin auf Updates. Der Netzwerkschlüssel berechtigt im Container
auch zur Webanwendung. Diese Eigenschaften müssen im Zielbetrieb berücksichtigt werden.

Es wird **keine `compose.magnitude.yaml`** mit ungetesteter Sicherheitswirkung
ausgeliefert. Noch fehlen ein geprüftes Image mit unveränderlichem Digest,
SBOM-/Schwachstellenprüfung, passende Artefakte und ein laufender Abnahmerechner.
Der offizielle [Dockerfile](https://github.com/magnitudedev/magnitude/blob/38c49115ba8d628113010d0032cbb4d1e1cdfddc/packaging/docker/Dockerfile)
liefert einen Healthcheck und startet nicht als Root. Ob Read-only-Rootfs,
Capability-Drop und beschränkte Scratchbereiche mit JIT/Kerneltuning funktionieren,
ist praktisch nachzuweisen.

Eine spätere optionale Compose-Datei muss versionierte Engine-/Containeridentität,
eigenes Modell-/Statevolume ohne Dokumentmounts, read-only GGUF-Eingang, CPU-/RAM-/PID-
Limits, kein Hostport, ein internes Netz ohne zusätzliche Egressanbindung und
minimale Rechte enthalten. NVIDIA-Geräte kommen ausschließlich über eine separate
GPU-Variante hinzu. RAM-Limit ist kein VRAM-Limit: tatsächliche VRAM-Belegung separat
messen. SSD-Kapazität, Lesebandbreite und I/O-Konkurrenz sind bei Expert-Offloading
Versuchsparameter. Native und VM-Läufe dürfen nicht ungekennzeichnet verglichen werden.

## Freigabe zum nächsten Integrationsschritt

1. Freigegebenen isolierten Testhost und verantwortliche Betreiber benennen;
   ausschließlich synthetische oder ausdrücklich freigegebene öffentliche Daten.
2. Release/Engine/Image und jedes Modellartefakt unveränderlich identifizieren;
   Lizenz-, Provenienz- und Lieferkettenprüfung abschließen.
3. Auf dem Zielhost lokale API, Schemas, SSE, Usage, Deadlines, Fehler und den
   Umgang mit dem bestehenden `unload`-Vertrag nachweisen.
4. Ausgehende Verbindungen, Logs, Cachepartitionen und Löschung gemäß
   [Security Review](../security/magnitude_security_review.md) prüfen.
5. Erst dann den vorhandenen Providervertrag erweitern, explizite serverseitige
   Endpunkt-/IP-/Pfadautorisierung und Mock-Vertragstests ergänzen. Kein OpenAI-SDK
   mit implizitem Cloudstandard, kein externer Fallback.
6. [Vergleichsprotokoll](../evaluation/inference_engine_comparison.md) durchführen;
   Routing bleibt bis zur bewerteten Evidenz unverändert.

Die Umsetzung erfordert voraussichtlich Änderungen an Adapter, Transport, Policy,
Pilotbindung, Modellidentitätsprüfung, Runtime/Status und Compose. Der Aufwand ist
mehr als ein Austausch der Base-URL; eine belastbare Zeit-/Kostenmessung fehlt.
Entscheidung und Wiederaufnahmebedingungen: [ADR 008](../decisions/008-inference-engine-selection.md).
