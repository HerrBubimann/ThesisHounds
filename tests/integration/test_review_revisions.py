"""Stale forms must never silently become the latest human decision or note."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from frontend.api_client import read_response
from tests.fixtures import CONFIG
from tests.fixtures.assessments import AssessmentProvider, human_submission


@pytest.fixture(params=["AI_ASSISTED", "MANUAL_ONLY"])
def review_api(tmp_path, request):
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    provider = AssessmentProvider()
    with patch("app.main.create_provider", return_value=provider), TestClient(app) as client:
        key = client.post(
            "/api/v1/assessments",
            json={
                "work_type": "PA1",
                "profile_id": "pa1-example",
                "profile_confirmed": True,
                "mode": request.param,
            },
        ).json()["id"]
        path = "/api/v1/assessments/" + key
        assert client.post(path + "/human-review", json=human_submission()).is_success
        if request.param == "AI_ASSISTED":
            assert client.post(path + "/ai-review").status_code == 202

            async def wait():
                await app.state.runtime.assessments.tasks[key]

            client.portal.call(wait)
            assert client.post(path + "/release", json={"confirmed": True}).is_success
            assert client.post(path + "/manual-review", json={"confirmed": True}).is_success
        yield app.state.runtime.assessments, client, path, key, provider


def decision(**changes):
    return {
        "criterion_id": "literature",
        "include_ai_finding": False,
        "conclusion": "SYNTHETIC_CONCLUSION",
        "rationale": "SYNTHETIC_REASON",
        **changes,
    }


def test_concurrent_decision_writers_cannot_replace_the_same_read_revision(review_api):
    service, client, path, key, provider = review_api
    first = client.post(path + "/decisions", json=decision()).json()
    record = service.records[key]
    audit_size, ledger_size, calls = (
        len(record.audit),
        len(record.decision_ledger),
        len(provider.contexts),
    )
    payload = decision(expected_revision=first["revision"])
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(lambda _: client.post(path + "/decisions", json=payload), range(2))
        )
    assert sorted(r.status_code for r in responses) == [200, 409]
    rejected = next(r for r in responses if r.status_code == 409)
    assert rejected.json()["code"] == "REVIEW_REVISION_CONFLICT"
    assert len(record.decisions) == 2
    assert len(record.audit) == audit_size + 1 and len(record.decision_ledger) == ledger_size + 1
    assert len(provider.contexts) == calls
    assert "expected_revision" not in client.get(path + "/decisions").json()[-1]
    # Omitting a revision cannot bypass the protection for existing content.
    assert client.post(path + "/decisions", json=decision()).status_code == 409


def test_revision_is_scoped_to_the_criterion_and_expiry_does_not_move_on_write(review_api):
    service, client, path, key, _ = review_api
    expires = client.get(path).json()["expires_at"]
    first = client.post(path + "/decisions", json=decision()).json()
    assert client.post(path + "/decisions", json=decision(criterion_id="methodology")).is_success
    assert client.post(
        path + "/decisions", json=decision(expected_revision=first["revision"])
    ).is_success
    assert client.get(path).json()["expires_at"] == expires
    expected = service.records[key].created_at + timedelta(
        seconds=service.config.limits.retention_seconds
    )
    assert datetime.fromisoformat(expires) == expected


def test_expired_case_is_still_removed_at_the_existing_retention_boundary(review_api):
    service, client, path, key, _ = review_api
    service.records[key].created_at = datetime.now(UTC) - timedelta(
        seconds=service.config.limits.retention_seconds + 1
    )
    assert client.get(path).status_code == 404
    assert key not in service.records


def test_decision_readback_obeys_the_case_acl(review_api):
    service, client, path, key, _ = review_api
    assert client.get(path + "/decisions").json() == []
    service.access.assignments[key] = frozenset({"another-reviewer"})
    assert client.get(path + "/decisions").status_code == 404


@pytest.mark.parametrize("review_api", ["AI_ASSISTED"], indirect=True)
def test_concurrent_note_revisions_only_append_one_successful_change(review_api):
    service, client, path, key, provider = review_api
    note = {"criterion_id": "literature", "text": "SYNTHETIC_INITIAL_NOTE"}
    first = client.post(path + "/reviewer-notes", json=note).json()
    record = service.records[key]
    audit_size, ledger_size, calls = (
        len(record.audit),
        len(record.decision_ledger),
        len(provider.contexts),
    )
    update = {**note, "note_id": first["id"], "expected_revision": first["revision"]}
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(
            pool.map(lambda _: client.post(path + "/reviewer-notes", json=update), range(2))
        )
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert len(record.reviewer_notes) == 2
    assert len(record.audit) == audit_size + 1 and len(record.decision_ledger) == ledger_size + 1
    assert len(provider.contexts) == calls
    assert "expected_revision" not in next(r for r in responses if r.is_success).json()
    assert (
        client.post(path + "/reviewer-notes", json={**note, "expected_revision": 1}).status_code
        == 409
    )


@pytest.mark.parametrize("review_api", ["AI_ASSISTED"], indirect=True)
def test_workspace_progress_counts_history_and_supplements_without_duplicate_ids(review_api):
    from app.assessments.workspace_view import build_workspace

    service, _, _, key, _ = review_api
    record = service.records[key]
    primary, second = record.ai[:2]
    extra = primary.model_copy(
        deep=True, update={"finding_id": "synthetic-supplement", "supplemental": []}
    )
    primary.supplemental = [extra, extra.model_copy(deep=True)]
    record.finding_feedback = [
        {"finding_id": primary.finding_id},
        {"finding_id": primary.finding_id},
        {"finding_id": extra.finding_id},
        {"finding_id": second.finding_id},
        {"finding_id": "synthetic-unknown"},
    ]
    progress = build_workspace(record)["progress"]
    assert progress[primary.criterion_id]["feedback_count"] == 3
    assert progress[second.criterion_id]["feedback_count"] == 1
    assert progress[record.ai[-1].criterion_id]["feedback_count"] == 0


@pytest.mark.parametrize("invalid", [-1, True, "1"])
def test_revision_input_is_strict_and_cannot_change_history(review_api, invalid):
    service, client, path, key, _ = review_api
    assert (
        client.post(path + "/decisions", json=decision(expected_revision=invalid)).status_code
        == 422
    )
    assert not service.records[key].decisions


def test_two_ui_tabs_keep_their_read_revision_and_draft_until_explicit_reconciliation(review_api):
    _, client, path, key, _ = review_api

    def backend(method, target, **kwargs):
        return read_response(client.request(method, target, **kwargs))

    def field(ui, label):
        return next(item for item in ui.text_area if item.label == label)

    def click(ui, label):
        next(item for item in ui.button if item.label == label).click().run()
        assert not ui.exception

    with (
        patch("frontend.assessment_review.request_backend", side_effect=backend),
        patch("frontend.api_client.request_backend", side_effect=backend),
    ):
        tabs = []
        for _ in range(2):
            ui = AppTest.from_string(
                "from frontend.assessment_review import render_assessment_review\n"
                "render_assessment_review()",
                default_timeout=10,
            )
            ui.session_state.assessment_id = key
            ui.run()
            assert not ui.exception
            tabs.append(ui)
        for ui, text in zip(tabs, ["SYNTHETIC_TAB_A", "SYNTHETIC_TAB_B"], strict=True):
            field(ui, "Menschliche Schlussfolgerung").set_value(text)
            field(ui, "Begründung der Entscheidung").set_value("SYNTHETIC_REASON")
            for item in ui.selectbox:
                if item.label == "KI-Befund übernehmen?":
                    item.select("Nein")
        click(tabs[0], "Entscheidung versioniert speichern")
        click(tabs[1], "Entscheidung versioniert speichern")
        assert tabs[1].error
        assert field(tabs[1], "Menschliche Schlussfolgerung").value == "SYNTHETIC_TAB_B"
        assert client.get(path + "/decisions").json()[-1]["conclusion"] == "SYNTHETIC_TAB_A"
        assert any("SYNTHETIC_TAB_A" in item.value for item in tabs[1].text)
        click(tabs[1], "Vergleich bestätigen und Entwurf behalten")
        assert field(tabs[1], "Menschliche Schlussfolgerung").value == "SYNTHETIC_TAB_B"
        click(tabs[1], "Entscheidung versioniert speichern")
        assert client.get(path + "/decisions").json()[-1]["conclusion"] == "SYNTHETIC_TAB_B"


@pytest.mark.parametrize("review_api", ["AI_ASSISTED"], indirect=True)
def test_note_editor_keeps_a_stale_draft_when_another_tab_saves(review_api):
    _, client, path, key, _ = review_api
    first = client.post(
        path + "/reviewer-notes", json={"criterion_id": "literature", "text": "SYNTHETIC_ORIGINAL"}
    ).json()

    def backend(method, target, **kwargs):
        return read_response(client.request(method, target, **kwargs))

    with (
        patch("frontend.assessment_review.request_backend", side_effect=backend),
        patch("frontend.api_client.request_backend", side_effect=backend),
    ):
        ui = AppTest.from_string(
            "from frontend.assessment_review import render_assessment_review\n"
            "render_assessment_review()",
            default_timeout=10,
        )
        ui.session_state.assessment_id = key
        ui.run()
        next(
            item for item in ui.selectbox if item.label == "Vorhandene Anmerkung überarbeiten"
        ).select(first["id"]).run()
        next(
            item for item in ui.text_area if item.label == "Gutachteranmerkung / Antwort"
        ).set_value("SYNTHETIC_LOCAL_DRAFT")
        assert client.post(
            path + "/reviewer-notes",
            json={
                "note_id": first["id"],
                "criterion_id": "literature",
                "text": "SYNTHETIC_OTHER_TAB",
                "expected_revision": first["revision"],
            },
        ).is_success
        next(
            item for item in ui.button if item.label == "Gutachteranmerkung speichern"
        ).click().run()
        assert not ui.exception and ui.error
        assert (
            next(
                item for item in ui.text_area if item.label == "Gutachteranmerkung / Antwort"
            ).value
            == "SYNTHETIC_LOCAL_DRAFT"
        )
        next(
            item for item in ui.button if item.label == "Vergleich bestätigen und Entwurf behalten"
        ).click().run()
        assert not ui.exception
        next(
            item for item in ui.button if item.label == "Gutachteranmerkung speichern"
        ).click().run()
        assert not ui.exception
        notes = client.get(path + "/comparison").json()["reviewer_workspace"]["notes"]
        assert notes[0]["text"] == "SYNTHETIC_LOCAL_DRAFT"
