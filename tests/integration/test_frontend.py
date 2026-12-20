from unittest.mock import patch

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from frontend.api_client import BackendError, request_backend
from frontend.control_center import render_tree
from tests.fixtures import ROOT

APP_PATH = ROOT / "frontend/app.py"


def test_dashboard_and_system_navigation() -> None:
    calls = []

    def backend(method, path, **kwargs):
        calls.append((method, path))
        if path == "/api/v1/security/status":
            return {"mode": "DEVELOPMENT", "inference": "IN_PROCESS_MOCK_ONLY"}
        if path == "/api/v1/assessments":
            return []
        if path == "/health":
            return {"status": "ok"}
        if path == "/api/v1/system/resources":
            return {"cpu_percent": 0, "ram_available_bytes": 1024}
        raise AssertionError(path)

    with patch("frontend.api_client.request_backend", side_effect=backend):
        app = AppTest.from_file(APP_PATH, default_timeout=10).run()
        assert not app.exception
        # Each page owns its H1; the test-mode notice stays visible on every page.
        assert app.title[0].value == "Dashboard"
        assert any("Testbetrieb" in m.value for m in app.markdown)
        assert len(app.metric) == 4 and all(m.value == "0" for m in app.metric)
        assert not app.text_area
        next(b for b in app.button if b.label == "Systemstatus").click().run()
        assert not app.exception
        assert any(m.value == "Erreichbar" for m in app.metric)
        assert all(method == "GET" for method, _ in calls)
        assert not any("/runs" in path for _, path in calls)


def test_dashboard_when_backend_is_down() -> None:
    with patch(
        "frontend.api_client.request_backend", side_effect=BackendError("Backend nicht erreichbar")
    ):
        app = AppTest.from_file(APP_PATH, default_timeout=10).run()
        assert not app.exception
        assert app.error[0].value == "Backend nicht erreichbar"
        assert not app.metric and not app.text_area
        assert any(b.label == "Verbindung erneut prüfen" for b in app.button)


def test_frontend_client_sanitizes_upstream_errors() -> None:
    with patch("httpx.Client.send", return_value=httpx.Response(503, text="PRIVATE_UPSTREAM")):
        with pytest.raises(BackendError) as error:
            request_backend("GET", "/api/v1/models")
        assert "PRIVATE_UPSTREAM" not in str(error.value)


@pytest.mark.parametrize(
    ("inference", "label"),
    [
        ("IN_PROCESS_MOCK_ONLY", "DEVELOPMENT · Mock-Inferenz"),
        ("LOCAL_OLLAMA_PILOT", "DEVELOPMENT · lokaler Modellpilot (Ollama)"),
        ("LOCAL_VLLM_PILOT", "DEVELOPMENT · lokaler Modellpilot (vLLM)"),
    ],
)
def test_sidebar_labels_each_inference_engine(inference, label) -> None:
    def backend(method, path, **kwargs):
        if path == "/api/v1/security/status":
            return {"mode": "DEVELOPMENT", "inference": inference}
        if path == "/api/v1/assessments":
            return []
        raise AssertionError(path)

    with patch("frontend.api_client.request_backend", side_effect=backend):
        app = AppTest.from_file(APP_PATH, default_timeout=10).run()
        assert not app.exception
        captions = [caption.value for caption in app.sidebar.caption]
        assert label in captions


@pytest.mark.parametrize(
    ("serving", "line"),
    [
        (
            {"enabled": True, "phase": "OFF", "message": "Modelldienst ist aus."},
            "⚪ HPC: Modelldienst ist aus.",
        ),
        (
            {"enabled": True, "phase": "FAILED", "message": "GPU belegt [HPC_QUEUE_TIMEOUT]"},
            "🔴 HPC: GPU belegt [HPC_QUEUE_TIMEOUT]",
        ),
        (None, "🔴 HPC-Status nicht abrufbar"),
    ],
)
def test_sidebar_shows_the_hpc_model_service_state(serving, line) -> None:
    def backend(method, path, **kwargs):
        if path == "/api/v1/security/status":
            return {"mode": "DEVELOPMENT", "inference": "HPC_VLLM_PILOT"}
        if path == "/api/v1/assessments":
            return []
        if path == "/api/v1/hpc/serving":
            if serving is None:
                raise BackendError("Backend nicht erreichbar.")
            return serving
        raise AssertionError(path)

    with patch("frontend.api_client.request_backend", side_effect=backend):
        app = AppTest.from_file(APP_PATH, default_timeout=10).run()
        assert not app.exception
        captions = [caption.value for caption in app.sidebar.caption]
        assert "DEVELOPMENT · Modellpilot auf dem HPC-Cluster (vLLM, auf Abruf)" in captions
        assert line in captions


def _failed_case(code):
    from frontend.assessment_review import render_workflow_stage

    record = {"ai_state": "FAILED", "failure": {"code": code, "id": "ref-1"}}
    render_workflow_stage("/api/v1/assessments/x", record)


FAILED_SERVICE = {
    "enabled": True,
    "embargo": True,
    "phase": "FAILED",
    "message": "Serve-Job beendet: Auf der GPU ist nicht genug Speicher frei. [HPC_JOB_ENDED]",
}


@pytest.mark.parametrize(
    ("code", "serving", "shown"),
    [
        ("REVIEW_MODEL_UNAVAILABLE", FAILED_SERVICE, True),
        ("REVIEW_TIMEOUT", FAILED_SERVICE, True),
        ("REVIEW_MODEL_UNAVAILABLE", {"enabled": False}, False),
        ("REVIEW_MODEL_UNAVAILABLE", {"enabled": True, "phase": "READY", "message": "ok"}, False),
        ("REVIEW_MODEL_UNAVAILABLE", None, False),
        ("REVIEW_INVALID_OUTPUT", FAILED_SERVICE, False),
    ],
)
def test_failed_case_names_the_cluster_service_reason(code, serving, shown) -> None:
    def backend(method, path, **kwargs):
        assert path == "/api/v1/hpc/serving"
        if serving is None:
            raise BackendError("Backend nicht erreichbar.")
        return serving

    with patch("frontend.api_client.request_backend", side_effect=backend):
        app = AppTest.from_function(_failed_case, args=(code,), default_timeout=10).run()
    assert not app.exception
    warnings = [w.value for w in app.warning]
    expected = "Aktueller Zustand des Modelldienstes auf dem Cluster: " + FAILED_SERVICE["message"]
    assert (expected in warnings) is shown
    assert [c.value for c in app.caption][-1] == "Fehlerreferenz: ref-1"


@pytest.mark.parametrize("status", [502, 503])
def test_model_service_errors_do_not_name_a_specific_engine(status) -> None:
    with patch("httpx.Client.send", return_value=httpx.Response(status, text="UPSTREAM")):
        with pytest.raises(BackendError) as error:
            request_backend("GET", "/api/v1/models")
    assert "Ollama" not in str(error.value)
    assert "lokale Modelldienst" in str(error.value)


def test_control_center_displays_mock_run_and_graph():
    from app.schemas.domain import AgentRecord, RunRecord

    run = RunRecord(
        mode="D", document_id="synthetic-demo", criteria=["Test"], mocked=True
    ).model_dump(mode="json")
    node = AgentRecord(
        agent_id="test",
        run_id=run["run_id"],
        name="Master",
        role="orchestrator",
        model_id="qwen",
        manufacturer="Alibaba",
        task="Test",
    ).model_dump(mode="json")

    def backend(method, path, **kwargs):
        if path == "/api/v1/models/status":
            return {"models": []}
        if path == "/api/v1/system/resources":
            return {
                "privacy_mode": "LOCAL_ONLY",
                "cpu_percent": 0,
                "ram_available_bytes": 1024,
                "active_agents": 0,
            }
        if path == "/api/v1/runs":
            return [run] if method == "GET" else run
        if path.endswith("/graph"):
            return {"nodes": [node], "edges": []}
        if path.endswith("/findings"):
            return []
        return run

    with patch("frontend.control_center.request_backend", side_effect=backend):
        app = AppTest.from_string(
            "from frontend.control_center import render_control_center\nrender_control_center()"
        ).run()
        assert not app.exception
        assert any("MOCK-DATEN" in warning.value for warning in app.warning)
        assert app.get("graphviz_chart")
    dot = render_tree([{**node, "name": "PRIVATE_DOT_INJECTION", "role": "bad;role"}], [])
    assert "PRIVATE_DOT_INJECTION" not in dot and "bad;role" not in dot


@pytest.mark.parametrize("decision", ["ACCEPTED", "REJECTED"])
def test_finding_review_requires_explicit_decision_and_uses_run_endpoint(decision):
    from app.schemas.domain import Finding, RunRecord

    run = RunRecord(
        mode="D",
        document_id="synthetic-demo",
        criteria=["Methodik"],
        status="WAITING_FOR_REVIEW",
    ).model_dump(mode="json")
    finding = Finding(
        run_id=run["run_id"],
        agent_id="synthetic",
        model_id="qwen",
        model="qwen3:8b",
        manufacturer="Alibaba",
        category="methodology",
        kind="STRENGTH",
        statement="Synthetic finding",
        rationale="Synthetic rationale",
        page=1,
        quote="Synthetic quotation",
    ).model_dump(mode="json")
    with patch("frontend.control_center.request_backend", return_value=finding) as backend:
        app = AppTest.from_string(
            "from frontend.control_center import render_finding\n"
            f"render_finding({finding!r}, {run!r})"
        ).run()
        assert not app.exception and app.selectbox[0].value is None
        app.button[0].click().run()
        assert not app.exception and app.warning
        backend.assert_not_called()
        app.selectbox[0].select(decision)
        app.text_area[0].set_value("Human correction")
        app.text_input[0].set_value("Human rationale")
        app.button[0].click().run()
        assert not app.exception
        backend.assert_called_once_with(
            "POST",
            f"/api/v1/runs/{run['run_id']}/findings/{finding['finding_id']}/review",
            json={
                "decision": decision,
                "note": "Human rationale",
                "edited_statement": "Human correction",
            },
        )
