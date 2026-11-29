# Quantisierungsvergleich: noch keine Messwerte

Stand 29.11.2026. Das vLLM-Pilotprofil akzeptiert nur **FP16-Safetensors ohne
Quantisierung**. Andere Verfahren sind hier nicht freigegeben; das ist keine
Aussage über fehlende Fähigkeiten der Engine.

| Versuchsfaktor | Erforderliche Prüfung |
|---|---|
| FP16 / BF16 | Modellformat, Tensor-/Kernelunterstützung, Kontext, VRAM |
| FP8 | Exakte GPU-/Kernel-/Quantizerkombination; nicht aus Ampere-Unterstützung folgern |
| AWQ / GPTQ / andere | Offizielle Versions-/Modell-/Hardwarekompatibilität und erzeugtes Artefakt |

Jede Quantisierung braucht ein eigenes vollständiges Manifest, Lizenz-/Provenienz-
prüfung und unabhängige Fachbewertung. Modellnamen reichen nicht. Änderungen an
dtype/Quantisierung erfordern abgestimmte Registry-/Serverprofil-/Vertragstests;
neue YAML-Werte dürfen keine bestehende Validierung umgehen.

Gleicher Basismodellcommit, Tokenizer, Template, Kontext, Dokumente, Prompts,
Sampling, Outputbudget und Hardware; höhere freigegebene Präzision als Referenz,
dann jede kompatible Quantisierung getrennt. Fachlich bestätigte Referenzbefunde
sind noch zu erstellen. Erheben: Precision/Recall/F1 bei annotiertem Korpus,
Evidenz-/Zitatgenauigkeit, Halluzinationen, unberechtigte Kritik, Kriterienabdeckung,
semantische Planung und Injectionrobustheit. Schemaerfolg ersetzt keine Fachqualität.

Es werden weder Qualitätsverlust noch Gleichwertigkeit einer Quantisierung
behauptet. Alle Ergebnisfelder: **nicht erhoben**. Geschwindigkeit darf unterschrittene
Fach- oder Datenschutzgrenzen nicht überstimmen.
