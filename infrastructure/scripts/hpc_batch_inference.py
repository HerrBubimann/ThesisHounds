"""Batch inference against a job-local Ollama, vLLM or Magnitude server.

Started by hpc_ollama_batch.sh or hpc_native_batch.py inside a SLURM job.
Runs every prompt against every model, writes one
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
import math
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from functools import partial
from pathlib import Path
from uuid import uuid4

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


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Inferenz-Redirects sind gesperrt")


def post_json(
    base_url: str, path: str, payload: dict | None, timeout: float, *, api_key: str | None = None
) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key
    request = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=data,
        headers=headers,
        method="POST" if data is not None else "GET",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(request, timeout=timeout) as response:
        raw = response.read(8_000_001)
        if len(raw) > 8_000_000:
            raise ValueError("Inferenzantwort überschreitet 8 MB")
        result = json.loads(raw.decode("utf-8"))
        if not isinstance(result, dict):
            raise ValueError("Inferenzantwort muss ein JSON-Objekt sein")
        return result


def chat_request(engine: str, model: str, messages: list, schema: dict | None, options: dict):
    if engine == "ollama":
        payload = {"model": model, "messages": messages, "stream": False, "options": options}
        if model.startswith("qwen3"):
            payload["think"] = False
        if schema is not None:
            payload["format"] = schema
        return "/api/chat", payload
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "n": 1,
        "temperature": options.get("temperature", 0),
        "max_tokens": options.get("num_predict", 768),
        "cache_salt": uuid4().hex,
    }
    if engine == "vllm":
        payload["seed"] = options.get("seed", 42)
        if model.startswith("qwen3"):
            payload["chat_template_kwargs"] = {"enable_thinking": False}
    elif engine == "magnitude":
        payload.update(cache_prompt=False, store=False)
    else:
        raise ValueError(f"Unbekannte Engine: {engine}")
    if schema is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "thesishounds_output", "schema": schema, "strict": True},
        }
    prefix = "/inference/v1" if engine == "magnitude" else "/v1"
    return prefix + "/chat/completions", payload


def native_response(response: dict, model: str) -> tuple[str, bool, dict]:
    """Normalize OpenAI-compatible usage; missing engine measurements stay unknown."""
    if response.get("model") != model or len(response["choices"]) != 1:
        raise ValueError("Falsches Modell oder unerwartete Anzahl Antworten")
    choice = response["choices"][0]
    message = choice["message"]
    content = message["content"]
    if (
        not isinstance(content, str)
        or not content.strip()
        or message.get("tool_calls")
        or message.get("function_call")
        or message.get("refusal")
        or choice.get("finish_reason") not in {"stop", "length"}
    ):
        raise ValueError("Ungültige oder leere Modellantwort")
    usage = response.get("usage") or {}
    if not isinstance(usage, dict):
        raise ValueError("Usage muss ein Objekt sein")
    for key in ("prompt_tokens", "completion_tokens"):
        if key in usage and (type(usage[key]) is not int or usage[key] < 0):
            raise ValueError("Ungültige Tokenzahl")
    metrics = timing_metrics({})
    metrics.update(
        prompt_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens")
    )
    timings = response.get("timings") or {}
    for source, target in (("prompt_ms", "prompt_seconds"), ("predicted_ms", "generation_seconds")):
        value = timings.get(source)
        if value is not None:
            if type(value) not in {float, int} or not math.isfinite(value) or value < 0:
                raise ValueError("Ungültiger Zeitwert")
            metrics[target] = value / 1000
    for count, duration, rate in (
        ("prompt_tokens", "prompt_seconds", "prefill_tokens_per_second"),
        ("output_tokens", "generation_seconds", "tokens_per_second"),
    ):
        if metrics[count] is not None and metrics[duration]:
            metrics[rate] = metrics[count] / metrics[duration]
    return content, choice["finish_reason"] == "length", metrics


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
    engine: str = "ollama",
) -> dict:
    send = send or post_json
    path, payload = chat_request(engine, model, case["messages"], schema, options)
    row = {"engine": engine, "model": model, "case_id": case["id"], "repeat": repeat, "error": None}
    started = time.monotonic()
    try:
        response = send(base_url, path, payload, timeout)
        if engine == "ollama":
            content = (response.get("message") or {}).get("content", "")
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Leere oder ungültige Modellantwort")
            truncated, metrics = response.get("done_reason") == "length", timing_metrics(response)
        else:
            content, truncated, metrics = native_response(response, model)
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
    ) as exc:
        row.update(latency_seconds=time.monotonic() - started, error=f"{type(exc).__name__}: {exc}")
        return row
    row.update(latency_seconds=time.monotonic() - started, answer=content,
               truncated=truncated, **metrics)  # fmt: skip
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
            "first_load_seconds": ok[0].get("load_seconds") if ok else None,
            "mean_tokens_per_second": mean_of("tokens_per_second"),
            "mean_prefill_tokens_per_second": mean_of("prefill_tokens_per_second"),
        }
    return summary


def loaded_models(base_url: str) -> list[dict]:
    """Size and VRAM share of currently loaded models (shows whether the GPU is used)."""
    try:
        models = post_json(base_url, "/api/ps", None, 30).get("models", [])
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return []
    return [
        {"name": m.get("name"), "size_bytes": m.get("size"), "vram_bytes": m.get("size_vram")}
        for m in models
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", required=True, help="z. B. http://127.0.0.1:21234")
    parser.add_argument("--engine", choices=["ollama", "vllm", "magnitude"], default="ollama")
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--prompts", type=Path, help="JSONL-Datei; ohne Angabe: synthetic")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if not 1 <= args.repeats <= 20:
        parser.error("--repeats muss zwischen 1 und 20 liegen")
    api_key = os.environ.get("TH_HPC_API_KEY")
    send = partial(post_json, api_key=api_key) if api_key else post_json

    if args.prompts:
        cases, schema, validate = load_prompts(args.prompts), None, None
        suite = str(args.prompts)
    else:
        cases, schema, validate = synthetic_suite()
        suite = "synthetic (app.evaluation.model_benchmark)"

    args.output.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    gpu_usage: dict[str, list[dict] | None] = {}
    total = len(args.models) * len(cases) * args.repeats
    with (args.output / "results.jsonl").open("w", encoding="utf-8") as results:
        for model in args.models:
            for repeat in range(args.repeats):
                for case in cases:
                    row = run_case(
                        args.host, model, case, repeat, schema=schema, validate=validate,
                        options=DEFAULT_OPTIONS, timeout=args.timeout,
                        engine=args.engine, send=send,
                    )  # fmt: skip
                    rows.append(row)
                    results.write(json.dumps(row, ensure_ascii=False) + "\n")
                    results.flush()
                    status = (
                        "FEHLER " + row["error"]
                        if row["error"]
                        else "SCHEMAFEHLER"
                        if row.get("schema_valid") is False
                        else "ABGESCHNITTEN"
                        if row.get("truncated")
                        else "ok"
                    )
                    print(f"[{len(rows)}/{total}] {model} {case['id']} "
                          f"{row['latency_seconds']:.1f}s {status}", flush=True)  # fmt: skip
            gpu_usage[model] = loaded_models(args.host) if args.engine == "ollama" else None

    _, sample_payload = chat_request(args.engine, args.models[0], [], None, DEFAULT_OPTIONS)
    effective_options = (
        DEFAULT_OPTIONS
        if args.engine == "ollama"
        else {
            key: value
            for key, value in sample_payload.items()
            if key not in {"model", "messages", "cache_salt"}
        }
    )
    summary = {
        "engine": args.engine,
        "suite": suite,
        "cases": len(cases),
        "repeats": args.repeats,
        "options": effective_options,
        "models": summarize(rows),
        "loaded_models_after_run": gpu_usage,
        "note": "Job-lokale Inferenz; fehlende Engine-Messwerte sind null. "
        "Inhaltliche Qualität ist nicht bewertet.",
    }
    (args.output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary["models"], ensure_ascii=False, indent=2))
    failed = sum(
        r["error"] is not None or r.get("schema_valid") is False or r.get("truncated", False)
        for r in rows
    )
    if failed:
        print(
            f"{failed}/{len(rows)} Aufrufe fehlgeschlagen, schemaungültig oder abgeschnitten.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
