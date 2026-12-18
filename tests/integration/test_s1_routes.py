"""Layer-1 routes: S1 runs in the independent AI review, results only after release (synthetic)."""

import time
from contextlib import contextmanager

import pytest
from app.assessments.s1_executor import S1Executor
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.assessments import human_submission

BASE = "/api/v1/assessments"


def wait_for_ai(client, path):
    for _ in range(200):
        if client.get(path).json()["ai_state"] != "RUNNING":
            return
        time.sleep(0.02)


@contextmanager
def case(tmp_path, *, flag, release, work_type="PA1", preset=None):
    app = create_app(
        Settings(
            _env_file=None,
            config_dir=CONFIG,
            document_store_dir=tmp_path,
            enable_s1_executor=flag,
        )
    )
    request = {
        "work_type": work_type,
        "profile_id": work_type.lower() + "-example",
        "profile_confirmed": True,
    }
    if preset:
        request["supervisor_preset"] = preset
    with TestClient(app) as client:
        key = client.post(BASE, json=request).json()["id"]
        path = f"{BASE}/{key}"
        record = app.state.runtime.assessments.records[key]
        if release:
            assert client.post(path + "/ai-review").status_code == 202
            wait_for_ai(client, path)
            assert client.post(path + "/human-review", json=human_submission()).is_success
            assert client.post(path + "/release", json={"confirmed": True}).is_success
        yield client, path, record


def test_human_questions_are_available_before_release_without_ai_content(tmp_path):
    with case(tmp_path, flag=False, release=False) as (client, path, _):
        response = client.get(path + "/human-questions")
        assert response.is_success, response.text
        payload = response.json()
        assert len(payload["questions"]) == 13 and payload["ai_answer_allowed"] is False
        assert all(q["disposition"] == "HUMAN_REQUIRED" for q in payload["questions"])
        assert client.get(path + "/human-questions").json() == payload


def test_s1_runs_in_the_independent_review_but_stays_embargoed_until_release(tmp_path):
    with case(tmp_path, flag=True, release=False) as (client, path, record):
        assert client.post(path + "/ai-review").status_code == 202
        wait_for_ai(client, path)
        # B4: computed once inside the independent review, before any release.
        assert record.s1_status == "COMPLETED" and record.s1_results
        response = client.get(path + "/s1-results")
        assert response.status_code == 409
        assert "findings" not in response.text and "question_coverage" not in response.text


def test_s1_results_are_off_by_default_and_coverage_stays_unchanged(tmp_path):
    with case(tmp_path, flag=False, release=True) as (client, path, record):
        assert record.s1_status == "DISABLED" and not record.s1_results
        assert client.get(path + "/s1-results").status_code == 403
        rows = client.get(path + "/scientific-evidence").json()["question_coverage"]
        assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
        assert sum(r["disposition"] == "BLOCKED_APPROVAL" for r in rows) == 113


@pytest.mark.parametrize("work_type", ["PA1", "PA2", "BA"])
def test_s1_results_with_flag_return_validated_findings_without_grades(tmp_path, work_type):
    with case(tmp_path, flag=True, release=True, work_type=work_type) as (client, path, _):
        response = client.get(path + "/s1-results")
        assert response.is_success, response.text
        payload = response.json()
        assert payload["automatic_grade_effect"] is False
        # Standard rule after gate 2: counts only, tendencies hidden, no points.
        rule = payload["standard_rule"]
        assert payload["standard_rule_status"] == "COMPUTED"
        assert rule["show_tendency"] is False and rule["points"] is None
        assert len(rule["criteria"]) == 18
        assert all(c["tendency"] is None for c in rule["criteria"])
        assert all(b["rated"] is None for b in rule["blocks"])
        assert payload["gate_model_id"] == "mistral"  # another manufacturer than qwen
        assert payload["work_type"] == work_type and payload["supervisor_preset"] == "neutral"
        rows = payload["question_coverage"]
        assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
        # H7: the own S1 budget suffices; no call fails and no question is NOT_RUN.
        assert sum(r["disposition"] == "REVIEWED" for r in rows) == 113
        assert not any("(429)" in f["rationale"] for f in payload["findings"])
        assert payload["model_calls"] == payload["model_call_attempts"] > 0
        assert payload["model_calls"] <= payload["budget"]["max_model_calls"]
        assert payload["budget"]["status"] == "PROVISIONAL_UNTIL_SCRUM_21"
        # Measured consumption for SCRUM-21 (estimated tokens, one per UTF-8 byte).
        assert payload["budget"]["used_model_calls"] == payload["model_calls"]
        assert 0 < payload["budget"]["reserved_tokens"] <= payload["budget"]["max_tokens"]
        assert len(payload["findings"]) == 113 and payload["s1_results_sha256"]
        assert {f["layer"] for f in payload["findings"]} == {"S1"}
        assert all(f["provenance"][0]["advisory_only"] for f in payload["sub_checks"])
        assert set(payload["gate_routes"].values()) <= {"2a", "2b"}
        # No points and no grade anywhere: the only "points" key is the disabled null field.
        assert response.text.count('"points"') == response.text.count('"points":null') == 1
        assert 'grade"' not in response.text
        # M2: GET only reads the stored result.
        assert client.get(path + "/s1-results").json() == payload
        general = client.get(path + "/scientific-evidence").json()["question_coverage"]
        assert sum(r["disposition"] == "BLOCKED_APPROVAL" for r in general) == 113
        provenance = client.get(path + "/provenance").json()
        assert provenance["s1_results_sha256"] == payload["s1_results_sha256"]


def test_supervisor_preset_comes_from_the_case_and_is_bound_into_the_snapshot(tmp_path):
    # M3
    with case(tmp_path, flag=True, release=True, preset="palleduhn_2026") as (client, path, _):
        assert client.get(path + "/s1-results").json()["supervisor_preset"] == "palleduhn_2026"
        assert client.get(path + "/provenance").json()["supervisor_preset"] == "palleduhn_2026"
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    with TestClient(app) as client:
        response = client.post(
            BASE,
            json={
                "work_type": "PA1",
                "profile_id": "pa1-example",
                "profile_confirmed": True,
                "supervisor_preset": "unbekannt",
            },
        )
        assert response.status_code == 422


def test_s1_failure_never_fails_the_independent_review_and_get_does_not_recompute(
    tmp_path, monkeypatch
):
    async def broken(self, *args, **kwargs):
        raise ValueError("synthetic failure")

    monkeypatch.setattr(S1Executor, "run", broken)
    with case(tmp_path, flag=True, release=True) as (client, path, record):
        assert client.get(path).json()["ai_state"] == "COMPLETED"
        assert record.s1_status == "FAILED"
        response = client.get(path + "/s1-results")
        assert response.status_code == 409 and "S1_RESULTS_UNAVAILABLE" in response.text
        assert record.s1_status == "FAILED"  # M2: no lazy run through GET
        assert any(e["action"] == "S1_FAILED" for e in record.audit)


def test_gate_2_needs_another_manufacturer(tmp_path):
    with case(tmp_path, flag=True, release=False) as (client, path, record):
        workflow = client.app.state.runtime.assessments
        assert workflow._s1_gate_model("qwen") == "mistral"
        workflow.config.agents.s1_gate_model = "qwen"
        assert workflow._s1_gate_model("qwen") is None  # same manufacturer: gate stays pending
        workflow.config.agents.s1_gate_model = None
        assert workflow._s1_gate_model("qwen") is None


def test_unknown_gate_model_leaves_gate_2_pending_without_breaking_startup(tmp_path):
    with case(tmp_path, flag=True, release=False) as (client, path, record):
        workflow = client.app.state.runtime.assessments
        workflow.config.agents.s1_gate_model = "not-registered"
        assert workflow._s1_gate_model("qwen") is None
