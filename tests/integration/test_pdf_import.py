"""Real isolated extraction, complete-page accounting and existing human-first workflow."""

import json
from unittest.mock import patch

import httpx
import pytest
from app.services.document_store import SYNTHETIC_PAGES
from app.services.pdf_limits import MAX_PDF_BYTES

from frontend.api_client import BackendError, read_response, request_pdf
from tests.fixtures.assessments import human_submission
from tests.fixtures.pdf_import import (
    BASE,
    adopt,
    completed,
    import_api,
    multipage_pdf,
    payload,
    sized_pdf,
    upload,
)


@pytest.mark.parametrize("work_type", ["PA1", "PA2", "BA"])
def test_full_pdf_enters_existing_workflow_only_after_bound_human_confirmation(tmp_path, work_type):
    data = multipage_pdf(list(SYNTHETIC_PAGES.values()))
    with import_api(tmp_path) as (service, client, root, provider):
        key = upload(client, root, data, work_type)
        row = completed(service, client, key)
        assert row["state"] == "PREVIEW_AVAILABLE", row
        assert row["complete"] and row["text_pages"] == row["total_pages"] == 3
        assert not service.records and not provider.contexts
        assert client.get(BASE + "/" + key + "/original-pdf").content == data
        assert client.post(BASE, json=payload(data, work_type)).json()["id"] == key
        assert (
            client.post(
                BASE + "/" + key + "/adopt",
                json={
                    "confirmed": False,
                    "preview_sha256": row["preview_sha256"],
                },
            ).status_code
            == 409
        )
        result = adopt(client, key, row)
        assert result.status_code == 200, result.text
        record = result.json()
        assert (
            record["work_type"] == work_type
            and record["profile"]["id"] == work_type.lower() + "-example"
        )
        assert not record["human_completed"] and not record["ai_released"]
        assert len(service.records) == 1
        path = "/api/v1/assessments/" + record["id"]
        assert adopt(client, key, row).json()["id"] == record["id"]
        assert client.get(path + "/original-pdf").content == data
        document = client.get(path + "/document").json()
        assert document["source_sha256"] == service.pdf_imports[key].source_sha256
        assert document["analysis_id"] == record["id"]
        assert not service.pdf_imports[key].source and service.pdf_imports[key].document is None
        assert client.get(BASE + "/" + key).json()["state"] == "ADOPTED"
        for endpoint in ["comparison", "scientific-evidence", "academic-checks", "report"]:
            assert client.get(path + "/" + endpoint).status_code != 200
        assert client.post(path + "/release", json={"confirmed": True}).status_code == 409
        assert client.delete(path).status_code == 204
        assert not service.records and not service.pdf_imports
        assert client.get(path + "/original-pdf").status_code == 404
        assert client.get(BASE + "/" + key + "/document").status_code == 404


def test_imported_document_preserves_independent_ai_embargo_and_page_evidence(tmp_path):
    with import_api(tmp_path) as (service, client, root, provider):
        key = upload(client, root, multipage_pdf(list(SYNTHETIC_PAGES.values())))
        row = completed(service, client, key)
        record = adopt(client, key, row).json()
        path = "/api/v1/assessments/" + record["id"]
        assert client.post(path + "/ai-review").status_code == 202

        async def wait():
            await service.tasks[record["id"]]

        client.portal.call(wait)
        assert client.get(path + "/comparison").status_code == 409
        assert client.post(path + "/human-review", json=human_submission()).status_code == 200
        assert client.get(path + "/comparison").status_code == 409
        assert client.post(path + "/release", json={"confirmed": True}).status_code == 200
        comparison = client.get(path + "/comparison")
        assert comparison.status_code == 200
        assert "HUMAN_PRIVATE_MARKER" not in json.dumps(provider.contexts)
        assert "AI_EMBARGO_MARKER" in comparison.text
        finding = service.records[record["id"]].ai[0]
        evidence = client.get(path + "/findings/" + finding.finding_id + "/evidence")
        assert evidence.status_code == 200
        assert evidence.json()["page"] == 2 and evidence.json()["matched"]
        doc = client.get(path + "/document").json()
        value = evidence.json()
        assert doc["pages"]["2"][value["source_start"] : value["source_end"]] == value["quote"]


def test_large_bachelor_pdf_has_every_page_every_chunk_and_actual_progress(tmp_path):
    texts = [
        f"{n} Synthetic chapter. " + "Synthetic evidence. " * 80 + f"END_PAGE_{n}"
        for n in range(1, 201)
    ]
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, multipage_pdf(texts), "BA")
        row = completed(service, client, key)
        assert row["state"] == "PREVIEW_AVAILABLE", row
        assert row["processed_pages"] == row["total_pages"] == row["text_pages"] == 200
        document = client.get(BASE + "/" + key + "/document").json()
        assert len(document["pages"]) == 200
        assert {chunk["page"] for chunk in row["chunks"]} == set(range(1, 201))
        for number, text in document["pages"].items():
            chunks = [c for c in row["chunks"] if c["page"] == int(number)]
            actual = "".join(text[c["start"] : c["end"]] for c in chunks)
            assert actual == text
            assert f"END_PAGE_{number}" in actual
        progress = [e["processed_pages"] for e in row["history"] if e["state"] == "EXTRACTING"]
        assert progress == list(range(201))
        assert {"VALIDATING", "QUEUED", "STRUCTURING", "PREPARING"} <= {
            e["state"] for e in row["history"]
        }
        result = adopt(client, key, row)
        assert result.status_code == 200


@pytest.mark.parametrize("texts", [[None], ["Synthetic text", None], ["Tabelle 1 Synthetic table"]])
def test_scan_partial_and_unverified_objects_stay_explicit_and_cannot_be_adopted(tmp_path, texts):
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, multipage_pdf(texts))
        row = completed(service, client, key)
        assert row["state"] == "PARTIALLY_PROCESSED", row
        assert not row["complete"] and row["processed_pages"] == len(texts)
        assert row["warnings"] and len(row["pages"]) == len(texts)
        assert adopt(client, key, row).status_code == 409
        assert not service.records
        assert client.delete(BASE + "/" + key).status_code == 204
        assert not service.pdf_imports


def test_manual_only_uploaded_document_cannot_call_ai(tmp_path):
    with import_api(tmp_path) as (service, client, root, provider):
        key = upload(client, root, multipage_pdf(["Synthetic text"]), mode="MANUAL_ONLY")
        row = completed(service, client, key)
        result = adopt(client, key, row).json()
        assert client.post("/api/v1/assessments/" + result["id"] + "/ai-review").status_code == 403
        assert not provider.contexts


def test_exactly_30_mb_crosses_ingress_worker_adoption_and_binary_preview(tmp_path):
    data = sized_pdf(MAX_PDF_BYTES)
    assert len(data) == 30_000_000
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, data, "BA")
        row = completed(service, client, key)
        assert row["state"] == "PREVIEW_AVAILABLE", row
        assert row["size_bytes"] == MAX_PDF_BYTES and row["complete"]
        assert row["processed_pages"] == row["total_pages"] == 1
        assert client.get(BASE + "/" + key + "/original-pdf").content == data
        record = adopt(client, key, row).json()
        path = "/api/v1/assessments/" + record["id"] + "/original-pdf"

        def backend(request):
            response = client.get(request.url.path)
            return httpx.Response(
                response.status_code, headers=response.headers, content=response.content
            )

        with patch(
            "frontend.api_client.PinnedBackendTransport", return_value=httpx.MockTransport(backend)
        ):
            assert request_pdf(path) == data
        # Raising the binary ceiling never raises JSON/model-response ceilings.
        with pytest.raises(BackendError, match="Größenlimit"):
            read_response(httpx.Response(200, content=b"x" * 8_000_001))
        assert client.delete("/api/v1/assessments/" + record["id"]).status_code == 204
