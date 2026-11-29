"""Slow file operations must not stall requests or bypass checks after yielding."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest.mock import patch

import pytest
from app.config import Settings
from app.main import create_app
from app.services.document_store import load_pilot_preview
from fastapi.testclient import TestClient

from tests.fixtures.assessments import AssessmentProvider
from tests.fixtures.pilot import pilot_setup

BASE = "/api/v1/assessments"
CREATE = {"work_type": "PA1", "profile_id": "pa1-example", "profile_confirmed": True}


@pytest.fixture
def pilot_api(tmp_path):
    directory, catalog, document_id = pilot_setup(tmp_path)
    app = create_app(
        Settings(
            _env_file=None,
            config_dir=directory,
            document_store_dir=tmp_path / "runtime",
            pilot_document_dir=catalog,
        )
    )
    with (
        patch("app.main.create_provider", return_value=AssessmentProvider()),
        TestClient(app) as client,
    ):
        response = client.post(BASE, json={**CREATE, "document_id": document_id})
        assert response.status_code == 201
        yield app.state.runtime.assessments, client, response.json()["id"], catalog, document_id


def test_preview_reads_the_pdf_once_and_serves_the_verified_bytes(pilot_api):
    _, client, key, catalog, document_id = pilot_api
    pdf_path = catalog / (document_id[6:] + ".pdf")
    original = Path.read_bytes
    reads = []

    def read(path):
        if path == pdf_path:
            reads.append(path)
        return original(path)

    with patch.object(Path, "read_bytes", read):
        response = client.get(f"{BASE}/{key}/original-pdf")
    assert response.status_code == 200
    assert reads == [pdf_path]
    assert response.content == original(pdf_path)


@pytest.mark.parametrize(
    "change,expected_status", [("acl", 404), ("delete", 404), ("document", 409)]
)
def test_preview_yields_to_other_requests_and_rechecks_live_state(
    pilot_api, change, expected_status
):
    service, client, key, _, _ = pilot_api
    entered, resume = Event(), Event()

    def blocked(*args):
        entered.set()
        if not resume.wait(15):
            raise TimeoutError("Synthetic file operation was not released")
        return load_pilot_preview(*args)

    with (
        patch("app.api.assessments.load_pilot_preview", side_effect=blocked),
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        pending = pool.submit(client.get, f"{BASE}/{key}/original-pdf")
        try:
            assert entered.wait(5)
            # A blocked event loop would prevent health and deletion from responding.
            assert pool.submit(client.get, "/health").result(timeout=5).status_code == 200
            assert not pending.done()
            if change == "delete":
                assert client.delete(f"{BASE}/{key}").status_code == 204
            else:

                async def mutate():
                    if change == "acl":
                        service.access.assignments[key] = frozenset({"another-reviewer"})
                    else:
                        service.records[key].document.pages[1] = "SYNTHETIC_CHANGED_DOCUMENT"

                client.portal.call(mutate)
        finally:
            resume.set()
        response = pending.result(timeout=5)
    assert response.status_code == expected_status
    assert not response.content.startswith(b"%PDF-")


def test_creation_rechecks_capacity_after_background_document_load(pilot_api):
    service, client, _, _, document_id = pilot_api
    service.config.limits = service.config.limits.model_copy(update={"max_retained_runs": 2})
    original = service._creation_document
    entered, resume = Event(), Event()

    def blocked(request, profile):
        if request.document_id == document_id:
            entered.set()
            if not resume.wait(15):
                raise TimeoutError("Synthetic file operation was not released")
        return original(request, profile)

    with (
        patch.object(service, "_creation_document", side_effect=blocked),
        ThreadPoolExecutor() as pool,
    ):
        pending = pool.submit(client.post, BASE, json={**CREATE, "document_id": document_id})
        try:
            assert entered.wait(5)
            response = pool.submit(client.post, BASE, json=CREATE).result(timeout=5)
            assert response.status_code == 201
        finally:
            resume.set()
        assert pending.result(timeout=5).status_code == 429
    assert len(service.records) == 2
    assert set(service.access.assignments) == set(service.records)


def test_catalog_file_io_yields_to_health_requests(pilot_api):
    _, client, _, _, _ = pilot_api
    entered, resume = Event(), Event()

    def blocked(_root):
        entered.set()
        if not resume.wait(15):
            raise TimeoutError("Synthetic file operation was not released")
        return []

    with (
        patch("app.api.assessments.pilot_documents", side_effect=blocked),
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        pending = pool.submit(client.get, BASE + "/pilot-documents")
        try:
            assert entered.wait(5)
            assert pool.submit(client.get, "/health").result(timeout=5).status_code == 200
        finally:
            resume.set()
        assert pending.result(timeout=5).status_code == 200
