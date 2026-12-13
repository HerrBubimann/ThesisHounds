"""Deterministic invariants of the scientific quality gate (synthetic data only)."""

from uuid import uuid4

import pytest
from app.assessments.counter_evidence import (
    absence_may_be_asserted_as_error,
    classify_absence,
    find_counter_evidence,
)
from app.assessments.error_taxonomy import (
    REASON_TO_ERROR_CLASS,
    SCIENTIFIC_ERROR_CLASSES,
    deterministic_error_candidates,
)
from app.assessments.quality_gate import apply_quality_gate, document_hash
from app.assessments.schemas import AssessmentFinding, FindingFeedback
from app.evaluation.metrics import feedback_codes
from app.security.document_security import inspect_document
from app.services.context_management import LocalContextIndex
from app.services.document_store import Document
from app.validation.nli import check_entailment, deterministic_flags, premise_windows

PAGES = {
    1: "Das Modell erreichte eine Genauigkeit von 91,5 % auf dem Testdatensatz. "
    "Als Baseline wurde eine logistische Regression verwendet.",
    2: "Einschränkung: Die Genauigkeit gilt nur für die Stichprobe aus dem Jahr 2021. "
    "Die Baseline wurde im Anhang ausführlich beschrieben.",
}


def make(quote="Genauigkeit von 91,5 %", page=1, complete=True, **extra):
    key = str(uuid4())
    document = Document(
        document_id="synthetic",
        analysis_id=key,
        classification="PUBLIC",
        pages=PAGES,
        complete=complete,
        source_sha256="a" * 64,
    )
    finding = AssessmentFinding(
        assessment_id=key,
        criterion_id="methodology",
        category="methodology",
        model_id="m",
        manufacturer="x",
        agent_id="a",
        judgment="NEGATIVE",
        kind="WEAKNESS",
        description="Die Genauigkeit wurde ohne Baseline berichtet",
        rationale="synthetic",
        page=page,
        quote=quote,
        data_classification="PUBLIC",
        **extra,
    )
    return document, finding


class FakeNLI:
    model_id, revision, artifact_sha256 = "fake", "r1", "b" * 64

    def __init__(self, max_tokens=512, scores=None):
        self.max_tokens, self.scores, self.calls = max_tokens, scores, []

    def count_tokens(self, premise, hypothesis):
        return (len(premise) + len(hypothesis)) // 4

    def predict(self, premise, hypothesis):
        self.calls.append((premise, hypothesis))
        return self.scores or {"ENTAILMENT": 0.1, "NEUTRAL": 0.2, "CONTRADICTION": 0.7}


def test_nli_uses_original_text_as_premise_and_claim_as_hypothesis():
    backend = FakeNLI()
    result = check_entailment(backend, "Original", "KI-Behauptung", page=3, premise_start=10)
    assert backend.calls == [("Original", "KI-Behauptung")]
    assert result.label == "CONTRADICTION" and result.premise_page == 3
    assert result.score_calibrated is False and result.scientific_truth_verified is False


def test_nli_unavailable_and_empty_are_explicit_not_neutral():
    assert check_entailment(None, "a", "b").status == "UNAVAILABLE"
    assert check_entailment(FakeNLI(), " ", "b").status == "EMPTY_INPUT"


def test_nli_refuses_instead_of_truncating():
    result = check_entailment(FakeNLI(max_tokens=5), "x" * 400, "claim")
    assert result.status == "INPUT_TOO_LONG" and result.label is None


def test_nli_windows_cover_long_premise_without_gaps():
    windows = premise_windows("a" * 2500, 900, 150)
    assert windows[0][0] == 0 and windows[-1][1] == 2500
    assert all(b[0] < a[1] for a, b in zip(windows, windows[1:], strict=False))
    backend = FakeNLI(scores={"ENTAILMENT": 0.9, "NEUTRAL": 0.05, "CONTRADICTION": 0.05})
    result = check_entailment(backend, "a" * 2500, "claim")
    assert len(result.windows) == len(windows) and result.label == "ENTAILMENT"


@pytest.mark.parametrize(
    ("premise", "hypothesis", "flag"),
    [
        ("Die Genauigkeit betrug 91,5 %.", "Die Genauigkeit betrug 95 %.", "NUMBER_NOT_IN"),
        ("Es wurde keine Baseline verwendet.", "Es wurde eine Baseline verwendet.", "NEGATION"),
        ("Gilt nur für Gruppe A.", "Gilt für alle Gruppen.", "QUALIFIER"),
        ("Erhebung im Jahr 2021.", "Erhebung im Jahr 2023.", "YEAR"),
    ],
)
def test_deterministic_flags_catch_numbers_negation_qualifiers_and_time(premise, hypothesis, flag):
    assert any(flag in f for f in deterministic_flags(premise, hypothesis))


def test_german_decimal_and_thousands_notation_are_not_false_number_mismatches():
    assert (
        deterministic_flags("Genauigkeit 91,5 % bei 1.200 Fällen", "91,5 % bei 1200 Fällen") == []
    )


def test_absence_taxonomy_never_turns_missing_hits_into_errors():
    base = {"pages_total": 4, "extraction_complete": True, "unreliable_blocks": 0}
    assert (
        classify_absence(**base, pages_examined={1, 2}, present_hits=0)
        == "NOT_FOUND_IN_SEARCHED_SECTIONS"
    )
    assert (
        classify_absence(**base, pages_examined={1, 2, 3, 4}, present_hits=0)
        == "NOT_FOUND_IN_FULL_RELIABLE_EXTRACTION"
    )
    assert (
        classify_absence(
            **{**base, "extraction_complete": False}, pages_examined=set(), present_hits=0
        )
        == "NOT_VERIFIABLE_EXTRACTION_LIMITED"
    )
    assert (
        classify_absence(**base, pages_examined=set(), present_hits=0, data_available=False)
        == "NOT_VERIFIABLE_DATA_MISSING"
    )
    assert classify_absence(**base, pages_examined=set(), present_hits=1) == "PRESENT_VERIFIED"
    contradicted = classify_absence(**base, pages_examined=set(), present_hits=0, contradicted=True)
    assert absence_may_be_asserted_as_error(contradicted)
    assert not absence_may_be_asserted_as_error("NOT_FOUND_IN_FULL_RELIABLE_EXTRACTION")


def test_counter_evidence_finds_limitations_on_other_pages_and_reports_scope():
    document, finding = make()
    with LocalContextIndex(document) as index:
        report = find_counter_evidence(index, finding, document)
    assert report.scope.pages_total == 2 and report.scope.chunks_in_index >= 2
    assert any(c.page == 2 for c in report.candidates)
    assert all(c.status == "CANDIDATE_UNVERIFIED" for c in report.candidates)
    assert report.note == "NO_HIT_DOES_NOT_PROVE_ABSENCE"


def test_absence_claim_in_search_report_is_never_full_extraction_proof():
    document, finding = make(quote="", claim_type="ABSENCE", required_context=[1, 2])
    with LocalContextIndex(document) as index:
        report = find_counter_evidence(index, finding, document)
    assert report.absence_status == "NOT_FOUND_IN_SEARCHED_SECTIONS"


def test_gate_blocks_fabricated_quote_and_stays_unproven_for_valid_quote():
    document, fabricated = make(quote="Erfundenes Zitat, das nicht existiert")
    apply_quality_gate(fabricated, document, criterion_ids={"methodology"})
    assert fabricated.quality_gate["status"] == "BLOCKED"
    assert "ORIGINAL_QUOTE" in fabricated.quality_gate["blocking_steps"]
    assert "FABRICATED_EVIDENCE" in fabricated.error_candidates
    document, valid = make()
    apply_quality_gate(valid, document, criterion_ids={"methodology"})
    gate = valid.quality_gate
    assert gate["status"] == "HUMAN_ATTENTION"  # NLI and security scan are missing
    assert gate["scientific_truth_verified"] is False and gate["human_review_status"] == "PENDING"
    assert valid.document_hash == document_hash(document) == "a" * 64


def test_gate_blocks_unknown_criterion_and_changed_document():
    document, finding = make()
    apply_quality_gate(finding, document, criterion_ids={"other"})
    assert finding.quality_gate["status"] == "BLOCKED"
    document, finding = make(document_hash="c" * 64)
    apply_quality_gate(finding, document, criterion_ids={"methodology"})
    assert "DOCUMENT_VERSION" in finding.quality_gate["blocking_steps"]


def test_gate_passes_only_with_every_automated_signal_and_still_requires_human():
    document, finding = make(verification_status="MODEL_SUPPORTED")
    report = inspect_document(document)
    nli = check_entailment(
        FakeNLI(scores={"ENTAILMENT": 0.9, "NEUTRAL": 0.05, "CONTRADICTION": 0.05}),
        PAGES[1],
        "Die Genauigkeit betrug 91,5 %.",
    ).model_dump()
    with LocalContextIndex(document) as index:
        counter = find_counter_evidence(index, finding, document).model_dump()
    counter["candidates"] = []
    apply_quality_gate(
        finding,
        document,
        criterion_ids={"methodology"},
        security_report=report,
        nli=nli,
        counter_evidence=counter,
    )
    assert finding.quality_gate["status"] == "TECHNICAL_CHECKS_PASSED"
    assert finding.quality_gate["human_review_status"] == "PENDING"


def test_partially_extracted_document_is_not_reported_as_clean():
    document, _ = make(complete=False)
    report = inspect_document(document)
    assert report.state == "PARTIALLY_SCANNED" and report.coverage["extraction_complete"] is False
    assert inspect_document(make()[0]).state == "NO_INDICATOR_FOUND"


def test_error_taxonomy_is_complete_and_human_class_overrides_reason():
    assert len(SCIENTIFIC_ERROR_CLASSES) == 13
    assert set(REASON_TO_ERROR_CLASS.values()) <= set(SCIENTIFIC_ERROR_CLASSES)
    feedback = FindingFeedback(
        finding_id="f",
        action="REJECT",
        reason="WRONG_STATEMENT",
        rationale="r",
        error_class="NUMERICAL_ERROR",
    )
    assert (
        feedback_codes("REJECT", "WRONG_STATEMENT", feedback.error_class)["error_category"]
        == "NUMERICAL_ERROR"
    )
    assert feedback_codes("REJECT", "WRONG_STATEMENT")["error_category"] == "FACTUAL_ERROR"
    with pytest.raises(ValueError):
        FindingFeedback(finding_id="f", action="REJECT", rationale="r", error_class="MADE_UP")
    _, finding = make(quote="nicht vorhanden")
    finding.evidence_status = "REJECTED"
    assert "FABRICATED_EVIDENCE" in deterministic_error_candidates(finding)
