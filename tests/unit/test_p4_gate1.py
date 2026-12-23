"""AP 1 tests: Gate 1 Hard Gate (quotes, pages, Decimal math, S1 absence, relevance, audit)."""

from __future__ import annotations

import pytest
from app.assessments.contracts import Answer, FindingState
from app.assessments.finding_interfaces import CalculationClaim
from app.assessments.gate1 import evaluate_gate1, recheck_quotes_gate1
from app.assessments.relevance_rules import RELEVANCE_RULES_VERSION, assign_relevance
from app.validation.evidence_validator import check_evidence_tolerant

from tests.fixtures.p4_fixtures import (
    SYNTHETIC_PAGE_MAP,
    make_funnel_document,
    make_s1_finding,
    make_s2_finding,
)


def test_gate1_stops_hallucinated_quote_and_wrong_page_with_non_finding_audit_A4_11():
    doc = make_funnel_document()
    hallucinated = make_s2_finding(
        "s2-hallucinated",
        page=3,
        quote="Dieses Zitat existiert nirgends in der synthetischen Arbeit.",
    )
    wrong_page = make_s2_finding(
        "s2-wrong-page",
        page=1,  # Real quote actually lives on page 3!
        quote=(
            "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
            "ohne Kreuzvalidierung."
        ),
    )
    res = evaluate_gate1([hallucinated, wrong_page], doc, page_map=SYNTHETIC_PAGE_MAP)

    assert res.findings == []
    assert len(res.rejected_entries) == 2
    by_id = {e.source_finding_id: e for e in res.rejected_entries}
    assert by_id["s2-hallucinated"].reason_code == "HALLUCINATED_QUOTE"
    assert by_id["s2-wrong-page"].reason_code == "WRONG_PAGE"
    # Audit entry never looks like a finding (no description/rationale/relevance fields).
    dumped = by_id["s2-hallucinated"].model_dump()
    assert dumped["entry_type"] == "GATE_REJECTION"
    assert not ({"description", "rationale", "scientific_relevance"} & set(dumped))


def test_tolerant_quote_matching_handles_hyphen_ligature_quotes_masked_headers_A4_06():
    doc = make_funnel_document()
    # Hyphenation + ligature + straight quotes on page 2.
    chk = check_evidence_tolerant(
        doc,
        2,
        'Die Evaluierung nutzt eine effiziente "kontextbezogene Analyse"',
        page_map=SYNTHETIC_PAGE_MAP,
    )
    assert chk.status == "QUOTE_MATCHED"
    assert chk.match_mode == "NORMALIZED"
    assert chk.start is not None and chk.end is not None and chk.end > chk.start

    # Masked first-page identity header matches cleanly via offset-preserving mask.
    masked_chk = check_evidence_tolerant(
        doc,
        1,
        "Studierender: XXXXXXXXXXXXXX",
        page_map=SYNTHETIC_PAGE_MAP,
    )
    assert masked_chk.status == "QUOTE_MATCHED"
    assert masked_chk.match_mode == "MASKED_HEADER"

    # Anti-false-positive guard: fabricated word change still fails (no fuzzy matching).
    bad = check_evidence_tolerant(
        doc,
        2,
        'Die Evaluierung nutzt eine ineffiziente "kontextbezogene Analyse"',
        page_map=SYNTHETIC_PAGE_MAP,
    )
    assert bad.status == "REJECTED" and bad.reason_code == "HALLUCINATED_QUOTE"


def test_printed_vs_pdf_page_resolution_and_conflict_detection_A4_07():
    doc = make_funnel_document()
    # Printed page "1" maps to PDF page 3 in SYNTHETIC_PAGE_MAP.
    ok = check_evidence_tolerant(
        doc,
        None,
        "Als Baseline diente eine logistische Regression mit einer Genauigkeit von 88,5 %.",
        printed_page="1",
        page_map=SYNTHETIC_PAGE_MAP,
    )
    assert ok.status == "QUOTE_MATCHED"
    assert ok.pdf_page == 3 and ok.printed_page == "1"

    # Conflicting PDF page and printed page fails closed.
    conflict = check_evidence_tolerant(
        doc,
        3,
        "Als Baseline diente eine logistische Regression mit einer Genauigkeit von 88,5 %.",
        printed_page="4",
        page_map=SYNTHETIC_PAGE_MAP,
    )
    assert conflict.status == "REJECTED" and conflict.reason_code == "PAGE_MAPPING_CONFLICT"


def test_decimal_calculation_and_citation_id_checks_A4_08():
    doc = make_funnel_document()
    good_calc = make_s2_finding(
        "s2-calc-ok",
        module="s2.zahlen_konsistenz",
        page=3,
        quote="In der Erhebung stimmten 30 von 40 Teilnehmenden (75,0 %) der Strukturierung zu.",
        calculation=CalculationClaim(
            operation="ratio_percent",
            operands=["30", "40"],
            claimed_value="75.0",
            tolerance="0.1",
        ),
        citation_ids=["MUE2024", "10.1000/synthetic-2024"],
    )
    bad_calc = make_s2_finding(
        "s2-calc-bad",
        module="s2.zahlen_konsistenz",
        page=3,
        quote="In der Erhebung stimmten 30 von 40 Teilnehmenden (75,0 %) der Strukturierung zu.",
        calculation=CalculationClaim(
            operation="ratio_percent",
            operands=["30", "40"],
            claimed_value="50.0",
            tolerance="0.1",
        ),
    )
    bad_cite = make_s2_finding(
        "s2-cite-bad",
        module="s2.literatur_pflicht",
        page=6,
        quote=(
            "[MUE2024] Müller (2024): Synthetische Bewertungsverfahren. "
            "DOI: 10.1000/synthetic-2024."
        ),
        citation_ids=["INVENTED2099"],
    )
    res = evaluate_gate1([good_calc, bad_calc, bad_cite], doc)
    assert [f.finding_id for f in res.findings] == ["s2-calc-ok"]
    reasons = {r.source_finding_id: r.reason_code for r in res.rejected_entries}
    assert reasons["s2-calc-bad"] == "CALCULATION_MISMATCH"
    assert reasons["s2-cite-bad"] == "UNKNOWN_CITATION_ID"


def test_s1_invalid_becomes_unclear_and_s1_absence_routes_to_gate2b_A4_10():
    doc = make_funnel_document()
    # S1 invalid quote -> UNCLEAR (not silently dropped as S2).
    s1_bad_quote = make_s1_finding(
        "s1-bad",
        question_id="2.2-K2",
        page=3,
        quote="Nicht vorhandenes Zitat in Schicht 1.",
    )
    # S1 core "nein" without quote (valid absence scope) -> passes Gate 1 -> GATE_2B.
    s1_absence_ok = make_s1_finding(
        "s1-abs-ok",
        question_id="2.2-K3",
        answer=Answer.NOT_FULFILLED,
        claim_type="ABSENCE",
        page=None,
        quote="",
        search_scope=["hauptteil", "anhang"],
        absence_reason="Keine Kontrollgruppe im Hauptteil beschrieben.",
    )
    # S1 core "nein" without search scope -> UNCLEAR in Gate 1.
    s1_absence_bad = make_s1_finding(
        "s1-abs-bad",
        question_id="2.2-K4",
        answer=Answer.NOT_FULFILLED,
        claim_type="ABSENCE",
        page=None,
        quote="",
        search_scope=[],
        absence_reason="",
    )
    res = evaluate_gate1([s1_bad_quote, s1_absence_ok, s1_absence_bad], doc)
    by_id = {f.finding_id: f for f in res.findings}
    assert by_id["s1-bad"].finding_state == FindingState.GATE1_UNCLEAR
    assert by_id["s1-abs-ok"].finding_state == FindingState.GATE1_PASSED
    assert by_id["s1-abs-ok"].gate_route == "GATE_2B"
    assert by_id["s1-abs-ok"].scientific_relevance == "HIGH"
    assert by_id["s1-abs-bad"].finding_state == FindingState.GATE1_UNCLEAR

    s1_map = {s.question_id: s for s in res.s1_statuses}
    assert s1_map["2.2-K2"].effective_answer == Answer.UNCLEAR and not s1_map["2.2-K2"].gate_passed
    assert s1_map["2.2-K3"].gate == "2b" and s1_map["2.2-K3"].status == "PENDING"
    assert s1_map["2.2-K4"].effective_answer == Answer.UNCLEAR


def test_relevance_rules_are_deterministic_versioned_and_have_fallback_A4_09():
    doc = make_funnel_document()
    cases = [
        (make_s1_finding("r1", is_core=True, answer=Answer.NOT_FULFILLED), "HIGH", "GATE_2AB"),
        (
            make_s1_finding(
                "r2",
                question_id="2.2-E1",
                is_core=False,
                is_exc=True,
                answer=Answer.FULFILLED,
                kind="STRENGTH",
            ),
            "STRENGTH",
            "GATE_2AB",
        ),
        (make_s1_finding("r3", is_core=True, answer=Answer.PARTIAL), "MEDIUM", "DIRECT_GATE_3"),
        (
            make_s1_finding("r4", preset_only=True, answer=Answer.NOT_FULFILLED),
            "LOW",
            "DIRECT_GATE_3",
        ),
        (
            make_s2_finding(
                "r5", module="s2.custom_unknown", severity="HIGH", severity_source="METHOD_PROFILE"
            ),
            "HIGH",
            "GATE_2AB",
        ),
        # A severity without an approved method profile never decides relevance.
        (
            make_s2_finding("r5b", module="s2.custom_unknown", severity="HIGH"),
            "MEDIUM",
            "DIRECT_GATE_3",
        ),
        (
            make_s2_finding("r6", module="s2.custom_unknown", kind="CRITICISM"),
            "MEDIUM",
            "DIRECT_GATE_3",
        ),
    ]
    raw = [c[0] for c in cases]
    res = evaluate_gate1(raw, doc)
    by_id = {f.finding_id: f for f in res.findings}
    for finding_raw, expected_rel, expected_route in cases:
        f = by_id[finding_raw.finding_id]
        assert f.scientific_relevance == expected_rel
        assert f.gate_route == expected_route
        assert f.relevance_rule_version == RELEVANCE_RULES_VERSION
        assert f.relevance_rule_id != ""

    fallback = assign_relevance(make_s2_finding("fb", module="s2.unlisted_agent", kind="CRITICISM"))
    assert fallback.relevance == "MEDIUM" and fallback.fallback_applied is True
    assert fallback.rule_id == "R_FALLBACK"


def test_incomplete_extraction_is_not_verifiable_and_recheck_loop_is_bounded_A4_24():
    incomplete_doc = make_funnel_document(complete=False)
    f = make_s1_finding("s1-inc", answer=Answer.NOT_FULFILLED)
    res = evaluate_gate1([f], incomplete_doc)
    assert res.findings[0].finding_state == FindingState.GATE1_NOT_VERIFIABLE
    assert res.findings[0].evidence_certainty == "NOT_ASSESSABLE"
    assert res.findings[0].scientific_relevance == "LOW"
    assert res.s1_statuses[0].effective_answer == Answer.NOT_VERIFIABLE

    doc = make_funnel_document()
    rechecked = recheck_quotes_gate1(
        [
            {
                "page": 4,
                "quote": (
                    "Das vorgeschlagene Verfahren erreichte eine Genauigkeit von 91,5 % "
                    "gegenüber der Baseline."
                ),
            },
            {"page": 4, "quote": "Halluziniertes Zitat aus Synthese."},
        ],
        doc,
        source_id="test:recheck",
        loop_index=1,
        max_loops=1,
    )
    assert len(rechecked.verified) == 1 and len(rechecked.failed) == 1
    with pytest.raises(ValueError, match="GATE1_RECHECK_LOOP_LIMIT_EXCEEDED"):
        recheck_quotes_gate1([], doc, source_id="test:recheck", loop_index=2, max_loops=1)


def test_gate1_regel_measurement_scope_mismatch_supporting_quotes_and_decimal_ops():
    from app.validation.numeric_checks import verify_calculation_claim

    doc = make_funnel_document()
    regel_ok = make_s1_finding(
        "s1-regel-ok",
        question_id="3.1-K1",
        method="REGEL",
        claim_type="MEASUREMENT",
        answer=Answer.FULFILLED,
        page=3,
        quote="",
        calculation=CalculationClaim(
            operation="sum_percent",
            operands=["40", "35", "25"],
            claimed_value="100",
            expected_total="100",
            tolerance="0.5",
        ),
    )
    bad_scope_s2 = make_s2_finding("s2-foreign", case_id="other-case")
    bad_scope_s1 = make_s1_finding("s1-foreign", case_id="other-case", question_id="1.1-K1")
    bad_support = make_s2_finding(
        "s2-bad-sup",
        page=3,
        quote="Als Baseline diente eine logistische Regression mit einer Genauigkeit von 88,5 %.",
        supporting_quotes=[{"page": 4, "quote": "Halluzinierter Zusatzbeleg."}],
    )
    res = evaluate_gate1(
        [regel_ok, bad_scope_s2, bad_scope_s1, bad_support],
        doc,
        known_criteria={"2.2", "3.1"},
    )
    by_id = {f.finding_id: f for f in res.findings}
    assert by_id["s1-regel-ok"].evidence_certainty == "VERIFIED_HARD"
    assert by_id["s1-regel-ok"].gate_route == "DIRECT_GATE_3"
    assert by_id["s1-foreign"].finding_state == FindingState.GATE1_UNCLEAR
    rej_codes = {r.source_finding_id: r.reason_code for r in res.rejected_entries}
    assert rej_codes["s2-foreign"] == "SCOPE_MISMATCH"
    assert rej_codes["s2-bad-sup"] == "HALLUCINATED_QUOTE"

    ok_sum, _, _ = verify_calculation_claim(
        "sum", ["10", "20"], "30", require_operands_in_text=False
    )
    ok_diff, _, _ = verify_calculation_claim(
        "difference", ["91,5", "88,5"], "3,0", require_operands_in_text=False
    )
    ok_mean, _, _ = verify_calculation_claim(
        "mean", ["10", "20", "30"], "20", require_operands_in_text=False
    )
    bad_op, _, _ = verify_calculation_claim(
        "sum", ["10", "999"], "1009", source_text="Hier steht nur 10."
    )
    assert ok_sum and ok_diff and ok_mean and not bad_op


def test_gate1_handles_schicht1_na_unclear_variant_v_questions_and_core_inference():
    doc = make_funnel_document()
    # Variant -V question where is_core=False (Exzellenz in PA1) and is_exc omitted -> STRENGTH!
    v_exc = make_s1_finding(
        "s1-v-exc",
        question_id="1.2-V1",
        is_core=False,
        is_exc=None,
        answer=Answer.FULFILLED,
        kind="STRENGTH",
        page=2,
        quote="Frühere Arbeiten betonen Transparenz als Kerngütekriterium.",
    )
    # Core question with is_core=None (inferred from -K) and NOT_FULFILLED -> GATE_2B.
    k_inferred = make_s1_finding(
        "s1-k-inferred",
        question_id="2.2-K1",
        is_core=None,
        answer=Answer.NOT_FULFILLED,
        claim_type="ABSENCE",
        quote="",
        page=None,
        search_scope=["hauptteil"],
        absence_reason="Keine Kreuzvalidierung beschrieben.",
    )
    # Deterministic REGEL NOT_APPLICABLE without quote -> passes Gate 1 as VERIFIED_HARD.
    regel_na = make_s1_finding(
        "s1-regel-na",
        question_id="4.4-K2",
        method="REGEL",
        answer=Answer.NOT_APPLICABLE,
        kind="OBSERVATION",
        quote="",
        page=None,
    )
    # Honest S1 UNCLEAR without quote -> stays GATE1_UNCLEAR without HALLUCINATED_QUOTE tag.
    honest_unclear = make_s1_finding(
        "s1-honest-unclear",
        question_id="2.1-K2",
        answer=Answer.UNCLEAR,
        kind="QUESTION",
        quote="",
        page=None,
    )
    # REGEL ABSENCE ("nein" on a core question) is a failed search, never VERIFIED_HARD: it must
    # pass the Gate 2b counter-evidence check before it can become a KO candidate.
    regel_abs = make_s1_finding(
        "s1-regel-abs",
        question_id="4.2-K1",
        method="REGEL",
        claim_type="ABSENCE",
        answer=Answer.NOT_FULFILLED,
        quote="",
        page=None,
        search_scope=["gesamt"],
        absence_reason="Kein Verzeichnis im vollständigen Dokument gefunden.",
    )
    res = evaluate_gate1([v_exc, k_inferred, regel_na, honest_unclear, regel_abs], doc)
    by_id = {f.finding_id: f for f in res.findings}
    s1_by_qid = {s.question_id: s for s in res.s1_statuses}

    assert by_id["s1-v-exc"].scientific_relevance == "STRENGTH"
    assert by_id["s1-v-exc"].gate_route == "GATE_2AB"
    assert by_id["s1-k-inferred"].gate_route == "GATE_2B"
    assert by_id["s1-regel-na"].finding_state == FindingState.GATE1_PASSED
    assert by_id["s1-regel-na"].evidence_certainty == "VERIFIED_HARD"
    assert s1_by_qid["4.4-K2"].effective_answer == Answer.NOT_APPLICABLE
    assert s1_by_qid["4.4-K2"].gate_passed is True
    assert by_id["s1-honest-unclear"].finding_state == FindingState.GATE1_UNCLEAR
    assert "GATE1_HALLUCINATED_QUOTE" not in by_id["s1-honest-unclear"].uncertainties
    assert by_id["s1-regel-abs"].evidence_certainty == "UNCERTAIN"
    assert by_id["s1-regel-abs"].gate_route == "GATE_2B"
    assert "ABSENCE_CLAIM_REQUIRES_COUNTER_CHECK" in by_id["s1-regel-abs"].uncertainties
    assert s1_by_qid["4.2-K1"].gate_passed is False
    assert s1_by_qid["4.2-K1"].status == "PENDING"
