"""Real loopback HTTP contracts for HPC batch engines; no model downloads or GPU."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from infrastructure.scripts import hpc_batch_inference as batch


@pytest.fixture
def inference_http():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, self.headers.get("Authorization"), payload))
            if self.path not in {"/v1/chat/completions", "/inference/v1/chat/completions"}:
                self.send_error(404)
                return
            raw = json.dumps(
                {
                    "model": payload["model"],
                    "choices": [
                        {
                            "message": {"role": "assistant", "content": '{"result":"synthetic"}'},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 12, "completion_tokens": 6},
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", "https://example.invalid/should-never-be-called")
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.parametrize("engine,prefix", [("vllm", "/v1"), ("magnitude", "/inference/v1")])
def test_hpc_batch_writes_engine_results_through_real_http(
    inference_http, tmp_path, monkeypatch, engine, prefix
):
    host, requests = inference_http
    monkeypatch.setenv("TH_HPC_API_KEY", "synthetic-job-key")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("NO_PROXY", "")
    prompts = tmp_path / "prompts.jsonl"
    prompts.write_text(json.dumps({"id": "public-fixture", "prompt": "synthetic text"}) + "\n")
    output = tmp_path / "output"
    assert (
        batch.main(
            [
                "--engine",
                engine,
                "--host",
                host,
                "--models",
                "reviewed-id",
                "--prompts",
                str(prompts),
                "--output",
                str(output),
            ]
        )
        == 0
    )
    assert len(requests) == 1
    path, authorization, payload = requests[0]
    assert path == prefix + "/chat/completions" and authorization == "Bearer synthetic-job-key"
    assert payload["model"] == "reviewed-id" and payload["stream"] is False
    row = json.loads((output / "results.jsonl").read_text())
    summary = json.loads((output / "summary.json").read_text())
    assert row["engine"] == engine and row["output_tokens"] == 6
    assert summary["engine"] == engine and summary["models"]["reviewed-id"]["errors"] == 0
    assert summary["models"]["reviewed-id"]["mean_tokens_per_second"] is None


def test_batch_transport_rejects_redirects(inference_http):
    host, _ = inference_http
    with pytest.raises(ValueError, match="Redirect"):
        batch.post_json(host, "/redirect", None, 2, api_key="synthetic-job-key")
