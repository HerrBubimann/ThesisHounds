# Architekturentscheidungen

ADRs bewahren datierte Begründungen und Alternativen. Sie ersetzen weder den
[aktuellen Funktionsstand](../architecture/implementation_status.md) noch eine
Hochschul-/Produktivfreigabe. Frühere Implementierungsdetails können überholt sein.

| ADR | Thema | Geltung |
|---|---|---|
| [001](001-independent-assessment-mvp.md) | Getrennte unabhängige Begutachtung | Human-First-Grenze gilt; LangGraph-Detail durch 012 ersetzt |
| [002](002-inference-and-research-boundaries.md) | Lokale Inferenz, geschlossene Recherche und Notenhoheit | Sicherheitsgrundsatz |
| [003](003-evidence-based-routing.md) | Evidenzbasiertes Routing und manueller Fallback | Technische Auswahl, keine gemessenen Fähigkeiten ohne Beleg |
| [004](004-mandatory-coverage-and-adversarial-review.md) | Pflichtcoverage und begrenzte Gegenprüfung | Durch 011 um wissenschaftliche Verträge ergänzt |
| [005](005-source-spans-and-offline-verification.md) | Exakte Spans und Offlineverifikation | Durch 011 ergänzt |
| [006](006-comparable-synthetic-experiments.md) | Vergleichbare synthetische Experimente | Kein Nachweis realer Modellqualität |
| [007](007-mosbach-rules-and-offline-citations.md) | Quellengebundene Mosbach-Kandidaten | Fachfreigaben weiterhin offen |
| [008](008-inference-engine-selection.md) | Ursprüngliche Engineauswahl | Historischer Auswahlstand; optionale Piloten durch 009/010 ergänzt |
| [009](009-optional-vllm-serving.md) | Optionaler vLLM-PUBLIC-Pilot | Keine reale Engine-/Hochschulabnahme |
| [010](010-magnitude-public-pilot.md) | Optionaler Magnitude-PUBLIC-Pilot | Keine reale Engine-/Hochschulabnahme |
| [011](011-scientific-evidence-foundation.md) | Gemeinsame Evidenz und wissenschaftliche Verträge | Entwicklungsumfang und Grenzen |
| [012](012-remove-unused-langgraph-json-dependencies.md) | Feste Python-Sequenz statt ungenutztem Framework | Dependency-Bereinigung; aktuelle Implementierung |
