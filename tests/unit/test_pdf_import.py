"""Retry/cancellation races and complete exact-span preparation, with synthetic fixtures."""

import asyncio
import json
from unittest.mock import patch

import pytest
from app.services.context_management import LocalContextIndex
from app.services.document_intelligence import structure_document
from app.services.document_store import Document, main, register_pilot_pdf
from app.services.pdf_security import extract_assessment_pdf, inspect_pdf
from pypdf._page import PageObject

from tests.fixtures.pdf_import import BASE, approval, completed, import_api, multipage_pdf, upload


def test_cancel_reaps_inflight_work_retry_processes_once_and_duplicate_upload_is_idempotent(
    tmp_path,
):
    data = multipage_pdf(["SYNTHETIC_RETRY"])
    entered = None

    async def blocked(*args, **kwargs):
        nonlocal entered
        entered = True
        await asyncio.Event().wait()

    with import_api(tmp_path) as (service, client, root, _):
        with patch("app.assessments.pdf_import.extract_assessment_pdf", side_effect=blocked):
            key = upload(client, root, data)
            assert client.post(BASE + "/" + key + "/retry").status_code == 409
            cancelled = client.post(BASE + "/" + key + "/cancel")
            assert entered
            assert cancelled.status_code == 200 and cancelled.json()["state"] == "CANCELLED"
            assert service.tasks[key].done()
        assert client.post(BASE + "/" + key + "/retry").status_code == 200
        row = completed(service, client, key)
        assert row["attempt"] == 2 and row["state"] == "PREVIEW_AVAILABLE"
        assert client.post(BASE + "/" + key + "/retry").status_code == 409


def test_timeouts_are_explicit_and_retry_budget_is_bounded(tmp_path):
    async def expired(*args, **kwargs):
        raise TimeoutError("SYNTHETIC_ERROR_MUST_NOT_LEAK")

    with import_api(tmp_path) as (service, client, root, _):
        with patch("app.assessments.pdf_import.extract_assessment_pdf", side_effect=expired):
            key = upload(client, root, multipage_pdf(["SYNTHETIC_TIMEOUT"]))
            for attempt in range(1, 4):
                row = completed(service, client, key)
                assert row["error_code"] == "PDF_IMPORT_TIMEOUT" and row["state"] == "FAILED"
                assert row["attempt"] == attempt
                if attempt < 3:
                    assert client.post(BASE + "/" + key + "/retry").status_code == 200
            assert client.post(BASE + "/" + key + "/retry").status_code == 409
        assert client.delete(BASE + "/" + key).status_code == 204


def test_page_extraction_loss_is_not_verifiable_instead_of_absence():
    original = PageObject.extract_text

    def extract(page, *args, **kwargs):
        if b"SYNTHETIC_LOSS" in page.get_contents().get_data():
            raise ValueError("SYNTHETIC_INTERNAL_PARSER_FAILURE")
        return original(page, *args, **kwargs)

    with patch.object(PageObject, "extract_text", extract):
        pages, inspection = inspect_pdf(
            multipage_pdf(["SYNTHETIC_OK", "SYNTHETIC_LOSS"]), partial=True
        )
    assert "SYNTHETIC_OK" in pages[1] and pages[2] == ""
    assert inspection["page_status"] == {1: "TEXT_EXTRACTED", 2: "NOT_VERIFIABLE"}


def test_headings_and_punctuation_are_never_lost_between_original_and_chunks():
    text = (
        "...\n1 Einleitung\nSynthetic introduction.\n1.1 Methoden\nSynthetic method!\n"
        "Literaturverzeichnis\nSynthetic citation.\nAnhang\nSynthetic appendix?"
    )
    document = Document(
        document_id="synthetic-test",
        analysis_id="synthetic-case",
        pages={1: text},
        structure_version="text-structure.v2",
    )
    structure = structure_document(document)
    assert [s["title"] for s in structure.sections] == [
        "Einleitung",
        "Methoden",
        "Literaturverzeichnis",
        "Anhang",
    ]
    with LocalContextIndex(document, pseudonymize=False) as index:
        for chunk in index.chunks:
            assert chunk.text == text[chunk.start : chunk.end]
        assert "".join(c.text for c in index.chunks) == text


def test_async_adapter_cancellation_kills_and_waits_for_child():
    class Process:
        returncode = None
        stdin = None
        stdout = None
        killed = False
        waited = False

        def write(self, data):
            pass

        async def drain(self):
            pass

        def close(self):
            pass

        async def readline(self):
            raise asyncio.CancelledError()

        def kill(self):
            self.killed = True

        async def wait(self):
            self.waited = True
            self.returncode = -1

    process = Process()
    process.stdin = process.stdout = process

    async def run():
        with patch(
            "app.services.pdf_security.asyncio.create_subprocess_exec", return_value=process
        ):
            with pytest.raises(asyncio.CancelledError):
                await extract_assessment_pdf(
                    b"synthetic", max_pages=200, deadline_seconds=20, progress=lambda *args: None
                )

    asyncio.run(run())
    assert process.killed and process.waited


def test_offline_cli_approves_only_exact_bytes_and_does_not_extract_or_store_original(tmp_path):
    source, metadata, root = (
        tmp_path / "synthetic.pdf",
        tmp_path / "approval.json",
        tmp_path / "catalog",
    )
    source.write_bytes(multipage_pdf(["SYNTHETIC_OFFLINE_APPROVAL"]))
    metadata.write_text(approval().model_dump_json(), encoding="utf-8")
    args = [
        "document_store",
        str(source),
        "--store",
        str(root),
        "--approval",
        str(metadata),
        "--approve-upload-only",
    ]
    with (
        patch("sys.argv", args),
        patch("app.services.document_store.extract_pdf_subprocess") as parser,
    ):
        assert main() == 0
        parser.assert_not_called()
        assert main() == 1
    entries = list((root / "upload-approvals").glob("*.json"))
    assert len(entries) == 1 and json.loads(entries[0].read_text("utf-8"))["kind"] == "SYNTHETIC"
    assert not list(root.glob("*.pdf")) and not list(root.glob("*.json"))


def test_partial_pdfs_cannot_bypass_preview_through_the_existing_operator_registration(tmp_path):
    with pytest.raises(ValueError, match="EXTRACTION_INCOMPLETE"):
        register_pilot_pdf(
            tmp_path / "catalog", multipage_pdf(["SYNTHETIC_TEXT", None]), approval()
        )
    assert not (tmp_path / "catalog").exists()
