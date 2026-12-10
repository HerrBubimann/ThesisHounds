"""Synthetic approved research configuration through the existing assessment state machine."""

import asyncio
import json
import shutil
from unittest.mock import patch

import pytest
from app.assessments.provenance import content_digest
from app.assessments.rubric_understanding import EvaluationAnchor, Expectation, prepare_context
from app.assessments.scientific_consistency import consistency_map
from app.config import Settings
from app.core.configuration import RuntimeConfig
from app.evaluation.academic_calibration import CalibrationPartition
from app.evaluation.lab import ExperimentRequest, condition, run_experiment
from app.llm.gateway import LLMGateway
from app.llm.providers.demo import DemoProvider
from app.main import create_app
from app.services.document_intelligence import structure_document
from app.services.document_store import Document
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.assessments import AssessmentProvider, human_submission
from tests.unit.test_rubric_understanding import approve, profile

BASE = "/api/v1/assessments"
REQUEST = {"work_type": "PA1", "profile_confirmed": True, "profile_id": "pa1-example"}


def configured(tmp_path):
    directory = tmp_path / "config"
    shutil.copytree(CONFIG, directory)
    # Synthetic large-context capability, not a measured model capability or production change.
    import yaml

    path = directory / "models.yaml"
    value = yaml.safe_load(path.read_text("utf-8"))
    for model in value["models"]:
        model["context_length"] = 32768
    path.write_text(yaml.safe_dump(value), "utf-8")
    return directory


def research_context(catalog):
    context = prepare_context(catalog)
    context.version = "synthetic-research.v1"
    context.expectations = [
        Expectation(
            criterion_id="methodology",
            aspect="TRACEABILITY",
            description="SYNTHETIC_EXPECTATION",
            source="Synthetic methodological recommendation",
            kind="METHODOLOGICAL_RECOMMENDATION",
        )
    ]
    context.anchors = [
        EvaluationAnchor(
            id="anchor",
            criterion_id="methodology",
            label="NOT_ASSESSABLE",
            description="SYNTHETIC_ANCHOR",
            example_id="calibration-1",
            example_sha256=content_digest("SYNTHETIC_CALIBRATION_EXCERPT"),
            source_document_sha256="1" * 64,
            example_text="SYNTHETIC_CALIBRATION_EXCERPT",
            example_rationale="Synthetischer Vertragstest, kein Expertenurteil.",
        )
    ]
    return context


def test_context_preparation_api_cannot_self_approve_and_bound_context_preserves_embargo(tmp_path):
    provider = AssessmentProvider()
    app = create_app(
        Settings(
            _env_file=None,
            config_dir=configured(tmp_path),
            document_store_dir=tmp_path / "documents",
        )
    )
    with patch("app.main.create_provider", return_value=provider), TestClient(app) as client:
        template = client.post(BASE + "/academic-context/template", json=REQUEST)
        assert template.status_code == 200
        assert (
            client.post(BASE + "/academic-context/approve", json=template.json()).status_code == 403
        )
        service = app.state.runtime.assessments
        catalog = service.profiles.get("pa1-example", "PA1")
        approve(service.academic_contexts, research_context(catalog), catalog)
        key = client.post(BASE, json=REQUEST).json()["id"]
        path = BASE + "/" + key
        record = service.records[key]
        assert record.academic_context["status"] == "HUMAN_APPROVED"
        assert client.post(path + "/human-review", json=human_submission()).status_code == 200
        initial = record.human_snapshot
        assert client.post(path + "/ai-review").status_code == 202

        async def wait():
            await service.tasks[key]

        client.portal.call(wait)
        assert client.get(path).json()["ai_state"] == "COMPLETED"
        assert "SYNTHETIC_EXPECTATION" in json.dumps(provider.contexts)
        assert "HUMAN_PRIVATE_MARKER" not in json.dumps(provider.contexts)
        assert "SYNTHETIC_ANCHOR" not in json.dumps(provider.contexts)
        assert client.get(path + "/provenance").status_code == 409
        assert client.post(path + "/release", json={"confirmed": True}).status_code == 200
        provenance = client.get(path + "/provenance")
        assert provenance.status_code == 200
        assert provenance.json()["academic_context"]["status"] == "HUMAN_APPROVED"
        assert client.post(path + "/manual-review", json={"confirmed": True}).status_code == 200
        for criterion in catalog.criteria:
            assert (
                client.post(
                    path + "/decisions",
                    json={
                        "criterion_id": criterion.id,
                        "include_ai_finding": False,
                        "conclusion": "Synthetische menschliche Entscheidung",
                        "rationale": "Begründung",
                    },
                ).status_code
                == 200
            )
        assert "AI_EMBARGO_MARKER" not in client.get(path + "/draft").json()["text"]
        assert client.post(path + "/finalize", json={"confirmed": True}).status_code == 200
        assert record.human_snapshot == initial
        record.academic_context["context"]["academic_level"] = "Injected level"
        assert client.get(path).status_code == 409


def test_methodology_lab_executes_three_separate_conditions_and_freezes_anchors(tmp_path):
    config = RuntimeConfig(configured(tmp_path))
    from app.assessments.rubric_understanding import AcademicContextRegistry

    catalog = profile()
    context = research_context(catalog)
    registry = AcademicContextRegistry(
        config.directory / "institutions" / "dhbw" / "mosbach" / "academic_context"
    )
    approve(registry, context, catalog)
    document, _, _, _ = condition(config, catalog, "baseline")
    partition = CalibrationPartition(
        protocol_id="synthetic-test",
        calibration_document_sha256=["1" * 64],
        evaluation_document_sha256=[content_digest(document.pages)],
        anchor_sha256=content_digest([a.model_dump() for a in context.anchors]),
        frozen_before_evaluation=True,
    )
    gateway = LLMGateway(config.models, {"ollama": DemoProvider()}, config.policy)
    request = ExperimentRequest(
        architectures=["D"],
        repeats=2,
        methodology_conditions=["catalog", "rubiscot", "anchors"],
        calibration_partition=partition,
    )
    result = asyncio.run(run_experiment(gateway, config, request))
    assert result["complete"], [
        (r["methodology_condition"], r.get("error_code")) for r in result["results"]
    ]
    assert result["mocked"] and len(result["consistency"]) == 3
    assert {r["methodology_condition"] for r in result["results"]} == {
        "catalog",
        "rubiscot",
        "anchors",
    }
    assert all(r["quality"]["precision"] is None for r in result["results"])
    request.calibration_partition = None
    failed = asyncio.run(run_experiment(gateway, config, request))
    assert not failed["complete"]
    assert all(
        r["model_calls"] == 0 for r in failed["results"] if r["methodology_condition"] == "anchors"
    )


def test_missing_approved_expectations_are_not_silently_counted_as_rubiscot(tmp_path):
    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": DemoProvider()}, config.policy)
    result = asyncio.run(
        run_experiment(
            gateway,
            config,
            ExperimentRequest(architectures=["D"], repeats=1, methodology_conditions=["rubiscot"]),
        )
    )
    assert not result["complete"] and result["total_model_calls"] == 0
    with pytest.raises(ValueError, match="IDENTICAL_FIXED_D"):
        ExperimentRequest(methodology_conditions=["catalog", "rubiscot"])


def test_scientific_content_problem_and_procedure_keep_original_spans_and_no_absence_claim():
    document = Document(
        document_id="synthetic",
        analysis_id="flow",
        classification="PUBLIC",
        pages={
            1: "1 Problemstellung\nSynthetisches Problem.",
            2: "2 Durchführung\nSynthetischer Ablauf.",
        },
    )
    structure = structure_document(document)
    result = consistency_map(document, structure)
    for aspect in ("PROBLEM", "PROCEDURE"):
        row = next(r for r in result["nodes"] if r["aspect"] == aspect)
        assert row["candidates"]
        for ref in row["candidates"]:
            assert document.pages[ref["page"]][ref["start"] : ref["end"]]
    assert (
        not result["absence_proven"] and result["semantic_consistency"] == "HUMAN_REVIEW_REQUIRED"
    )
