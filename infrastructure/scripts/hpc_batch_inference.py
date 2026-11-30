"""Batch inference against a job-local Ollama server on the HPC cluster.

Started by infrastructure/hpc/ollama_batch.sh inside a SLURM job, after that script has
started `ollama serve` on 127.0.0.1. Runs every prompt against every model, writes one
JSON line per call to results.jsonl and aggregated timings to summary.json.

Prompt sources:
- default suite "synthetic": the synthetic cases and system prompt of
  app.evaluation.model_benchmark, answered in the app's AIObservation JSON schema, so
  results are comparable with the local benchmark;
- --prompts FILE: JSON Lines, one object per line with "id" and either "prompt"
  (optional "system") or "messages". Only synthetic or public texts belong there.

Only the standard library is needed for the HTTP part; the synthetic suite imports
the backend (available in the cluster venv).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path

NS = 1e-9
DEFAULT_OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 768}


def load_prompts(path: Path) -> list[dict]:
    cases = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{number}: kein gültiges JSON ({exc.msg})") from exc
        if not isinstance(item, dict) or not item.get("id"):
            raise ValueError(f"{path}:{number}: Objekt mit Feld 'id' erwartet")
        if "messages" in item:
            messages = item["messages"]
        elif "prompt" in item:
            messages = [{"role": "user", "content": str(item["prompt"])}]
            if item.get("system"):
                messages.insert(0, {"role": "system", "content": str(item["system"])})
        else:
            raise ValueError(f"{path}:{number}: 'prompt' oder 'messages' fehlt")
        cases.append({"id": str(item["id"]), "messages": messages})
    if not cases:
        raise ValueError(f"{path}: keine Prompts gefunden")
    if len({c["id"] for c in cases}) != len(cases):
        raise ValueError(f"{path}: doppelte ids")
    return cases


def synthetic_suite() -> tuple[list[dict], dict, Callable[[str], None]]:
    """Cases, JSON schema and validator of the app's synthetic model benchmark."""
    from app.assessments.ai_review import SYSTEM
    from app.assessments.schemas import AIObservation
    from app.evaluation.model_benchmark import CASES

    cases = [
        {
            "id": case["id"],
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": json.dumps(case, ensure_ascii=False)},
            ],
        }
        for case in CASES
    ]
    return cases, AIObservation.model_json_schema(), AIObservation.model_validate_json


def post_json(base_url: str, path: str, payload: dict | None, timeout: float) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if data is not None else "GET",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def timing_metrics(response: dict) -> dict:
    """Ollama reports durations in nanoseconds; derive seconds and tokens per second."""

    def seconds(key: str) -> float | None:
        value = response.get(key)
        return value * NS if isinstance(value, int | float) else None

    def rate(count_key: str, duration_key: str) -> float | None:
        count, duration = response.get(count_key), seconds(duration_key)
        return count / duration if count and duration else None

    return {
        "total_seconds": seconds("total_duration"),
        "load_seconds": seconds("load_duration"),
        "prompt_tokens": response.get("prompt_eval_count"),
        "prompt_seconds": seconds("prompt_eval_duration"),
        "output_tokens": response.get("eval_count"),
        "generation_seconds": seconds("eval_duration"),
        "prefill_tokens_per_second": rate("prompt_eval_count", "prompt_eval_duration"),
        "tokens_per_second": rate("eval_count", "eval_duration"),
    }


def run_case(
    base_url: str,
    model: str,
    case: dict,
    repeat: int,
    *,
    schema: dict | None,
    validate: Callable[[str], None] | None,
    options: dict,
    timeout: float,
    send: Callable[..., dict] | None = None,
) -> dict:
    send = send or post_json
    payload = {"model": model, "messages": case["messages"], "stream": False, "options": options}
    if model.startswith("qwen3"):
        # Same as the app's OllamaProvider: thinking would consume the output token budget.
        payload["think"] = False
    if schema is not None:
        payload["format"] = schema
    row = {"model": model, "case_id": case["id"], "repeat": repeat, "error": None}
    started = time.monotonic()
    try:
        response = send(base_url, "/api/chat", payload, timeout)
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        row.update(latency_seconds=time.monotonic() - started, error=f"{type(exc).__name__}: {exc}")
        return row
    content = (response.get("message") or {}).get("content", "")
    row.update(latency_seconds=time.monotonic() - started, answer=content,
               truncated=response.get("done_reason") == "length",
               **timing_metrics(response))  # fmt: skip
    if validate is not None:
        try:
            validate(content)
            row["schema_valid"] = True
        except ValueError as exc:
            row["schema_valid"] = False
            row["schema_error"] = str(exc).splitlines()[0][:300]
    return row


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def summarize(rows: Iterable[dict]) -> dict:
    by_model: dict[str, list[dict]] = {}
    for row in rows:
        by_model.setdefault(row["model"], []).append(row)
    summary = {}
    for model, model_rows in by_model.items():
        ok = [r for r in model_rows if r["error"] is None]
        latencies = [r["latency_seconds"] for r in ok]

        def mean_of(key: str, source: list[dict] = ok) -> float | None:
            values = [r[key] for r in source if r.get(key) is not None]
            return statistics.mean(values) if values else None

        checked = [r for r in ok if "schema_valid" in r]
        summary[model] = {
            "calls": len(model_rows),
            "errors": len(model_rows) - len(ok),
            "truncated": sum(bool(r.get("truncated")) for r in ok),
            "schema_valid_rate": (
                statistics.mean(r["schema_valid"] for r in checked) if checked else None
            ),
            "mean_latency_seconds": statistics.mean(latencies) if latencies else None,
            "median_latency_seconds": statistics.median(latencies) if latencies else None,
            "p95_latency_seconds": percentile(latencies, 0.95) if latencies else None,
            # The first call per model includes loading the weights into (V)RAM.
            "first_load_seconds": ok[0]["load_seconds"] if ok else None,
            "mean_tokens_per_second": mean_of("tokens_per_second"),
            "mean_prefill_tokens_per_second": mean_of("prefill_tokens_per_second"),
        }
    return summary


def loaded_models(base_url: str) -> list[dict]:
    """Size and VRAM share of currently loaded models (shows whether the GPU is used)."""
    try:
        models = post_json(base_url, "/api/ps", None, 30).get("models", [])
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return []
    return [
        {"name": m.get("name"), "size_bytes": m.get("size"), "vram_bytes": m.get("size_vram")}
        for m in models
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", required=True, help="z. B. http://127.0.0.1:21234")
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--prompts", type=Path, help="JSONL-Datei; ohne Angabe: synthetic")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if not 1 <= args.repeats <= 20:
        parser.error("--repeats muss zwischen 1 und 20 liegen")

    if args.prompts:
        cases, schema, validate = load_prompts(args.prompts), None, None
        suite = str(args.prompts)
    else:
        cases, schema, validate = synthetic_suite()
        suite = "synthetic (app.evaluation.model_benchmark)"

    args.output.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    gpu_usage: dict[str, list[dict]] = {}
    total = len(args.models) * len(cases) * args.repeats
    with (args.output / "results.jsonl").open("w", encoding="utf-8") as results:
        for model in args.models:
            for repeat in range(args.repeats):
                for case in cases:
                    row = run_case(
                        args.host, model, case, repeat, schema=schema, validate=validate,
                        options=DEFAULT_OPTIONS, timeout=args.timeout,
                    )  # fmt: skip
                    rows.append(row)
                    results.write(json.dumps(row, ensure_ascii=False) + "\n")
                    results.flush()
                    status = "FEHLER " + row["error"] if row["error"] else "ok"
                    print(f"[{len(rows)}/{total}] {model} {case['id']} "
                          f"{row['latency_seconds']:.1f}s {status}", flush=True)  # fmt: skip
            gpu_usage[model] = loaded_models(args.host)

    summary = {
        "suite": suite,
        "cases": len(cases),
        "repeats": args.repeats,
        "options": DEFAULT_OPTIONS,
        "models": summarize(rows),
        "loaded_models_after_run": gpu_usage,
        "note": "Zeiten stammen vom job-lokalen Ollama; inhaltliche Qualität ist nicht bewertet.",
    }
    (args.output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary["models"], ensure_ascii=False, indent=2))
    failed = sum(r["error"] is not None for r in rows)
    if failed == len(rows):
        print("Alle Aufrufe sind fehlgeschlagen.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
