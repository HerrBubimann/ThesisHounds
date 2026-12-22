"""Reworked review UI: explicit gaps, draft backup, tabbed comparison and case navigation."""

from unittest.mock import patch

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from tests.fixtures import CONFIG
from tests.fixtures.assessments import AssessmentProvider, assessment


def click(ui, title):
    next(b for b in ui.button if b.label == title).click().run()
    assert not ui.exception


def download_labels(ui):
    return [element.proto.label for element in ui.get("download_button")]


def test_release_names_missing_inputs_without_posting_and_offers_a_local_draft_backup():
    script = """
from frontend.assessment_review import render_human
render_human("/case", [
    {"id": "method", "description": "Synthetische Methode"},
    {"id": "extra", "description": "Synthetisch optional", "required": False},
])
"""
    calls = []

    def backend(method, path, **kwargs):
        calls.append((method, path))
        return {}

    with patch("frontend.assessment_review.request_backend", side_effect=backend):
        ui = AppTest.from_string(script).run()
        assert not ui.exception
        assert "Entwurf als JSON-Datei sichern" not in download_labels(ui)
        next(c for c in ui.checkbox if "Erstbewertung ausdrücklich" in c.label).check()
        click(ui, "Erstbewertung unveränderlich freigeben")
        warning = next(w.value for w in ui.warning if "Vor der Freigabe fehlen" in w.value)
        assert "method: Einschätzung, Beobachtungen, Begründung" in warning
        assert "extra" not in warning  # Untouched optional criteria are not demanded.
        assert not calls
        next(t for t in ui.text_area if t.label == "Beobachtungen").set_value("Beobachtung")
        click(ui, "Entwurf in Sitzung speichern")
        assert "Entwurf als JSON-Datei sichern" in download_labels(ui)
        assert any("0 von 1 Pflichtkriterien" in p.proto.text for p in ui.get("progress"))
        assert not calls


def test_comparison_is_tabbed_scopes_extras_per_criterion_and_gates_the_report(tmp_path):
    with assessment(tmp_path) as (_, client, path, _, provider):

        def backend(method, target, **kwargs):
            result = client.request(method, target, **kwargs)
            result.raise_for_status()
            return result.json()

        with (
            patch("frontend.assessment_review.request_backend", side_effect=backend),
            patch("frontend.api_client.request_backend", side_effect=backend),
        ):
            ui = AppTest.from_string(
                "from frontend.assessment_review import render_comparison, request_backend\n"
                f"render_comparison({path!r}, request_backend('GET', {path!r}))",
                default_timeout=15,
            ).run()
            assert not ui.exception
            labels = [tab.label for tab in ui.tabs]  # Includes the explorer's nested tabs.
            assert {
                "Übersicht",
                "Belege & Befunde",
                "Entscheidungen",
                "Gutachten",
                "Weitere Prüfungen",
            } <= set(labels)
            assert any("noch nicht verfügbar" in m.value for m in ui.markdown)
            click(ui, "Ohne KI-Diskussion menschlich prüfen")
            comparison = client.get(path + "/comparison").json()
            criteria = [row["criterion_id"] for row in comparison["criteria"]]
            for criterion in criteria:
                next(s for s in ui.selectbox if s.label == "Menschliche Entscheidung für").select(
                    criterion
                ).run()
                expected = [
                    f["finding_id"]
                    for row in comparison["criteria"]
                    for f in (row.get("ai") or {}).get("supplemental", [])
                    if f["criterion_id"] == criterion
                ]
                extras = next(
                    m for m in ui.multiselect if m.label.startswith("Zusätzliche Befunde")
                )
                assert len(extras.options) == len(expected)
                next(s for s in ui.selectbox if s.label == "KI-Befund übernehmen?").select("Nein")
                next(
                    a for a in ui.text_area if a.label == "Menschliche Schlussfolgerung"
                ).set_value("Synthetische Schlussfolgerung")
                next(a for a in ui.text_area if a.label == "Begründung der Entscheidung").set_value(
                    "Synthetische Begründung"
                )
                click(ui, "Entscheidung versioniert speichern")
            assert client.get(path).json()["state"] == "READY_FOR_FINALIZATION"
            assert "Druckansicht (HTML) herunterladen" in download_labels(ui)
            # No Markdown export: adopted model text must not reach a Markdown viewer.
            assert not any("Markdown" in label for label in download_labels(ui))
            assert any(
                b.label == "Gutachtenentwurf abschließend menschlich freigeben" for b in ui.button
            )
            assert "Synthetische Schlussfolgerung" not in str(provider.contexts)


def test_case_header_returns_to_the_case_list_without_deleting_the_case(tmp_path):
    api = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    with (
        patch("app.main.create_provider", return_value=AssessmentProvider()),
        TestClient(api) as client,
    ):
        key = client.post(
            "/api/v1/assessments",
            json={"work_type": "PA1", "profile_id": "pa1-example", "profile_confirmed": True},
        ).json()["id"]

        def backend(method, target, **kwargs):
            result = client.request(method, target, **kwargs)
            result.raise_for_status()
            return result.json()

        with (
            patch("frontend.assessment_review.request_backend", side_effect=backend),
            patch("frontend.api_client.request_backend", side_effect=backend),
        ):
            ui = AppTest.from_string(
                "from frontend.assessment_review import render_assessment_review\n"
                "render_assessment_review()",
                default_timeout=15,
            )
            ui.session_state.assessment_id = key
            ui.run()
            assert not ui.exception
            assert ui.title[0].value.startswith("PA1")
            assert any("Ihr nächster Schritt" in m.value for m in ui.markdown)
            assert any(t.label == "Dokument neben der Bewertung anzeigen" for t in ui.toggle)
            assert any(b.label == "Bearbeitungsbeginn dokumentieren" for b in ui.button)
            click(ui, "Zur Fallübersicht")
            assert "assessment_id" not in ui.session_state
        assert client.get("/api/v1/assessments/" + key).status_code == 200
