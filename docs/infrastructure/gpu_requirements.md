# GPU-Anforderungen und beobachtete Hardware

<!-- documentation-review: 2026-12-10 -->
> Technischer Abgleich **10.12.2026** · [Projektstand](../project_status.md) · [Aktuelle Prüfnachweise](../validation.md).
> Betriebshinweis: Die aktuellen Kriterien-/Formularverbesserungen ändern keine Engine-, GPU- oder Clusterfreigabe. Die unten dokumentierte Konfiguration bleibt von echter Zielhost- und Modellabnahme getrennt.
<!-- /documentation-review -->

Stand 29.11.2026. Hochschulhardware: **nicht bekannt, nicht abgenommen**.
Die Inventur betrifft ausschließlich den Entwicklungsrechner.

| Merkmal | Tatsächlich beobachtet |
|---|---|
| OS / CPU | Windows 11, AMD64, 32 logische CPUs |
| RAM | 65.938.980.864 Bytes OS-sichtbar; freie Kapazität schwankt |
| NVIDIA-GPUs | Eine gemeldete RTX 3080, 10240 MiB VRAM |
| Freier VRAM | Inventur-Snapshot 6894 MiB, keine Reservierungszusage |
| Compute Capability / Treiber | 8.6 / 621.40 |
| CUDA | NVIDIA-SMI zeigte CUDA UMD 13.5; Toolkitinstallation nicht ermittelt |
| Docker | Windows-CLI 29.2.1, desktop-linux; Daemon nicht erreichbar |
| Docker-GPU / WSL2 | Nicht praktisch abgenommen |
| Freier Speicher | Rund 175,7 Milliarden Bytes auf dem untersuchten Laufwerk |
| SSD-Typ / I/O / ROCm | Nicht ermittelt bzw. nicht getestet |

```powershell
.venv/Scripts/python.exe infrastructure/scripts/inspect_inference_hardware.py
nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version,compute_cap --format=csv,noheader,nounits
docker version
```

Die [Anforderungen von v0.34.0](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/getting_started/installation/gpu.cuda.inc.md)
nennen mindestens Compute Capability 7.5 und vorgebaute CUDA-12.9-Binaries.
Der [Installationsüberblick](https://github.com/vllm-project/vllm/blob/v0.34.0/docs/getting_started/installation/gpu.md)
fordert Linux und beschreibt Windows über WSL. AMD/ROCm und Intel/XPU besitzen
eigene Installationspfade; dieser Stand liefert nur einen NVIDIA-Single-GPU-Pilot.
Eine CPU-, ROCm- oder XPU-Konfiguration wird nicht attestiert.

Compute Capability allein genügt nicht: Imagearchitektur, Treiber/Kernel,
Containerzugriff, tatsächliche Kernels, Modellarchitektur, dtype, Gewichte und
KV-Speicher gemeinsam prüfen. Die CUDA-Anzeige des Treibers ist keine Aussage
über das Toolkit im Image. Auf 10 GB VRAM sind kleine FP16-Modelle der erste
Versuch. Acht Milliarden Parameter benötigen bereits ungefähr 16 GB reine
FP16-Gewichte, zuzüglich KV-Cache und Workspace. Ein 8B-FP16-Betrieb auf dieser GPU
wird deshalb nicht zugesagt. Kein konkretes Modellartefakt ist freigegeben.

Multi-GPU und Parallelgrößen >1 sind nicht implementiert. Die Hochschule muss
GPU-Typ/-Anzahl, VRAM/RAM, Treiber/CUDA, Speicherkapazität/I/O, isolierte Netze
und verantwortliche Betreiber für eine tatsächliche Abnahme benennen.
