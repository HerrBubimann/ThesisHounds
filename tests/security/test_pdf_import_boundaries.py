"""Exact-byte ingress authorization, parser failures, ACLs, erasure and embargo integrity."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from unittest.mock import patch

import httpx
import pytest
from app.config import Settings
from app.services.document_store import approve_test_upload, require_test_upload_approval
from app.services.pdf_limits import MAX_PDF_BYTES
from app.services.pdf_security import extract_pdf_subprocess

from frontend.api_client import BackendError, request_pdf
from tests.fixtures.pdf_import import (
    BASE,
    adopt,
    approval,
    completed,
    import_api,
    multipage_pdf,
    payload,
    sized_pdf,
    upload,
)


def test_client_assertion_does_not_authorize_unregistered_pdf_and_content_never_leaks(
    tmp_path, caplog
):
    data = multipage_pdf(["SYNTHETIC_INGRESS_CANARY"])
    with import_api(tmp_path) as (service, client, _, provider):
        with patch("app.assessments.pdf_import.extract_assessment_pdf") as parser:
            result = client.post(BASE, json=payload(data))
            assert result.status_code == 403
            assert result.json()["code"] == "PDF_OPERATOR_APPROVAL_REQUIRED"
            parser.assert_not_called()
        assert not service.pdf_imports and not service.records and not provider.contexts
        assert "SYNTHETIC_INGRESS_CANARY" not in result.text + caplog.text


@pytest.mark.parametrize(
    "kind,code",
    [
        ("format", "PDF_SIGNATURE_OR_TRAILER_DENIED"),
        ("corrupt", "PDF_SECURITY_OR_PARSER_REJECTED"),
        ("encrypted", "PDF_ENCRYPTED"),
        ("active", "PDF_ACTIVE_CONTENT"),
        ("pages", "PDF_PAGE_LIMIT"),
    ],
)
def test_bad_files_fail_with_fixed_reasons_and_no_partial_success(tmp_path, kind, code, caplog):
    if kind == "format":
        data = b"SYNTHETIC_NOT_PDF"
    elif kind == "corrupt":
        data = b"%PDF-1.7\nSYNTHETIC_BROKEN_XREF\n%%EOF"
    else:
        data = multipage_pdf(
            ["SYNTHETIC_PDF_CANARY"] * (3 if kind == "pages" else 1),
            encrypted=kind == "encrypted",
            active=kind == "active",
        )
    with import_api(tmp_path, pdf_import_max_pages=2) as (service, client, root, _):
        key = upload(client, root, data)
        row = completed(service, client, key)
        assert row["state"] == "FAILED" and row["error_code"] == code, row
        assert not row["complete"] and row["preview_sha256"] is None
        assert client.get(BASE + "/" + key + "/document").status_code == 409
        assert not service.records
        assert "SYNTHETIC_PDF_CANARY" not in str(row) + caplog.text
        assert client.delete(BASE + "/" + key).status_code == 204
        assert not service.pdf_imports and not service.tasks


def test_size_encoding_and_chunked_request_boundaries_precede_state_mutation(tmp_path):
    with import_api(tmp_path, pdf_import_max_bytes=1024) as (service, client, _, _):
        response = client.post(BASE, json=payload(b"x" * 1025))
        assert response.status_code == 413 and not service.pdf_imports
        invalid = payload(b"x")
        invalid["content_base64"] = "!invalid!"
        assert client.post(BASE, json=invalid).status_code == 422
        # No Content-Length; the dedicated ingress bound must cover streaming input too.
        response = client.post(
            BASE,
            content=iter([b"x" * 9000, b"y" * 9000]),
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 413 and not service.pdf_imports
        response = client.post(
            "/api/v1/assessments",
            content=b"x" * 1_048_577,
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 413


def test_30_mb_plus_one_byte_is_rejected_before_authorization_parser_or_storage(tmp_path):
    data = sized_pdf(MAX_PDF_BYTES + 1)
    with import_api(tmp_path) as (service, client, root, _):
        with (
            patch("app.assessments.pdf_import.require_test_upload_approval") as authorization,
            patch("app.assessments.pdf_import.extract_assessment_pdf") as parser,
        ):
            response = client.post(BASE, json=payload(data))
            assert response.status_code == 413
            assert response.json()["code"] == "PDF_IMPORT_SIZE_LIMIT"
            authorization.assert_not_called()
            parser.assert_not_called()
        assert not service.pdf_imports and not root.exists()
        with pytest.raises(ValueError):
            approve_test_upload(root, data, approval())
        with patch("app.services.pdf_security.subprocess.run") as worker:
            with pytest.raises(ValueError):
                extract_pdf_subprocess(data)
            worker.assert_not_called()
    assert Settings(_env_file=None).pdf_import_max_bytes == MAX_PDF_BYTES
    with pytest.raises(ValueError):
        Settings(_env_file=None, pdf_import_max_bytes=MAX_PDF_BYTES + 1)
    with patch(
        "frontend.api_client.PinnedBackendTransport",
        return_value=httpx.MockTransport(
            lambda request: httpx.Response(
                200, headers={"Content-Type": "application/pdf"}, content=data
            )
        ),
    ):
        with pytest.raises(BackendError, match="Größenlimit"):
            request_pdf("/api/v1/assessments/synthetic-boundary/original-pdf")


def test_all_import_surfaces_require_the_same_owner_and_permissions(tmp_path):
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, multipage_pdf(["SYNTHETIC_PRIVATE_ACCESS_CANARY"]))
        row = completed(service, client, key)
        service.access.assignments[key] = frozenset({"FOREIGN_OWNER"})
        for suffix in ["", "/document", "/original-pdf"]:
            result = client.get(BASE + "/" + key + suffix)
            assert result.status_code == 404
            assert "SYNTHETIC_PRIVATE_ACCESS_CANARY" not in result.text
        for suffix in ["cancel", "retry"]:
            assert client.post(BASE + "/" + key + "/" + suffix).status_code == 404
        assert adopt(client, key, row).status_code == 404
        assert client.delete(BASE + "/" + key).status_code == 404


@pytest.mark.parametrize("change", ["text", "source", "approval", "profile", "preview"])
def test_changed_import_or_approval_never_enters_a_case(tmp_path, change):
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, multipage_pdf(["SYNTHETIC_ORIGINAL"]))
        row = completed(service, client, key)
        job = service.pdf_imports[key]
        if change == "text":
            job.document.pages[1] = "SYNTHETIC_TAMPER"
        elif change == "source":
            job.source += b"SYNTHETIC_TAMPER"
        elif change == "approval":
            (root / "upload-approvals" / (job.source_sha256 + ".json")).unlink()
        elif change == "profile":
            original = service.profiles.profiles["pa1-example"]
            service.profiles.profiles["pa1-example"] = original.model_copy(
                update={"version": "CHANGED"}
            )
        else:
            row["preview_sha256"] = "a" * 64
        assert adopt(client, key, row).status_code in {403, 409}
        assert not service.records
        # Integrity failures do not prevent authorized deletion.
        assert client.delete(BASE + "/" + key).status_code == 204


def test_retention_and_runtime_close_erase_staged_and_adopted_originals(tmp_path):
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, multipage_pdf(["SYNTHETIC_TTL"]))
        completed(service, client, key)
        job = service.pdf_imports[key]
        job.created_at -= timedelta(seconds=service.config.limits.retention_seconds + 1)
        assert client.get(BASE + "/" + key).status_code == 404
        assert key not in service.pdf_imports and key not in service.access.assignments
        assert not list((root.parent / "runtime").glob("**/*"))
        second = upload(client, root, multipage_pdf(["SYNTHETIC_CLOSE"]))
        row = completed(service, client, second)
        assert adopt(client, second, row).status_code == 200
    assert not service.records and not service.pdf_imports and not service.tasks
    # A fresh worker/runtime never claims recovered successes from metadata-only approvals.
    with import_api(tmp_path) as (fresh, client, _, _):
        assert not fresh.records and not fresh.pdf_imports
        assert client.get(BASE + "/" + second).status_code == 404


def test_false_declaration_and_changed_bytes_cannot_reuse_an_operator_approval(tmp_path):
    data = multipage_pdf(["SYNTHETIC_APPROVAL"])
    with import_api(tmp_path) as (service, client, root, _):
        approve_test_upload(root, data, approval())
        request = payload(data)
        request["synthetic_or_authorized_public_test_data"] = False
        assert client.post(BASE, json=request).status_code == 403
        request = payload(data + b"\n")
        assert client.post(BASE, json=request).status_code == 403
        request = payload(data)
        request["assessment"]["work_type"] = "BA"
        assert client.post(BASE, json=request).status_code == 422
        assert not service.pdf_imports


@pytest.mark.parametrize("change", ["delete", "acl", "parallel-adoption"])
def test_adoption_rechecks_after_io_and_concurrent_confirmation_creates_at_most_one_case(
    tmp_path, change
):
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, multipage_pdf(["SYNTHETIC_ADOPTION_RACE"]))
        row = completed(service, client, key)
        entered, resume = Event(), Event()

        def delayed(*args):
            entered.set()
            assert resume.wait(10)
            return require_test_upload_approval(*args)

        with (
            patch("app.assessments.pdf_import.require_test_upload_approval", side_effect=delayed),
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            pending = pool.submit(adopt, client, key, row)
            try:
                assert entered.wait(5)
                assert client.get("/health").status_code == 200
                if change == "delete":
                    assert client.delete(BASE + "/" + key).status_code == 204
                elif change == "acl":
                    service.access.assignments[key] = frozenset({"FOREIGN_OWNER"})
                else:
                    second = pool.submit(adopt, client, key, row)
            finally:
                resume.set()
            result = pending.result(timeout=10)
            if change == "parallel-adoption":
                other = second.result(timeout=10)
                assert result.status_code == other.status_code == 200
                assert result.json()["id"] == other.json()["id"] and len(service.records) == 1
            else:
                assert result.status_code == 404 and not service.records
