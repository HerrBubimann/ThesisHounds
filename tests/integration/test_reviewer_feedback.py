"""Reviewer free-text feedback and the optional per-case catalog draft through the real API."""

import json

from app.assessments.provenance import content_digest

from tests.fixtures.assessments import assessment, human_submission
from tests.fixtures.catalog_import import (
    catalog_payload,
    form_pdf,
    reviewer_feedback,
    table_docx,
)


def test_free_text_feedback_without_catalog_import_is_frozen_with_the_release(tmp_path):
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        assert client.get(path + "/catalog-import-preview").json() == {}
        payload = {**human_submission(), "feedback": reviewer_feedback()}
        assert client.post(path + "/human-review", json=payload).is_success
        snapshot = client.get(path + "/human-review").json()["snapshot"]
        assert snapshot["content"]["feedback"] == reviewer_feedback()
        # Immutable: a second submission is rejected; changed content fails integrity.
        assert client.post(path + "/human-review", json=payload).status_code == 409
        record = app.state.runtime.assessments.records[key]
        record.human.feedback.general = "changed after release"
        response = client.get(path + "/human-review")
        assert response.status_code == 409
        assert response.json()["code"] == "INDEPENDENT_REVIEW_INTEGRITY_FAILED"


def test_feedback_is_optional_and_existing_submissions_keep_working(tmp_path):
    with assessment(tmp_path, release=False) as (_, client, path, _, _):
        assert client.post(path + "/human-review", json=human_submission()).is_success
        assert client.get(path + "/human-review").json()["snapshot"]["content"]["feedback"] is None


def test_invalid_feedback_is_rejected_before_any_state_change(tmp_path):
    with assessment(tmp_path, release=False) as (_, client, path, _, _):
        for feedback in (
            {"sections": [{"section_id": "7", "remarks": "x"}]},
            {"sections": [{"section_id": "1", "remarks": "x"}] * 2},
            {"general": "x" * 4001},
            {"unknown": "x"},
        ):
            payload = {**human_submission(), "feedback": feedback}
            assert client.post(path + "/human-review", json=payload).status_code == 422
        assert not client.get(path).json()["human_completed"]


def test_catalog_draft_lifecycle_never_changes_profile_binding_or_review(tmp_path):
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        record = app.state.runtime.assessments.records[key]
        before = (record.confirmed_binding, content_digest(record.profile.model_dump()))
        draft = client.post(
            path + "/catalog-import-preview", json=catalog_payload(form_pdf(), "pdf")
        ).json()
        assert (draft["status"], draft["active"], draft["model_used"]) == ("DRAFT", False, False)
        assert draft["approval"] == "REQUIRES_SUBJECT_APPROVAL"
        assert draft["binding"] == record.confirmed_binding
        assert client.get(path + "/catalog-import-preview").json() == draft
        target = next(e for e in draft["entries"] if e["entry_id"].startswith("draft-"))
        edit = {
            "revision": 1,
            "entries": [{"entry_id": target["entry_id"], "description": "Menschlich korrigiert"}],
        }
        edited = client.post(path + "/catalog-import-preview/edits", json=edit).json()
        assert edited["revision"] == 2
        changed = next(e for e in edited["entries"] if e["entry_id"] == target["entry_id"])
        assert changed["edited_by_human"] and changed["description"] == "Menschlich korrigiert"
        stale = client.post(path + "/catalog-import-preview/edits", json=edit)
        assert stale.status_code == 409
        assert stale.json()["code"] == "CATALOG_DRAFT_REVISION_CONFLICT"
        assert (record.confirmed_binding, content_digest(record.profile.model_dump())) == before
        # The human review still uses the confirmed profile; the draft does not add criteria.
        assert client.post(path + "/human-review", json=human_submission()).is_success
        assert client.delete(path + "/catalog-import-preview").json() == {"status": "DISCARDED"}
        assert client.get(path + "/catalog-import-preview").json() == {}
        actions = [entry["action"] for entry in record.audit]
        assert {"CATALOG_DRAFT_IMPORTED", "CATALOG_DRAFT_EDITED", "CATALOG_DRAFT_DISCARDED"} <= (
            set(actions)
        )
        # Audit events are metadata only.
        assert "Menschlich korrigiert" not in json.dumps(record.audit)


def test_docx_catalog_is_editable_and_deleted_with_the_case(tmp_path):
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        response = client.post(
            path + "/catalog-import-preview", json=catalog_payload(table_docx(), "docx")
        )
        assert response.is_success
        assert app.state.runtime.assessments.records[key].catalog_draft
        assert client.delete(path).status_code == 204
        assert key not in app.state.runtime.assessments.records
        assert client.get(path + "/catalog-import-preview").status_code == 404
