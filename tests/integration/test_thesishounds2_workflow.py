"""Synthetic end-to-end software evidence, never scientific model validation."""

import time

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.assessments import human_submission

BASE = "/api/v1/assessments"


def test_end_to_end_graph_verification_embargo_release_and_ledger(tmp_path):
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    with TestClient(app) as client:
        key = client.post(
            BASE, json={"work_type": "PA1", "profile_id": "pa1-example", "profile_confirmed": True}
        ).json()["id"]
        path = BASE + "/" + key
        assert client.get(path + "/scientific-evidence").status_code == 409
        assert client.post(path + "/ai-review").status_code == 202
        for _ in range(100):
            state = client.get(path).json()["ai_state"]
            if state != "RUNNING":
                break
            time.sleep(0.02)
        assert state == "COMPLETED"
        assert client.get(path + "/scientific-evidence").status_code == 409
        assert client.post(path + "/human-review", json=human_submission()).is_success
        assert client.post(path + "/release", json={"confirmed": True}).is_success
        response = client.get(path + "/scientific-evidence")
        assert response.is_success, response.text
        payload = response.json()
        assert payload["graph"]["case_id"] == key
        assert payload["review"]["graph_id"] == payload["graph"]["id"]
        assert payload["job_coverage"]["successful_ratio"] == 1
        assert len(payload["question_coverage"]) == 126
        assert client.get(path + "/comparison").json()["scientific_evidence"] == payload
        assert client.post(path + "/manual-review", json={"confirmed": True}).is_success
        fid = client.get(path + "/comparison").json()["criteria"][0]["criterion_id"]
        assert client.post(
            path + "/decisions",
            json={
                "criterion_id": fid,
                "include_ai_finding": False,
                "conclusion": "SYNTHETIC_HUMAN_FINAL",
                "rationale": "SYNTHETIC_REASON",
                "expected_revision": 0,
            },
        ).is_success
        history = client.get(path + "/decision-ledger").json()
        assert history["decisions"][-1]["previous_sha256"]
        assert (
            client.post(
                path + "/decisions",
                json={
                    "criterion_id": fid,
                    "include_ai_finding": False,
                    "conclusion": "STALE",
                    "rationale": "STALE",
                    "expected_revision": 0,
                },
            ).status_code
            == 409
        )
        assert client.delete(path).status_code == 204
        store = app.state.runtime.assessments.evidence_store
        assert store.coverage(key)["jobs"] == []


def test_manual_only_has_no_graph_jobs_or_model_calls_SEC_07_UI_03(tmp_path):
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    with TestClient(app) as client:
        key = client.post(
            BASE,
            json={
                "work_type": "PA1",
                "profile_id": "pa1-example",
                "profile_confirmed": True,
                "mode": "MANUAL_ONLY",
            },
        ).json()["id"]
        path = BASE + "/" + key
        assert client.post(path + "/ai-review").status_code == 403
        assert client.post(path + "/human-review", json=human_submission()).is_success
        for cid in ["literature", "methodology", "structure"]:
            assert client.post(
                path + "/decisions",
                json={
                    "criterion_id": cid,
                    "include_ai_finding": False,
                    "conclusion": "SYNTHETIC_HUMAN_FINAL",
                    "rationale": "SYNTHETIC_REASON",
                },
            ).is_success
        assert client.post(path + "/finalize", json={"confirmed": True}).is_success
        service = app.state.runtime.assessments
        record = service.records[key]
        assert record.budget.calls == 0 and record.evidence_graph is None
        assert service.evidence_store.coverage(key)["jobs"] == []
        assert client.get(path + "/scientific-evidence").status_code == 409
