"""The client allows PUT for exactly one backend route."""

import httpx
import pytest

from frontend import api_client
from frontend.api_client import BackendError, request_backend

CASE = "/api/v1/assessments/0b1c2d3e-0000-4000-8000-000000000000"
ROUTE = CASE + "/human-aids/inputs"


def test_material_form_reaches_the_backend(monkeypatch):
    seen = []

    def answer(request):
        seen.append((request.method, request.url.path, request.content))
        return httpx.Response(200, json={"stored": True})

    monkeypatch.setenv("BACKEND_URL", "http://127.0.0.1:8000")
    monkeypatch.setattr(api_client, "PinnedBackendTransport", lambda: httpx.MockTransport(answer))
    assert request_backend("PUT", ROUTE, json={"task_statement": "x"}) == {"stored": True}
    assert seen == [("PUT", ROUTE, b'{"task_statement":"x"}')]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("PUT", CASE),
        ("PUT", CASE + "/decisions"),
        ("PUT", ROUTE + "/x"),
        ("PUT", ROUTE + "\n"),
        ("PUT", "/api/v1/assessments/../profiles/human-aids/inputs"),
        ("PUT", "/api/v1/hpc/jobs"),
        ("put", ROUTE),
        ("PATCH", ROUTE),
    ],
)
def test_every_other_write_stays_refused(monkeypatch, method, path):
    def never():
        raise AssertionError("no request expected")

    monkeypatch.setenv("BACKEND_URL", "http://127.0.0.1:8000")
    monkeypatch.setattr(api_client, "PinnedBackendTransport", never)
    with pytest.raises(BackendError, match="Nicht freigegebenes"):
        request_backend(method, path, json={})
