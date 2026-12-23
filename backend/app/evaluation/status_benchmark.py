"""Measure real status requests using large synthetic documents and no model calls."""

import argparse
import json
import math
import platform
import statistics
import tempfile
import time
from pathlib import Path

from app.assessments.integrity import ai_review_entry
from app.assessments.provenance import content_digest, review_snapshot
from app.assessments.schemas import AssessmentFinding, AssessmentRequest
from app.assessments.state import AIReviewState
from app.config import Settings
from app.main import create_app
from app.security.access_control import DEMO_PRINCIPAL, current_principal
from app.services.document_store import Document
from fastapi.testclient import TestClient


def synthetic_record(service, pages):
    """Install a bounded fixture internally; this does not open a document ingress API."""
    key = service.create(
        AssessmentRequest(work_type="PA1", profile_id="pa1-example", profile_confirmed=True)
    )["id"]
    record = service.records[key]
    sentence = "SYNTHETIC STATUS BENCHMARK. Methodik und Ergebnisse werden lokal geprüft. "
    record.document = Document(
        document_id="synthetic-demo",
        analysis_id=key,
        classification="PUBLIC",
        pages={p: (f"Seite {p}. " + sentence * 50)[:3000] for p in range(1, pages + 1)},
        complete=True,
    )
    record.confirmed_binding = service.binding(record)
    record.provenance_snapshot["document_version_sha256"] = content_digest(record.document.pages)
    record.ai = [
        AssessmentFinding(
            assessment_id=key,
            criterion_id=criterion.id,
            category=criterion.category,
            model_id="synthetic-no-inference",
            manufacturer="SYNTHETIC",
            agent_id="synthetic-no-inference",
            judgment="NOT_ASSESSABLE",
            kind="UNVERIFIABLE",
            description="Synthetic benchmark fixture; no model execution.",
            rationale="Latency measurement only.",
        )
        for criterion in record.profile.criteria
    ]
    record.ai_state = AIReviewState.COMPLETED
    record.ai_snapshot = review_snapshot(
        record, "AI_INDEPENDENT_REVIEW", [finding.model_dump() for finding in record.ai]
    )
    token = current_principal.set(DEMO_PRINCIPAL)
    try:
        service.ledger(record, "AI_INDEPENDENT_REVIEW", ai_review_entry(record.ai_snapshot))
    finally:
        current_principal.reset(token)
    record.review_bundle = {
        "document_sha256": content_digest(record.document.pages),
        "profile_sha256": content_digest(record.profile.model_dump()),
        "results": {
            "academic": service.academic.check(record.document, record.institutional_rules)
        },
    }
    return record


def measure(operation, iterations):
    for _ in range(2):
        operation()
    durations = []
    for _ in range(iterations):
        started = time.perf_counter_ns()
        operation()
        durations.append((time.perf_counter_ns() - started) / 1_000_000)
    return {
        "iterations": iterations,
        "p50_ms": statistics.median(durations),
        "p95_ms": sorted(durations)[math.ceil(0.95 * len(durations)) - 1],
        "max_ms": max(durations),
    }


def benchmark(config_dir: Path, *, page_counts=(100, 500, 1000), iterations=10):
    if (
        not 1 <= iterations <= 1000
        or not page_counts
        or any(not 1 <= pages <= 2000 for pages in page_counts)
    ):
        raise ValueError("INVALID_BENCHMARK_LIMITS")
    samples = []
    with tempfile.TemporaryDirectory(prefix="thesishounds-status-benchmark-") as directory:
        application = create_app(
            Settings(
                _env_file=None,
                config_dir=config_dir,
                document_store_dir=Path(directory),
                security_mode="DEVELOPMENT",
                inference_mode="mock",
                local_inference_provider="ollama",
                enable_local_language_tool=False,
                public_metadata_dir=None,
                local_embedding_manifest_dir=None,
                citation_style_dir=None,
            )
        )
        with TestClient(application) as client:
            service = application.state.runtime.assessments

            async def prepare(pages):
                token = current_principal.set(DEMO_PRINCIPAL)
                try:
                    return synthetic_record(service, pages)
                finally:
                    current_principal.reset(token)

            for pages in page_counts:
                record = client.portal.call(prepare, pages)
                path = "/api/v1/assessments/" + record.id
                content_bytes = sum(
                    len(text.encode("utf-8")) for text in record.document.pages.values()
                )
                for phase in ("EMBARGOED", "RELEASED"):
                    if phase == "RELEASED":
                        payload = {
                            "release": True,
                            "criteria": [
                                {
                                    "criterion_id": criterion.id,
                                    "judgment": "NOT_ASSESSABLE",
                                    "observations": "SYNTHETIC HUMAN BENCHMARK",
                                    "rationale": "Latency measurement only.",
                                }
                                for criterion in record.profile.criteria
                            ],
                        }
                        client.post(path + "/human-review", json=payload).raise_for_status()
                        client.post(path + "/release", json={"confirmed": True}).raise_for_status()

                    def request_status(path=path, phase=phase):
                        response = client.get(path)
                        response.raise_for_status()
                        value = response.json()
                        if value["ai_released"] != (phase == "RELEASED"):
                            raise ValueError("BENCHMARK_PHASE_MISMATCH")

                    samples.append(
                        {
                            "pages": pages,
                            "content_bytes": content_bytes,
                            "phase": phase,
                            **measure(request_status, iterations),
                            "model_calls": record.budget.calls,
                        }
                    )
                client.delete(path).raise_for_status()
    return {
        "schema": "status-benchmark.v1",
        "synthetic_only": True,
        "inference": "NONE",
        "scope": "SEQUENTIAL_IN_PROCESS_HTTP_WITH_VALIDATION_AND_SERIALIZATION",
        "python": platform.python_version(),
        "platform": platform.system(),
        "warmups_per_sample": 2,
        "samples": samples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-dir", type=Path, default=Path("config"))
    parser.add_argument("--pages", nargs="+", type=int, default=[100, 500, 1000])
    parser.add_argument("--iterations", type=int, default=10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = benchmark(args.config_dir, page_counts=args.pages, iterations=args.iterations)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
