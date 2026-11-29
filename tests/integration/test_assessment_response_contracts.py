import base64
from unittest.mock import patch

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG

BASE = "/api/v1/assessments"


def test_every_assessment_json_endpoint_declares_a_response_contract():
    application = create_app(Settings(_env_file=None, config_dir=CONFIG))
    schema = application.openapi()
    paths = {path: methods for path, methods in schema["paths"].items() if path.startswith(BASE)}
    assert paths
    for path, methods in paths.items():
        for operation in methods.values():
            successful = {
                code: response
                for code, response in operation["responses"].items()
                if code.startswith("2") and code != "204"
            }
            for response in successful.values():
                if path.endswith("/original-pdf"):
                    assert response["content"]["application/pdf"]["schema"]["format"] == "binary"
                else:
                    assert response["content"]["application/json"]["schema"], path


def test_unexpected_private_response_fields_fail_closed(tmp_path, caplog):
    application = create_app(
        Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path)
    )
    with TestClient(application) as client:
        key = client.post(
            BASE,
            json={"work_type": "PA1", "profile_id": "pa1-example", "profile_confirmed": True},
        ).json()["id"]
        path = BASE + "/" + key
        status = client.get(path).json()
        status["unexpected_private_field"] = "SYNTHETIC_RESPONSE_LEAK_CANARY"
        with patch.object(application.state.runtime.assessments, "status", return_value=status):
            response = client.get(path)
        assert response.status_code == 500
        assert "SYNTHETIC_RESPONSE_LEAK_CANARY" not in response.text + caplog.text
        assert client.get(path).is_success


def test_yaml_preview_preserves_unvalidated_parser_values_for_human_correction(tmp_path):
    application = create_app(
        Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path)
    )
    source = (
        b"criteria:\n"
        b"- criterion_id: literature\n"
        b"  observations: 2026-11-29\n"
        b"  42: SYNTHETIC_RAW_KEY\n"
        b"- criterion_id: foreign\n"
        b"  retrieved_at: 2026-11-29\n"
        b"  tags: !!set {alpha: null, beta: null}\n"
    )
    with TestClient(application) as client:
        key = client.post(
            BASE,
            json={"work_type": "PA1", "profile_id": "pa1-example", "profile_confirmed": True},
        ).json()["id"]
        path = BASE + "/" + key
        response = client.post(
            path + "/human-review/import-preview",
            json={
                "format": "yaml",
                "content_base64": base64.b64encode(source).decode(),
                "synthetic_or_authorized_public_test_data": True,
            },
        )
        assert response.is_success
        preview = response.json()
        assert preview["mapped"][0]["extracted"]["observations"] == "2026-11-29"
        assert preview["mapped"][0]["extracted"]["42"] == "SYNTHETIC_RAW_KEY"
        assert preview["mapped"][0]["requires_manual_completion"]
        assert preview["unrecognized"][0]["retrieved_at"] == "2026-11-29"
        assert sorted(preview["unrecognized"][0]["tags"]) == ["alpha", "beta"]
        assert len(preview["missing_required"]) == 3
        assert client.get(path + "/human-review/import-preview").json() == preview
        assert client.post(path + "/release", json={"confirmed": True}).status_code == 409
