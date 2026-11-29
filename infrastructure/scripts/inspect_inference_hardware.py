"""Read-only host inventory. Compatibility candidates are never runtime approval."""

import csv
import json
import platform
import subprocess

import psutil


def inspect():
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(".")
    result = {
        "os": platform.system(),
        "architecture": platform.machine(),
        "cpu_count": psutil.cpu_count(),
        "ram_total_bytes": memory.total,
        "ram_available_bytes": memory.available,
        "disk_free_bytes": disk.free,
        "gpus": [],
        "docker_gpu_runtime": "UNVERIFIED",
        "gpu_acceptance": "PENDING",
    }
    try:
        output = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.free,driver_version,compute_cap",
                "--format=csv,noheader,nounits",
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        for row in csv.reader(output.stdout.splitlines()):
            if len(row) != 5:
                raise ValueError("UNEXPECTED_GPU_INVENTORY")
            name, total, free, driver, capability = [v.strip() for v in row]
            result["gpus"].append(
                {
                    "name": name,
                    "vram_total_mib": int(total),
                    "vram_free_mib": int(free),
                    "driver_version": driver,
                    "compute_capability": float(capability),
                    "cuda_toolkit_version": None,
                    "rocm_compatibility": "NOT_TESTED",
                }
            )
    except (OSError, subprocess.SubprocessError, ValueError):
        result["gpu_inventory_status"] = "UNAVAILABLE_OR_UNSUPPORTED"
    try:
        server = subprocess.run(
            ["docker", "info", "--format", "{{.OSType}}"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        result["docker_server_os"] = server.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        result["docker_server_os"] = "UNAVAILABLE"
    return result


if __name__ == "__main__":
    print(json.dumps(inspect(), indent=2))
