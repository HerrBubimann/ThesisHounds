"""No effective release, decision or finalization without its ledger entry (synthetic cases)."""

import json
from copy import deepcopy

import pytest
from app.assessments.evidence_store import EvidenceStore
from app.assessments.integrity import release_proof
from app.assessments.provenance import content_digest
from app.assessments.state import TerminalState
from app.llm.errors import LLMError

from tests.fixtures.assessments import assessment, human_submission

CONFIRM = {"confirmed": True}


def refused(client, path, detail):
    response = client.get(path + "/comparison")
    assert (response.status_code, response.json()["detail"]) == (409, detail)


@pytest.fixture
def released(tmp_path):
    with assessment(tmp_path) as (app, client, path, key, _):
        yield app.state.runtime.assessments, client, path, key


def test_release_is_bound_to_both_reviews_and_the_evidence(released):
    service, client, path, key = released
    record = service.records[key]
    entry = next(e for e in record.decision_ledger if e["origin"] == "AI_RELEASE")
    assert entry["content"] == release_proof(record)
    assert record.scientific_snapshot_hash in entry["content"].values()
    assert client.get(path + "/comparison").is_success
    # Changed and correctly re-hashed evidence is not what was released.
    from app.assessments.integrity import scientific_snapshot_payload

    record.quality_filter = {**record.quality_filter, "synthetic-change": True}
    record.scientific_snapshot_hash = content_digest(scientific_snapshot_payload(record))
    refused(client, path, "LEDGER_STATE_MISMATCH")


def test_setting_the_release_flag_directly_opens_nothing(tmp_path):
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        record = app.state.runtime.assessments.records[key]
        assert client.post(path + "/human-review", json=human_submission()).is_success
        assert record.human_snapshot and record.ai_snapshot
        record.ai_released = True
        for route in ("", "/comparison", "/s2-results", "/draft", "/decision-ledger"):
            assert client.get(path + route).status_code == 409
        record.ai_released = False
        assert client.post(path + "/release", json=CONFIRM).is_success
        assert client.get(path + "/comparison").is_success


@pytest.mark.parametrize("removed", [1, 2])
def test_removed_last_entries_are_detected_at_the_next_read(released, removed):
    service, client, path, key = released
    record = service.records[key]
    del record.decision_ledger[-removed:]
    refused(client, path, "LEDGER_HEAD_MISMATCH")


def test_entry_missing_in_the_store_is_detected(released):
    service, client, path, key = released
    count = len(service.records[key].decision_ledger)
    service.evidence_store.db.execute(
        "DELETE FROM decision_event WHERE case_id=? AND revision=?", (key, count)
    )
    refused(client, path, "LEDGER_HEAD_MISMATCH")


def test_truncation_in_both_copies_is_detected_while_the_state_depends_on_it(released):
    service, client, path, key = released
    record = service.records[key]
    count = len(record.decision_ledger)
    assert record.decision_ledger[-1]["origin"] == "AI_RELEASE"
    record.decision_ledger.pop()
    service.evidence_store.db.execute(
        "DELETE FROM decision_event WHERE case_id=? AND revision=?", (key, count)
    )
    refused(client, path, "LEDGER_STATE_MISMATCH")
    # Documented limit: whoever also resets the state leaves a consistent, shorter history.
    record.ai_released = False
    assert client.get(path).json()["ai_released"] is False


@pytest.mark.parametrize(
    "attribute",
    [
        "decisions",
        "discussion",
        "finding_feedback",
        "academic_decisions",
        "security_decisions",
        "method_confirmations",
        "reviewer_notes",
    ],
)
def test_recorded_human_acts_need_their_entry(released, attribute):
    service, client, path, key = released
    getattr(service.records[key], attribute).append({"synthetic": "without ledger"})
    refused(client, path, "LEDGER_STATE_MISMATCH")


def test_changed_or_removed_decision_is_detected(released):
    service, client, path, key = released
    record = service.records[key]
    assert client.post(path + "/manual-review", json=CONFIRM).is_success
    assert record.decision_ledger[-1]["origin"] == "DISCUSSION"
    criterion = record.profile.criteria[0].id
    body = {
        "criterion_id": criterion,
        "include_ai_finding": False,
        "conclusion": "Human",
        "rationale": "Synthetic",
    }
    assert client.post(path + "/decisions", json=body).is_success
    assert client.get(path + "/comparison").is_success
    kept = deepcopy(record.decisions)
    record.decisions[0]["conclusion"] = "changed"
    refused(client, path, "LEDGER_STATE_MISMATCH")
    record.decisions.clear()
    refused(client, path, "LEDGER_STATE_MISMATCH")
    record.decisions.extend(kept)
    assert client.get(path + "/comparison").is_success


def test_finalized_needs_the_approval_as_last_entry(released):
    service, client, path, key = released
    service.records[key].terminal = TerminalState.FINALIZED
    refused(client, path, "LEDGER_STATE_MISMATCH")


@pytest.mark.parametrize("action", ["release", "manual-review"])
def test_failed_ledger_write_leaves_the_state_unchanged(tmp_path, monkeypatch, action):
    with assessment(tmp_path, release=action != "release") as (app, client, path, key, _):
        service = app.state.runtime.assessments
        record = service.records[key]
        if action == "release":
            assert client.post(path + "/human-review", json=human_submission()).is_success

        def fail(*_args):
            raise LLMError(409, "SYNTHETIC_LEDGER_FAILURE")

        with monkeypatch.context() as patch:
            patch.setattr(service.evidence_store, "append_decision", fail)
            assert client.post(f"{path}/{action}", json=CONFIRM).status_code == 409
        assert record.ai_released is (action != "release") and not record.discussion
        assert client.post(f"{path}/{action}", json=CONFIRM).is_success


def test_erasure_stays_possible_for_an_inconsistent_case(released):
    service, client, path, key = released
    service.records[key].decision_ledger.clear()
    refused(client, path, "LEDGER_HEAD_MISMATCH")
    assert client.delete(path).status_code == 204
    assert key not in service.records


def test_one_inconsistent_case_does_not_hide_the_others(released):
    service, client, path, key = released
    other = client.post(
        "/api/v1/assessments",
        json={"work_type": "PA1", "profile_confirmed": True, "profile_id": "pa1-example"},
    ).json()["id"]
    service.records[key].decision_ledger.pop()
    rows = {row["id"]: row for row in client.get("/api/v1/assessments").json()}
    assert rows[key]["integrity_error"] == "LEDGER_HEAD_MISMATCH"
    assert rows[other]["integrity_error"] is None
    assert client.get(path).status_code == 409


def test_cancelled_after_release_keeps_the_status_but_no_content(released):
    _, client, path, key = released
    assert client.post(path + "/cancel").json()["state"] == "CANCELLED"
    assert client.get(path).json()["state"] == "CANCELLED"
    rows = client.get("/api/v1/assessments").json()
    assert next(r for r in rows if r["id"] == key)["integrity_error"] is None
    assert client.get(path + "/comparison").status_code == 409


def test_withdrawing_state_that_the_ledger_records_is_detected(released):
    service, client, path, key = released
    record = service.records[key]
    record.ai_released = False
    refused(client, path, "LEDGER_STATE_MISMATCH")
    record.ai_released = True
    assert client.post(path + "/manual-review", json=CONFIRM).is_success
    for criterion in record.profile.criteria:
        body = {"include_ai_finding": False, "conclusion": "Human", "rationale": "Synthetic"}
        assert client.post(
            path + "/decisions", json={"criterion_id": criterion.id, **body}
        ).is_success
    assert client.post(path + "/finalize", json=CONFIRM).is_success
    assert client.get(path + "/comparison").is_success
    record.terminal = None  # A finalized case must not be reopened.
    refused(client, path, "LEDGER_STATE_MISMATCH")


def test_ai_snapshot_without_its_entry_cannot_be_released(tmp_path):
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        assert client.post(path + "/human-review", json=human_submission()).is_success
        record = app.state.runtime.assessments.records[key]
        value = json.loads(record.ai_snapshot)
        value.pop("integrity_sha256")
        value["created_at"] = "synthetic replacement"
        record.ai_snapshot = json.dumps({**value, "integrity_sha256": content_digest(value)})
        response = client.post(path + "/release", json=CONFIRM)
        assert (response.status_code, response.json()["detail"]) == (409, "LEDGER_STATE_MISMATCH")
        assert record.ai_released is False


def test_failed_entry_at_ai_completion_leaves_a_readable_failed_case(tmp_path, monkeypatch):
    original = EvidenceStore.append_decision

    def fail(self, case_id, entry, revision):
        if entry["origin"] == "AI_INDEPENDENT_REVIEW":
            raise LLMError(409, "SYNTHETIC_LEDGER_FAILURE")
        return original(self, case_id, entry, revision)

    monkeypatch.setattr(EvidenceStore, "append_decision", fail)
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        record = app.state.runtime.assessments.records[key]
        assert record.ai_state == "FAILED" and not record.ai_snapshot and not record.ai
        assert client.get(path).json()["state"] == "FAILED"


def test_human_snapshot_without_its_entry_is_detected_before_the_release(tmp_path):
    """The release proof cannot help yet: only the entry of the first review binds it."""
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        assert client.post(path + "/human-review", json=human_submission()).is_success
        record = app.state.runtime.assessments.records[key]
        value = json.loads(record.human_snapshot)
        value.pop("integrity_sha256")
        value["created_at"] = "synthetic replacement"
        record.human_snapshot = json.dumps({**value, "integrity_sha256": content_digest(value)})
        response = client.get(path)
        assert (response.status_code, response.json()["detail"]) == (409, "LEDGER_STATE_MISMATCH")


def test_failed_ledger_write_leaves_the_case_open_at_finalization(released, monkeypatch):
    service, client, path, key = released
    record = service.records[key]
    assert client.post(path + "/manual-review", json=CONFIRM).is_success
    for criterion in record.profile.criteria:
        body = {"include_ai_finding": False, "conclusion": "Human", "rationale": "Synthetic"}
        assert client.post(
            path + "/decisions", json={"criterion_id": criterion.id, **body}
        ).is_success

    def fail(*_args):
        raise LLMError(409, "SYNTHETIC_LEDGER_FAILURE")

    with monkeypatch.context() as patch:
        patch.setattr(service.evidence_store, "append_decision", fail)
        assert client.post(path + "/finalize", json=CONFIRM).status_code == 409
    assert record.terminal is None
    assert client.get(path + "/comparison").is_success
    assert client.post(path + "/finalize", json=CONFIRM).is_success
