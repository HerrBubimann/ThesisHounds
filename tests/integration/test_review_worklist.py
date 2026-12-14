"""Released review tasks stay scoped, current and independent of the human first review."""

from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from tests.fixtures.assessments import assessment, human_submission


def missing_context(findings):
    value = findings[0]
    value.description = "SYNTHETIC_CONTEXT_GAP"
    value.judgment = "NOT_ASSESSABLE"
    value.abstention = "INSUFFICIENT_EVIDENCE"
    value.context_trace.update(
        empty=True,
        empty_reason="MODEL_CONTEXT_LIMIT",
        selection=[],
        evidence_availability="UNCLEAR",
        extraction_incomplete=False,
    )
    value.performance.update(semantic_execution="NOT_EXECUTED_NO_CONTEXT", model_calls=0)
    value.evidence_status = "UNVERIFIED"


def test_worklist_requires_release_and_tracks_human_decisions_without_model_calls(tmp_path):
    with assessment(tmp_path, release=False, ai_transform=missing_context) as (
        app,
        client,
        path,
        key,
        provider,
    ):
        assert client.get(path + "/comparison").status_code == 409
        assert "review_worklist" not in client.get(path).json()
        client.post(path + "/human-review", json=human_submission())
        client.post(path + "/release", json={"confirmed": True})
        work = client.get(path + "/comparison").json()["review_worklist"]
        assert work["open_decisions"] == 3
        assert work["criteria"][0]["not_executed_finding_ids"]
        assert work["criteria"][0]["context_issues"][0]["reason"] == "MODEL_CONTEXT_LIMIT"
        calls = len(provider.contexts)
        client.post(path + "/manual-review", json={"confirmed": True})
        response = client.post(
            path + "/decisions",
            json={
                "criterion_id": "literature",
                "include_ai_finding": False,
                "conclusion": "SYNTHETIC_HUMAN_DECISION",
                "rationale": "Synthetic original reviewed.",
            },
        )
        assert response.is_success
        updated = client.get(path + "/comparison").json()["review_worklist"]
        assert updated["open_decisions"] == 2 and updated["criteria"][0]["decision_saved"]
        assert len(provider.contexts) == calls
        assert "SYNTHETIC_HUMAN_DECISION" not in str(provider.contexts)
        app.state.runtime.assessments.access.assignments[key] = frozenset({"foreign"})
        assert client.get(path + "/comparison").status_code == 404


def test_review_overview_and_task_filter_show_missing_execution_without_writing(tmp_path):
    with assessment(tmp_path, ai_transform=missing_context) as (_, client, path, _, _):
        calls = []

        def backend(method, target, **kwargs):
            calls.append((method, target))
            response = client.request(method, target, **kwargs)
            response.raise_for_status()
            return response.json()

        with (
            patch("frontend.assessment_review.request_backend", side_effect=backend),
            patch("frontend.api_client.request_backend", side_effect=backend),
        ):
            ui = AppTest.from_string(
                "from frontend.assessment_review import render_comparison, request_backend\n"
                f"render_comparison({path!r}, request_backend('GET', {path!r}))"
            ).run()
            assert not ui.exception
            assert any(
                m.label == "Prüfschritte ohne Modellaufruf" and m.value == "1" for m in ui.metric
            )
            next(s for s in ui.selectbox if s.label == "Arbeitsvorrat").select(
                "Nicht ausgeführt"
            ).run()
            assert not ui.exception
            assert any("wegen des Modellfensters" in w.value for w in ui.warning)
            assert any("1 Befunde im gewählten Arbeitsvorrat" in c.value for c in ui.caption)
            assert all(method == "GET" for method, _ in calls)
