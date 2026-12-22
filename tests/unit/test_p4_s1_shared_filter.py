"""Layer 1 in the shared quality filter (A4-35) and the standard rule delegated to P2."""

from __future__ import annotations

import asyncio

import pytest
from app.assessments.catalog import default_catalog
from app.assessments.contracts import Answer
from app.assessments.finding_interfaces import S1GateStatus, S3RawFinding
from app.assessments.gate1 import _determine_route
from app.assessments.quality_funnel import (
    parse_s1_locator,
    run_quality_funnel,
    s1_findings_to_s3,
)
from app.assessments.s1_checks import captions
from app.assessments.s1_executor import S1Executor
from app.assessments.standard_rule import QuestionInput, StandardRuleConfig, evaluate
from app.assessments.standard_rule_bridge import evaluate_standard_rule_post_gate
from app.services.document_store import Document

from tests.fixtures.p4_fixtures import make_funnel_document, make_s1_finding
from tests.unit.test_s1_executor import DEFECT, KiAnswer, Scripted, run
from tests.unit.test_s1_gate import FIRST, FakeGate, document

INTRO = (
    "Forschungsfrage: Wie verbessert ein mehrstufiger Qualitätsfilter die Nachvollziehbarkeit "
    "wissenschaftlicher Gutachten?"
)


def _questions(criterion: str, count: int) -> list[str]:
    catalog = default_catalog()
    ids = [
        qid
        for qid, q in catalog.questions.items()
        if q["criterion_id"] == criterion and q.get("methode") != "MENSCH"
    ]
    assert len(ids) >= count
    return ids[:count]


def _status(qid, criterion, answer, *, passed=True, preset=False, status="PASSED"):
    return S1GateStatus(
        question_id=qid,
        criterion_id=criterion,
        original_answer=answer,
        effective_answer=answer,
        status=status if passed else "UNCLEAR",
        gate_passed=passed,
        preset_only=preset,
        reason="synthetic",
        rule_version="relevance-rules.v2",
    )


def _entry(package, finding_id):
    for card in package.block_cards:
        for entry in card.entries:
            if entry.finding.finding_id == finding_id:
                return entry.finding
    raise AssertionError(finding_id)


def test_bridge_has_no_own_rule_and_matches_p2_standard_rule_exactly():
    catalog = default_catalog().data
    first, second, third = _questions("1.1", 3)
    statuses = [
        _status(first, "1.1", Answer.FULFILLED),
        _status(second, "1.1", Answer.NOT_VERIFIABLE),
        _status(third, "1.1", Answer.NOT_FULFILLED, passed=False),
    ]
    summary = evaluate_standard_rule_post_gate(
        statuses, work_type="BA", show_tendency=True, catalog=catalog
    )
    p2 = evaluate(
        catalog,
        "BA",
        {
            first: QuestionInput(first, Answer.FULFILLED, gate_passed=True),
            second: QuestionInput(second, Answer.NOT_VERIFIABLE, gate_passed=True),
            third: QuestionInput(third, Answer.NOT_FULFILLED, gate_passed=False),
        },
        config=StandardRuleConfig(show_tendency=True),
    )
    view = {c.criterion_id: c for c in summary.criteria}
    assert len(view) == len(p2.criteria) == 18
    for c in p2.criteria:
        got = view[c.criterion_id]
        assert (got.status, got.tendency, got.k_n, got.k_yes_min, got.k_yes_max) == (
            c.status,
            c.tendency,
            c.k_n,
            c.k_yes_min,
            c.k_yes_max,
        )
        assert (got.e_n, got.e_yes_min, got.e_yes_max) == (c.e_n, c.e_yes_min, c.e_yes_max)
    assert summary.rule_version == p2.rule_version
    assert summary.bridge_version == "standard-rule-bridge.v2"
    # nicht prüfbar and a failed gate are never a "nein" (G3): both stay in the unclear range.
    assert {second, third} <= set(view["1.1"].unclear_ids)


def test_bridge_hides_tendency_by_default_excludes_presets_and_blocks_points():
    first, second = _questions("1.1", 2)
    summary = evaluate_standard_rule_post_gate(
        [
            _status(first, "1.1", Answer.FULFILLED),
            _status(second, "1.1", Answer.NOT_FULFILLED, preset=True),
        ],
        work_type="PA1",
    )
    assert summary.tendency_hidden is True and summary.points is None
    assert all(c.tendency is None for c in summary.criteria)
    assert second not in {q for c in summary.criteria for q in c.unclear_ids}
    with pytest.raises(ValueError, match="POINTS_NOT_APPROVED_OF_01"):
        evaluate_standard_rule_post_gate([], work_type="PA1", enable_points=True)
    empty = evaluate_standard_rule_post_gate([], work_type="PA1")
    assert empty.input_status == "NO_LAYER1_INPUT" and empty.criteria == []


def test_p2_route_decision_wins_for_catalog_answers_and_rule_measurements_skip_gate2():
    regel_no = make_s1_finding(method="REGEL", s1_gate_route="NONE")
    assert _determine_route(regel_no, "HIGH", has_verified_quote=True, is_core=True) == (
        "DIRECT_GATE_3"
    )
    model_yes = make_s1_finding(answer=Answer.FULFILLED, kind="OBSERVATION", s1_gate_route="2a")
    assert _determine_route(model_yes, "LOW", has_verified_quote=False) == "GATE_2A"
    model_no = make_s1_finding(s1_gate_route="2b")
    assert _determine_route(model_no, "HIGH", has_verified_quote=False, is_core=True) == "GATE_2B"
    # Without an executor decision the P4 fallback still sends every core "nein" to 2b.
    fallback = make_s1_finding(method="REGEL")
    assert _determine_route(fallback, "HIGH", has_verified_quote=True, is_core=True) == "GATE_2B"
    with pytest.raises(ValueError, match="S2_CANNOT_ANSWER_S1"):
        S3RawFinding(
            finding_id="s2-x",
            case_id="c",
            layer="S2",
            module="s2.staerken",
            criterion_ids=["1.1"],
            description="d",
            rationale="r",
            s1_gate_route="2a",
        )


@pytest.mark.parametrize(
    ("gate_status", "route", "certainty", "gate_passed", "effective"),
    [
        ("PASSED", "2a", "VERIFIED_INTERPRETED", True, Answer.FULFILLED),
        ("REJECTED", "2b", "CHALLENGED", False, Answer.UNCLEAR),
        ("PENDING", "2a", "UNCERTAIN", False, Answer.UNCLEAR),
    ],
)
def test_layer1_gate_verdict_is_adopted_once_without_a_second_model_call(
    gate_status, route, certainty, gate_passed, effective
):
    doc = make_funnel_document()
    question_id = _questions("1.1", 1)[0]
    answer = Answer.FULFILLED if route == "2a" else Answer.NOT_FULFILLED
    raw = make_s1_finding(
        "s1-gated",
        criterion_id="1.1",
        question_id=question_id,
        answer=answer,
        kind="OBSERVATION" if route == "2a" else "CRITICISM",
        page=1,
        quote=INTRO,
        search_scope=["page:1"],
        absence_reason="synthetic",
        s1_gate_route=route,
        extra_provenance={
            "schicht1_gate_hint": route,
            "schicht1_gate_status": gate_status,
            "schicht1_gate_model": "mistral",
        },
    )
    # gateway=None: any attempt to call a second skeptic model would end as unavailable for
    # every status; PASSED/REJECTED prove that P2's verdict was adopted instead.
    package = asyncio.run(run_quality_funnel([raw], doc, work_type="PA1", gateway=None))
    finding = _entry(package, "s1-gated")
    assert finding.evidence_certainty == certainty
    assert package.audit_protocol is not None
    status = {s.question_id: s for s in package.s1_gate_report.answers}[question_id]
    assert status.gate_passed is gate_passed
    assert status.effective_answer == effective
    assert package.standard_rule_summary.input_status == "COMPUTED"


COUNTER = (
    "Die Kontrollgruppe sowie die detaillierte Stichprobenbeschreibung werden im Anhang "
    "vollständig dokumentiert."
)
OWN = "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz ohne Kreuzvalidierung."


def _locator(doc, page: int, quote: str) -> str:
    start = doc.pages[page].index(quote)
    return f"s1:{page}:{start}:{start + len(quote)}"


@pytest.mark.parametrize("own_quote", [False, True])
def test_layer1_2b_counter_evidence_stays_counter_evidence_and_the_no_stays_visible(own_quote):
    """W1: P2 appends the 2b counter locator to evidence_ids; it is never the 'nein' evidence."""
    from app.assessments.contracts import QuestionResult, UnifiedFinding, VersionManifest
    from app.assessments.quality_funnel import s1_findings_to_s3

    doc = make_funnel_document()
    counter_loc = _locator(doc, 5, COUNTER)
    locators = [_locator(doc, 3, OWN), counter_loc] if own_quote else [counter_loc]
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
    finding = UnifiedFinding(
        finding_id="00000000-0000-5000-8000-0000000000c1",
        case_id=doc.analysis_id,
        criterion_ids=["2.2"],
        layer="S1",
        module="s1.ki",
        kind="QUESTION",
        description="2.2-K1: Dokumentiert die Arbeit eine Kreuzvalidierung?",
        rationale="Ohne Kreuzvalidierung | Gate 2b: counter-evidence located (CHALLENGED)",
        potential_impact="Affects criterion 2.2 (Kern question)",
        relevance="MEDIUM",
        evidence_certainty="MEDIUM",
        certainty_reason="A quote match establishes the location only, not the claim.",
        evidence_ids=locators,
        provenance=[
            {
                "layer": "S1",
                "question_id": "2.2-K1",
                "method": "KI",
                "gate": "2b",
                "gate_status": "REJECTED",
            }
        ],
        uncertainties=["GATE_2B_REJECTED"],
        versions=versions,
        question_id="2.2-K1",
        is_core_question=True,
    )
    # P2 stores the challenged answer as UNCLEAR and clears the absence reason.
    result = QuestionResult(
        case_id=doc.analysis_id,
        question_id="2.2-K1",
        profile_version="0.3.1-entwurf",
        dimension="QUALITY",
        applicability="APPLICABLE",
        answer=Answer.UNCLEAR,
        search_scope=["hauptteil"],
        extraction_quality="SUFFICIENT",
        evidence_ids=locators,
        rule_version="s1-llm.v4",
        rationale="Ohne Kreuzvalidierung | Gate 2b: counter-evidence located (CHALLENGED)",
    )
    raw = s1_findings_to_s3([finding], [result], doc, s1_gate_model="mistral")[0]
    assert raw.counter_quotes == [{"page": 5, "quote": COUNTER}]
    assert raw.supporting_quotes == []
    assert (raw.page, raw.quote) == ((3, OWN) if own_quote else (None, ""))
    assert raw.s1_answer == Answer.NOT_FULFILLED
    assert raw.claim_type == ("TEXT" if own_quote else "ABSENCE")

    package = asyncio.run(run_quality_funnel([raw], doc, work_type="PA1", gateway=None))
    unified = _entry(package, finding.finding_id)
    assert [ref.quote for ref in unified.counter_evidence] == [COUNTER]
    assert COUNTER not in [ref.quote for ref in unified.primary_evidence]
    status = {s.question_id: s for s in package.s1_gate_report.answers}["2.2-K1"]
    assert status.original_answer == Answer.NOT_FULFILLED
    assert status.effective_answer == Answer.UNCLEAR and status.gate_passed is False


def test_stored_rule_inputs_use_the_shared_gate_status_after_the_quality_filter():
    """W2: human_adjusted_rule counts the same gated answers as the stored standard rule."""
    from app.workflows.assessment_workflow import AssessmentWorkflow

    first, second = _questions("1.1", 2)
    results = {
        "question_coverage": [
            {"question_id": first, "answer": "FULFILLED"},
            {"question_id": second, "answer": "FULFILLED"},
        ],
        "gate_report": [
            {"question_id": first, "status": "PASSED"},
            {"question_id": second, "status": "PASSED"},
        ],
        "gate_routes": {first: "2a", second: "2a"},
        "measurements": {},
    }
    p2_only = AssessmentWorkflow._stored_rule_inputs(results)
    assert p2_only[first].gate_passed and p2_only[second].gate_passed
    shared = AssessmentWorkflow._stored_rule_inputs(
        {
            **results,
            "standard_rule_source": "QUALITY_FILTER_POST_GATE",
            # The shared Gate 1 left the second answer unclear although P2's gate passed it.
            "quality_filter_gate_report": [
                {"question_id": first, "status": "PASSED"},
                {"question_id": second, "status": "REJECTED"},
            ],
        }
    )
    assert shared[first].gate_passed is True and shared[second].gate_passed is False


def test_one_tendency_switch_for_cockpit_and_s1_results(tmp_path):
    """W6: the cockpit follows S1_SHOW_TENDENCY (local only); no second config switch."""
    from app.config import Settings
    from app.core.configuration import ExecutionLimits
    from app.main import create_app
    from fastapi.testclient import TestClient

    from tests.fixtures import CONFIG

    with pytest.raises(ValueError):
        ExecutionLimits.model_validate({"show_tendency": True})
    for flag in (False, True):
        app = create_app(
            Settings(
                _env_file=None,
                config_dir=CONFIG,
                document_store_dir=tmp_path / str(flag),
                s1_show_tendency=flag,
            )
        )
        with TestClient(app):
            config = app.state.runtime.assessments._gate3_config(scope_deviation=0.1)
            assert config.show_tendency is flag and config.scope_deviation == 0.1


def test_a_question_with_diverging_occurrences_stays_unclear_V1():
    """V1: a 'nein' never disappears behind a later 'ja' for the same question."""
    from app.assessments.finding_interfaces import merge_s1_statuses
    from app.assessments.standard_rule_bridge import standard_inputs_from_gate

    qid = _questions("1.1", 1)[0]
    no = _status(qid, "1.1", Answer.NOT_FULFILLED)
    yes = _status(qid, "1.1", Answer.FULFILLED)
    merged = merge_s1_statuses([no, yes])
    assert len(merged) == 1
    assert merged[0].gate_passed is False and merged[0].effective_answer == Answer.UNCLEAR
    answers, _, _ = standard_inputs_from_gate([no, yes])
    assert answers[qid].gate_passed is False and answers[qid].answer == Answer.UNCLEAR
    # Agreeing occurrences that all passed still count.
    assert merge_s1_statuses([yes, yes.model_copy()])[0].gate_passed is True

    # Through the gates: each occurrence keeps its own Gate-2 verdict, Gate 3 merges them.
    doc = make_funnel_document()
    common = dict(criterion_id="1.1", question_id=qid, page=1, quote=INTRO)
    passed_yes = make_s1_finding(
        "s1-yes",
        answer=Answer.FULFILLED,
        kind="OBSERVATION",
        s1_gate_route="2a",
        extra_provenance={"schicht1_gate_hint": "2a", "schicht1_gate_status": "PASSED"},
        **common,
    )
    rejected_yes = make_s1_finding(
        "s1-yes-2",
        answer=Answer.FULFILLED,
        kind="OBSERVATION",
        s1_gate_route="2a",
        extra_provenance={"schicht1_gate_hint": "2a", "schicht1_gate_status": "REJECTED"},
        **common,
    )
    package = asyncio.run(
        run_quality_funnel([passed_yes, rejected_yes], doc, work_type="PA1", gateway=None)
    )
    answers = [s for s in package.s1_gate_report.answers if s.question_id == qid]
    assert len(answers) == 1 and answers[0].gate_passed is False
    assert answers[0].effective_answer == Answer.UNCLEAR
    # Gate 3 merges the duplicates and keeps the more cautious certainty.
    assert _entry(package, "s1-yes").evidence_certainty == "CHALLENGED"


@pytest.mark.parametrize(("verdict", "expected"), [("PARTIAL", "PARTIAL"), (None, "PARTIAL")])
def test_adopted_2a_rejection_keeps_partial_and_misread_apart_V2(verdict, expected):
    """V2: P2's REJECTED covers PARTIAL and MISINTERPRETED; the shared filter keeps which."""
    doc = make_funnel_document()
    qid = _questions("1.1", 1)[0]
    provenance = {"schicht1_gate_hint": "2a", "schicht1_gate_status": "REJECTED"}
    if verdict:
        provenance["schicht1_gate_verdict"] = verdict
    raw = make_s1_finding(
        "s1-2a",
        criterion_id="1.1",
        question_id=qid,
        answer=Answer.PARTIAL,
        kind="OBSERVATION",
        page=1,
        quote=INTRO,
        s1_gate_route="2a",
        extra_provenance=provenance,
    )
    package = asyncio.run(run_quality_funnel([raw], doc, work_type="PA1", gateway=None))
    assert _entry(package, "s1-2a").quote_supports_claim == expected
    misread = raw.model_copy(
        update={
            "finding_id": "s1-2a-misread",
            "extra_provenance": {**provenance, "schicht1_gate_verdict": "MISINTERPRETED"},
        }
    )
    package = asyncio.run(run_quality_funnel([misread], doc, work_type="PA1", gateway=None))
    finding = _entry(package, "s1-2a-misread")
    assert finding.quote_supports_claim == "MISINTERPRETED"
    assert finding.evidence_certainty == "CHALLENGED"


def test_adapter_derives_the_2a_verdict_from_p2s_downgraded_answer_V2():
    from app.assessments.contracts import QuestionResult, UnifiedFinding, VersionManifest
    from app.assessments.quality_funnel import s1_findings_to_s3

    doc = make_funnel_document()
    loc = _locator(doc, 3, OWN)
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
    finding = UnifiedFinding(
        finding_id="00000000-0000-5000-8000-0000000000a2",
        case_id=doc.analysis_id,
        criterion_ids=["2.2"],
        layer="S1",
        module="s1.ki",
        kind="OBSERVATION",
        description="2.2-K1: Dokumentiert die Arbeit eine Kreuzvalidierung?",
        rationale="Synthetisch.",
        potential_impact="Affects criterion 2.2 (Kern question)",
        relevance="MEDIUM",
        evidence_certainty="MEDIUM",
        certainty_reason="A quote match establishes the location only, not the claim.",
        evidence_ids=[loc],
        provenance=[
            {"layer": "S1", "question_id": "2.2-K1", "method": "KI", "gate": "2a"}
            | {"gate_status": "REJECTED"}
        ],
        versions=versions,
        question_id="2.2-K1",
        is_core_question=True,
    )
    for answer, verdict in ((Answer.PARTIAL, "PARTIAL"), (Answer.UNCLEAR, "MISINTERPRETED")):
        result = QuestionResult(
            case_id=doc.analysis_id,
            question_id="2.2-K1",
            profile_version="0.3.1-entwurf",
            dimension="QUALITY",
            applicability="APPLICABLE",
            answer=answer,
            search_scope=["hauptteil"],
            extraction_quality="SUFFICIENT",
            evidence_ids=[loc],
            rule_version="s1-llm.v4",
            rationale="Synthetisch.",
        )
        raw = s1_findings_to_s3([finding], [result], doc)[0]
        assert raw.extra_provenance["schicht1_gate_verdict"] == verdict


def test_gate3_merge_keeps_relevance_rule_version_and_origin_V11(monkeypatch):
    """V11: a relevance taken over from a merged duplicate keeps its rule version and origin."""
    from app.assessments import gate3
    from app.assessments.gate1 import evaluate_gate1

    from tests.fixtures.p4_fixtures import make_s2_finding

    doc = make_funnel_document()
    first, second = (
        make_s2_finding(fid, description="Fehlende Kreuzvalidierung gefährdet die Modellgüte")
        for fid in ("s2-dup-medium", "s2-dup-high")
    )
    medium, high = evaluate_gate1([first, second], doc).findings
    medium.scientific_relevance, medium.relevance = "MEDIUM", "MEDIUM"
    medium.relevance_rule_id, medium.relevance_rule_version = "R_MEDIUM", "rules.old"
    high.scientific_relevance, high.relevance = "HIGH", "HIGH"
    high.relevance_rule_id, high.relevance_rule_version = "R_HIGH", "rules.v2"
    # The merge branch only runs when the lower-ranked finding is the representative.
    monkeypatch.setitem(gate3.RELEVANCE_SORT_RANK, "HIGH", 9)
    merged, count = gate3._deduplicate_findings([medium, high])
    assert count == 1 and len(merged) == 1
    rep = merged[0]
    assert (rep.scientific_relevance, rep.relevance_rule_id) == ("HIGH", "R_HIGH")
    assert rep.relevance_rule_version == "rules.v2"
    origin = next(p for p in rep.provenance if p.get("stage") == "G3_MERGE")
    assert origin["relevance_from_finding"] == "s2-dup-high"
    assert origin["previous_relevance_rule_id"] == "R_MEDIUM"


def test_prose_revision_section_ids_are_bounded_V9():
    from app.assessments.finding_interfaces import ProseDraftRevisionRequest
    from pydantic import ValidationError

    ok = ProseDraftRevisionRequest(
        updated_text="Text.", rationale="Grund.", edited_sections=["summary"]
    )
    assert ok.edited_sections == ["summary"]
    for bad in (["x" * 41], [""]):
        with pytest.raises(ValidationError):
            ProseDraftRevisionRequest(updated_text="Text.", rationale="Grund.", edited_sections=bad)


@pytest.mark.parametrize("quote", ["", DEFECT])
@pytest.mark.parametrize("language", [False, True])
def test_long_model_reason_or_many_locators_never_drop_the_whole_layer(quote, language):
    """One 800-character reason, 14 cover fields or page-wide spans once disabled layer 1."""

    class PageCounts:
        async def check_pages(self, pages, *, classification):
            return {
                "status": "COMPLETED_PAGE_CHECK",
                "pages": dict.fromkeys(pages, 1),
                "quote_counts": {"x": len(pages)},
                "pages_checked": len(pages),
                "pages_total": len(pages),
                "complete": True,
            }

    catalog = default_catalog()
    reason = ("Grund. " * 115)[:800]
    answers = {
        qid: KiAnswer(result="nein", quote=quote, page=FIRST, reasoning=reason)
        for qid, item in catalog.questions.items()
        if item["methode"] != "MENSCH"
    }
    source = document(intro=DEFECT)
    executor = S1Executor(
        catalog,
        answerer=Scripted(answers),
        gate=FakeGate(),
        language_tool=PageCounts() if language else None,
    )
    result = run(executor, source)
    origin = [*result.findings, *result.sub_checks]
    assert max(len(f.evidence_ids) for f in origin) > 9
    stored = Document(
        document_id="synthetic",
        analysis_id="case-s1",
        classification="PUBLIC",
        pages=dict(source.pages),
        complete=True,
    )
    raw = s1_findings_to_s3(origin, result.results, stored, measurements=result.measurements)
    assert [r.finding_id for r in raw] == [f.finding_id for f in origin]
    assert any(len(r.absence_reason) > 400 for r in raw)
    for before, after in zip(origin, raw, strict=True):
        located = [v for v in before.evidence_ids if parse_s1_locator(v, stored.pages)]
        carried = bool(after.quote) + len(after.supporting_quotes) + len(after.counter_quotes)
        assert carried == len(located)
        for item in after.supporting_quotes:
            assert item["quote"] in stored.pages[item["page"]]
    package = asyncio.run(
        run_quality_funnel(raw, stored, work_type="PA1", known_criteria=set(catalog.criteria))
    )
    cover = next(s for s in package.s1_gate_report.answers if s.question_id == "4.1-K1")
    assert cover.gate_passed


def test_overlong_layer1_texts_are_marked_as_shortened_and_never_drop_the_layer():
    source = document(intro=DEFECT)
    result = run(S1Executor(default_catalog(), gate=FakeGate()), source)
    stored = Document(
        document_id="synthetic",
        analysis_id="case-s1",
        classification="PUBLIC",
        pages=dict(source.pages),
        complete=True,
    )
    long = "Quelle fehlt im Verzeichnis. " * 400
    first = result.findings[0].model_copy(
        update={
            "description": long,
            "rationale": long,
            "potential_impact": long,
            "colloquium_question": long,
        }
    )
    (raw,) = s1_findings_to_s3([first], result.results, stored)
    for value in (raw.description, raw.rationale, raw.potential_impact, raw.colloquium_hint):
        assert value.endswith("[gekürzt, vollständig im Schicht-1-Ergebnis]")
        assert value.startswith("Quelle fehlt im Verzeichnis.")
    assert first.rationale == long


def test_absurd_caption_number_does_not_abort_the_layer():
    assert captions({1: "Abbildung " + "9" * 5000 + ": Synthetisch"})[0]["title"] == "Synthetisch"
