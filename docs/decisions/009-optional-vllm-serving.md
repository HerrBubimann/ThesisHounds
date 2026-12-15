# ADR 009: Optionaler vLLM-PUBLIC-Pilot im vorhandenen Gateway

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Entscheidungshistorie: Datum, Annahmescope und damalige Alternativen bleiben erhalten. Die aktuellen Änderungen integrieren Kriterien, Oberfläche und Evaluation in dieselben bestehenden Vertrauensgrenzen.
<!-- /documentation-review -->

Status: angenommen für die experimentelle Softwareintegration, 29.11.2026.
Reale GPU-/Netzwerkabnahme und Hochschulfreigabe: offen.

## Kontext und Entscheidung

vLLM 0.34.0 besitzt einen dokumentierten Chat-/Schema-/Streamingvertrag und ein
offizielles gepinntes Image. Die bestehende Providerabstraktion ist geeignet,
braucht jedoch providergebundene Discovery und residenten Betrieb. Eine RTX
3080/10 GB wurde erkannt; Docker war nicht erreichbar, keine echten Gewichte freigegeben.

Ein optionaler `VLLMProvider` nutzt `local_pilot` und explizites
`LOCAL_INFERENCE_PROVIDER=vllm`. Ollama bleibt Standard. Keine zusätzliche Inferenz-/
Batchingarchitektur oder automatische Umschaltung. P0: ein lokaler FP16-Safetensors-
Snapshot, ein Server, eine NVIDIA-GPU, Architektur A. Multi-GPU, Quantisierung und
weitere Server bleiben bis zum nachgewiesenen Bedarf zurückgestellt.

Jeder Reviewaufruf benötigt Gateway-/Policy-/Scope-/Budgetfreigabe. PUBLIC bleibt
die einzige zugelassene Klassifizierung. Vollständige Datei-/Tokenizer-/Template-
manifeste und read-only Mounts ergänzen Versions-/Lizenzreviews. HTTP-/DNS-Pins,
Bearerkey, interne Netze und abgeschaltete Downloads/Telemetry wirken gemeinsam.
Prefix Caching bleibt aus; jeder Request erhält zusätzlich einen neuen Salt.
Human-First und sämtliche Produktionssperren bleiben unverändert.

Discovery/Evidenz sind an Provider, Alias, Manifest und bei vLLM Engineversion
gebunden. Ohne passende Fachbelege bleibt MANUAL_DEFAULT. Admission nutzt die
vorhandene Semaphore plus begrenzte Queue/Deadline. Keine externen Fallbacks oder
still ausgelassenen Pflichtkriterien.

## Folgen und offene Abnahme

Softwaretests einschließlich registriertem PDF-Pilot verwenden synthetische
Fixtures/HTTP-Mocks. Sie bestätigen keine GPU-Inferenz. Compose ist statisch
prüfbar, publiziert keinen vLLM-Port und benötigt Ollama nicht. Read-only/JIT/Scratch,
Serverstart, echte Schemas, Logs, Egress und Speicherremanenz sind auf freigegebener
Hardware zu prüfen. Die technische GPU-Definition-of-Done ist noch nicht erreicht.

Wissenschaftliche Performance-/Qualitätsaussagen brauchen gepaarte Bedingungen
und fachlich bestätigte Referenzbefunde. Höhere Geschwindigkeit erteilt keine
Daten-, Modell-, Hochschul- oder Produktionsfreigabe.

[Betrieb](../infrastructure/vllm.md), [Security](../security/vllm_security_review.md),
[Vergleich](../evaluation/inference_engine_comparison.md).
