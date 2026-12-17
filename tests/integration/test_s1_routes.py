"""Layer-1 routes: embargo, feature flag and the human-only question export (synthetic only)."""

import time
from contextlib import contextmanager

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.assessments import human_submission

BASE = "/api/v1/assessments"


@contextmanager
def case(tmp_path, *, flag, release, precheck=False):
    app = create_app(
        Settings(
            _env_file=None,
            config_dir=CONFIG,
            document_store_dir=tmp_path,
            enable_s1_executor=flag,
            enable_s1_human_precheck=precheck,
        )
    )
    with TestClient(app) as client:
        key = client.post(
            BASE, json={"work_type": "PA1", "profile_id": "pa1-example", "profile_confirmed": True}
        ).json()["id"]
        path = f"{BASE}/{key}"
        if release:
            assert client.post(path + "/ai-review").status_code == 202
            for _ in range(100):
                if client.get(path).json()["ai_state"] != "RUNNING":
                    break
                time.sleep(0.02)
            assert client.post(path + "/human-review", json=human_submission()).is_success
            assert client.post(path + "/release", json={"confirmed": True}).is_success
        yield client, path


def test_human_questions_are_available_before_release_without_ai_content(tmp_path):
    with case(tmp_path, flag=False, release=False) as (client, path):
        response = client.get(path + "/human-questions")
        assert response.is_success, response.text
        payload = response.json()
        assert len(payload["questions"]) == 13 and payload["ai_answer_allowed"] is False
        assert all(q["disposition"] == "HUMAN_REQUIRED" for q in payload["questions"])
        assert client.get(path + "/human-questions").json() == payload


def test_s1_results_are_embargoed_until_release_even_when_the_flag_is_on(tmp_path):
    with case(tmp_path, flag=True, release=False) as (client, path):
        response = client.get(path + "/s1-results")
        assert response.status_code == 409
        assert "findings" not in response.text and "question_coverage" not in response.text


def test_s1_results_are_off_by_default_and_coverage_stays_unchanged(tmp_path):
    with case(tmp_path, flag=False, release=True) as (client, path):
        assert client.get(path + "/s1-results").status_code == 403
        rows = client.get(path + "/scientific-evidence").json()["question_coverage"]
        assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
        assert sum(r["disposition"] == "BLOCKED_APPROVAL" for r in rows) == 113


def test_s1_results_with_flag_return_validated_findings_without_grades(tmp_path):
    with case(tmp_path, flag=True, release=True) as (client, path):
        response = client.get(path + "/s1-results")
        assert response.is_success, response.text
        payload = response.json()
        assert payload["automatic_grade_effect"] is False and payload["standard_rule"] is None
        assert payload["standard_rule_status"] == "REQUIRES_GATE_1_2B"
        rows = payload["question_coverage"]
        assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
        assert sum(r["disposition"] == "REVIEWED" for r in rows) == 113
        assert len(payload["findings"]) == 113
        assert {f["layer"] for f in payload["findings"]} == {"S1"}
        assert not any(r["answer"] == "NOT_FULFILLED" for r in rows)
        assert "points" not in response.text and 'grade"' not in response.text
        assert client.get(path + "/s1-results").json() == payload  # cached, stable
        # The general coverage route is untouched by the executor.
        general = client.get(path + "/scientific-evidence").json()["question_coverage"]
        assert sum(r["disposition"] == "BLOCKED_APPROVAL" for r in general) == 113


def test_human_precheck_route_output_is_advisory_and_off_by_default(tmp_path):
    with case(tmp_path, flag=True, release=True) as (client, path):
        assert client.get(path + "/s1-results").json()["human_prechecks"] == []
    with case(tmp_path, flag=True, release=True, precheck=True) as (client, path):
        payload = client.get(path + "/s1-results").json()
        rows = payload["question_coverage"]
        assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
        human = {r["question_id"] for r in rows if r["disposition"] == "HUMAN_REQUIRED"}
        assert not human & {f["question_id"] for f in payload["findings"]}
        assert {f["question_id"] for f in payload["human_prechecks"]} <= human
        assert all(f["module"] == "s1.vorpruefung" for f in payload["human_prechecks"])
    with case(tmp_path, flag=False, release=True, precheck=True) as (client, path):
        assert client.get(path + "/s1-results").status_code == 403  # needs the executor flag
