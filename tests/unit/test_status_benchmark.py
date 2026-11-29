import json
from unittest.mock import AsyncMock, patch

import pytest
from app.evaluation.status_benchmark import benchmark, main

from tests.fixtures import CONFIG


def test_cli_measures_real_status_requests_without_inference_or_document_exports(tmp_path, capsys):
    report_path = tmp_path / "status-benchmark.json"
    with (
        patch(
            "sys.argv",
            [
                "status_benchmark",
                "--config-dir",
                str(CONFIG),
                "--pages",
                "3",
                "--iterations",
                "2",
                "--output",
                str(report_path),
            ],
        ),
        patch(
            "app.llm.providers.demo.DemoProvider.complete",
            AsyncMock(side_effect=AssertionError("Benchmark must not run a model")),
        ) as model,
        patch(
            "app.security.egress_policy.PinnedInferenceTransport.handle_async_request",
            AsyncMock(side_effect=AssertionError("Benchmark must not call an upstream service")),
        ) as upstream,
    ):
        main()
    result = json.loads(report_path.read_text(encoding="utf-8"))
    assert result == json.loads(capsys.readouterr().out)
    assert result["synthetic_only"] and result["inference"] == "NONE"
    assert {sample["phase"] for sample in result["samples"]} == {"EMBARGOED", "RELEASED"}
    for sample in result["samples"]:
        assert sample["pages"] == 3 and sample["content_bytes"] > 0
        assert sample["iterations"] == 2 and sample["model_calls"] == 0
        assert 0 < sample["p50_ms"] <= sample["p95_ms"] <= sample["max_ms"]
    assert "SYNTHETIC STATUS BENCHMARK" not in report_path.read_text(encoding="utf-8")
    model.assert_not_called()
    upstream.assert_not_called()


@pytest.mark.parametrize(
    "pages,iterations", [([1], 0), ([1], -1), ([1], 1001), ([], 1), ([0], 1), ([2001], 1)]
)
def test_benchmark_rejects_unbounded_or_empty_workloads(pages, iterations):
    with pytest.raises(ValueError, match="INVALID_BENCHMARK_LIMITS"):
        benchmark(CONFIG, page_counts=pages, iterations=iterations)
