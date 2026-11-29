import pytest
from app.llm.model_registry import ModelDefinition, ModelRegistry
from pydantic import ValidationError

from tests.fixtures import CONFIG


@pytest.mark.parametrize(
    "provider,engine",
    [("ollama", "OLLAMA"), ("magnitude", "MAGNITUDE"), ("mock", "MOCK"), ("other", "UNSUPPORTED")],
)
def test_engine_metadata_is_derived_without_changing_manufacturer_or_approval(provider, engine):
    original = ModelRegistry.load(CONFIG / "models.yaml").get("qwen")
    data = {**original.model_dump(), "provider": provider, "engine_version": "0.3.8"}
    model = ModelDefinition.model_validate(data)
    assert model.inference_engine == engine
    assert model.manufacturer == original.manufacturer
    assert model.approval_status == original.approval_status
    assert model.version is None and model.expected_digest is None
    assert ModelDefinition.model_validate(model.model_dump()) == model


@pytest.mark.parametrize("version", ["", "x" * 101])
def test_engine_version_validation(version):
    original = ModelRegistry.load(CONFIG / "models.yaml").get("qwen")
    with pytest.raises(ValidationError):
        ModelDefinition.model_validate({**original.model_dump(), "engine_version": version})
