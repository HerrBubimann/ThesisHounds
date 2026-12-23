"""CAT/DATA/VER/ORCH anchors refer to the supplied 2.0 minimum test matrix."""

from copy import deepcopy

import pytest
from app.assessments.catalog import ScientificCatalog, migrate_legacy_answer
from app.assessments.contracts import Answer, QuestionResult
from app.assessments.evidence_graph import EvidenceGraph, build_graph, enrich_graph
from app.assessments.methods import MethodRegistry
from app.assessments.profile_registry import ProfileRegistry
from app.assessments.schemas import AssessmentFinding, ScientificClaim
from app.assessments.verification import scientific_review
from app.llm.errors import LLMError
from app.services.document_store import Document
from pydantic import ValidationError

from tests.fixtures import CONFIG


def scientific_fixture():
    doc = Document(
        document_id="synthetic-test",
        analysis_id="case-a",
        classification="PUBLIC",
        pages={
            1: "Methodik\nDie Daten wurden zuerst geteilt.",
            2: "Ergebnisse\nDie Ergebnisse sind begrenzt.",
        },
        complete=True,
    )
    finding = AssessmentFinding(
        assessment_id=doc.analysis_id,
        criterion_id="methodology",
        category="methodology",
        model_id="synthetic",
        manufacturer="synthetic",
        agent_id="synthetic-module",
        judgment="MIXED",
        kind="METHOD_CONCERN",
        description="Reihenfolge prüfen",
        rationale="Synthetische Interpretation",
        page=1,
        quote=doc.pages[1],
    )
    profile = ProfileRegistry(CONFIG / "assessment_profiles").get("pa1-example", "PA1")
    return doc, finding, profile


def review(doc, findings, profile):
    return scientific_review(
        doc,
        profile,
        build_graph(doc),
        findings,
        method_version="draft.v1",
        reference_version="empty.v1",
    )


@pytest.mark.parametrize("work_type", ["PA1", "PA2", "BA"], ids=lambda x: "CAT-01-" + x)
def test_catalog_preserves_all_ids_and_human_only_dispositions(work_type):
    catalog = ScientificCatalog()
    rows = catalog.coverage(work_type)
    assert len(rows) == 126 and len({r["question_id"] for r in rows}) == 126
    assert len(catalog.criteria) == 18
    assert sum(r["disposition"] == "HUMAN_REQUIRED" for r in rows) == 13
    assert sum(r["disposition"] == "BLOCKED_APPROVAL" for r in rows) == 113
    assert all(r["answer"] is None for r in rows)
    assert next(r for r in rows if r["question_id"] == "1.1-V1")["requirement_type"] == (
        "Exzellenz" if work_type == "PA1" else "Kern"
    )


def result(**updates):
    return QuestionResult(
        case_id="case-a",
        question_id="1.1-K1",
        profile_version=ScientificCatalog().version,
        dimension="EXISTENCE",
        rationale="Synthetic fixture",
        **updates,
    )


@pytest.mark.parametrize("answer", list(Answer), ids=lambda a: "CAT-02-" + a)
def test_seven_states_require_distinct_evidence_semantics(answer):
    args = {"answer": answer, "extraction_quality": "SUFFICIENT"}
    if answer in {Answer.FULFILLED, Answer.PARTIAL, Answer.CONTRADICTORY}:
        args["evidence_ids"] = ["span-a"]
    if answer == Answer.CONTRADICTORY:
        args["counter_evidence_ids"] = ["span-b"]
    if answer == Answer.NOT_FULFILLED:
        args.update(
            search_scope=["reviewed-introduction"],
            absence_reason="Reviewed absence",
            rule_version="synthetic-rule.v1",
        )
    if answer == Answer.NOT_APPLICABLE:
        args.update(applicability="NOT_APPLICABLE", rule_version="synthetic-rule.v1")
    assert result(**args).answer == answer


@pytest.mark.parametrize(
    "updates",
    [
        {"answer": "FULFILLED"},
        {"answer": "PARTIAL"},
        {"answer": "NOT_FULFILLED"},
        {"answer": "CONTRADICTORY", "evidence_ids": ["s"]},
        {"answer": "NOT_APPLICABLE"},
        {
            "answer": "NOT_FULFILLED",
            "search_scope": ["all"],
            "absence_reason": "missing",
            "rule_version": "v1",
            "extraction_quality": "UNREADABLE",
        },
    ],
)
def test_missing_evidence_never_silently_becomes_a_verified_answer(updates):
    with pytest.raises(ValidationError):
        result(**updates)


@pytest.mark.parametrize(
    "legacy", ["ja", "nein", "unklar", "nicht_anwendbar"], ids=lambda a: "DATA-01-" + a
)
def test_legacy_values_are_preserved_without_invented_provenance(legacy):
    migrated = migrate_legacy_answer(legacy)
    assert migrated["legacy_answer"] == legacy
    assert migrated["answer"] == "UNCLEAR" and migrated["provenance"] == "legacy"


def test_human_questions_and_invented_ids_are_rejected():
    catalog = ScientificCatalog()
    for qid in [
        "invented",
        next(k for k, q in catalog.questions.items() if q["methode"] == "MENSCH"),
    ]:
        value = result().model_copy(update={"question_id": qid})
        with pytest.raises(ValueError):
            catalog.validate_result(value)


def test_graph_is_versioned_scoped_and_exact_DATA_02_DATA_04():
    doc, _, _ = scientific_fixture()
    graph = build_graph(doc)
    assert build_graph(doc) == graph
    assert graph.anchor(1, "Die Daten wurden zuerst geteilt.")
    assert graph.anchor(1, "Erfundener Beleg") is None
    with pytest.raises(LLMError):
        graph.require_document(doc.model_copy(update={"analysis_id": "case-b"}))
    changed = doc.model_copy(update={"pages": {1: "Changed original"}})
    assert build_graph(changed).id != graph.id
    with pytest.raises(LLMError):
        graph.require_document(changed)
    payload = graph.model_dump()
    payload["spans"][0]["case_id"] = "case-b"
    with pytest.raises(ValidationError):
        EvidenceGraph.model_validate(payload)
    payload = graph.model_dump()
    payload["relations"][0]["to_id"] = "foreign-entity"
    with pytest.raises(ValidationError):
        EvidenceGraph.model_validate(payload)


def test_existing_claims_enrich_shared_graph_without_new_extraction():
    doc, finding, _ = scientific_fixture()
    finding.scientific_claims = [
        ScientificClaim(
            category="OWN_RESULT",
            statement="Synthetisches Ergebnis",
            passage={"page": 2, "quote": doc.pages[2]},
            support=[{"page": 1, "quote": doc.pages[1]}],
            rationale="Synthetic",
        )
    ]
    graph = build_graph(doc)
    enriched = enrich_graph(doc, graph, [finding])
    assert len(enriched.spans) == len(graph.spans)
    assert enriched.id != graph.id
    assert len([r for r in enriched.relations if r.type == "SUPPORTS"]) == 1
    assert all(r.status == "INFERRED" for r in enriched.relations if r.type == "SUPPORTS")
    assert graph == build_graph(doc)  # Original version was not mutated.


def test_invalid_quote_is_audit_only_and_unreadable_is_not_failure_DATA_02_DATA_03():
    doc, finding, profile = scientific_fixture()
    finding.quote = "Erfunden"
    invalid = review(doc, [finding], profile)
    assert invalid["findings"] == [] and invalid["invalid_finding_ids"] == [finding.finding_id]
    incomplete = doc.model_copy(update={"complete": False})
    uncheckable = review(incomplete, [finding], profile)["findings"][0]
    assert uncheckable["verification_status"] == "NOT_VERIFIABLE"


def test_matching_quote_cannot_verify_interpretation_VER_01_VER_04():
    doc, finding, profile = scientific_fixture()
    output = review(doc, [finding], profile)
    assert output["findings"][0]["verification_status"] == "UNRESOLVED"
    assert {e["stage"] for e in output["verification_events"]} == {"V1", "V2", "V3", "V4", "V5"}
    assert output["synthesis"][0]["presentation"] == "OPEN_QUESTION"
    assert not output["semantic_truth_verified"] and not output["automatic_grade_effect"]


def test_counterevidence_duplicates_and_conflicts_are_preserved_VER_02_VER_03():
    doc, finding, profile = scientific_fixture()
    finding.verification_rounds = [
        {"verdict": "UNSUPPORTED", "counter_page": 2, "counter_quote": doc.pages[2]}
    ]
    duplicate = finding.model_copy(
        deep=True, update={"finding_id": "duplicate", "agent_id": "another-module"}
    )
    output = review(doc, [finding, duplicate], profile)
    assert len(output["findings"]) == 1
    combined = output["findings"][0]
    assert combined["verification_status"] == "CHALLENGED"
    assert combined["counter_evidence_ids"]
    assert len(combined["provenance"]) == 2
    strength = finding.model_copy(deep=True, update={"finding_id": "strength", "kind": "STRENGTH"})
    conflict = review(doc, [finding, strength], profile)
    assert len(conflict["findings"]) == 2
    assert all(f["related_findings"][0]["type"] == "CONTRADICTS" for f in conflict["findings"])


def test_synthesis_only_references_existing_findings_VER_05():
    doc, finding, profile = scientific_fixture()
    output = review(doc, [finding], profile)
    assert {s["finding_id"] for s in output["synthesis"]} <= {
        f["finding_id"] for f in output["findings"]
    }
    assert all(set(s) == {"finding_id", "presentation", "question"} for s in output["synthesis"])


def test_profiles_are_drafts_and_mentions_do_not_activate_ORCH_01_ORCH_02():
    registry = MethodRegistry(CONFIG / "method_profiles")
    assert len(registry.profiles) == 18
    assert all(p.approval_status == "DRAFT" for p in registry.profiles.values())
    uses = [
        {
            "family": "MACHINE_LEARNING",
            "use": "APPLIED",
            "expert_confirmed": True,
            "evidence_ids": ["s1"],
        },
        {
            "family": "EXPERT_INTERVIEWS",
            "use": "APPLIED",
            "expert_confirmed": True,
            "evidence_ids": ["s2"],
        },
    ]
    assert registry.checks(uses, "BA") == []
    for key in ["MACHINE_LEARNING", "EXPERT_INTERVIEWS"]:
        data = registry.profiles[key].model_dump()
        data.update(
            approval_status="APPROVED", approved_by="SYNTHETIC_REVIEWER", approved_at="2026-12-12"
        )
        registry.profiles[key] = type(registry.profiles[key]).model_validate(data)
    combined = registry.checks(uses, "BA")
    assert len(combined) == 3
    assert len(next(c for c in combined if c["check"]["id"] == "reproducibility")["profiles"]) == 2
    for state in ["MENTIONED", "PLANNED", "COMBINED", "PARTIAL", "IMPLICIT", "UNCLEAR"]:
        mentioned = deepcopy(uses)
        for use in mentioned:
            use["use"] = state
        assert registry.checks(mentioned, "BA") == []
