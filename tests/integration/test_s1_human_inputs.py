"""Layer-1 human inputs, post-release rule, MENSCH aids and S1 || S2 (synthetic data only)."""

import asyncio
import json
from dataclasses import asdict
from unittest.mock import patch

import pytest
from app.agents.academic_review import AcademicReviewServices
from app.assessments.catalog import ScientificCatalog
from app.assessments.s1_executor import S1Executor, standard_inputs_from_results
from app.assessments.schemas import CatalogCriterionReview
from app.assessments.standard_rule import evaluate
from app.config import Settings
from app.llm.gateway import LLMGateway
from app.services.document_store import SYNTHETIC_PAGES
from streamlit.testing.v1 import AppTest

from tests.fixtures.assessments import human_submission
from tests.integration.test_s1_routes import case, wait_for_ai

CATALOG = ScientificCatalog()
MARKER = "HUMAN_PRIVATE_MARKER"


def with_layer1(**extra):
    payload = human_submission()
    payload["question_answers"] = [
        {"question_id": "4.4-M1", "answer": "ja", "note": MARKER},
        {"question_id": "1.2-M1", "answer": "unklar"},
    ]
    payload["catalog_criteria"] = [
        {"criterion_id": "2.4", "not_relevant": True, "note": MARKER},
        {"criterion_id": "1.1", "tendency": "+"},
    ]
    payload.update(extra)
    return payload


def test_human_questions_list_the_18_criteria_with_g5_only_where_allowed(tmp_path):
    with case(tmp_path, flag=False, release=False) as (client, path, _):
        payload = client.get(path + "/human-questions").json()
        assert len(payload["criteria"]) == 18 and len(payload["questions"]) == 13
        allowed = {c["criterion_id"] for c in payload["criteria"] if c["not_relevant_allowed"]}
        assert allowed == {"2.4", "3.2"}
        assert MARKER not in json.dumps(payload)


@pytest.mark.parametrize(
    ("field", "row"),
    [
        ("question_answers", {"question_id": "1.1-K1", "answer": "ja"}),  # not MENSCH
        ("question_answers", {"question_id": "1.2-M1", "answer": "nicht_anwendbar"}),
        ("question_answers", {"question_id": "invented", "answer": "ja"}),
        ("catalog_criteria", {"criterion_id": "1.1", "not_relevant": True}),  # "nie"
        ("catalog_criteria", {"criterion_id": "9.9", "tendency": "o"}),
        ("catalog_criteria", {"criterion_id": "2.4", "not_relevant": True, "tendency": "+"}),
        ("catalog_criteria", {"criterion_id": "1.1", "tendency": "1,3"}),  # no grades
    ],
)
def test_invalid_layer1_human_inputs_are_rejected_and_never_unlock(tmp_path, field, row):
    with case(tmp_path, flag=False, release=False) as (client, path, record):
        payload = human_submission()
        payload[field] = [row]
        assert client.post(path + "/human-review", json=payload).status_code == 422
        assert record.human is None
        assert client.post(path + "/release", json={"confirmed": True}).status_code == 409


@pytest.mark.parametrize("field", ["question_answers", "catalog_criteria"])
def test_duplicate_layer1_entries_are_rejected(tmp_path, field):
    with case(tmp_path, flag=False, release=False) as (client, path, _):
        payload = with_layer1()
        payload[field] = [payload[field][0], payload[field][0]]
        assert client.post(path + "/human-review", json=payload).status_code == 422


def test_catalog_criterion_review_survives_model_validation_round_trip():
    criterion = CatalogCriterionReview.model_validate({"criterion_id": "2.4", "not_relevant": True})

    assert criterion.model_dump() == {
        "criterion_id": "2.4",
        "tendency": None,
        "not_relevant": True,
        "note": "",
    }


def test_layer1_human_inputs_are_snapshotted_and_never_reach_the_ai_branch(tmp_path, monkeypatch):
    seen = []
    original_complete = LLMGateway.complete

    async def spy(self, model_id, role, classification, messages, *args, **kwargs):
        seen.append(json.dumps(messages, ensure_ascii=False))
        return await original_complete(
            self, model_id, role, classification, messages, *args, **kwargs
        )

    monkeypatch.setattr(LLMGateway, "complete", spy)
    with case(tmp_path, flag=True, release=False) as (client, path, record):
        # Human review first, AI afterwards: the AI branch must still never see it.
        assert client.post(path + "/human-review", json=with_layer1()).is_success
        snapshot = client.get(path + "/human-review").json()["snapshot"]
        assert snapshot["content"]["question_answers"][0]["question_id"] == "4.4-M1"
        assert snapshot["content"]["catalog_criteria"][0]["not_relevant"] is True
        assert client.post(path + "/ai-review").status_code == 202
        wait_for_ai(client, path)
        assert record.s1_status == "COMPLETED" and seen
        assert not any(MARKER in message for message in seen)
        # The independent S1 rule never contains the human G5 input.
        independent = {c["criterion_id"]: c for c in record.s1_results["standard_rule"]["criteria"]}
        assert independent["2.4"]["status"] != "NOT_RELEVANT"
        assert MARKER not in json.dumps(record.s1_results, default=str)


def test_human_adjusted_rule_only_after_release_and_independent_rule_unchanged(tmp_path):
    with case(tmp_path, flag=True, release=False) as (client, path, record):
        assert client.post(path + "/ai-review").status_code == 202
        wait_for_ai(client, path)
        assert client.post(path + "/human-review", json=with_layer1()).is_success
        before = client.get(path + "/s1-results")
        assert before.status_code == 409 and "human_adjusted_rule" not in before.text
        assert client.post(path + "/release", json={"confirmed": True}).is_success
        payload = client.get(path + "/s1-results").json()
        adjusted = payload["human_adjusted_rule"]
        assert adjusted["origin"] == "AFTER_RELEASE_HUMAN_INPUTS"
        assert adjusted["human_inputs"] == {"not_relevant": ["2.4"], "consent_4_4_m1": "ja"}
        by_id = {c["criterion_id"]: c for c in adjusted["criteria"]}
        assert by_id["2.4"]["status"] == "NOT_RELEVANT"
        assert adjusted["points"] is None and adjusted["automatic_grade_effect"] is False
        assert all(c["tendency"] is None for c in adjusted["criteria"])  # OF-10 default off
        # The stored independent result is untouched and its digest still matches.
        independent = {c["criterion_id"]: c for c in payload["standard_rule"]["criteria"]}
        assert independent["2.4"]["status"] != "NOT_RELEVANT"
        assert (
            payload["s1_results_sha256"]
            == client.get(path + "/provenance").json()["s1_results_sha256"]
        )
        assert "human_adjusted_rule" not in record.s1_results


def test_rebuilt_rule_inputs_reproduce_the_stored_independent_rule(tmp_path):
    with case(tmp_path, flag=True, release=True) as (client, path, record):
        workflow = client.app.state.runtime.assessments
        executor = S1Executor(CATALOG)
        rebuilt = evaluate(
            CATALOG.data,
            record.s1_results["work_type"],
            standard_inputs_from_results(record.s1_results),
            config=workflow._rule_config(),
            preset_only=executor.preset_only_ids(),
            style_hints=executor.style_hint_ids(),
            scope_deviation=record.s1_results["scope_deviation"],
        )
        assert json.loads(json.dumps(asdict(rebuilt), default=str)) == json.loads(
            json.dumps(record.s1_results["standard_rule"], default=str)
        )
        # Without human G5/4.4-M1 inputs there is no adjusted rule.
        assert client.get(path + "/s1-results").json()["human_adjusted_rule"] is None


def test_s1_findings_carry_catalog_version_and_digest(tmp_path):
    with case(tmp_path, flag=True, release=True) as (client, path, _):
        findings = client.get(path + "/s1-results").json()["findings"]
        expected = f"{CATALOG.version}@sha256:{CATALOG.digest}"
        assert findings and {f["versions"]["catalog"] for f in findings} == {expected}


def test_s1_runs_concurrently_with_layer2(tmp_path, monkeypatch):
    state = {}
    original_run = S1Executor.run
    original_checks = AcademicReviewServices.run_checks

    def started():
        return state.setdefault("s1_started", asyncio.Event())

    async def s1_run(self, *args, **kwargs):
        started().set()
        return await original_run(self, *args, **kwargs)

    async def checks(self, *args, **kwargs):
        # Sequential execution would never set the event before layer 2 finishes.
        await asyncio.wait_for(started().wait(), timeout=5)
        state["s2_saw_s1"] = True
        return await original_checks(self, *args, **kwargs)

    monkeypatch.setattr(S1Executor, "run", s1_run)
    monkeypatch.setattr(AcademicReviewServices, "run_checks", checks)
    with case(tmp_path, flag=True, release=True) as (client, path, record):
        assert state.get("s2_saw_s1") is True
        assert record.s1_status == "COMPLETED"
        assert client.get(path).json()["ai_state"] == "COMPLETED"


def test_layer2_failure_discards_layer1_and_stores_nothing(tmp_path, monkeypatch):
    async def broken(self, *args, **kwargs):
        await asyncio.sleep(0)
        raise ValueError("synthetic layer-2 failure")

    monkeypatch.setattr(AcademicReviewServices, "run_checks", broken)
    with case(tmp_path, flag=True, release=False) as (client, path, record):
        assert client.post(path + "/ai-review").status_code == 202
        wait_for_ai(client, path)
        assert client.get(path).json()["ai_state"] == "FAILED"
        assert record.s1_status == "NOT_RUN" and record.s1_results == {}
        assert not any(e["action"] == "S1_COMPLETED" for e in record.audit)


def test_human_aids_are_embargoed_then_deterministic_hints(tmp_path):
    with case(tmp_path, flag=False, release=False) as (client, path, record):
        inputs = {
            "task_statement": (
                "Lokales Assistenzsystem Nachvollziehbarkeit Gutachten Quantencomputer"
            ),
            "supervisor_consent_text": "Zustimmung zu 70 Seiten erteilt.",
            "plagiarism_report": [
                {"passage": "Die Studie berichtet keine statistische Signifikanz.", "source": "X"},
                {"passage": "Dieser Satz steht nicht in der Arbeit.", "source": "Y"},
            ],
            "synthetic_or_authorized_public_test_data": True,
        }
        stored = client.put(path + "/human-aids/inputs", json=inputs)
        assert stored.is_success, stored.text
        assert stored.json()["plagiarism_items"] == 2
        assert "Quantencomputer" not in stored.text  # metadata only
        # Human aid material is not part of the confirmed binding (AI branch input).
        workflow = client.app.state.runtime.assessments
        assert record.human_aid_inputs
        assert record.confirmed_binding == workflow.binding(record)
        denied = client.get(path + "/human-aids")
        assert denied.status_code == 409 and "Quantencomputer" not in denied.text
        assert client.post(path + "/ai-review").status_code == 202
        wait_for_ai(client, path)
        assert client.post(path + "/human-review", json=with_layer1()).is_success
        assert client.get(path + "/human-aids").status_code == 409
        assert client.post(path + "/release", json={"confirmed": True}).is_success
        data = client.get(path + "/human-aids").json()
        assert data["model_calls"] == 0 and data["rule_input"] is False
        assert data["ai_answer_allowed"] is False
        aids = {a["question_id"]: a for a in data["aids"]}
        assert set(aids) == {"1.2-M1", "4.1-M1", "4.4-M1", "4.5-M1"}
        assert all(CATALOG.questions[q]["methode"] == "MENSCH" for q in aids)
        assert "quantencomputer" in aids["1.2-M1"]["missing_terms"]
        assert 0 < aids["1.2-M1"]["coverage_share"] < 1
        assert aids["4.4-M1"]["page_limits_mentioned"] == [70]
        assert aids["4.4-M1"]["human_answer"] == "ja"
        located = [i["located"] for i in aids["4.5-M1"]["items"]]
        assert located == [True, False] and aids["4.5-M1"]["items"][0]["pages"] == [3]
        assert aids["4.1-M1"]["status"] == "DECLARATION_NOT_FOUND"
        assert "grade" not in json.dumps(data) and "points" not in json.dumps(data)


def test_human_aids_inputs_require_test_data_confirmation_and_stay_out_of_manual_only(tmp_path):
    with case(tmp_path, flag=False, release=False) as (client, path, _):
        response = client.put(path + "/human-aids/inputs", json={"task_statement": "x"})
        assert response.status_code == 422
    with case(tmp_path / "manual", flag=False, release=False) as (client, _, _):
        key = client.post(
            "/api/v1/assessments",
            json={
                "work_type": "PA1",
                "profile_id": "pa1-example",
                "profile_confirmed": True,
                "mode": "MANUAL_ONLY",
            },
        ).json()["id"]
        manual = f"/api/v1/assessments/{key}"
        assert client.post(manual + "/human-review", json=with_layer1()).is_success
        assert client.get(manual + "/human-aids").status_code == 409


def test_tendency_flag_defaults_off_and_is_refused_outside_local():
    assert Settings(_env_file=None).s1_show_tendency is False
    with pytest.raises(ValueError, match="S1_TENDENCY_NOT_APPROVED_OF_10"):
        Settings(_env_file=None, s1_show_tendency=True, deployment_mode="university")


FAKE_CATALOG = {
    "work_type": "PA1",
    "catalog_version": "synthetic",
    "ai_answer_allowed": False,
    "questions": [
        {
            "question_id": "4.4-M1",
            "criterion_id": "4.4",
            "criterion_name": "Umfang",
            "question": "Zustimmung?",
            "not_applicable_if": "im Seitenbereich",
        }
    ],
    "criteria": [
        {
            "criterion_id": "2.4",
            "block_id": 2,
            "name": "Lösungsmuster",
            "wording": "",
            "not_relevant_allowed": True,
            "not_relevant_condition": "synthetisch",
        },
        {
            "criterion_id": "1.1",
            "block_id": 1,
            "name": "Problemstellung",
            "wording": "",
            "not_relevant_allowed": False,
            "not_relevant_condition": "",
        },
    ],
}


def test_frontend_sends_layer1_inputs_only_when_the_reviewer_chooses_them():
    script = """
from frontend.assessment_review import render_human
render_human("/case", [{"id": "method", "description": "Synthetische Methode"}])
"""
    posted = []

    def backend(method, target, **kwargs):
        posted.append((method, target, kwargs.get("json")))
        return FAKE_CATALOG if target.endswith("/human-questions") else {}

    with patch("frontend.assessment_review.request_backend", side_effect=backend):
        ui = AppTest.from_string(script, default_timeout=15).run()
        assert not ui.exception
        assert not any(t.endswith("/human-questions") for _, t, _ in posted)
        next(t for t in ui.toggle if t.label.startswith("Schicht 1 mit erfassen")).set_value(
            True
        ).run()
        assert not ui.exception
        # "Nicht relevant" exists only for the criterion whose catalog entry allows it.
        assert len([c for c in ui.checkbox if c.label == "Nicht relevant"]) == 1
        next(b for b in ui.selectbox if b.label.startswith("4.4-M1")).select("ja")
        next(c for c in ui.checkbox if c.label == "Nicht relevant").check()
        next(b for b in ui.selectbox if b.label == "Einschätzung").select("MIXED")
        for area in ui.text_area:
            if area.label in {"Beobachtungen", "Begründung"}:
                area.set_value("Synthetische menschliche Beobachtung")
        next(c for c in ui.checkbox if "Erstbewertung ausdrücklich" in c.label).check()
        next(b for b in ui.button if b.label == "Erstbewertung unveränderlich freigeben").click()
        ui.run()
        assert not ui.exception
        payload = next(p for m, t, p in posted if m == "POST" and t.endswith("/human-review"))
        assert payload["question_answers"] == [{"question_id": "4.4-M1", "answer": "ja"}]
        assert payload["catalog_criteria"] == [
            {"criterion_id": "2.4", "tendency": None, "not_relevant": True}
        ]


def test_frontend_human_aids_only_after_release_and_labelled_as_hints():
    calls = []
    aids = {
        "version": "human-aids.v1",
        "catalog_version": "synthetic",
        "aids": [
            {
                "question_id": "4.5-M1",
                "aid": "PLAGIARISM_REPORT_LOCATIONS",
                "status": "HINT",
                "items": [{"passage": "Synthetisch", "source": "X", "pages": [], "located": False}],
                "note": "Nur Ort.",
            }
        ],
        "disclaimer": "Hinweis für die Gutachter:in, keine Antwort",
        "ai_answer_allowed": False,
        "rule_input": False,
        "model_calls": 0,
        "classification": "RESTRICTED",
    }

    def backend(method, target, **kwargs):
        calls.append(target)
        return aids

    for record in (
        {"ai_released": False, "mode": "AI_ASSISTED"},
        {"ai_released": True, "mode": "MANUAL_ONLY"},
    ):
        ui = AppTest.from_string(
            "from frontend.s1_view import render_human_aids\n"
            f"render_human_aids('/case', {record!r}, lambda *a, **k: None)",
            default_timeout=10,
        ).run()
        assert not ui.exception and not ui.toggle
    with patch("frontend.assessment_review.request_backend", side_effect=backend):
        ui = AppTest.from_string(
            "from frontend.assessment_review import request_backend\n"
            "from frontend.s1_view import render_human_aids\n"
            "render_human_aids('/case', {'ai_released': True, 'mode': 'AI_ASSISTED'}, "
            "request_backend)",
            default_timeout=10,
        ).run()
        assert not ui.exception and not calls
        next(t for t in ui.toggle if t.label == "Hilfen laden").set_value(True).run()
        assert not ui.exception and calls == ["/case/human-aids"]
        assert any("keine Antwort" in c.value for c in ui.caption)
        # Report passages are untrusted text and render as plain text, never as a caption.
        assert any("nicht gefunden (UNKLAR)" in t.value for t in ui.text)


def test_synthetic_pages_used_by_the_aid_test_are_unchanged():
    assert "keine statistische Signifikanz" in SYNTHETIC_PAGES[3]
