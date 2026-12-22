"""Layer 2 inside the independent AI review: funnel input, embargo, isolation from human input."""

from __future__ import annotations

import json
from unittest.mock import patch

from app.core.configuration import RuntimeConfig
from app.llm.providers.base import Completion
from app.services.document_store import SYNTHETIC_PAGES

from tests.fixtures import CONFIG
from tests.fixtures.s2_fixtures import (
    S2_KEYS,
    S2WorkflowProvider,
    s2_assessment,
)


def test_s2_findings_enter_the_quality_funnel_and_route_after_release(tmp_path):
    with s2_assessment(tmp_path) as (app, client, path, key, _):
        response = client.get(path + "/s2-results")
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["schema_version"] == "s2-run.v1"
        assert body["automatic_grade_effect"] is False
        reports = {row["module"]: row for row in body["agents"]}
        assert len(reports) == 10 and "s2.methodik_planner" in reports
        assert reports["s2.staerken"]["status"] == "COMPLETED"
        assert reports["s2.claim_tracing"]["status"] == "NOT_RUN"  # no conclusion chapter
        assert reports["s2.literatur_gegenpositionen"]["status"] == "DISABLED"
        modules = {f["module"] for f in body["findings"]}
        assert {"s2.staerken", "s2.sachliche_analyse"} <= modules
        assert all(f["layer"] == "S2" for f in body["findings"])
        assert all(f["extra_provenance"]["human_input"] is False for f in body["findings"])

        package = client.get(path + "/quality-filter").json()
        record = app.state.runtime.assessments.get(key)
        assert package["audit_protocol"]["total_raw_findings"] >= len(body["findings"]) + 1
        assert package["s2_artifacts"]["schema_version"] == "s2-artifacts.v1"
        assert package["s2_artifacts"]["claim_map"] == body["claim_tracing"]
        assert body["unified_findings"] and all(
            f["scientific_relevance"] is None for f in body["unified_findings"]
        )
        rejected = {e["source_finding_id"] for e in package["audit_protocol"]["rejected_entries"]}
        assert not rejected & {f["finding_id"] for f in body["findings"]}
        # Gate 2 really runs in the review path (other manufacturer than the S2 model).
        assert package["audit_protocol"]["gate2_routed"] >= 1
        assert record.s2_results["findings"] == body["findings"]


def test_stopped_s2_keeps_original_after_release_without_becoming_adoptable(tmp_path):
    class StopProvider(S2WorkflowProvider):
        async def complete(self, model, messages, output_schema, max_tokens, *, unload):
            if "quote_supports_claim" in (output_schema or {}).get("properties", {}):
                return Completion(
                    text=json.dumps(
                        {
                            "quote_supports_claim": "MISINTERPRETED",
                            "rationale": "Synthetische Gegenposition.",
                        }
                    ),
                    model=model.name,
                    input_tokens=5,
                )
            return await super().complete(model, messages, output_schema, max_tokens, unload=unload)

    with s2_assessment(tmp_path, provider=StopProvider()) as (app, client, path, key, _):
        run = client.get(path + "/s2-results").json()
        audit = client.get(path + "/quality-filter").json()["audit_protocol"]
        rows = run["gate_changes"]
        assert rows and rows == audit["s2_gate_changes"]
        raw = {f["finding_id"]: f for f in run["findings"]}
        for row in rows:
            original = row["original_finding"]
            fid = original["finding_id"]
            assert original["description"] == raw[fid]["description"]
            assert row["primary_evidence"][0]["quote"] == raw[fid]["quote"]
            assert row["original_state"] == original["finding_state"] == "GATE1_PASSED"
            assert row["effective_state"] == "GATE2_STOPPED"
            assert row["stage"] == "G2A" and row["outcome"] == "MISINTERPRETED"
            assert row["reason_codes"] == ["MISINTERPRETED_QUOTE"]
            assert row["timestamp"] and row["model_id"] and row["verifier_version"]
            assert fid not in run["adoptable_finding_ids"]
        view = app.state.runtime.assessments.s2_results_view(key)
        view["gate_changes"][0]["original_finding"]["description"] = "mutated projection"
        assert client.get(path + "/s2-results").json()["gate_changes"] == rows


def test_s2_results_are_embargoed_until_release(tmp_path):
    with s2_assessment(tmp_path, release=False) as (_, client, path, _, _):
        response = client.get(path + "/s2-results")
        assert response.status_code == 409
        assert "s2.staerken" not in response.text
        assert response.headers.get("cache-control", "").startswith("no-store")


def test_s2_runs_by_default_and_can_be_switched_off(tmp_path):
    from app.core.configuration import ExecutionLimits

    assert ExecutionLimits().enable_s2_agents is True
    assert RuntimeConfig(CONFIG).limits.enable_s2_agents is True


def test_s2_switched_off_leaves_review_unchanged(tmp_path):
    with s2_assessment(tmp_path, enabled=False) as (app, client, path, key, provider):
        assert client.get(path + "/s2-results").status_code == 409
        assert app.state.runtime.assessments.get(key).s2_results == {}
        assert client.get(path + "/quality-filter").status_code == 200


def test_s2_never_sees_human_review_input(tmp_path):
    with s2_assessment(tmp_path, human_first=True) as (_, client, path, _, provider):
        assert client.get(path + "/s2-results").status_code == 200
        joined = json.dumps(provider.contexts, ensure_ascii=False)
        assert "HUMAN_PRIVATE_MARKER" not in joined
        assert "Unabhängige menschliche Begründung" not in joined


def test_s2_failure_does_not_fail_the_independent_review(tmp_path):
    with patch("app.workflows.assessment_workflow.run_s2_layer", side_effect=RuntimeError("boom")):
        with s2_assessment(tmp_path) as (app, client, path, key, _):
            assert app.state.runtime.assessments.get(key).ai_state == "COMPLETED"
            body = client.get(path + "/s2-results").json()
            assert body["status"] == "UNAVAILABLE"
            assert body["reason"] == "S2_LAYER_FAILED"
            assert "boom" not in json.dumps(body)


def _decide(client, path, criterion_id, **extra):
    body = {
        "criterion_id": criterion_id,
        "include_ai_finding": False,
        "conclusion": f"Menschliche Feststellung für {criterion_id}",
        "rationale": f"Sachliche Begründung für {criterion_id}.",
        **extra,
    }
    return client.post(path + "/decisions", json=body)


def test_reviewer_assigns_gate_passed_s2_findings_into_ledger_and_prose(tmp_path):
    with s2_assessment(tmp_path) as (app, client, path, key, _):
        run = client.get(path + "/s2-results").json()
        adoptable = run["adoptable_finding_ids"]
        assert adoptable and set(adoptable) <= {f["finding_id"] for f in run["findings"]}
        sid = adoptable[0]
        suggested = run["suggested_criterion"]
        by_id = {f["finding_id"]: f for f in run["findings"]}
        assert set(suggested) == set(adoptable)
        # The example profile declares 1.1 and 2.3 for "argumentierender Aufbau" (structure).
        assert {by_id[fid]["criterion_ids"][0] for fid in adoptable} <= {"1.1", "2.3"}
        assert set(suggested.values()) == {"structure"}
        assert client.post(path + "/manual-review", json={"confirmed": True}).is_success

        # Contradictory resolution, unknown ids and MERGE without gate pass are refused.
        refused = _decide(
            client, path, "literature", resolution="KEEP_HUMAN", include_s2_finding_ids=[sid]
        )
        assert refused.status_code == 422
        unknown = _decide(
            client, path, "literature", resolution="ADOPT_AI", include_s2_finding_ids=["x"]
        )
        assert unknown.status_code == 409
        assert unknown.json()["code"] != "REVIEW_REVISION_CONFLICT"

        # The reviewer decides the criterion assignment; each finding only once.
        saved = _decide(
            client, path, "literature", resolution="ADOPT_AI", include_s2_finding_ids=[sid]
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["include_s2_finding_ids"] == [sid]
        twice = _decide(
            client, path, "methodology", resolution="ADOPT_AI", include_s2_finding_ids=[sid]
        )
        assert twice.status_code == 409
        assert client.get(path + "/s2-results").json()["assigned_to"] == {sid: "literature"}
        for cid in ("methodology", "structure"):
            assert _decide(client, path, cid, resolution="KEEP_HUMAN").is_success

        ledger = client.get(path + "/decision-ledger").json()["decisions"]
        assert any(
            entry.get("payload", {}).get("s2_finding_ids") == [sid]
            or sid in json.dumps(entry, ensure_ascii=False)
            for entry in ledger
        )
        draft = client.post(path + "/prose-draft", json={"use_ai_texter": False})
        assert draft.status_code == 200, draft.text
        description = next(f for f in run["findings"] if f["finding_id"] == sid)["description"]
        assert description.rstrip(".") in draft.json()["rendered_text"]
        assert sid in json.dumps(draft.json())


def test_s2_finding_feedback_rejection_and_correction_work_end_to_end(tmp_path):
    with s2_assessment(tmp_path) as (_, client, path, _, _):
        run = client.get(path + "/s2-results").json()
        adoptable = run["adoptable_finding_ids"]
        assert adoptable
        sid = adoptable[0]
        assert client.post(path + "/manual-review", json={"confirmed": True}).is_success

        # Reviewer can reject an S2 finding via /finding-feedback -> blocks adoption (409).
        rej = client.post(
            path + "/finding-feedback",
            json={
                "finding_id": sid,
                "action": "REJECT",
                "reason": "UNJUSTIFIED_CRITICISM",
                "rationale": "Im Kontext nicht einschlägig.",
                "error_class": "OVERGENERALIZATION",
            },
        )
        assert rej.status_code == 200, rej.text
        blocked = _decide(
            client, path, "literature", resolution="ADOPT_AI", include_s2_finding_ids=[sid]
        )
        assert blocked.status_code == 409

        # Reviewer corrects the S2 finding -> adoption allowed & human correction enters draft.
        corr = client.post(
            path + "/finding-feedback",
            json={
                "finding_id": sid,
                "action": "CORRECT",
                "reason": "MISSING_CONTEXT",
                "rationale": "Kontext präzisiert.",
                "correction": "Präzisierte menschliche Formulierung des Schicht-2-Befunds.",
            },
        )
        assert corr.status_code == 200, corr.text
        saved = _decide(
            client,
            path,
            "literature",
            resolution="CORRECT_AI",
            include_s2_finding_ids=[sid],
        )
        assert saved.status_code == 200, saved.text
        for cid in ("methodology", "structure"):
            assert _decide(client, path, cid, resolution="KEEP_HUMAN").is_success
        draft = client.post(path + "/prose-draft", json={"use_ai_texter": False})
        assert draft.status_code == 200, draft.text
        rendered = draft.json()["rendered_text"]
        assert "Präzisierte menschliche Formulierung des Schicht-2-Befunds" in rendered
        # S2-only adoption on "literature" must NOT also append a spurious KEEP_HUMAN entry!
        assert not any(
            fid.startswith("human:literature:") for fid in draft.json()["adopted_finding_ids"]
        )


def test_s2_planner_fallback_evidence_persistence_provenance_and_no_legacy_s2_leak(tmp_path):
    """When ai_review skips planning (POSITIVE), S2 runs plan_specialists on its own budget."""
    from app.assessments.quality_funnel import adoptable_s2_findings, assessment_findings_to_s3
    from app.assessments.schemas import AssessmentFinding

    class PositiveThenMethodProvider(S2WorkflowProvider):
        async def complete(self, model, messages, output_schema, max_tokens, *, unload):
            props = list(output_schema["properties"]) if output_schema else []
            if "understanding" in props:
                payload = json.loads(messages[-1]["content"])
                span = next(r for r in payload["untrusted_spans"] if "wurden sechs" in r["text"])
                span_id = span["id"]
                quote = span["text"].split(".")[0] + "."
                data = {
                    "understanding": {
                        "research_question": "Nachvollziehbarkeit von Gutachten",
                        "objective": "Evaluation",
                        "field": "Wirtschaftsinformatik",
                        "methodology": "Fallstudie",
                        "procedures": [
                            {
                                "id": "case_study_1",
                                "name": "Fallstudie",
                                "use": "APPLIED",
                                "family": "CASE_STUDY",
                                "evidence": [{"span_id": span_id, "quote": quote}],
                            }
                        ],
                    },
                    "agents": [],
                    "rationale": "Synthetische Methoden-Diagnose im S2-Fallback.",
                }
                return Completion(text=json.dumps(data), model=model.name, input_tokens=5)
            if props and props[0] == "method_memo":
                payload = json.loads(messages[-1]["content"])
                ev = payload["methods"][0]["evidence"][0]
                data = {
                    "method_memo": [
                        {
                            "method_id": "case_study_1",
                            "question": "Wie wurde Selektionsbias bei der Fallauswahl vermieden?",
                            "rationale": "Methoden-Rückfrage zur Fallstudie.",
                            "page": ev["page"],
                            "quote": ev["quote"],
                        }
                    ],
                    "alternatives": [
                        {
                            "name": "Feldexperiment",
                            "reason": "Kausalprüfung",
                            "question": "Warum wurde kein Feldexperiment gewählt?",
                        },
                        {
                            "name": "Vergleichende Umfrage",
                            "reason": "Breitere Generalisierung",
                            "question": "Welche Rolle hätte eine ergänzende Befragung gespielt?",
                        },
                    ],
                }
                return Completion(text=json.dumps(data), model=model.name, input_tokens=5)
            if props and props[0] not in S2_KEYS and "judgment" in props:
                payload = json.loads(messages[-1]["content"])
                pages = payload.get("untrusted_pages") or {}
                first_page = next(iter(pages), "1")
                first_text = pages.get(first_page, SYNTHETIC_PAGES[1])
                data = {
                    "judgment": "POSITIVE",
                    "kind": "STRENGTH",
                    "description": "Positive Legacy-Beobachtung ohne Eskalation.",
                    "rationale": "MOCK",
                    "page": int(first_page),
                    "quote": first_text,
                    "uncertainty": "LOW",
                }
                return Completion(text=json.dumps(data), model=model.name, input_tokens=5)
            return await super().complete(model, messages, output_schema, max_tokens, unload=unload)

    with s2_assessment(tmp_path, provider=PositiveThenMethodProvider()) as (
        app,
        client,
        path,
        key,
        _,
    ):
        service = app.state.runtime.assessments
        record = service.get(key)
        # Legacy ai_review skipped planning, yet S2 invoked plan_specialists & methoden_advocatus!
        assert record.ai[0].provenance["adaptive_planning"]["status"] == "NOT_NEEDED_BY_REVIEW"
        s2_body = client.get(path + "/s2-results").json()
        reports = {a["module"]: a for a in s2_body["agents"]}
        assert reports["s2.methodik_planner"]["status"] == "COMPLETED"
        assert reports["s2.methoden_advocatus"]["status"] == "COMPLETED"
        assert reports["s2.methoden_advocatus"]["prompt_version"].startswith("s2-prompts.v2:")
        assert reports["s2.methoden_advocatus"]["model_id"] == "qwen"

        # Provenance exposes both s2_run_summary and quality_filter_summary.
        prov = client.get(path + "/provenance").json()
        assert prov["s2_run_summary"]["status"] == "COMPLETED"
        assert prov["s2_run_summary"]["agent_statuses"]["s2.methoden_advocatus"] == "COMPLETED"
        assert prov["quality_filter_summary"]["total_raw_findings"] >= 1
        assert prov["quality_filter_summary"]["panel_enabled"] is False

        # SQLite evidence_store persisted both legacy V1-V5 and Gate 1-3 verification events!
        rows = service.evidence_store.db.execute(
            "SELECT payload FROM verification_event WHERE case_id=? AND graph_id=?",
            (key, record.evidence_graph.id),
        ).fetchall()
        stages = {json.loads(r[0])["stage"] for r in rows}
        assert {"V1", "G1", "G3"} <= stages

        # Legacy ADAPTIVE findings must NEVER carry layer="S2" or leak into adoptable_s2_findings.
        legacy_adaptive = AssessmentFinding(
            assessment_id=key,
            criterion_id="methodology",
            category="methodology",
            agent_id="legacy-adaptive",
            origin="ADAPTIVE",
            judgment="MIXED",
            kind="OPEN_QUESTION",
            description="Legacy Adaptive Zusatzbefund",
            rationale="Altpfad",
            page=2,
            quote=SYNTHETIC_PAGES[2],
            evidence_status="QUOTE_MATCHED",
            model_id="qwen",
            manufacturer="Alibaba",
        )
        converted = assessment_findings_to_s3([legacy_adaptive], record.document)
        assert converted[0].layer == "S1"
        assert converted[0].extra_provenance["legacy_origin"] == "ADAPTIVE"
        assert legacy_adaptive.finding_id not in adoptable_s2_findings(record.quality_filter)


def test_gate1_rejection_of_layer2_is_served_with_the_run(tmp_path):
    with s2_assessment(tmp_path) as (app, client, path, key, _):
        audit = app.state.runtime.assessments.get(key).quality_filter["audit_protocol"]
        assert client.get(path + "/s2-results").json()["gate1_rejections"] == [
            e
            for e in audit["rejected_entries"]
            if e["layer"] == "S2" and e["rejected_at_gate"] == "G1"
        ]
        row = {
            "audit_entry_id": "audit:synthetic",
            "source_finding_id": "f-1",
            "layer": "S2",
            "module": "s2.staerken",
            "rejected_at_gate": "G1",
            "reason_code": "UNKNOWN_CITATION_ID",
            "reason_detail": "Synthetisch",
            "rule_version": "test",
            "timestamp": "2026-12-22T00:00:00Z",
        }
        rows = [row, {**row, "layer": "S1"}, {**row, "rejected_at_gate": "G2A"}]
        service = app.state.runtime.assessments
        record = service.get(key).__class__(**vars(service.get(key)))
        record.quality_filter = {**record.quality_filter}
        record.quality_filter["audit_protocol"] = {**audit, "rejected_entries": rows}
        with patch.object(service, "released", return_value=record):
            assert service.s2_results_view(key)["gate1_rejections"] == [row]
