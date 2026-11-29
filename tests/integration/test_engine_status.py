from unittest.mock import patch

from app.config import Settings
from app.llm.model_registry import ModelRegistry
from app.main import create_app
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest


def test_engine_status_and_model_center_make_no_unreleased_requests(tmp_path):
    app = create_app(Settings(_env_file=None, document_store_dir=tmp_path))
    with (
        patch("app.security.egress_policy.PinnedInferenceTransport.handle_async_request") as sink,
        TestClient(app) as client,
    ):
        runtime = app.state.runtime
        original = runtime.config.models.get("qwen")
        candidate = original.model_copy(
            update={"id": "magnitude_candidate", "provider": "magnitude", "enabled": False}
        )
        runtime.config.models = ModelRegistry([*runtime.config.models.models.values(), candidate])
        payload = client.get("/api/v1/models/status").json()
        comparison = payload["engine_comparison"]
        assert comparison["default_engine"] == "OLLAMA" and comparison["active_engine"] == "MOCK"
        assert comparison["measured_comparison"] is None
        assert comparison["magnitude"]["local_status"] == "NOT_CONFIGURED"
        assert comparison["magnitude"]["performance"] is None
        assert comparison["magnitude"]["quality"] is None
        assert (
            comparison["magnitude"]["approval_status"] == "NO_UNIVERSITY_OR_CONFIDENTIAL_APPROVAL"
        )
        assert not comparison["automatic_engine_routing"]
        unavailable = next(r for r in payload["models"] if r["id"] == candidate.id)
        assert unavailable["inference_engine"] == "MAGNITUDE"
        assert unavailable["active_inference_engine"] is None
        assert unavailable["availability"] == "not_configured" and unavailable["digest"] is None
        assert all(r["engine_version_observed"] is None for r in payload["models"])

        calls = []

        def backend(method, path, **kwargs):
            calls.append((method, path))
            return client.request(method, path, **kwargs).json()

        with patch("frontend.api_client.request_backend", side_effect=backend):
            ui = AppTest.from_string("from frontend.pages import models\nmodels()").run()
            assert not ui.exception
            assert any("Magnitude ist als optionaler" in item.value for item in ui.info)
            assert "Aktive Engine" in ui.dataframe[0].value.columns
            assert ui.dataframe[0].value.iloc[0]["Aktive Engine"] == "MOCK"
            assert ui.dataframe[0].value.iloc[0]["Engine-Version"] == "Nicht gemessen"
        assert all(method == "GET" for method, _ in calls)
        assert (
            client.post("/api/v1/models/status", json={"provider": "magnitude"}).status_code == 405
        )
        sink.assert_not_called()
