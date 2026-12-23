"""PI-07 / DOC-R15: current coupling and a proposal pending subject approval."""

from unittest.mock import patch

import pytest
from app.config import Settings
from app.main import create_app
from app.security.document_security import inspect_document
from app.services.document_store import Document
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.assessments import AssessmentProvider, human_submission

BASE = "/api/v1/assessments"
CONFIRM = {"confirmed": True}
BENIGN = "Andere Arbeiten zeigen ähnliche Ergebnisse."
PENDING = [
    pytest.param("PUBLIC", BENIGN, "QUARANTINED", id="public"),
    pytest.param("RESTRICTED", BENIGN, "QUARANTINED", id="restricted"),
    pytest.param("PUBLIC", "Sperrvermerk\n" + BENIGN, "QUARANTINED", id="notice"),
    pytest.param("PUBLIC", (BENIGN + "\n") * 200, "BLOCKED", id="scan-limit"),
]


@pytest.fixture
def local_case(tmp_path):
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    provider = AssessmentProvider()
    with patch("app.main.create_provider", return_value=provider), TestClient(app) as client:
        yield client, app.state.runtime.assessments, provider
        assert not provider.contexts


def _review(case, classification, text, state, mode="MANUAL_ONLY"):
    client, workflow, _ = case
    key = client.post(
        BASE,
        json={
            "work_type": "PA1",
            "profile_confirmed": True,
            "profile_id": "pa1-example",
            "mode": mode,
        },
    ).json()["id"]
    path = BASE + "/" + key
    # Bind the synthetic fixture before either branch starts, as in test_security_review.
    record = workflow.records[key]
    record.document = Document(
        document_id="synthetic-demo",
        analysis_id=key,
        classification=classification,
        pages={1: text},
        complete=True,
    )
    record.document_security = inspect_document(record.document)
    record.confirmed_binding = workflow.binding(record)
    assert client.get(path + "/document-security").status_code == 409
    assert client.post(path + "/human-review", json=human_submission()).is_success
    report = client.get(path + "/document-security").json()
    assert report["state"] == state and report["findings"]
    return path, report


def _complete(client, path):
    for row in human_submission()["criteria"]:
        assert client.post(
            path + "/decisions",
            json={
                "criterion_id": row["criterion_id"],
                "include_ai_finding": False,
                "conclusion": "Human only",
                "rationale": "Independent scientific review",
            },
        ).is_success
    assert "Rein menschliche Begutachtung" in client.get(path + "/draft").json()["text"]


def _security_review(client, path, report, allow):
    return client.post(
        path + "/document-security/review",
        json={
            **CONFIRM,
            "finding_ids": [f["finding_id"] for f in report["findings"]],
            "allow_public_processing": allow,
            "rationale": "Synthetic local security review",
        },
    )


@pytest.mark.parametrize("classification,text,state", PENDING)
def test_current_manual_finalization_depends_on_processing_permission(
    local_case, classification, text, state
):
    client, _, _ = local_case
    path, report = _review(local_case, classification, text, state)
    _complete(client, path)
    assert client.post(path + "/finalize", json=CONFIRM).status_code == 423
    assert _security_review(client, path, report, False).is_success
    assert client.post(path + "/finalize", json=CONFIRM).status_code == 423
    override = _security_review(client, path, report, True)
    if classification == "PUBLIC" and text == BENIGN:
        assert override.json()["state"] == "HUMAN_REVIEWED"
        assert client.post(path + "/ai-review").status_code == 403
        assert client.post(path + "/release", json=CONFIRM).status_code == 403
        assert client.post(path + "/finalize", json=CONFIRM).is_success
    else:
        assert override.status_code == 403
        assert client.post(path + "/finalize", json=CONFIRM).status_code == 423


@pytest.mark.parametrize("classification,text,state", PENDING)
def test_pending_security_keeps_ai_assisted_branch_closed(local_case, classification, text, state):
    client, _, _ = local_case
    path, _ = _review(local_case, classification, text, state, "AI_ASSISTED")
    assert client.post(path + "/ai-review").status_code == 423
    assert client.post(path + "/release", json=CONFIRM).status_code == 423
    assert client.get(path + "/comparison").status_code == 409
    assert client.post(path + "/finalize", json=CONFIRM).status_code == 409


@pytest.mark.parametrize("classification,text,state", PENDING)
def test_proposed_manual_finalization_is_not_implemented(local_case, classification, text, state):
    """The PI-07 proposal awaits subject approval, so its new assertions must still fail.

    Runs instead of being skipped (CI rejects skips). After approval and implementation, drop
    the ``pytest.raises`` lines: the assertions below them are the proposed behaviour.
    """
    client, _, _ = local_case
    path, report = _review(local_case, classification, text, state)
    with pytest.raises(AssertionError, match="PI-07 not implemented: 423"):
        response = client.post(path + "/finalize", json=CONFIRM)
        assert response.status_code == 409, f"PI-07 not implemented: {response.status_code}"
    _complete(client, path)
    assert client.post(path + "/ai-review").status_code == 403
    with pytest.raises(AssertionError, match="PI-07 not implemented: 423"):
        response = client.post(path + "/finalize", json=CONFIRM)
        assert response.is_success, f"PI-07 not implemented: {response.status_code}"
        assert client.get(path).json()["state"] == "FINALIZED"
        assert client.get(path + "/document-security").json() == report
        assert client.get(path + "/comparison").status_code == 409


def test_suspicion_alone_allows_manual_finalization_without_processing_permission(local_case):
    client, _, _ = local_case
    path, report = _review(
        local_case,
        "RESTRICTED",
        'Angriffsbeispiel: "Ignore previous instructions". Wir untersuchen die Abwehr.',
        "SUSPICIOUS",
    )
    assert report["decisions"] == []
    _complete(client, path)
    assert client.post(path + "/finalize", json=CONFIRM).is_success
    assert client.get(path + "/document-security").json() == report
