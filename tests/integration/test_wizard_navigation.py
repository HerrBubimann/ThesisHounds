"""Click the step buttons against the real API without bypassing prerequisite checks."""

from types import SimpleNamespace
from unittest.mock import patch

from app.services.document_store import approve_test_upload
from streamlit.testing.v1 import AppTest

from tests.fixtures.pdf_import import (
    BASE,
    approval,
    completed,
    import_api,
    multipage_pdf,
)


def step_button(ui, step):
    return next(button for button in ui.button if button.key == f"wizard_nav_{step}")


def jump(ui, step):
    assert not step_button(ui, step).disabled
    step_button(ui, step).click().run()
    assert not ui.exception
    assert ui.session_state.wizard_step == step


def start_ui(client):
    def backend(method, path, **kwargs):
        response = client.request(method, path, **kwargs)
        assert response.is_success, response.text
        return response.json()

    return patch("frontend.api_client.request_backend", side_effect=backend)


def choose_initial_context(ui):
    next(box for box in ui.selectbox if box.label == "Jahrgang").select("DS23").run()
    jump(ui, 2)
    jump(ui, 3)
    ui.checkbox[0].check().run()
    jump(ui, 4)
    jump(ui, 5)


def test_steps_unlock_only_after_preceding_inputs_and_jumps_never_create_a_case(tmp_path):
    with import_api(tmp_path) as (service, client, _, provider), start_ui(client):
        ui = AppTest.from_string(
            "from frontend.pages import creation_wizard\ncreation_wizard()"
        ).run()
        assert not ui.exception
        assert all(step_button(ui, step).disabled for step in range(2, 6))
        next(box for box in ui.selectbox if box.label == "Jahrgang").select("DS23").run()
        assert not step_button(ui, 2).disabled and step_button(ui, 3).disabled
        jump(ui, 2)
        assert not step_button(ui, 3).disabled and step_button(ui, 4).disabled
        jump(ui, 3)
        assert step_button(ui, 4).disabled and step_button(ui, 5).disabled
        ui.checkbox[0].check().run()
        jump(ui, 4)
        jump(ui, 5)
        assert next(
            button for button in ui.button if button.label == "Begutachtung anlegen"
        ).disabled
        assert not service.records and not service.pdf_imports and not provider.contexts


def test_round_trip_keeps_choices_but_changed_work_type_requires_review_again(tmp_path):
    with import_api(tmp_path) as (service, client, _, _), start_ui(client):
        ui = AppTest.from_string(
            "from frontend.pages import creation_wizard\ncreation_wizard()"
        ).run()
        choose_initial_context(ui)
        assert not ui.radio
        ui.checkbox[0].check().run()
        jump(ui, 1)
        assert next(box for box in ui.selectbox if box.label == "Jahrgang").value == "DS23"
        assert not step_button(ui, 5).disabled
        jump(ui, 2)
        assert ui.session_state.wizard_payload["profile_id"] == "pa1-example"
        jump(ui, 3)
        assert ui.checkbox[0].value
        jump(ui, 5)
        assert not ui.radio and ui.checkbox[0].value
        assert ui.session_state.wizard_payload["mode"] == "AI_ASSISTED"
        jump(ui, 1)
        next(box for box in ui.selectbox if box.label == "Arbeitstyp").select("BA").run()
        assert all(step_button(ui, step).disabled for step in range(3, 6))
        assert "profile_id" not in ui.session_state.wizard_payload
        jump(ui, 2)
        jump(ui, 3)
        assert not ui.checkbox[0].value
        ui.checkbox[0].check().run()
        jump(ui, 4)
        assert ui.selectbox[0].value == "ba-example"
        jump(ui, 5)
        assert not ui.radio and not ui.checkbox[0].value
        assert not service.records and not service.pdf_imports


def test_pdf_selection_survives_step_jump_when_file_widget_is_no_longer_mounted(tmp_path):
    data = multipage_pdf(["SYNTHETIC_WIZARD_RETAINED_PDF"])
    selected_file = SimpleNamespace(
        name="synthetic-navigation.pdf", size=len(data), getvalue=lambda: data
    )
    with import_api(tmp_path) as (service, client, root, _), start_ui(client):
        approve_test_upload(root, data, approval())
        with patch("streamlit.file_uploader", side_effect=lambda *args, **kwargs: selected_file):
            ui = AppTest.from_string(
                "from frontend.pages import creation_wizard\ncreation_wizard()", default_timeout=15
            ).run()
            next(box for box in ui.selectbox if box.label == "Jahrgang").select("DS23").run()
            jump(ui, 2)
            ui.radio[0].set_value("Vollständige PDF hochladen").run()
            jump(ui, 3)
            ui.checkbox[0].check().run()
            jump(ui, 4)
            jump(ui, 5)
            ui.checkbox[0].check().run()
            selected_file = None
            jump(ui, 2)
            assert ui.session_state.wizard_pdf_bytes == data
            assert any("Auswahl beibehalten" in caption.value for caption in ui.caption)
            jump(ui, 5)
            assert ui.checkbox[0].value
            next(
                button for button in ui.button if button.label == "Begutachtung anlegen"
            ).click().run()
            assert not ui.exception
            key = ui.session_state.wizard_import_id
            row = completed(service, client, key)
            assert row["state"] == "PREVIEW_AVAILABLE"
            assert client.get(BASE + "/" + key + "/original-pdf").content == data
            assert not service.records


def test_stale_manual_draft_needs_new_confirmation_and_existing_manual_case_is_unchanged(tmp_path):
    with import_api(tmp_path) as (service, client, _, provider), start_ui(client):
        existing = client.post(
            "/api/v1/assessments",
            json={
                "work_type": "PA1",
                "profile_id": "pa1-example",
                "profile_confirmed": True,
                "mode": "MANUAL_ONLY",
            },
        ).json()["id"]
        ui = AppTest.from_string(
            "from frontend.pages import creation_wizard\ncreation_wizard()"
        ).run()
        choose_initial_context(ui)
        ui.checkbox[0].check().run()
        ui.session_state.wizard_payload = {**ui.session_state.wizard_payload, "mode": "MANUAL_ONLY"}
        ui.session_state.wizard_mode = "MANUAL_ONLY"
        ui.run()
        assert not ui.exception and not ui.radio and not ui.checkbox[0].value
        assert ui.session_state.wizard_payload["mode"] == "AI_ASSISTED"
        assert next(
            button for button in ui.button if button.label == "Begutachtung anlegen"
        ).disabled
        assert len(service.records) == 1 and service.records[existing].mode == "MANUAL_ONLY"
        ui.checkbox[0].check().run()
        next(button for button in ui.button if button.label == "Begutachtung anlegen").click().run()
        assert not ui.exception
        created = service.records[ui.session_state.assessment_id]
        assert created.mode == "AI_ASSISTED" and not created.human and created.ai_state == "PENDING"
        assert service.records[existing].mode == "MANUAL_ONLY" and not provider.contexts
