"""Only allowlisted, status-bound domain codes may select a frontend message."""

import httpx
import pytest
from app.config import Settings
from app.llm.errors import APIErrorCode, LLMError
from app.main import create_app
from fastapi.testclient import TestClient

from frontend.api_client import DOMAIN_ERROR_MESSAGES, BackendError, read_response
from tests.fixtures import CONFIG

PRIVATE = "SYNTHETIC_PRIVATE_ERROR_CANARY"


@pytest.mark.parametrize("code", list(APIErrorCode))
def test_domain_codes_cross_api_and_select_only_fixed_ui_text(tmp_path, code):
    status = next(status for status, name in DOMAIN_ERROR_MESSAGES if name == code)
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))

    @app.get("/api/v1/test-error")
    async def error():
        raise LLMError(status, "Sanitized public explanation", code=code)

    with TestClient(app) as client:
        response = client.get("/api/v1/test-error")
    assert response.status_code == status and response.json()["code"] == code
    with pytest.raises(BackendError) as exc:
        read_response(httpx.Response(status, json={**response.json(), "detail": PRIVATE}))
    assert str(exc.value) == DOMAIN_ERROR_MESSAGES[(status, code)]
    assert PRIVATE not in str(exc.value)


@pytest.mark.parametrize(
    "body",
    [
        {"code": PRIVATE, "detail": PRIVATE},
        {"code": [PRIVATE], "detail": PRIVATE},
        {"code": {"private": PRIVATE}},
        {"code": None},
        {"detail": "DOCUMENT_VERSION_CHANGED"},
        [PRIVATE],
    ],
)
def test_unknown_or_malformed_codes_fall_back_without_echoing_content(body):
    with pytest.raises(BackendError) as exc:
        read_response(httpx.Response(409, json=body))
    assert str(exc.value) == "Aktion ist im aktuellen Ausführungsstatus nicht möglich."
    assert PRIVATE not in str(exc.value)


@pytest.mark.parametrize("content", [b"not JSON", b"\xff", b""])
def test_non_json_errors_keep_the_status_message(content):
    with pytest.raises(BackendError, match="aktuellen Ausführungsstatus"):
        read_response(httpx.Response(409, content=content))


def test_error_codes_are_bound_to_http_status_and_unknown_details_remain_generic():
    assert LLMError(409, "DOCUMENT_VERSION_CHANGED").code == "DOCUMENT_VERSION_CHANGED"
    assert LLMError(503, "DOCUMENT_VERSION_CHANGED").code == "HTTP_503"
    assert LLMError(409, PRIVATE).code == "HTTP_409"
    with pytest.raises(BackendError, match="nicht verfügbar"):
        read_response(
            httpx.Response(503, json={"code": "DOCUMENT_VERSION_CHANGED", "detail": PRIVATE})
        )


def test_error_body_limit_also_applies_before_domain_message_selection(monkeypatch):
    monkeypatch.setattr("frontend.api_client.MAX_BACKEND_RESPONSE_BYTES", 100)
    with pytest.raises(BackendError, match="Größenlimit"):
        read_response(httpx.Response(409, content=b"x" * 101))
