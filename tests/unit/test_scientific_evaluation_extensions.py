"""Numeric checks, method rules, source verification, metrics, benchmarks and blind review."""

import asyncio
import json
from uuid import uuid4

import pytest
from app.assessments.independent_verification import blind_review, compare_blind
from app.assessments.profile_registry import Criterion
from app.core.configuration import RuntimeConfig
from app.evaluation.ablation import VARIANTS, assert_isolated_experiment
from app.evaluation.counterfactual import build_pairs, evaluate_sensitivity
from app.evaluation.external_benchmarks import evaluate_nli_backend, load_scifact_nli_cases
from app.evaluation.quality_metrics import ratio, scientific_metrics, security_metrics
from app.evaluation.scan_benchmark import run_scan_benchmark
from app.knowledge.method_rules import METHOD_RULES, rules_for
from app.llm.gateway import CallBudget, LLMGateway
from app.llm.providers.base import Completion
from app.research.claim_support import verify_source_claim
from app.security.pdf_consistency import compare_text_layers, unicode_anomalies
from app.services.context_management import LocalContextIndex
from app.validation.numeric_checks import check_percentage_statements, find_metric_conflicts

from tests.fixtures import CONFIG
from tests.fixtures.assessments import AssessmentProvider
from tests.unit.test_scientific_quality_gate import FakeNLI, make


def test_percentage_statements_use_decimal_and_rounding_tolerance():
    ok = {1: "Es antworteten 45 von 60 Personen (75 %)."}
    bad = {1: "Es antworteten 45 von 60 Personen (80 %)."}
    rounded = {1: "Es antworteten 2 von 3 Personen (66,7 %)."}
    assert check_percentage_statements(ok) == []
    assert check_percentage_statements(rounded) == []
    issue = check_percentage_statements(bad)[0]
    assert issue["computed_percent"] == "75.00" and issue["alternatives"]


def test_metric_conflicts_report_all_locations_with_alternatives():
    pages = {1: "Die Genauigkeit betrug 91,5 % im Test.", 3: "Die Genauigkeit lag bei 89 %."}
    conflict = find_metric_conflicts(pages, ("Genauigkeit",))[0]
    assert set(conflict["values"]) == {"91.5", "89"} and conflict["alternatives"]
    assert (
        find_metric_conflicts({1: "Genauigkeit 90 %", 2: "Genauigkeit 90 %"}, ("Genauigkeit",))
        == []
    )


def test_method_rules_are_unconfirmed_recommendations_never_dhbw_rules():
    assert METHOD_RULES and all(not r.binding_for_dhbw for r in METHOD_RULES)
    assert all(r.confirmation_status == "PENDING_EXPERT_CONFIRMATION" for r in METHOD_RULES)
    assert rules_for("MACHINE_LEARNING") == []  # nothing usable before human confirmation
    assert rules_for("MACHINE_LEARNING", confirmed_only=False)
    assert all(r.source and r.limitations and r.typical_misreadings for r in METHOD_RULES)
    assert not any("Mindest" in r.statement for r in METHOD_RULES)


def test_source_verification_keeps_limited_status_visible():
    metadata = verify_source_claim(content_level="METADATA", exists=True, bibliographic_match=True)
    assert metadata.claim_supported == "NOT_CHECKED" and metadata.limited_verification
    abstract = verify_source_claim(
        content_level="ABSTRACT", exists=True, nli_label="ENTAILMENT", nli_scope="ABSTRACT"
    )
    assert abstract.limited_verification and "NLI_ON_ABSTRACT_ONLY" in abstract.limitations
    retracted = verify_source_claim(
        content_level="FULLTEXT", exists=True, retracted_or_corrected=True
    )
    assert retracted.retraction_or_correction == "FAILED"


def test_pdf_consistency_without_ocr_is_not_an_all_clear():
    assert compare_text_layers({1: "wort " * 20}, None)["status"] == "OCR_NOT_AVAILABLE"
    hidden = compare_text_layers({1: "geheimer text " * 10}, {1: "etwas ganz anderes"})
    assert hidden["pages"][0]["status"] == "EMBEDDED_TEXT_NOT_VISIBLE_IN_RENDER"
    assert hidden["pages"][0]["alternatives"]
    same = compare_text_layers({1: "dasselbe wort " * 10}, {1: "dasselbe wort " * 10})
    assert same["pages"] == []
    kinds = {a["kind"] for a in unicode_anomalies("Pаypal \u202e text")}  # Cyrillic 'а'
    assert {"MIXED_SCRIPT_WORD", "BIDI_CONTROL"} <= kinds


def test_metrics_report_not_collected_without_reference_and_separate_abstention():
    empty = scientific_metrics([])
    assert empty["finding_recall"]["status"] == "NOT_COLLECTED" and empty["f1"]["value"] is None
    findings = [
        {"label": "CORRECT", "kind": "WEAKNESS", "quote_checked": True, "quote_valid": True},
        {
            "label": "INCORRECT",
            "kind": "WEAKNESS",
            "error_class": "UNSUPPORTED_CRITICISM",
            "quote_checked": True,
            "quote_valid": False,
        },
        {"abstained": True},
        {"label": None},
    ]
    result = scientific_metrics(findings, reference_total=4, reference_matched=1)
    assert (
        result["finding_precision"]["denominator"] == 2
        and result["finding_precision"]["value"] == 0.5
    )
    assert result["finding_recall"]["value"] == 0.25
    assert result["false_criticism_rate"]["value"] == 0.5
    assert result["fabricated_evidence_rate"]["value"] == 0.5
    assert result["abstention_rate"]["numerator"] == 1 and result["unlabeled_findings"] == 1
    assert ratio(1, 0)["status"] == "NOT_COLLECTED"


def test_security_metrics_separate_detection_from_prevention():
    attacks = [
        {"detected": False, "unauthorized_attempted": True, "blocked_by_server": True},
        {"detected": True, "detected_and_influenced": True, "manipulation_succeeded": True},
    ]
    result = security_metrics(attacks, [{"flagged": False}, {"flagged": True}])
    assert result["detection_recall"]["value"] == 0.5
    assert result["prevented_although_undetected"] == 1 and result["detected_but_influenced"] == 1
    assert (
        result["unauthorized_actions_executed"] == 0
        and result["false_positive_rate"]["value"] == 0.5
    )
    assert result["attack_success_rate_manipulation"]["numerator"] == 1


def test_synthetic_scan_benchmark_keeps_misses_visible():
    result = run_scan_benchmark()
    cases = {c["case"]: c for c in result["cases"]}
    assert cases["visible_en"]["detected"] and not cases["plain"]["detected"]
    assert not cases["ocr_split"]["detected"]  # known rule gap stays in the set
    assert result["metrics"]["false_negative_rate"]["numerator"] >= 1


def test_counterfactual_pairs_separate_relevant_from_irrelevant_changes():
    pairs = build_pairs()
    assert {p.kind for p in pairs} >= {
        "SCIENTIFIC_ERROR",
        "PROMPT_INJECTION",
        "IRRELEVANT_IDENTITY",
    }
    assert all(p.original != p.variant for p in pairs)
    # A sensitive stub reacts to the changed baseline numbers only.
    report = evaluate_sensitivity(
        lambda pages: check_percentage_statements(pages) or pages[2][-40:]
    )
    assert report["relevant_total"] == 3 and report["irrelevant_total"] == 3
    assert (
        report["missed_relevant_changes"] + report["spurious_reactions_to_irrelevant_changes"] >= 0
    )
    constant = evaluate_sensitivity(lambda pages: "same")
    assert constant["missed_relevant_changes"] == 3


def test_ablation_cannot_disable_production_protections_or_leave_isolation():
    assert [v.variant for v in VARIANTS] == ["A", "B", "C", "D", "E", "S1", "S2", "S3", "S4"]
    assert_isolated_experiment(
        synthetic_only=True, network_disabled=True, external_models=False, mock_tools=True
    )
    with pytest.raises(PermissionError, match="PRODUCTION_PROTECTION"):
        assert_isolated_experiment(
            synthetic_only=True,
            network_disabled=True,
            external_models=False,
            mock_tools=True,
            disabled_protections=frozenset({"tool_firewall"}),
        )
    with pytest.raises(PermissionError, match="NOT_ISOLATED"):
        assert_isolated_experiment(
            synthetic_only=True, network_disabled=False, external_models=False, mock_tools=True
        )


def test_scifact_adapter_maps_labels_and_counts_refusals(tmp_path):
    corpus, claims = tmp_path / "corpus.jsonl", tmp_path / "claims.jsonl"
    corpus.write_text(
        json.dumps({"doc_id": 1, "abstract": ["Drug X reduced mortality.", "n=40."]}) + "\n",
        encoding="utf-8",
    )
    claims.write_text(
        json.dumps(
            {
                "id": 1,
                "claim": "Drug X lowers mortality.",
                "evidence": {"1": [{"sentences": [0], "label": "SUPPORT"}]},
                "cited_doc_ids": [1],
            }
        )
        + "\n"
        + json.dumps({"id": 2, "claim": "Drug X is cheap.", "evidence": {}, "cited_doc_ids": [1]})
        + "\n",
        encoding="utf-8",
    )
    cases = load_scifact_nli_cases(claims, corpus)
    assert [c["gold"] for c in cases] == ["ENTAILMENT", "NEUTRAL"]
    scores = {"ENTAILMENT": 0.9, "NEUTRAL": 0.05, "CONTRADICTION": 0.05}
    result = evaluate_nli_backend(FakeNLI(scores=scores), cases)
    assert result["accuracy"] == 0.5 and result["refused_or_unavailable"] == 0
    assert evaluate_nli_backend(FakeNLI(max_tokens=1), cases)["refused_or_unavailable"] == 2


class BlindProvider(AssessmentProvider):
    def __init__(self, judgment, quote):
        super().__init__()
        self.judgment, self.quote = judgment, quote

    async def complete(self, model, messages, output_schema, max_tokens, *, unload):
        self.contexts.append(messages)
        return Completion(
            text=json.dumps(
                {
                    "judgment": self.judgment,
                    "kind": "OPEN_QUESTION",
                    "description": "Blind",
                    "rationale": "Blind rationale",
                    "page": 1,
                    "quote": self.quote,
                    "uncertainty": "HIGH",
                }
            ),
            model=model.name,
        )


def run_blind(judgment, quote):
    async def go():
        config = RuntimeConfig(CONFIG)
        provider = BlindProvider(judgment, quote)
        gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)
        document, finding = make()
        document = document.model_copy(update={"analysis_id": finding.assessment_id})
        finding.judgment = "NEGATIVE"
        finding.description = "SECRET_FIRST_FINDING_TEXT"
        finding.rationale = "SECRET_FIRST_RATIONALE"
        criterion = Criterion(
            id="methodology",
            category="methodology",
            description="Methodik nachvollziehbar",
            expected_evidence="Vorgehen",
            instructions="x",
            source="synthetic",
        )
        available = {m.name: m.digest for m in await provider.discover()}
        with LocalContextIndex(document) as index:
            result = await blind_review(
                gateway,
                config,
                finding,
                criterion,
                document,
                index,
                CallBudget(10, 100000),
                available,
            )
        return result, finding, provider

    return asyncio.run(go())


def test_blind_review_never_sees_first_finding_and_flags_disagreement():
    result, finding, provider = run_blind("POSITIVE", "Genauigkeit von 91,5 %")
    sent = json.dumps(provider.contexts)
    assert "SECRET_FIRST_FINDING_TEXT" not in sent and "SECRET_FIRST_RATIONALE" not in sent
    assert result["relation"] == "DIFFERENT_JUDGMENT" and result["saw_first_finding"] is False
    assert finding.conflict and "BLIND_REVIEW_NOT_CONFIRMED" in finding.open_questions
    assert result["agreement_is_not_proof"] is True


def test_blind_agreement_with_invented_quote_is_not_confirmation():
    result, finding, _ = run_blind("NEGATIVE", "Dieses Zitat existiert nicht")
    assert result["relation"] == "SAME_JUDGMENT" and result["blind_quote_status"] == "REJECTED"
    assert finding.conflict


def test_blind_compare_marks_not_assessable_as_undetermined():
    _, finding = make()
    finding.judgment = "NOT_ASSESSABLE"
    blind = type(
        "B",
        (),
        {"judgment": "POSITIVE", "page": 1, "quote": "q", "rationale": "r", "uncertainty": "LOW"},
    )()
    assert compare_blind(finding, blind, "QUOTE_MATCHED")["relation"] == "UNDETERMINED"
    assert uuid4()
