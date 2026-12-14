# ADR 010: Magnitude als optionalen PUBLIC-Pilot anbinden

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Entscheidungshistorie: Datum, Annahmescope und damalige Alternativen bleiben erhalten. Die aktuellen Änderungen integrieren Kriterien, Oberfläche und Evaluation in dieselben bestehenden Vertrauensgrenzen.
<!-- /documentation-review -->

Status: **angenommen für die technische Integration**, 29.11.2026.
Ersetzt die Zurückstellung der Adapter-/Composeimplementierung aus
[ADR 008](008-inference-engine-selection.md), keine Produktionsfreigabe.

## Kontext und Entscheidung

Der optionale Adapter wird auf ausdrücklichen Umsetzungswunsch ergänzt. Das
geprüfte lokale Chat-/JSON-Schema-/SSE-Protokoll lässt sich unabhängig von einem
realen Modell über den vorhandenen Providervertrag testen. Enginebetrieb,
Netzwerkabnahme und wissenschaftliche Qualität bleiben separate Nachweise.

Magnitude 0.3.8 verwendet ausschließlich `LLMGateway`, explizite Pilot-/PUBLIC-
Freigaben, eine überprüfte einzelne GGUF-Datei und drei begrenzte lokale Pfade.
Default bleibt Mock beziehungsweise Ollama. Ein Modell wird resident gehalten,
Architektur A und höchstens ein gleichzeitiger Modellaufruf sind erforderlich.
Ungeprüfte Modelle, vertrauliche Daten, Cloudproxys und Ersatzprovider bleiben gesperrt.

Lokale Artefaktintegrität ersetzt keine Fernattestierung geladener Gewichte.
Beobachtete Engineversion und Ressourcenwerte werden ohne API-Nachweis nicht
erfunden. Der Container benötigt einen unabhängig geprüften offiziellen
Imagedigest und eine saubere vorab erzeugte Seedkonfiguration. Modell-/Konfigurations-
Mounts sind schreibgeschützt, Runtime-State und Logs flüchtig. Kein automatischer
Download und keine aktivierte GPU-Variante.

## Validierung und Folgen

Synthetische Vertragstests prüfen Fehler, SSE, Schemas, Usage, Abbruch und Grenzen;
der vollständige PDF-Begutachtungsablauf verwendet den realen Adapter mit Mock-HTTP.
Statische Composeprüfungen erzwingen die dokumentierte Isolation. Das belegt weder
realen Modellbetrieb noch gemessenen Geschwindigkeits- oder Qualitätsvorteil.

Die Zielhostabnahme aus [Security Review](../security/magnitude_security_review.md)
bleibt vor tatsächlicher Nutzung erforderlich. Institutionelle Freigaben und
Engine-Routingpräferenzen entstehen nicht aus dieser Implementierung.
Konfiguration und offene Prüfungen: [Magnitude](../infrastructure/magnitude.md).
