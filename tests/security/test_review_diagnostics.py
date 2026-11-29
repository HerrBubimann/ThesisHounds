import json
from unittest.mock import AsyncMock, patch
from uuid import UUID

import pytest
from app.assessments.diagnostics import ReviewErrorCode, review_failure
from app.assessments.schemas import AssessmentRequest
from app.config import Settings
from app.llm.errors import LLMError
from app.main import create_app
from fastapi.testclient import TestClient
from pydantic import ValidationError

from tests.fixtures import CONFIG
from tests.fixtures.assessments import AssessmentProvider, human_submission

RAW_ERROR = "SYNTHETIC_RAW_EXCEPTION_TOKEN"
BASE = "/api/v1/assessments"


@pytest.mark.parametrize(
    "error,code",
    [
        (TimeoutError(RAW_ERROR), ReviewErrorCode.TIMEOUT),
        (LLMError(429, RAW_ERROR), ReviewErrorCode.RESOURCE_LIMIT),
        (LLMError(403, RAW_ERROR), ReviewErrorCode.POLICY_BLOCKED),
        (LLMError(409, RAW_ERROR), ReviewErrorCode.INTEGRITY_FAILED),
        (LLMError(422, RAW_ERROR), ReviewErrorCode.INVALID_REQUEST),
        (LLMError(502, RAW_ERROR), ReviewErrorCode.MODEL_ERROR),
        (LLMError(503, RAW_ERROR), ReviewErrorCode.MODEL_UNAVAILABLE),
        (LLMError(504, RAW_ERROR), ReviewErrorCode.TIMEOUT),
        (LLMError(500, RAW_ERROR), ReviewErrorCode.INTERNAL_ERROR),
        (RuntimeError(RAW_ERROR), ReviewErrorCode.INTERNAL_ERROR),
        (
            ExceptionGroup(RAW_ERROR, [ExceptionGroup(RAW_ERROR, [TimeoutError(RAW_ERROR)])]),
            ReviewErrorCode.TIMEOUT,
        ),
        (
            ExceptionGroup(RAW_ERROR, [TimeoutError(RAW_ERROR), RuntimeError(RAW_ERROR)]),
            ReviewErrorCode.MULTIPLE_FAILURES,
        ),
    ],
)
def test_diagnostic_metadata_never_contains_exception_messages(error, code):
    first, second = review_failure(error), review_failure(error)
    assert first.code == code
    assert first.id != second.id
    assert set(first.model_dump()) == {"code", "id"}
    assert RAW_ERROR not in first.model_dump_json()


def test_validation_diagnostic_does_not_retain_rejected_input():
    with pytest.raises(ValidationError) as error:
        AssessmentRequest.model_validate({"work_type": RAW_ERROR})
    failure = review_failure(error.value)
    assert failure.code == ReviewErrorCode.INVALID_OUTPUT
    assert RAW_ERROR not in failure.model_dump_json()


@pytest.mark.parametrize(
    "error,code",
    [
        (TimeoutError(RAW_ERROR), "REVIEW_TIMEOUT"),
        (LLMError(503, RAW_ERROR), "REVIEW_MODEL_UNAVAILABLE"),
        (
            ExceptionGroup(RAW_ERROR, [TimeoutError(RAW_ERROR), RuntimeError(RAW_ERROR)]),
            "REVIEW_MULTIPLE_FAILURES",
        ),
    ],
)
def test_failed_review_exposes_only_scoped_failure_metadata(tmp_path, error, code, caplog):
    application = create_app(
        Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path)
    )
    with (
        patch("app.main.create_provider", return_value=AssessmentProvider()),
        TestClient(application) as client,
    ):
        key = client.post(
            BASE,
            json={"work_type": "PA1", "profile_id": "pa1-example", "profile_confirmed": True},
        ).json()["id"]
        path = BASE + "/" + key
        assert client.post(path + "/human-review", json=human_submission()).is_success
        service = application.state.runtime.assessments
        with patch.object(service.academic, "run_checks", AsyncMock(side_effect=error)):
            assert client.post(path + "/ai-review").status_code == 202

            async def wait():
                await service.tasks[key]

            client.portal.call(wait)
        response = client.get(path)
        status = response.json()
        assert status["state"] == "FAILED" and status["ai_state"] == "FAILED"
        assert status["failure"]["code"] == code
        assert UUID(status["failure"]["id"])
        assert set(status["failure"]) == {"code", "id"}
        assert client.get(path).json()["failure"] == status["failure"]
        assert service.records[key].audit[-1]["failure"] == status["failure"]
        exposed = response.text + json.dumps(service.records[key].audit) + caplog.text
        for marker in (RAW_ERROR, "HUMAN_PRIVATE_MARKER", "AI_EMBARGO_MARKER"):
            assert marker not in exposed
        assert "failure" not in client.get(BASE).json()[0]
        assert client.get(path + "/comparison").status_code == 409
        assert client.get(path + "/draft").status_code == 409
        assert not service.records[key].ai
        service.access.assignments[key] = frozenset({"another-reviewer"})
        assert client.get(path).status_code == 404
