"""Layer-1 routes: S1 runs in the independent AI review, results only after release (synthetic)."""

import time
from contextlib import contextmanager
from unittest.mock import patch

import pytest
from app.assessments.s1_executor import S1Executor
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from frontend.api_client import DOMAIN_ERROR_MESSAGES, BackendError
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
        # Computed once inside the independent review, before any release.
        assert record.s1_status == "COMPLETED" and record.s1_results
        response = client.get(path + "/s1-results")
        assert response.status_code == 409
        assert "findings" not in response.text and "question_coverage" not in response.text


def test_unexpected_s1_bug_never_fails_the_independent_layer_two_review(tmp_path):
    async def broken(*args, **kwargs):
        raise AttributeError("handler bug")  # not one of the formerly caught types

    with patch.object(S1Executor, "run", broken):
        with case(tmp_path, flag=True, release=False) as (client, path, record):
            assert client.post(path + "/ai-review").status_code == 202
            wait_for_ai(client, path)
            assert client.get(path).json()["ai_state"] == "COMPLETED"
            assert record.s1_status == "FAILED" and not record.s1_results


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
        # The own S1 budget suffices; no call fails and no question is NOT_RUN.
        assert sum(r["disposition"] == "REVIEWED" for r in rows) == 113
        assert not any("(429)" in f["rationale"] for f in payload["findings"])
        assert payload["model_calls"] == payload["model_call_attempts"] > 0
        assert payload["model_calls"] <= payload["budget"]["max_model_calls"]
        assert payload["budget"]["status"] == "PROVISIONAL_UNTIL_SCRUM_21"
        # Measured consumption for SCRUM-21 (estimated tokens, one per UTF-8 byte).
        assert payload["budget"]["used_model_calls"] == payload["model_calls"]
        assert 0 < payload["budget"]["reserved_tokens"] <= payload["budget"]["max_tokens"]
        assert len(payload["findings"]) == 113 and payload["s1_results_sha256"]
        assert payload["research_core"]["provenance"] == "MODEL_INTERPRETATION"
        assert payload["research_core"]["semantic_truth_verified"] is False
        assert {f["layer"] for f in payload["findings"]} == {"S1"}
        assert all(f["provenance"][0]["advisory_only"] for f in payload["sub_checks"])
        assert set(payload["gate_routes"].values()) <= {"2a", "2b"}
        # No points and no grade anywhere: the only "points" key is the disabled null field.
        assert response.text.count('"points"') == response.text.count('"points":null') == 1
        assert 'grade"' not in response.text
        # GET only reads the stored result.
        assert client.get(path + "/s1-results").json() == payload
        general = client.get(path + "/scientific-evidence").json()["question_coverage"]
        assert sum(r["disposition"] == "BLOCKED_APPROVAL" for r in general) == 113
        provenance = client.get(path + "/provenance").json()
        assert provenance["s1_results_sha256"] == payload["s1_results_sha256"]


def test_supervisor_preset_comes_from_the_case_and_is_bound_into_the_snapshot(tmp_path):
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
        assert record.s1_status == "FAILED"  # No lazy run through GET
        assert any(e["action"] == "S1_FAILED" for e in record.audit)


def test_layer1_runs_through_the_shared_quality_filter_with_one_standard_rule(tmp_path):
    """W8 / A4-35: the review path puts layer 1 into Gate 1-3 and shows one standard rule."""
    with case(tmp_path, flag=True, release=True) as (client, path, record):
        s1 = client.get(path + "/s1-results").json()
        qf = client.get(path + "/quality-filter").json()
        assert s1["standard_rule_source"] == "QUALITY_FILTER_POST_GATE"
        gated = {a["question_id"] for a in qf["s1_gate_report"]["answers"]}
        assert gated and {a["question_id"] for a in s1["quality_filter_gate_report"]} == gated
        # Catalog layer-1 findings are in the cockpit package next to layer 2.
        layers = {
            e["finding"]["module"].split(".")[0]
            for card in qf["block_cards"]
            for e in card["entries"]
        }
        assert "s1" in layers
        # /s1-results and the cockpit show the same counts: one rule, computed by P2's code.
        summary = {c["criterion_id"]: c for c in qf["standard_rule_summary"]["criteria"]}
        assert qf["standard_rule_summary"]["input_status"] == "COMPUTED"
        for c in s1["standard_rule"]["criteria"]:
            view = summary[c["criterion_id"]]
            for key in ("k_n", "k_yes_min", "k_yes_max", "e_n", "e_yes_min", "e_yes_max"):
                assert view[key] == c[key], (c["criterion_id"], key)
        assert record.s1_status == "COMPLETED"
        assert "s1_results" in integrity_payload_keys(record)


def integrity_payload_keys(record) -> set[str]:
    from app.assessments.integrity import scientific_snapshot_payload

    return set(scientific_snapshot_payload(record))


def test_layer1_failure_inside_the_shared_filter_never_fails_the_review(tmp_path):
    """W3: a layer-1 problem in the shared filter drops layer 1 only."""
    from app.workflows.assessment_workflow import AssessmentWorkflow

    def broken(self, *args, **kwargs):
        raise KeyError("layer-1 rule bug")

    with patch.object(AssessmentWorkflow, "_s1_rule_after_filter", broken):
        with case(tmp_path, flag=True, release=True) as (client, path, record):
            assert client.get(path).json()["ai_state"] == "COMPLETED"
            assert record.s1_status == "FAILED" and not record.s1_results
            assert any(e["action"] == "S1_FAILED" for e in record.audit)
            qf = client.get(path + "/quality-filter").json()
            # The filter ran again without layer 1: no layer-1 answer and no counted rule.
            assert qf["s1_gate_report"]["answers"] == []
            assert qf["standard_rule_summary"]["input_status"] == "NO_LAYER1_INPUT"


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


def _ui_backend(client, calls):
    def backend(method, target, **kwargs):
        calls.append((method, target))
        response = client.request(method, target, **kwargs)
        if response.is_error:
            body = response.json() if response.content else {}
            code = body.get("code") if isinstance(body, dict) else None
            msg = DOMAIN_ERROR_MESSAGES.get(
                (response.status_code, code), "Aktion nicht freigegeben"
            )
            raise BackendError(msg)
        return response.json()

    return backend


def test_frontend_shows_human_questions_pre_release_and_s1_cockpit_post_release(tmp_path):
    # Pre-release: human checklist toggle works with 0 AI content; /s1-results is never called.
    with case(tmp_path / "pre", flag=True, release=False, preset="palleduhn_2026") as (
        client,
        path,
        _,
    ):
        assert client.get(path).json()["supervisor_preset"] == "palleduhn_2026"
        calls: list[tuple[str, str]] = []
        backend = _ui_backend(client, calls)
        with (
            patch("frontend.assessment_review.request_backend", side_effect=backend),
            patch("frontend.api_client.request_backend", side_effect=backend),
        ):
            ui = AppTest.from_string(
                "from frontend.assessment_review import render_assessment_review\n"
                "render_assessment_review()",
                default_timeout=15,
            )
            ui.session_state.assessment_id = path.rsplit("/", 1)[-1]
            ui.run()
            assert not ui.exception
            assert not any(t.endswith("/s1-results") for _, t in calls)
            assert any("Palleduhn 2026" in m.value for m in ui.markdown)
            toggle = next(t for t in ui.toggle if "13 Gutachter-Leitfragen" in t.label)
            toggle.set_value(True).run()
            assert not ui.exception
            assert any(t.endswith("/human-questions") for _, t in calls)
            assert any("1.2-M1" in m.value for m in ui.markdown)
            assert any("2.5-M1" in m.value for m in ui.markdown)
            assert not any(t.endswith("/s1-results") for _, t in calls)

    # Post-release with S1 enabled: Layer-1 tab loads /s1-results on opt-in, no grades/points.
    with case(tmp_path / "post_on", flag=True, release=True, preset="palleduhn_2026") as (
        client,
        path,
        _,
    ):
        calls = []
        backend = _ui_backend(client, calls)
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
            assert "Schicht 1 (Katalog)" in [tab.label for tab in ui.tabs]
            assert not any(t.endswith("/s1-results") for _, t in calls)
            s1_toggle = next(t for t in ui.toggle if "Schicht-1-Ergebnisse" in t.label)
            s1_toggle.set_value(True).run()
            assert not ui.exception
            assert any(t.endswith("/s1-results") for _, t in calls)
            assert any(
                m.label == "Von KI beantwortete Fragen (S1)" and m.value == "113" for m in ui.metric
            )
            assert any("MODEL_INTERPRETATION" in c.value for c in ui.caption)
            assert any("Palleduhn 2026" in c.value for c in ui.caption)
            assert not ui.error

    # Post-release with S1 disabled (default): neutral info message, no red error banner.
    with case(tmp_path / "post_off", flag=False, release=True) as (client, path, _):
        calls = []
        backend = _ui_backend(client, calls)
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
            s1_toggle = next(t for t in ui.toggle if "Schicht-1-Ergebnisse" in t.label)
            s1_toggle.set_value(True).run()
            assert not ui.exception
            assert not ui.error
            assert any("deaktiviert" in i.value for i in ui.info)


def test_s1_cockpit_never_renders_or_calls_backend_in_manual_only_or_pre_release():
    calls = []

    def forbidden(method, target, **kwargs):
        calls.append((method, target))
        raise AssertionError("S1 route must not be called")

    for record in (
        {"ai_released": False, "mode": "AI_ASSISTED"},
        {"ai_released": True, "mode": "MANUAL_ONLY"},
    ):
        ui = AppTest.from_string(
            "from frontend.s1_view import render_s1_cockpit\n"
            f"render_s1_cockpit('/api/v1/assessments/x', {record!r}, lambda *a, **k: None)",
            default_timeout=10,
        ).run()
        assert not ui.exception
        assert not ui.toggle
        assert not calls
