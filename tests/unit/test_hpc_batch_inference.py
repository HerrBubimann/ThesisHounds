"""HPC batch inference: prompt parsing, Ollama timing metrics, error capture, summary."""

import json
import urllib.error

import pytest

from infrastructure.scripts import hpc_batch_inference as batch


def write_lines(path, *items):
    path.write_text("\n".join(json.dumps(i) for i in items) + "\n\n", encoding="utf-8")
    return path


def test_load_prompts_supports_prompt_system_and_messages(tmp_path):
    path = write_lines(
        tmp_path / "p.jsonl",
        {"id": "a", "prompt": "Hallo", "system": "Kurz"},
        {"id": "b", "messages": [{"role": "user", "content": "x"}]},
    )
    cases = batch.load_prompts(path)
    assert cases[0]["messages"] == [
        {"role": "system", "content": "Kurz"},
        {"role": "user", "content": "Hallo"},
    ]
    assert cases[1]["messages"] == [{"role": "user", "content": "x"}]


@pytest.mark.parametrize(
    "content,error",
    [
        ("{not json", "kein gültiges JSON"),
        ('{"prompt": "x"}', "'id'"),
        ('{"id": "a"}', "'prompt' oder 'messages'"),
        ('{"id": "a", "prompt": "x"}\n{"id": "a", "prompt": "y"}', "doppelte"),
        ("\n", "keine Prompts"),
    ],
)
def test_load_prompts_rejects_bad_files(tmp_path, content, error):
    path = tmp_path / "p.jsonl"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        batch.load_prompts(path)


def test_timing_metrics_converts_nanoseconds():
    metrics = batch.timing_metrics(
        {"total_duration": 3e9, "load_duration": 1e9, "prompt_eval_count": 100,
         "prompt_eval_duration": 5e8, "eval_count": 50, "eval_duration": 1e9}
    )  # fmt: skip
    assert metrics["total_seconds"] == 3
    assert metrics["prefill_tokens_per_second"] == 200
    assert metrics["tokens_per_second"] == 50
    assert batch.timing_metrics({})["tokens_per_second"] is None


CASE = {"id": "c1", "messages": [{"role": "user", "content": "x"}]}


def test_run_case_records_answer_schema_and_payload():
    sent = {}

    def send(base_url, path, payload, timeout):
        sent.update(path=path, payload=payload)
        return {"message": {"content": '{"ok": true}'}, "eval_count": 10, "eval_duration": 1e9,
                "done_reason": "length"}  # fmt: skip

    def validate(text):
        if "ok" not in text:
            raise ValueError("bad")

    row = batch.run_case(
        "http://127.0.0.1:1", "qwen3:8b", CASE, 0, schema={"type": "object"},
        validate=validate, options={"seed": 42}, timeout=5, send=send,
    )  # fmt: skip
    assert sent["path"] == "/api/chat"
    assert sent["payload"]["format"] == {"type": "object"} and not sent["payload"]["stream"]
    assert sent["payload"]["think"] is False  # like the app's OllamaProvider for qwen3
    assert row["error"] is None and row["schema_valid"] is True and row["truncated"] is True
    assert row["tokens_per_second"] == 10


def test_run_case_captures_errors_instead_of_raising():
    def send(*_args):
        raise urllib.error.URLError("refused")

    row = batch.run_case(
        "http://x", "m", CASE, 0, schema=None, validate=None, options={}, timeout=1, send=send
    )
    assert "refused" in row["error"]


def test_invalid_schema_is_recorded_not_fatal():
    def validate(_text):
        raise ValueError("1 validation error\nmore")

    row = batch.run_case(
        "http://x", "m", CASE, 0, schema=None, validate=validate, options={}, timeout=1,
        send=lambda *_a: {"message": {"content": "nope"}},
    )  # fmt: skip
    assert row["schema_valid"] is False and row["schema_error"] == "1 validation error"


def test_summarize_per_model():
    rows = [
        {"model": "a", "error": None, "latency_seconds": 1.0, "tokens_per_second": 10,
         "load_seconds": 4.0, "schema_valid": True},
        {"model": "a", "error": None, "latency_seconds": 3.0, "tokens_per_second": 30,
         "load_seconds": 0.1, "schema_valid": False},
        {"model": "a", "error": "boom", "latency_seconds": 0.1},
    ]  # fmt: skip
    summary = batch.summarize(rows)["a"]
    assert summary["calls"] == 3 and summary["errors"] == 1
    assert summary["schema_valid_rate"] == 0.5
    assert summary["median_latency_seconds"] == 2.0
    assert summary["first_load_seconds"] == 4.0
    assert summary["mean_tokens_per_second"] == 20


def test_main_with_prompt_file_writes_results(tmp_path, monkeypatch):
    prompts = write_lines(tmp_path / "p.jsonl", {"id": "a", "prompt": "x"})

    def fake_post(base_url, path, payload, timeout):
        if path == "/api/ps":
            return {"models": [{"name": "m", "size": 5, "size_vram": 5}]}
        return {"message": {"content": "antwort"}, "eval_count": 4, "eval_duration": 2e9}

    monkeypatch.setattr(batch, "post_json", fake_post)
    out = tmp_path / "out"
    code = batch.main(
        ["--host", "http://127.0.0.1:1", "--models", "m", "--prompts", str(prompts),
         "--output", str(out)]
    )  # fmt: skip
    assert code == 0
    row = json.loads((out / "results.jsonl").read_text(encoding="utf-8"))
    assert row["answer"] == "antwort"
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["models"]["m"]["mean_tokens_per_second"] == 2
    assert summary["loaded_models_after_run"]["m"][0]["vram_bytes"] == 5


def test_main_fails_when_every_call_fails(tmp_path, monkeypatch):
    prompts = write_lines(tmp_path / "p.jsonl", {"id": "a", "prompt": "x"})

    def refuse(*_args):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(batch, "post_json", refuse)
    code = batch.main(
        ["--host", "http://x", "--models", "m", "--prompts", str(prompts),
         "--output", str(tmp_path / "o")]
    )  # fmt: skip
    assert code == 1


@pytest.mark.parametrize(
    "engine,path",
    [
        ("vllm", "/v1/chat/completions"),
        ("magnitude", "/inference/v1/chat/completions"),
    ],
)
def test_native_chat_contract_and_unavailable_measurements(engine, path):
    sent = {}

    def send(base_url, endpoint, payload, timeout):
        sent.update(endpoint=endpoint, payload=payload)
        return {
            "model": "qwen3-hpc",
            "choices": [
                {
                    "message": {"role": "assistant", "content": '{"ok": true}'},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 20, "completion_tokens": 4},
        }

    row = batch.run_case(
        "http://127.0.0.1:1",
        "qwen3-hpc",
        CASE,
        0,
        schema={"type": "object"},
        validate=json.loads,
        options=batch.DEFAULT_OPTIONS,
        timeout=1,
        send=send,
        engine=engine,
    )
    assert sent["endpoint"] == path
    assert sent["payload"]["response_format"]["json_schema"]["strict"] is True
    assert sent["payload"]["max_tokens"] == 768
    assert "options" not in sent["payload"] and "think" not in sent["payload"]
    if engine == "magnitude":
        assert sent["payload"]["cache_prompt"] is False and sent["payload"]["store"] is False
    else:
        assert sent["payload"]["chat_template_kwargs"] == {"enable_thinking": False}
    assert row["engine"] == engine and row["schema_valid"] is True
    assert row["prompt_tokens"] == 20 and row["output_tokens"] == 4
    assert row["tokens_per_second"] is None and row["load_seconds"] is None


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"model": "wrong", "choices": []},
        {"model": "m", "choices": [{"message": {"content": ""}, "finish_reason": "stop"}]},
        {
            "model": "m",
            "choices": [{"message": {"content": "ok", "tool_calls": [1]}, "finish_reason": "stop"}],
        },
        {
            "model": "m",
            "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
            "usage": {"completion_tokens": -1},
        },
    ],
)
def test_native_invalid_responses_are_recorded_as_errors(response):
    row = batch.run_case(
        "http://127.0.0.1:1",
        "m",
        CASE,
        0,
        schema=None,
        validate=None,
        options={},
        timeout=1,
        send=lambda *_: response,
        engine="vllm",
    )
    assert row["error"]


def test_magnitude_timings_are_normalized_without_inventing_load_time():
    content, truncated, metrics = batch.native_response(
        {
            "model": "m",
            "choices": [{"message": {"content": "ok"}, "finish_reason": "length"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 4},
            "timings": {"prompt_ms": 200, "predicted_ms": 500},
        },
        "m",
    )
    assert content == "ok" and truncated
    assert metrics["tokens_per_second"] == 8 and metrics["prefill_tokens_per_second"] == 50
    assert metrics["load_seconds"] is None


@pytest.mark.parametrize("failure", ["http", "schema", "truncated"])
def test_partial_batch_failure_sets_exit_code_but_keeps_all_results(tmp_path, monkeypatch, failure):
    prompts = write_lines(
        tmp_path / "p.jsonl", {"id": "a", "prompt": "x"}, {"id": "b", "prompt": "y"}
    )
    counter = []

    def send(*_args):
        counter.append(1)
        if len(counter) == 1 and failure == "http":
            raise urllib.error.URLError("unavailable")
        return {
            "model": "m",
            "choices": [
                {
                    "message": {
                        "content": "invalid"
                        if (len(counter) == 1 and failure == "schema")
                        else '{"ok":true}'
                    },
                    "finish_reason": "length"
                    if len(counter) == 1 and failure == "truncated"
                    else "stop",
                }
            ],
        }

    monkeypatch.setattr(batch, "post_json", send)
    monkeypatch.setattr(
        batch,
        "synthetic_suite",
        lambda: (batch.load_prompts(prompts), {"type": "object"}, json.loads),
    )
    out = tmp_path / "out"
    code = batch.main(
        ["--host", "http://127.0.0.1:1", "--engine", "vllm", "--models", "m", "--output", str(out)]
    )
    assert code == 1
    rows = [json.loads(line) for line in (out / "results.jsonl").read_text().splitlines()]
    assert len(rows) == 2 and rows[1]["schema_valid"]
    summary = json.loads((out / "summary.json").read_text())
    assert summary["engine"] == "vllm" and summary["loaded_models_after_run"]["m"] is None
