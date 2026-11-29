import subprocess
from unittest.mock import patch

import pytest
from app.llm.model_registry import ServingArtifact
from pydantic import ValidationError

from infrastructure.scripts import inspect_inference_hardware, verify_serving
from tests.fixtures.vllm import setup_vllm


@pytest.mark.parametrize(
    "name",
    [
        "../model.safetensors",
        "/models/weights.safetensors",
        "model.py",
        "x\\model.safetensors",
        "https://external.invalid/model.safetensors",
    ],
)
def test_manifest_paths_reject_traversal_remote_names_and_model_code(tmp_path, name):
    _, model, _ = setup_vllm(tmp_path)
    data = model.serving_artifact.model_dump()
    data["files"][name] = "a" * 64
    with pytest.raises(ValidationError):
        ServingArtifact.model_validate(data)


def test_readonly_provisioning_verifies_candidates_without_changing_approvals(tmp_path, capsys):
    settings, _, _ = setup_vllm(tmp_path)
    args = [
        "--config-dir",
        str(settings.config_dir),
        "--model-id",
        "qwen",
        "--artifact-dir",
        str(settings.vllm_artifact_dir),
    ]
    assert verify_serving.main(args) == 0
    assert "NOT_DEPLOYMENT_APPROVAL" in capsys.readouterr().out
    (settings.vllm_artifact_dir / "model.safetensors").write_bytes(b"CHANGED")
    assert verify_serving.main(args) == 1


def test_hardware_probe_keeps_runtime_and_cuda_toolkit_unknown():
    def run(command, **kwargs):
        if command[0] == "nvidia-smi":
            return subprocess.CompletedProcess(
                command, 0, "SYNTHETIC GPU, 10240, 8192, 621.40, 8.6\n"
            )
        raise subprocess.CalledProcessError(1, command)

    with patch.object(inspect_inference_hardware.subprocess, "run", side_effect=run):
        value = inspect_inference_hardware.inspect()
    assert value["gpus"][0]["compute_capability"] == 8.6
    assert value["gpus"][0]["cuda_toolkit_version"] is None
    assert value["docker_server_os"] == "UNAVAILABLE" and value["gpu_acceptance"] == "PENDING"
