# Lasttest paralleler wissenschaftlicher Modellanfragen

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Versuchs-/Messgrenze: Die unten genannten Studienbedingungen und Zahlen behalten ihren jeweiligen Erhebungszeitpunkt. Neue Kriterien-/Formularregressionen sind Softwaretests und keine reale Inferenz- oder Expertenstudie.
<!-- /documentation-review -->

Stand 29.11.2026. HTTP-Mock-Parallelität wurde geprüft; echte GPU-Skalierung ist
**nicht erhoben**. Bestehende Grenze: maximal vier aktive Modellaufrufe. Das
vLLM-Laborprofil beginnt mit zwei Sequenzen. Stufen 8/16 sind ohne Bedarfs-/
Hardwarebeleg nicht aktiviert; CLI-Argumente erhöhen keine globalen Limits.

Die vorhandene Benchmarkmatrix verwendet `--parallelism-grid 1 2 4` und identische
synthetische Methodik-, Quellen-, Formalia-, Evidenz-, Struktur-/Injectionfälle.
Diese Capability-Probes sind kein vollständiger menschlich bewerteter Agentendiskurs.
Adaptive Planung, Claims und unabhängige Gegenprüfung benötigen zusätzliche
Assessment-Lab-Versuche. Realer vLLM-Pilot: zunächst Architektur A, keine behaupteten
heterogenen Reviewer oder zusätzlichen Modellserver.

Pro Lastpunkt Kontext/Output, Warmup, Schedulerlimits, angefragte/tatsächliche
Dispatches, Assessmentwallzeit, Median/P95/P99, Durchsatz, Queuezeit, Fehler/Timeouts,
Schemaerfolg sowie Zielhost-Ressourcenzeitreihen protokollieren. Queuegauge und
Clientwallzeit erklären alleine keine Skalierungsgrenze. Stichprobengröße,
Zufallsreihenfolge, Qualitätsmargen und Abbruchschwellen vorab bestimmen.

Isolationstest: gleicher Prefix, verschiedene Scope-Canaries und serverseitige
IDs/Salts. Antwort/Usage müssen zum richtigen Budget gehören. Cancel wartender/
aktiver Aufrufe muss Slots freigeben; volle/abgelaufene Queues scheitern vor
weiterer Inferenz. Pflichtkriterien dürfen nicht still entfallen.

Tests erzwingen zwei überlappende HTTP-Mocks, vier getrennte Scopeantworten,
Budgets und Salts; Queue-Full, Deadline und Cancellation sind separat geprüft.
Das belegt Kontrollfluss, keine Continuous-Batching-Effizienz oder GPU-KV-Isolation.
Ohne reale Evidenz werden keine Parallelitätsgrenzen automatisch erhöht oder
schnellste Engines ausgewählt.
