"""Streamlit UI to real API/worker to explicit adoption. Only file selection is injected."""

from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from app.services.document_store import approve_test_upload
from streamlit.testing.v1 import AppTest

from tests.fixtures.pdf_import import (
    BASE,
    adopt,
    approval,
    completed,
    import_api,
    multipage_pdf,
    upload,
)


def click(ui, title):
    next(b for b in ui.button if b.label == title).click().run()
    assert not ui.exception


@pytest.mark.parametrize("work_type", ["PA1", "PA2", "BA"])
def test_wizard_upload_preview_confirmation_creates_real_case(tmp_path, work_type):
    data = multipage_pdf(["1 Einleitung. Synthetic question.", "2 Methodik. Synthetic method."])
    selected_file = SimpleNamespace(
        name="synthetic-test.pdf", size=len(data), getvalue=lambda: data
    )
    with import_api(tmp_path) as (service, client, root, provider):
        approve_test_upload(root, data, approval())
        calls = []

        def backend(method, path, **kwargs):
            calls.append((method, path))
            response = client.request(method, path, **kwargs)
            assert response.is_success, response.text
            if response.status_code == 204:
                return {}
            return response.json()

        with (
            patch("frontend.api_client.request_backend", side_effect=backend),
            patch("streamlit.file_uploader", return_value=selected_file),
        ):
            ui = AppTest.from_string(
                "from frontend.pages import creation_wizard\ncreation_wizard()", default_timeout=15
            ).run()
            next(s for s in ui.selectbox if s.label == "Arbeitstyp").select(work_type).run()
            next(s for s in ui.selectbox if s.label == "Jahrgang").select("DS23").run()
            click(ui, "Weiter")
            next(r for r in ui.radio if r.label == "Dokumentquelle").set_value(
                "Vollständige PDF hochladen"
            ).run()
            assert any(t.value == "synthetic-test.pdf" for t in ui.text)
            click(ui, "Weiter")
            ui.checkbox[0].check().run()
            click(ui, "Weiter")
            assert (
                next(s for s in ui.selectbox if s.label == "Bewertungskatalog").value
                == work_type.lower() + "-example"
            )
            click(ui, "Weiter")
            assert not ui.radio
            ui.checkbox[0].check().run()
            click(ui, "Begutachtung anlegen")
            key = ui.session_state.wizard_import_id
            completed(service, client, key)
            ui.run()
            assert not ui.exception and not service.records and not provider.contexts
            assert next(
                b for b in ui.button if b.label == "PDF für Begutachtung übernehmen"
            ).disabled
            assert any("2" in text.value and "Seiten" in text.value for text in ui.markdown)
            next(
                c for c in ui.checkbox if c.label.startswith("Original und Extraktion")
            ).check().run()
            click(ui, "PDF für Begutachtung übernehmen")
            record_id = ui.session_state.assessment_id
            assert service.records[record_id].document.source_sha256
            assert service.records[record_id].mode == "AI_ASSISTED"
            assert not service.records[record_id].human and not service.records[record_id].ai
            assert ("POST", BASE) in calls and ("POST", BASE + "/" + key + "/adopt") in calls
            assert not any(
                path.endswith("/comparison") or path.endswith("/ai-review") for _, path in calls
            )


def test_partial_preview_disables_confirmation_and_offers_complete_erasure(tmp_path):
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, multipage_pdf([None]))
        completed(service, client, key)

        def backend(method, path, **kwargs):
            response = client.request(method, path, **kwargs)
            assert response.is_success
            return {} if response.status_code == 204 else response.json()

        with patch("frontend.api_client.request_backend", side_effect=backend):
            ui = AppTest.from_string(
                "import streamlit as st\nfrom frontend.pdf_import import import_preview\n"
                "if st.session_state.get('wizard_import_id'):\n"
                "    import_preview(st.session_state.wizard_import_id)",
                default_timeout=15,
            )
            ui.session_state.wizard_import_id = key
            ui.run()
            assert not ui.exception
            assert next(
                c for c in ui.checkbox if c.label.startswith("Original und Extraktion")
            ).disabled
            assert next(
                b for b in ui.button if b.label == "PDF für Begutachtung übernehmen"
            ).disabled
            click(ui, "Import verwerfen und Upload löschen")
            assert key not in service.pdf_imports


def test_missing_import_explains_restart_and_allows_upload_again():
    from frontend.api_client import BackendError

    with patch(
        "frontend.api_client.request_backend", side_effect=BackendError("Import nicht verfügbar")
    ):
        ui = AppTest.from_string(
            "import streamlit as st\nfrom frontend.pdf_import import import_preview\n"
            "if st.session_state.get('wizard_import_id'):\n"
            "    import_preview(st.session_state.wizard_import_id)",
        )
        ui.session_state.wizard_import_id = "synthetic-lost-job"
        ui.run()
        assert not ui.exception
        assert any("Backendneustart" in message.value for message in ui.info)
        click(ui, "Zur PDF-Dateiauswahl zurückkehren")
        assert ui.session_state.wizard_step == 2
        assert "wizard_import_id" not in ui.session_state


def test_adopted_import_does_not_offer_metadata_deletion_as_original_erasure(tmp_path):
    with import_api(tmp_path) as (service, client, root, _):
        data = multipage_pdf(["SYNTHETIC_OWNERSHIP_TRANSFER"])
        key = upload(client, root, data)
        record_id = adopt(client, key, completed(service, client, key)).json()["id"]

        def backend(method, path, **kwargs):
            response = client.request(method, path, **kwargs)
            assert response.is_success
            return response.json()

        with patch("frontend.api_client.request_backend", side_effect=backend):
            ui = AppTest.from_string(
                f"from frontend.pdf_import import import_preview\nimport_preview({key!r})"
            ).run()
            assert not ui.exception
            labels = {button.label for button in ui.button}
            assert "Importmetadaten entfernen" in labels
            assert "Import verwerfen und Upload löschen" not in labels
            assert any("Fallverwaltung" in caption.value for caption in ui.caption)
        assert client.delete(BASE + "/" + key).status_code == 204
        assert client.get("/api/v1/assessments/" + record_id + "/original-pdf").content == data


def test_file_picker_shows_30_mb_and_blocks_oversized_file_before_copying_or_posting(tmp_path):
    selected_file = SimpleNamespace(
        name="synthetic-too-large.pdf", size=30_000_001, getvalue=Mock()
    )
    with import_api(tmp_path) as (service, client, _, _):

        def backend(method, path, **kwargs):
            assert method == "GET"
            response = client.get(path)
            assert response.is_success
            return response.json()

        with (
            patch("frontend.api_client.request_backend", side_effect=backend),
            patch("streamlit.file_uploader", return_value=selected_file) as picker,
        ):
            ui = AppTest.from_string(
                "from frontend.pages import creation_wizard\ncreation_wizard()"
            )
            ui.session_state.wizard_step = 2
            ui.session_state.wizard_use_upload = True
            ui.session_state.wizard_payload = {
                "work_type": "BA",
                "program": "data_science_ai",
                "cohort": "DS23",
            }
            ui.run()
            assert not ui.exception
            assert picker.call_args.kwargs["max_upload_size"] == 30
            assert any("30.000.000" in error.value for error in ui.error)
            assert next(button for button in ui.button if button.label == "Weiter").disabled
            selected_file.getvalue.assert_not_called()
            assert not service.pdf_imports and not service.records
