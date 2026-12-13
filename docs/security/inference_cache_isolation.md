# Inferenzcaches und Kontextisolation

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Die Optimierung ist ausschließlich reviewlokale Datenprojektion. Kein neuer promptübergreifender Cache, keine fallübergreifende Rechtewiederverwendung und keine gelockerte Inferenzisolation.
<!-- /documentation-review -->

Stand 29.11.2026. API-Kompatibilität und gemeinsamer Schlüssel ergeben keine
isolierte Mehrbenutzerplattform. ThesisHounds bleibt ein PUBLIC-Pilot ohne
Produktionsfreigabe für vertrauliche Dokumente.

vLLM-Baseline: **Prefix Caching aus**, zusätzlicher zufälliger serverseitiger
`cache_salt` pro Request, keine dokument-/clientgesteuerten Cache-IDs, keine
externen KV-Transferconnectoren, keine gemeinsamen Antwort-/Dokumentcaches.
Ein neuer Salt pro Request verzichtet bewusst auf Wiederverwendung zwischen Agenten.

Die [versionsgebundene Sicherheitsbeschreibung](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/usage/security.md)
dokumentiert Prefix-Timingseitenkanäle und Cache-Salting. Salts begrenzen
Hash-basierte Wiederverwendung, beweisen aber keine sichere Löschung, physische
GPU-Trennung oder vollständige Freiheit von Seitenkanälen. Ohne Salt darf nicht
auf Trennung pro Benutzer geschlossen werden.

Pflichtversuch: unabhängige Reviews mit gleichem langem Prefix, verschiedenen
Canaries/Salts und parallelen Aufrufen; anschließend Gegenprobe innerhalb eines
erlaubten Scopes. Outputs, TTFT/Prefill, Cachehits und In-flight-Überlappung prüfen.
Timeout, Cancel, TTL/Delete, Server-/Modellneustart und OOM zusätzlich testen.
Identische Ergebnisse alleine beweisen keine Abwesenheit von Timingabfluss.
Eviction ist keine sichere Löschung; beendete HTTP-Requests beweisen keine
unmittelbare Bereinigung des GPU-Speichers.

Compile-, Tokenizer- und Gewichtscaches unterscheiden sich von Request-KV-Zuständen.
Sie liegen in begrenztem lokalen Scratch bzw. read-only Modellmounts. Ob Fehlerfälle
Promptteile dorthin schreiben, ist noch mit Canaries zu prüfen. Die Python-Tests
belegen getrennte Antworten/Budgets, frische IDs/Salts und Queuebereinigung,
keine GPU-Cacheisolation oder Datenremanenz. Bei unzureichender Isolation sind
getrennte Modellinstanzen/Vertrauenszonen mit unabhängiger Abnahme erforderlich.
