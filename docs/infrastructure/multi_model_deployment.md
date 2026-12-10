# Mehrmodellbetrieb und Vertrauensgrenzen

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Betriebshinweis: Die aktuellen Kriterien-/Formularverbesserungen ändern keine Engine-, GPU- oder Clusterfreigabe. Die unten dokumentierte Konfiguration bleibt von echter Zielhost- und Modellabnahme getrennt.
<!-- /documentation-review -->

Stand 29.11.2026. Zunächst **eine vLLM-Instanz, ein Modell, eine explizite
NVIDIA-GPU, Architektur A**. Die Modellliste muss genau den Registryalias melden.
Ein Alias ist kein dynamischer Gewichtswechsel.

| Variante | Stand |
|---|---|
| Ein residenter vLLM-Modellserver | Optional implementiert, GPU-Runtime offen |
| Mehrere vLLM-Server | Zukunft: getrennte Clients, Endpoint-/IP-Pins, Manifeste und GPU-Budgets erforderlich |
| Ollama/vLLM für verschiedene Modelle | Providergebundene Gateway-/Routeridentität vorhanden; gemischter Runtime-Stack nicht freigegeben |
| Mehrere GPUs | Nicht implementiert; Hochschulhardware und Bedarf unbekannt |

Discovery verwendet `(provider, model_name)`. Gleichnamige Modelle verschiedener
Engines teilen keine Verfügbarkeit/Digests. Bare Namen bleiben nur bei eindeutiger
Registryidentität zulässig. vLLM-Routingevidenz benötigt Engineversion und
Manifestdigest. Ohne passende fachliche Evidenz bleibt MANUAL_DEFAULT; Security
ist eine harte Voraussetzung, kein gewichteter Optimierungsfaktor.

Der Standalone-Stack braucht weder Ollama noch Magnitude. Er verwendet Netzbereiche
des Standardstacks erneut und wird alternativ gestartet. Für gleichzeitige Stacks
sind getrennte Subnetze und Ressourcen nötig. Mehrere Server auf derselben GPU
dürfen nicht jeweils das gesamte freie VRAM verplanen. Kein automatisches
Überbuchen, Modelltauschen oder externer Fallback.

Unabhängige Gegenprüfung hängt weiterhin vom Modellhersteller ab. Dieselben
Gewichte unter zwei Engines ergeben keine unabhängigen Reviewer. Bestehende
heterogene Ollama-/Mock-Workflows bleiben erhalten; ein vLLM-Pilot E oder zusätzlicher
Server wird nicht stillschweigend vorgetäuscht.
