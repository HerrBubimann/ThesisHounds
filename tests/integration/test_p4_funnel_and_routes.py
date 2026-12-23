"""AP 6 tests: 4 canonical funnel cases + strength + S1-no + interception metrics + API routes."""

from __future__ import annotations

import asyncio

import pytest
from app.assessments.contracts import Answer, normalize_certainty_v2
from app.assessments.gate3 import Gate3Config
from app.assessments.quality_funnel import (
    FunnelCaseExpectation,
    compute_funnel_metrics,
    run_quality_funnel,
)
from app.assessments.state import AIReviewState
from app.core.configuration import RuntimeConfig
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget, LLMGateway

from tests.fixtures import CONFIG
from tests.fixtures.assessments import assessment
from tests.fixtures.p4_fixtures import (
    SYNTHETIC_PAGE_MAP,
    ScriptedP4Provider,
    make_funnel_document,
    make_s1_finding,
    make_s2_finding,
)


def test_four_canonical_funnel_cases_plus_strength_and_s1_no_with_metrics_AP6():
    """Concept v1.3 '4 Roh-Befunde im Trichter' + Strength + S1-'nein' with/without counter."""
    doc = make_funnel_document()
    raw_findings = [
        # (1) Hallucination -> Gate 1 rejects into audit protocol.
        make_s2_finding(
            "case1-hallucination",
            description="CASE1: Die Arbeit behauptet eine Genauigkeit von 99,9 %.",
            page=4,
            quote="Das Modell erzielte eine unübertreffliche Genauigkeit von 99,9 %.",
        ),
        # (2) Misinterpretation of a real quote -> Gate 2a stops.
        make_s2_finding(
            "case2-misinterpretation",
            description="CASE2: Es wurde keine Baseline verglichen.",
            page=3,
            quote=(
                "Als Baseline diente eine logistische Regression mit einer Genauigkeit von 88,5 %."
            ),
        ),
        # (3) Omitted context elsewhere in thesis -> Gate 2b marks CHALLENGED.
        make_s2_finding(
            "case3-omitted-context",
            description="CASE3: Die Arbeit generalisiert unzulässig ohne Einschränkung.",
            page=4,
            quote=(
                "Im Fazit wird daraus eine breite Übertragbarkeit auf sämtliche Branchen "
                "abgeleitet."
            ),
        ),
        # (4) True hit -> HIGH · VERIFIED_INTERPRETED + colloquium question.
        make_s2_finding(
            "case4-true-hit",
            description="CASE4: Fehlende Kreuzvalidierung auf dem internen Datensatz.",
            page=3,
            quote=(
                "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
                "ohne Kreuzvalidierung."
            ),
        ),
        # (5) Verified Strength -> STRENGTH · VERIFIED_INTERPRETED.
        make_s2_finding(
            "case5-strength",
            module="s2.staerken",
            criterion_ids=["1.1"],
            kind="STRENGTH",
            description="CASE5: Klare Trennung von Relevanz und Belegsicherheit als Zielsetzung.",
            page=1,
            quote="Zielsetzung ist die systematische Trennung von Relevanz und Belegsicherheit.",
        ),
        # (6) S1 core-question "nein" WITH counter-evidence -> Gate 2b sets UNCLEAR.
        make_s1_finding(
            "case6-s1-no-counter",
            criterion_id="2.2",
            question_id="2.2-K3",
            is_core=True,
            answer=Answer.NOT_FULFILLED,
            claim_type="ABSENCE",
            page=None,
            quote="",
            search_scope=["hauptteil"],
            absence_reason="Kontrollgruppe im Hauptteil nicht gefunden.",
            description="CASE6: Keine Kontrollgruppe dokumentiert.",
        ),
        # (7) S1 core-question "nein" WITHOUT counter-evidence -> passes Gate 2b.
        make_s1_finding(
            "case7-s1-no-clean",
            criterion_id="3.1",
            question_id="3.1-K2",
            is_core=True,
            answer=Answer.NOT_FULFILLED,
            claim_type="ABSENCE",
            page=None,
            quote="",
            search_scope=["literaturverzeichnis"],
            absence_reason="Nur eine Einzelquelle im Literaturverzeichnis vorhanden.",
            description="CASE7: Literaturverzeichnis enthält keine breite Quellenbasis.",
        ),
    ]

    provider = ScriptedP4Provider(
        g2a_by_claim={
            "CASE2": {
                "quote_supports_claim": "MISINTERPRETED",
                "rationale": "Zitat belegt ausdrücklich eine Baseline.",
            },
            "CASE3": {"quote_supports_claim": "SUPPORTED"},
            "CASE4": {"quote_supports_claim": "SUPPORTED"},
            "CASE5": {"quote_supports_claim": "SUPPORTED"},
        },
        g2b_by_claim={
            "CASE3": {
                "counter_found": True,
                "verdict": "QUALIFIED_BY_CONTEXT",
                "rationale": "Kapitel 5 schließt die Generalisierung explizit aus.",
                "counter_page": 5,
                "counter_quote": (
                    "eine Generalisierung auf andere Branchen wird ausdrücklich ausgeschlossen."
                ),
            },
            "CASE4": {"counter_found": False, "verdict": "NO_COUNTER_FOUND"},
            "CASE5": {"counter_found": False, "verdict": "NO_COUNTER_FOUND"},
            "CASE6": {
                "counter_found": True,
                "verdict": "COUNTER_FOUND",
                "rationale": "Kontrollgruppe ist laut Seite 5 im Anhang dokumentiert.",
                "counter_page": 5,
                "counter_quote": (
                    "Die Kontrollgruppe sowie die detaillierte Stichprobenbeschreibung "
                    "werden im Anhang vollständig dokumentiert."
                ),
                "addresses_s1_requirement": True,
            },
            "CASE7": {"counter_found": False, "verdict": "NO_COUNTER_FOUND"},
        },
    )
    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)

    package = asyncio.run(
        run_quality_funnel(
            raw_findings,
            doc,
            work_type="BA",
            gateway=gateway,
            runtime_config=config,
            budget=CallBudget(30, 100000),
            page_map=SYNTHETIC_PAGE_MAP,
            gate3_config=Gate3Config(enable_panel=False, show_tendency=False),
        )
    )

    active = {e.finding.finding_id: e.finding for c in package.block_cards for e in c.entries}
    rejected = {r.source_finding_id: r for r in package.audit_protocol.rejected_entries}

    # Verify each canonical funnel case landed in the exact right gate!
    assert rejected["case1-hallucination"].rejected_at_gate == "G1"
    assert "case1-hallucination" not in active

    assert rejected["case2-misinterpretation"].rejected_at_gate == "G2A"
    assert "case2-misinterpretation" not in active

    assert (
        normalize_certainty_v2(active["case3-omitted-context"].evidence_certainty) == "CHALLENGED"
    )
    assert active["case3-omitted-context"].counter_evidence[0].pdf_page == 5

    assert active["case4-true-hit"].scientific_relevance == "HIGH"
    assert (
        normalize_certainty_v2(active["case4-true-hit"].evidence_certainty)
        == "VERIFIED_INTERPRETED"
    )
    assert any("case4-true-hit" in q.source_finding_ids for q in package.colloquium_questions)

    assert active["case5-strength"].scientific_relevance == "STRENGTH"
    assert (
        normalize_certainty_v2(active["case5-strength"].evidence_certainty)
        == "VERIFIED_INTERPRETED"
    )

    s1_map = {s.question_id: s for s in package.s1_gate_report.answers}
    assert s1_map["2.2-K3"].effective_answer == Answer.UNCLEAR
    assert s1_map["2.2-K3"].gate_passed is False
    assert s1_map["3.1-K2"].effective_answer == Answer.NOT_FULFILLED
    assert s1_map["3.1-K2"].gate_passed is True

    # Interception rate computation (A4-34) with honest statistical-sufficiency guard!
    expectations = [
        FunnelCaseExpectation("case1-hallucination", "HALLUCINATION"),
        FunnelCaseExpectation("case2-misinterpretation", "MISINTERPRETATION"),
        FunnelCaseExpectation("case3-omitted-context", "OMITTED_CONTEXT"),
        FunnelCaseExpectation("case4-true-hit", "TRUE_HIT"),
        FunnelCaseExpectation("case5-strength", "STRENGTH_TRUE"),
        FunnelCaseExpectation("case6-s1-no-counter", "S1_NO_WITH_COUNTER"),
        FunnelCaseExpectation("case7-s1-no-clean", "S1_NO_WITHOUT_COUNTER"),
    ]
    metrics = compute_funnel_metrics(expectations, package, mocked=True)
    assert metrics["gate1_interception"]["rate"] == 1.0
    assert metrics["gate2a_interception"]["rate"] == 1.0
    assert metrics["gate2b_interception"]["rate"] == 1.0
    assert metrics["true_hit_retention"]["rate"] == 1.0
    assert metrics["false_stop_rate"]["rate"] == 0.0
    assert metrics["mocked"] is True
    assert metrics["minimum_cases_per_category_recommended"] == 25
    assert metrics["gate2a_interception"]["statistically_sufficient"] is False


def test_api_quality_filter_prose_draft_and_ledger_revisions_end_to_end(tmp_path):
    with assessment(tmp_path, release=True) as (app, client, path, key, _):
        # S5 Cockpit filter package available after released().
        qf = client.get(path + "/quality-filter")
        assert qf.status_code == 200, qf.text
        body = qf.json()
        assert len(body["block_cards"]) == 4
        assert body["prose_draft"] is None  # Strictly NO prose before Decision Ledger!
        assert body["standard_rule_summary"]["tendency_hidden"] is True
        assert body["semantic_truth_verified"] is False
        assert body["automatic_grade_effect"] is False

        # Prose draft blocked before Decision Ledger is complete!
        assert client.get(path + "/prose-draft").status_code == 409
        assert client.post(path + "/prose-draft", json={"use_ai_texter": False}).status_code == 409

        # Complete Decision Ledger with explicit resolutions (MERGE, CORRECT_AI, REJECT_AI).
        assert client.post(path + "/manual-review", json={"confirmed": True}).is_success
        comp = client.get(path + "/comparison").json()
        resolutions = ["MERGE", "CORRECT_AI", "REJECT_AI"]
        for row, res in zip(comp["criteria"], resolutions, strict=True):
            assert client.post(
                path + "/decisions",
                json={
                    "criterion_id": row["criterion_id"],
                    "include_ai_finding": res != "REJECT_AI",
                    "conclusion": f"Menschliche Entscheidung ({res}) für {row['criterion_id']}",
                    "rationale": f"Sachliche Begründung für {row['criterion_id']}.",
                    "resolution": res,
                },
            ).is_success

        # Now deterministic structured prose draft works after the Decision Ledger.
        draft_res = client.post(path + "/prose-draft", json={"use_ai_texter": False})
        assert draft_res.status_code == 200, draft_res.text
        draft_data = draft_res.json()
        assert draft_data["mode"] == "DETERMINISTIC_FALLBACK"
        assert draft_data["unlinked_sentence_count"] == 0
        assert draft_data["no_grade_verified"] is True
        assert len(draft_data["sections"]) == 5

        # Reviewer edit recorded as append-only revision in Decision Ledger (A4-32).
        rev1 = client.post(
            path + "/prose-draft/revisions",
            json={
                "expected_revision": 0,
                "updated_text": draft_data["rendered_text"]
                + "\n\nEigene sprachliche Präzisierung.",
                "rationale": "Sprachliche Glättung durch Gutachter:in.",
                "edited_sections": ["summary"],
            },
        )
        assert rev1.status_code == 200, rev1.text
        assert rev1.json()["revision"] == 1

        # Stale expected_revision=0 returns HTTP 409 REVIEW_REVISION_CONFLICT!
        stale = client.post(
            path + "/prose-draft/revisions",
            json={
                "expected_revision": 0,
                "updated_text": "Veraltete Bearbeitung.",
                "rationale": "Konfliktfall.",
                "edited_sections": ["summary"],
            },
        )
        assert stale.status_code == 409
        assert stale.json()["code"] == "REVIEW_REVISION_CONFLICT"

        # Ledger contains the immutable HUMAN_DRAFT_REVISION entry.
        ledger = client.get(path + "/decision-ledger").json()["decisions"]
        assert any(entry["origin"] == "HUMAN_DRAFT_REVISION" for entry in ledger)

        # Existing deterministic report.py GET /draft remains intact and unaffected.
        legacy_draft = client.get(path + "/draft")
        assert legacy_draft.status_code == 200
        assert legacy_draft.json()["label"] == "Gutachtenentwurf"


def test_schicht1_wire_adapter_roundtrip_with_s1_locators_and_gate_report():
    from app.assessments.contracts import QuestionResult, UnifiedFinding, VersionManifest
    from app.assessments.quality_funnel import s1_findings_to_s3

    doc = make_funnel_document()
    quote = (
        "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz ohne Kreuzvalidierung."
    )
    start = doc.pages[3].index(quote)
    end = start + len(quote)
    s1_loc = f"s1:3:{start}:{end}"

    # Construct exact schicht-1 UnifiedFinding + QuestionResult shapes (incl. preset STRENGTH).
    versions = VersionManifest(
        document="synthetic",
        catalog="0.3.1-entwurf",
        graph="none",
        extractor="s1-base-extract",
        model="qwen",
        prompt="s1-prompt.v4",
        rules="s1-llm.v4+relevance-rules.v2",
        method_profiles="none",
        reference_library="none",
    )
    f_core_no = UnifiedFinding(
        finding_id="00000000-0000-5000-8000-000000000001",
        case_id=doc.analysis_id,
        criterion_ids=["2.2"],
        layer="S1",
        module="s1.ki",
        kind="CRITICISM",
        description="2.2-K1: S1_SCHICHT1_NO — Dokumentiert die Arbeit eine Kreuzvalidierung?",
        rationale="Interne Auswertung ohne Kreuzvalidierung.",
        potential_impact="Affects criterion 2.2 (Kern question)",
        relevance="HIGH",
        evidence_certainty="MEDIUM",
        certainty_reason="A quote match establishes the location only, not the claim.",
        evidence_ids=[s1_loc],
        provenance=[{"layer": "S1", "question_id": "2.2-K1", "method": "KI", "gate": "2b"}],
        uncertainties=["GATE_2B_REQUIRED"],
        versions=versions,
        question_id="2.2-K1",
        is_core_question=True,
        preset_only=False,
    )
    qr_core_no = QuestionResult(
        case_id=doc.analysis_id,
        question_id="2.2-K1",
        profile_version="0.3.1-entwurf",
        dimension="QUALITY",
        applicability="APPLICABLE",
        answer=Answer.NOT_FULFILLED,
        search_scope=["hauptteil"],
        extraction_quality="SUFFICIENT",
        absence_reason="Keine Kreuzvalidierung belegt.",
        evidence_ids=[s1_loc],
        rule_version="s1-llm.v4",
        rationale="Interne Auswertung ohne Kreuzvalidierung.",
    )
    f_preset = UnifiedFinding(
        finding_id="00000000-0000-5000-8000-000000000002",
        case_id=doc.analysis_id,
        criterion_ids=["4.3"],
        layer="S1",
        module="s1.preset",
        kind="STRENGTH",
        description="Preset-only observation",
        rationale="Nur Betreuer-Preset.",
        potential_impact="Advisory preset check",
        relevance="LOW",
        evidence_certainty="LOW",
        certainty_reason="Location only.",
        evidence_ids=[s1_loc],
        provenance=[{"layer": "S1", "question_id": "4.3-K2", "method": "REGEL"}],
        versions=versions,
        question_id="4.3-K2",
        is_core_question=False,
        preset_only=True,
    )

    s3_raw = s1_findings_to_s3([f_core_no, f_preset], [qr_core_no], doc)
    assert len(s3_raw) == 2
    assert s3_raw[0].page == 3 and s3_raw[0].quote == quote
    assert s3_raw[1].preset_only is True
    # Stored schicht-1 v1 JSON payloads go through the lossless v1 -> v2 migration.
    as_json = s1_findings_to_s3(
        [f_core_no.model_dump(mode="json"), f_preset.model_dump(mode="json")],
        [qr_core_no.model_dump(mode="json")],
        doc,
    )
    assert [r.model_dump() for r in as_json] == [r.model_dump() for r in s3_raw]

    provider = ScriptedP4Provider(
        g2a_by_claim={"S1_SCHICHT1_NO": {"quote_supports_claim": "SUPPORTED"}},
        g2b_by_claim={"S1_SCHICHT1_NO": {"counter_found": False, "verdict": "NO_COUNTER_FOUND"}},
    )
    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)
    pkg = asyncio.run(
        run_quality_funnel(
            s3_raw,
            doc,
            work_type="BA",
            gateway=gateway,
            runtime_config=config,
            budget=CallBudget(20, 100000),
            page_map=SYNTHETIC_PAGE_MAP,
        )
    )
    wire = pkg.s1_gate_report.to_schicht1_gate_report()
    by_qid = {a["question_id"]: a for a in wire["answers"]}
    assert by_qid["2.2-K1"]["status"] == "PASSED"
    assert by_qid["2.2-K1"]["gate"] == "2b"
    assert by_qid["2.2-K1"]["quote_supports_claim"] is True


def test_workflow_guards_for_s3_persistence_stale_busy_and_revision_before_draft(tmp_path):
    from tests.fixtures.assessments import human_submission

    # 1. W4: after the independent AI review the snapshot-bound quality filter is never
    #    replaced by a rerun; only counts leave the method and the rerun is an audit event.
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        service = app.state.runtime.assessments
        rec = service.records[key]
        bound_filter = rec.quality_filter
        bound_hash = rec.scientific_snapshot_hash
        assert bound_filter and bound_hash and rec.ai_snapshot
        p1_quote = rec.document.pages[1][:40]
        s3_item = make_s2_finding(
            "s3-persisted-1",
            case_id=key,
            criterion_ids=["methodology"],
            page=1,
            quote=p1_quote,
            description="Synthetischer S3-Befund aus direkter Einspeisung.",
        )
        pkg = asyncio.run(service.run_s3_quality_filter(key, [s3_item]))
        assert pkg["audit_protocol"]["total_raw_findings"] == 1
        # Embargo: before release only counts leave the method, never gate content.
        assert pkg["stored"] is False and set(pkg) == {"stored", "audit_protocol"}
        assert "block_cards" not in pkg and "rejected_entries" not in pkg["audit_protocol"]
        assert rec.quality_filter == bound_filter
        assert rec.scientific_snapshot_hash == bound_hash
        assert rec.audit[-1]["action"] == "QUALITY_FILTER_RERUN_NOT_STORED"
        # A rerun never races with a running independent review.
        rec.ai_state = AIReviewState.RUNNING
        with pytest.raises(LLMError) as busy:
            asyncio.run(service.run_s3_quality_filter(key, [s3_item]))
        assert busy.value.status_code == 409
        rec.ai_state = AIReviewState.COMPLETED
        assert client.post(path + "/human-review", json=human_submission()).is_success
        assert client.post(path + "/release", json={"confirmed": True}).is_success
        qf = client.get(path + "/quality-filter")
        assert qf.status_code == 200
        assert qf.json()["audit_protocol"] == bound_filter["audit_protocol"]

    # 2. Revision saved BEFORE POST /prose-draft is preserved on GET /prose-draft;
    #    busy and STALE_REQUIRES_NEW_REVIEW are both rejected with HTTP 409.
    with assessment(tmp_path, release=True) as (app, client, path, key, _):
        assert client.post(path + "/manual-review", json={"confirmed": True}).is_success
        for row in client.get(path + "/comparison").json()["criteria"]:
            assert client.post(
                path + "/decisions",
                json={
                    "criterion_id": row["criterion_id"],
                    "include_ai_finding": False,
                    "conclusion": "Menschliche Entscheidung",
                    "rationale": "Begründung",
                    "resolution": "KEEP_HUMAN",
                },
            ).is_success

        # Save revision directly before ever calling POST /prose-draft.
        rev = client.post(
            path + "/prose-draft/revisions",
            json={
                "expected_revision": 0,
                "updated_text": "Direkt gespeicherte Gutachter-Fassung.",
                "rationale": "Eigene Redaktion vor Erstgenerierung.",
                "edited_sections": ["summary"],
            },
        )
        assert rev.status_code == 200
        fetched = client.get(path + "/prose-draft")
        assert fetched.status_code == 200
        assert fetched.json()["rendered_text"] == "Direkt gespeicherte Gutachter-Fassung."
        assert fetched.json()["revision"] == 1

        # Busy guard rejects concurrent AI texter request with HTTP 409.
        service = app.state.runtime.assessments
        service.records[key].busy = True
        try:
            busy_res = client.post(
                path + "/prose-draft",
                json={"use_ai_texter": True, "fallback_to_deterministic": True},
            )
            assert busy_res.status_code == 409
        finally:
            service.records[key].busy = False

        # Stale document/profile triggers HTTP 409 on GET/POST prose-draft and revisions.
        service.records[key].document = service.records[key].document.model_copy(
            update={"digest": "0" * 64}
        )
        assert client.get(path + "/prose-draft").status_code == 409
        assert client.post(path + "/prose-draft", json={"use_ai_texter": False}).status_code == 409
        assert (
            client.post(
                path + "/prose-draft/revisions",
                json={
                    "expected_revision": 1,
                    "updated_text": "Sollte wegen Stale blockiert werden.",
                    "rationale": "Stale-Test",
                },
            ).status_code
            == 409
        )


def _decide(client, path, criterion_id, resolution, **extra):
    return client.post(
        path + "/decisions",
        json={
            "criterion_id": criterion_id,
            "include_ai_finding": resolution not in {"REJECT_AI", "KEEP_HUMAN"},
            "conclusion": f"Menschliche Entscheidung ({resolution}) für {criterion_id}",
            "rationale": f"Sachliche Begründung für {criterion_id}.",
            "resolution": resolution,
            **extra,
        },
    )


def test_stale_prose_draft_is_withheld_after_ledger_change_and_revisions_are_validated(tmp_path):
    with assessment(tmp_path, release=True) as (app, client, path, key, _):
        assert client.post(path + "/manual-review", json={"confirmed": True}).is_success
        rows = client.get(path + "/comparison").json()["criteria"]
        for row in rows:
            assert _decide(client, path, row["criterion_id"], "ADOPT_AI").is_success
        record = app.state.runtime.assessments.records[key]
        adopted_id = next(
            f.finding_id for f in record.ai if f.criterion_id == rows[0]["criterion_id"]
        )

        draft = client.post(path + "/prose-draft", json={"use_ai_texter": False}).json()
        assert adopted_id in draft["adopted_finding_ids"]
        assert draft["ledger_basis_sha256"]

        # Reviewer edits the current draft: the revision is validated against the ledger.
        rev = client.post(
            path + "/prose-draft/revisions",
            json={
                "expected_revision": 0,
                "updated_text": draft["rendered_text"] + "\n\nEin neuer Satz ohne Befundbezug.",
                "rationale": "Ergänzung.",
            },
        )
        assert rev.status_code == 200, rev.text
        assert rev.json()["unlinked_sentence_count"] == 1
        assert rev.json()["requires_human_cleanup"] is True
        stored = client.get(path + "/prose-draft").json()
        assert stored["mode"] == "HUMAN_REVISED"
        assert stored["unlinked_sentence_count"] == 1

        # The reviewer now rejects the AI finding: the old draft must never be served again.
        first = rows[0]["criterion_id"]
        latest = next(d["revision"] for d in record.decisions if d["criterion_id"] == first)
        assert _decide(client, path, first, "REJECT_AI", expected_revision=latest).is_success
        fresh = client.get(path + "/prose-draft").json()
        assert adopted_id not in fresh["adopted_finding_ids"]
        assert adopted_id in fresh["excluded_finding_ids"]
        assert adopted_id not in fresh["rendered_text"]
        assert (
            "STORED_DRAFT_STALE_LEDGER_CHANGED_REGENERATED_DETERMINISTICALLY" in fresh["warnings"]
        )
        qf = client.get(path + "/quality-filter").json()
        assert qf["prose_draft"] is None and qf["prose_draft_stale"] is True

        # Editing on top of the stale draft is refused until the draft is regenerated.
        stale_rev = client.post(
            path + "/prose-draft/revisions",
            json={"expected_revision": 1, "updated_text": "Alt.", "rationale": "Alt."},
        )
        assert stale_rev.status_code == 409
        assert stale_rev.json()["detail"] == "PROSE_DRAFT_STALE_REGENERATE"
        regenerated = client.post(path + "/prose-draft", json={"use_ai_texter": False}).json()
        assert adopted_id not in regenerated["adopted_finding_ids"]
        qf = client.get(path + "/quality-filter").json()
        assert qf["prose_draft_stale"] is False and qf["prose_draft"] is not None


def _reseal(app, record):
    """Test-only: re-seal and re-release after injecting synthetic filter state.

    A changed scientific snapshot without a matching release entry is refused on purpose
    (test_ledger_evidence.py); this test is about adoption rules, so it releases again.
    """
    from app.assessments import integrity
    from app.assessments.provenance import content_digest
    from app.security.access_control import DEMO_PRINCIPAL, current_principal

    record.scientific_snapshot_hash = content_digest(integrity.scientific_snapshot_payload(record))
    token = current_principal.set(DEMO_PRINCIPAL)
    try:
        app.state.runtime.assessments.ledger(record, "AI_RELEASE", integrity.release_proof(record))
    finally:
        current_principal.reset(token)


def test_quality_filter_rejection_blocks_adoption_and_report_includes_adopted_s2(tmp_path):
    with assessment(tmp_path, release=True) as (app, client, path, key, _):
        record = app.state.runtime.assessments.records[key]
        assert client.post(path + "/manual-review", json={"confirmed": True}).is_success
        rows = client.get(path + "/comparison").json()["criteria"]
        first, second = rows[0]["criterion_id"], rows[1]["criterion_id"]
        rejected = next(f for f in record.ai if f.criterion_id == first)

        # Simulate a Gate-1 rejection of the legacy reviewer finding in the stored filter.
        protocol = record.quality_filter["audit_protocol"]
        protocol["rejected_entries"].append(
            {
                "audit_entry_id": "audit-1",
                "entry_type": "GATE_REJECTION",
                "source_finding_id": rejected.finding_id,
                "layer": "S1",
                "module": "legacy",
                "rejected_at_gate": "G1",
                "reason_code": "HALLUCINATED_QUOTE",
            }
        )
        for card in record.quality_filter["block_cards"]:
            card["entries"] = [
                e for e in card["entries"] if e["finding"]["finding_id"] != rejected.finding_id
            ]
        _reseal(app, record)
        response = _decide(client, path, first, "ADOPT_AI")
        assert response.status_code == 409
        assert response.json()["detail"] == "FINDING_REJECTED_BY_QUALITY_FILTER"

        # Inject one adoptable layer-2 finding (synthetic) onto a Block Card.
        template = next(e for c in record.quality_filter["block_cards"] for e in c["entries"])
        s2_entry = {
            **template,
            "finding": {
                **template["finding"],
                "finding_id": "s2-synthetic-1",
                "layer": "S2",
                "provenance": [{"module": "s2.sachliche_analyse"}],
                "description": "Synthetischer Schicht-2-Befund zur Methodik.",
                "finding_state": "GATE2_VERIFIED",
            },
            "evidence_certainty": "VERIFIED_INTERPRETED",
        }
        record.quality_filter["block_cards"][1]["entries"].append(s2_entry)
        _reseal(app, record)
        assert _decide(client, path, first, "KEEP_HUMAN").is_success
        assert _decide(
            client, path, second, "ADOPT_AI", include_s2_finding_ids=["s2-synthetic-1"]
        ).is_success
        for row in rows[2:]:
            assert _decide(client, path, row["criterion_id"], "KEEP_HUMAN").is_success

        report = client.get(path + "/draft").json()["text"]
        assert "Übernommener Schicht-2-Befund (s2-synthetic-1)" in report
        assert "Synthetischer Schicht-2-Befund zur Methodik." in report
        first_section = next(part for part in report.split("\n\n") if part.startswith(first + ":"))
        assert "Freigegebener Befund" not in first_section
