"""Synthetic usability, fair abstention and calibration-isolation regressions."""

import asyncio
import json
from unittest.mock import patch

from app.assessments.rubric_understanding import review_context
from app.config import Settings
from app.core.configuration import RuntimeConfig
from app.evaluation.lab import ExperimentRequest, run_experiment
from app.llm.gateway import LLMGateway
from app.llm.providers.demo import DemoProvider
from app.main import create_app
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from tests.fixtures import CONFIG
from tests.fixtures.assessments import AssessmentProvider, human_submission
from tests.integration.test_academic_context import BASE, REQUEST, configured, research_context
from tests.unit.test_rubric_understanding import approve


def test_human_can_read_frozen_standards_before_ai_without_calibration_examples(tmp_path):
    app = create_app(
        Settings(
            _env_file=None,
            config_dir=configured(tmp_path),
            document_store_dir=tmp_path / "documents",
        )
    )
    with patch("app.main.create_provider", return_value=AssessmentProvider()), TestClient(app) as c:
        service = app.state.runtime.assessments
        profile = service.profiles.get("pa1-example", "PA1")
        context = research_context(profile)
        context.interpretations[1].evaluation_anchors = ["anchor"]
        approve(service.academic_contexts, context, profile)
        key = c.post(BASE, json=REQUEST).json()["id"]
        path = BASE + "/" + key
        response = c.get(path + "/academic-context")
        assert response.status_code == 200 and "SYNTHETIC_EXPECTATION" in response.text
        assert "SYNTHETIC_CALIBRATION_EXCERPT" not in response.text
        assert "SYNTHETIC_ANCHOR" not in response.text
        assert not response.json()["criteria"][1]["interpretation"]["evaluation_anchors"]
        assert service.records[key].budget.calls == 0
        assert c.get(path + "/comparison").status_code == 409
        human = human_submission()
        human["criteria"][0].update(assessability="NOT_APPLICABLE", judgment="NEGATIVE")
        assert c.post(path + "/human-review", json=human).status_code == 422
        human["criteria"][0]["judgment"] = "NOT_ASSESSABLE"
        assert c.post(path + "/human-review", json=human).status_code == 200
        token = service.records[key].human_snapshot
        assert '"assessability": "NOT_APPLICABLE"' in token
        assert c.get(path + "/academic-context").json() == response.json()
        service.records[key].academic_context["context"]["version"] = "tampered"
        assert c.get(path + "/academic-context").status_code == 409


def test_one_review_validates_context_once_and_does_not_reload_per_criterion(tmp_path):
    config = RuntimeConfig(configured(tmp_path))
    gateway = LLMGateway(config.models, {"ollama": DemoProvider()}, config.policy)
    with patch("app.assessments.ai_review.review_context", wraps=review_context) as validate:
        result = asyncio.run(
            run_experiment(gateway, config, ExperimentRequest(architectures=["D"], repeats=1))
        )
    assert result["complete"] and validate.call_count == 1


def test_invalid_context_fails_lab_conditions_without_aborting_or_inference(tmp_path):
    directory = configured(tmp_path)
    path = directory / "institutions/dhbw/mosbach/academic_context/approval-invalid.json"
    path.write_text('{"unexpected": "SYNTHETIC_PRIVATE_ERROR"}', encoding="utf-8")
    config = RuntimeConfig(directory)
    gateway = LLMGateway(config.models, {"ollama": DemoProvider()}, config.policy)
    result = asyncio.run(
        run_experiment(
            gateway,
            config,
            ExperimentRequest(
                architectures=["D"], repeats=1, methodology_conditions=["catalog", "rubiscot"]
            ),
        )
    )
    assert not result["complete"] and len(result["results"]) == 2
    assert result["total_model_calls"] == 0
    assert all(r["error_code"] == 409 for r in result["results"])
    assert "SYNTHETIC_PRIVATE_ERROR" not in json.dumps(result)


def test_human_ui_restores_references_and_applicability_after_leaving_form():
    script = """
import streamlit as st
from frontend.assessment_review import render_human
if st.toggle("Andere Ansicht"):
    st.text("Andere Ansicht")
else:
    render_human("/case", [{"id": "method", "description": "Synthetische Methode"}])
"""
    posted = []

    def backend(method, path, **kwargs):
        posted.append((method, path, kwargs))
        return {}

    with patch("frontend.assessment_review.request_backend", side_effect=backend):
        ui = AppTest.from_string(script).run()
        next(s for s in ui.selectbox if s.label == "Beurteilbarkeit").select("NOT_APPLICABLE")
        next(t for t in ui.text_area if t.label == "Beobachtungen").set_value("Nicht anwendbar")
        next(t for t in ui.text_area if t.label == "Begründung").set_value(
            "Synthetische Begründung"
        )
        next(t for t in ui.text_input if t.label == "Relevante Seiten oder Kapitel").set_value(
            "S. 3"
        )
        next(b for b in ui.button if b.label == "Entwurf in Sitzung speichern").click().run()
        assert not ui.exception and not posted
        next(t for t in ui.toggle if t.label == "Andere Ansicht").set_value(True).run()
        next(t for t in ui.toggle if t.label == "Andere Ansicht").set_value(False).run()
        assert not ui.exception
        assert (
            next(t for t in ui.text_input if t.label == "Relevante Seiten oder Kapitel").value
            == "S. 3"
        )
        assert (
            next(s for s in ui.selectbox if s.label == "Beurteilbarkeit").value == "NOT_APPLICABLE"
        )
        next(c for c in ui.checkbox if "Erstbewertung ausdrücklich" in c.label).check()
        next(
            b for b in ui.button if b.label == "Erstbewertung unveränderlich freigeben"
        ).click().run()
        assert not ui.exception and len(posted) == 1
        row = posted[0][2]["json"]["criteria"][0]
        assert row["references"] == "S. 3" and row["judgment"] == "NOT_ASSESSABLE"
        assert row["assessability"] == "NOT_APPLICABLE"


def test_context_ui_does_not_fetch_any_model_or_comparison_data():
    from app.assessments.rubric_understanding import (
        AcademicContextRegistry,
        assessment_context_view,
    )

    from tests.unit.test_rubric_understanding import profile

    catalog = profile()
    payload = AcademicContextRegistry(
        CONFIG / "institutions/dhbw/mosbach/academic_context"
    ).resolve(catalog, "data_science_ai", None)
    calls = []

    def backend(method, path, **kwargs):
        calls.append((method, path))
        return assessment_context_view(payload, catalog)

    with patch("frontend.assessment_review.request_backend", side_effect=backend):
        ui = AppTest.from_string(
            "from frontend.assessment_review import render_academic_context\n"
            'render_academic_context("/case")'
        ).run()
        assert not calls
        ui.toggle[0].set_value(True).run()
        assert not ui.exception and calls == [("GET", "/case/academic-context")]
        assert any("keine zusätzliche Fachfreigabe" in c.value for c in ui.caption)
