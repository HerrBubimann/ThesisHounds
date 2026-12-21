"""Reviewer feedback fields and the catalog draft panel through Streamlit and the real API."""

from unittest.mock import patch

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from frontend.api_client import BackendError
from frontend.assessment_review import FEEDBACK_SECTIONS
from tests.fixtures import CONFIG
from tests.fixtures.assessments import BASE, AssessmentProvider
from tests.fixtures.catalog_import import catalog_payload, form_pdf

SCRIPT = (
    "from frontend.assessment_review import render_assessment_review\nrender_assessment_review()"
)


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def ui_for_case(tmp_path):
    return create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))


def run_ui(api, client, key):
    def backend(method, path, **kwargs):
        response = client.request(method, path, **kwargs)
        if response.is_error:
            raise BackendError("Aktion nicht freigegeben")
        return response.json()

    patches = (
        patch("frontend.assessment_review.request_backend", side_effect=backend),
        patch("frontend.api_client.request_backend", side_effect=backend),
    )
    for item in patches:
        item.start()
    app = AppTest.from_string(SCRIPT, default_timeout=10)
    app.session_state.assessment_id = key
    app.run()
    assert not app.exception
    return app, patches


def test_feedback_fields_are_optional_and_released_with_the_initial_review(tmp_path):
    api = ui_for_case(tmp_path)
    with (
        patch("app.main.create_provider", return_value=AssessmentProvider()),
        TestClient(api) as client,
    ):
        key = client.post(
            BASE, json={"work_type": "PA1", "profile_id": "pa1-example", "profile_confirmed": True}
        ).json()["id"]
        app, patches = run_ui(api, client, key)
        try:
            labels = [area.label for area in app.text_area]
            for section_id, title in FEEDBACK_SECTIONS.items():
                assert f"Bemerkungen {section_id}. {title}" in labels
            assert "Zusammenfassendes Feedback" in labels
            for box in app.selectbox:
                if box.label == "Einschätzung":
                    box.select("MIXED")
            for area in app.text_area:
                if area.label in {"Beobachtungen", "Begründung"}:
                    area.set_value("Synthetische Beobachtung")
            next(a for a in app.text_area if a.label.startswith("Bemerkungen 2.")).set_value(
                "Synthetisches Abschnittsfeedback"
            )
            click(app, "Entwurf in Sitzung speichern")
            assert app.session_state[f"{BASE}/{key}_feedback_draft"]["sections"] == [
                {"section_id": "2", "remarks": "Synthetisches Abschnittsfeedback"}
            ]
            next(box for box in app.checkbox if box.label.startswith("Ich schließe")).check()
            click(app, "Erstbewertung unveränderlich freigeben")
            feedback = api.state.runtime.assessments.records[key].human.feedback
            assert feedback.general == ""
            assert [s.section_id for s in feedback.sections] == ["2"]
        finally:
            for item in patches:
                item.stop()


def test_catalog_draft_panel_shows_draft_status_and_can_be_discarded(tmp_path):
    api = ui_for_case(tmp_path)
    with (
        patch("app.main.create_provider", return_value=AssessmentProvider()),
        TestClient(api) as client,
    ):
        key = client.post(
            BASE, json={"work_type": "PA1", "profile_id": "pa1-example", "profile_confirmed": True}
        ).json()["id"]
        path = f"{BASE}/{key}"
        client.post(path + "/catalog-import-preview", json=catalog_payload(form_pdf(), "pdf"))
        app, patches = run_ui(api, client, key)
        try:
            # Rendering alone does not call the backend; loading is an explicit action.
            assert not any("ENTWURF" in item.value for item in app.warning)
            click(app, "Gespeicherten Katalogentwurf laden")
            assert any("ENTWURF" in item.value for item in app.warning)
            click(app, "Änderungen im Entwurf speichern")
            assert client.get(path + "/catalog-import-preview").json()["revision"] == 2
            click(app, "Katalogentwurf verwerfen")
            assert client.get(path + "/catalog-import-preview").json() == {}
            assert any(b.label == "Katalog lokal einlesen" for b in app.button)
        finally:
            for item in patches:
                item.stop()
