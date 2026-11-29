"""Exercise genuine fragment reruns, including fresh backend checks after a denial."""

from dataclasses import replace
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.local_script_runner import LocalScriptRunner

from frontend.api_client import BackendError

PATH = "/api/v1/assessments/synthetic"
RECORD = {
    "profile": {"criteria": [{"id": "methodology", "description": "SYNTHETIC_CRITERION"}]},
    "source_sha256": "a" * 64,
    "document_version": "synthetic-version",
}
COMPARISON = {
    "criteria": [
        {
            "criterion_id": "methodology",
            "status": "AGREEMENT",
            "human": {"judgment": "MIXED", "observations": "SYNTHETIC_HUMAN"},
            "ai": {
                "finding_id": "synthetic-finding",
                "criterion_id": "methodology",
                "kind": "WEAKNESS",
                "judgment": "MIXED",
                "description": "SYNTHETIC_FINDING",
                "rationale": "SYNTHETIC_REASON",
                "supplemental": [],
            },
        }
    ],
    "finding_feedback": [],
}
DOCUMENT = {"document_id": "synthetic", "pages": {"1": "SYNTHETIC_TEXT"}, "source_sha256": "a" * 64}


def run_widget_fragment(ui, widget):
    # AppTest normally requests a whole-script rerun even for fragment widgets. Use the
    # fragment ID registered by Streamlit to reproduce the browser's scoped request.
    metadata = ui._session_state._state.get_widget_metadata(widget.id)
    assert metadata.fragment_id
    original = LocalScriptRunner.request_rerun
    original_init = LocalScriptRunner.__init__

    def init(runner, *args, **kwargs):
        original_init(runner, *args, **kwargs)
        # AppTest creates a new runner with a queued full run. Consume that bootstrap
        # request so it cannot override the browser-like fragment request below.
        runner._requests.on_scriptrunner_ready()

    def scoped(runner, data):
        return original(runner, replace(data, fragment_id=metadata.fragment_id))

    with (
        patch.object(LocalScriptRunner, "__init__", init),
        patch.object(LocalScriptRunner, "request_rerun", scoped),
    ):
        ui.run()


@pytest.mark.parametrize(
    "field,denied",
    [
        ("Befunde durchsuchen", False),
        ("Auf dieser Seite suchen", False),
        ("Befunde durchsuchen", True),
        ("Auf dieser Seite suchen", True),
        ("Original-PDF anzeigen", False),
        ("Original-PDF anzeigen", True),
    ],
)
def test_text_and_finding_filters_do_not_reload_pdf_and_recheck_current_access(field, denied):
    calls = []
    blocked = False

    def backend(method, target):
        assert method == "GET"
        calls.append(target)
        if blocked:
            raise BackendError("SYNTHETIC_ACCESS_DENIED")
        return DOCUMENT if target.endswith("/document") else COMPARISON

    def pdf(target):
        calls.append(target)
        if blocked:
            raise BackendError("SYNTHETIC_ACCESS_DENIED")
        return b"%PDF-SYNTHETIC"

    with (
        patch("frontend.api_client.request_backend", side_effect=backend),
        patch("frontend.api_client.request_pdf", side_effect=pdf),
        patch("frontend.evidence.st.pdf"),
    ):
        ui = AppTest.from_string(
            "from frontend.evidence import review_explorer\n"
            f"review_explorer({PATH!r}, {RECORD!r}, {COMPARISON!r})"
        ).run()
        if field == "Original-PDF anzeigen":
            widget = next(item for item in ui.toggle if item.label == field)
            widget.set_value(True)
        else:
            next(item for item in ui.toggle if item.label == "Original-PDF anzeigen").set_value(
                True
            ).run()
            assert not ui.exception and PATH + "/original-pdf" in calls
            widget = next(item for item in ui.text_input if item.label == field)
            widget.set_value("SYNTHETIC")
        calls.clear()
        blocked = denied
        run_widget_fragment(ui, widget)
        assert not ui.exception
        expected = {
            "Befunde durchsuchen": "/comparison",
            "Auf dieser Seite suchen": "/document",
            "Original-PDF anzeigen": "/original-pdf",
        }[field]
        assert calls == [PATH + expected]
        if denied:
            assert ui.error or ui.warning
