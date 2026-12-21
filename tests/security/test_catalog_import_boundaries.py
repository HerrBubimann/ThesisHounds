"""Catalog import and reviewer feedback stay on the human side of every boundary."""

import io
import json
import logging
import zipfile
from unittest.mock import patch

import pytest
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.assessments import BASE, AssessmentProvider, assessment, human_submission
from tests.fixtures.catalog_import import (
    CASE_MARKER,
    CATALOG_MARKER,
    catalog_payload,
    docx_document,
    form_pdf,
    pdf_pages,
    reviewer_feedback,
)
from tests.fixtures.pdf_import import multipage_pdf

FEEDBACK_MARKER = "SYNTHETIC_FEEDBACK_NEVER_TO_AI"


def bad_inputs():
    macro = docx_document(["1. A", "\u2022 B"], extra={"word/vbaProject.bin": b"x"})
    return [
        ("pdf", b"%PDF-1.7\nnot a pdf at all", "CATALOG_IMPORT_REJECTED"),
        ("pdf", multipage_pdf(["1. A"], encrypted=True), "CATALOG_IMPORT_REJECTED"),
        ("pdf", multipage_pdf(["1. A"], active=True), "CATALOG_IMPORT_REJECTED"),
        ("pdf", multipage_pdf([None, None]), "CATALOG_OCR_REQUIRED"),
        ("pdf", docx_document(["1. A"]), "CATALOG_IMPORT_REJECTED"),
        ("docx", b"PK\x03\x04 broken zip", "CATALOG_IMPORT_REJECTED"),
        ("docx", macro, "CATALOG_IMPORT_REJECTED"),
        ("docx", form_pdf(), "CATALOG_IMPORT_REJECTED"),
        (
            "docx",
            docx_document(["Kein Katalog " + CATALOG_MARKER]),
            "CATALOG_STRUCTURE_NOT_RECOGNIZED",
        ),
    ]


@pytest.mark.parametrize(("fmt", "data", "code"), bad_inputs())
def test_bad_catalog_files_fail_with_fixed_codes_and_no_state_or_content_leak(
    tmp_path, caplog, fmt, data, code
):
    caplog.set_level(logging.DEBUG)
    with assessment(tmp_path, release=False) as (app, client, path, key, _):
        response = client.post(path + "/catalog-import-preview", json=catalog_payload(data, fmt))
        assert response.status_code == 422
        assert response.json()["code"] == code
        assert CATALOG_MARKER not in response.text + caplog.text
        assert app.state.runtime.assessments.records[key].catalog_draft == {}
        assert client.get(path + "/catalog-import-preview").json() == {}


def test_oversized_or_undeclared_uploads_are_rejected_by_schema(tmp_path):
    with assessment(tmp_path, release=False) as (_, client, path, _, _):
        payload = catalog_payload(form_pdf(), "pdf")
        for change in (
            {"content_base64": "A" * 900_004},
            {"synthetic_or_authorized_public_test_data": False},
            {"format": "docm"},
            {"content_base64": "not base64 !!"},
        ):
            response = client.post(path + "/catalog-import-preview", json={**payload, **change})
            assert response.status_code in {413, 422}


def test_catalog_routes_require_case_access_and_writable_state(tmp_path):
    with assessment(tmp_path) as (app, client, path, key, _):
        service = app.state.runtime.assessments
        service.access.assignments[key] = frozenset({"another-person"})
        payload = catalog_payload(form_pdf(), "pdf")
        assert client.get(path + "/catalog-import-preview").status_code == 404
        assert client.post(path + "/catalog-import-preview", json=payload).status_code == 404
        assert client.delete(path + "/catalog-import-preview").status_code == 404
        edits = {"revision": 1, "entries": []}
        assert client.post(path + "/catalog-import-preview/edits", json=edits).status_code == 404


def test_feedback_and_catalog_draft_never_reach_the_independent_ai_branch(tmp_path):
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    provider = AssessmentProvider()

    with patch("app.main.create_provider", return_value=provider), TestClient(app) as client:
        key = client.post(
            BASE, json={"work_type": "PA1", "profile_confirmed": True, "profile_id": "pa1-example"}
        ).json()["id"]
        path = BASE + "/" + key
        # Human side first: feedback and a catalog draft carrying markers exist before the AI runs.
        draft = client.post(
            path + "/catalog-import-preview",
            json=catalog_payload(
                pdf_pages([["1. Themenerfassung und Strukturierung", "\u2022 " + CATALOG_MARKER]]),
                "pdf",
            ),
        )
        assert draft.is_success
        submission = {**human_submission(), "feedback": reviewer_feedback(FEEDBACK_MARKER)}
        assert client.post(path + "/human-review", json=submission).is_success
        assert client.post(path + "/ai-review").status_code == 202

        async def wait():
            await app.state.runtime.assessments.tasks[key]

        client.portal.call(wait)
        assert client.get(path).json()["ai_state"] == "COMPLETED"
        assert provider.contexts, "the mocked model must have been called"
        sent = json.dumps(provider.contexts, ensure_ascii=False)
        for marker in (FEEDBACK_MARKER, CATALOG_MARKER, CASE_MARKER, "HUMAN_PRIVATE_MARKER"):
            assert marker not in sent
        # The AI snapshot binds to the confirmed catalog, never to the draft.
        record = app.state.runtime.assessments.records[key]
        assert CATALOG_MARKER not in record.confirmed_binding + record.ai_snapshot
        assert FEEDBACK_MARKER not in record.ai_snapshot


def test_ai_side_status_and_embargoed_routes_do_not_expose_feedback(tmp_path):
    with assessment(tmp_path, release=False) as (_, client, path, _, _):
        submission = {**human_submission(), "feedback": reviewer_feedback(FEEDBACK_MARKER)}
        assert client.post(path + "/human-review", json=submission).is_success
        assert FEEDBACK_MARKER not in client.get(path).text
        assert FEEDBACK_MARKER not in client.get(BASE).text


def test_catalog_draft_is_volatile_and_not_written_to_disk(tmp_path):
    with assessment(tmp_path, release=False) as (_, client, path, _, _):
        assert client.post(
            path + "/catalog-import-preview",
            json=catalog_payload(
                pdf_pages([["1. Themenerfassung und Strukturierung", "\u2022 " + CATALOG_MARKER]]),
                "pdf",
            ),
        ).is_success
    for file in tmp_path.rglob("*"):
        if file.is_file():
            assert CATALOG_MARKER.encode() not in file.read_bytes()


def test_docx_with_external_relationship_is_only_warned_not_fetched(tmp_path):
    rels = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="r1" Type="x" Target="https://example.invalid/x" '
        'TargetMode="External"/></Relationships>'
    )
    data = docx_document(
        ["1. Themenerfassung und Strukturierung", "\u2022 Synthetisch"],
        extra={"word/_rels/document.xml.rels": rels},
    )
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert "word/_rels/document.xml.rels" in archive.namelist()
    with assessment(tmp_path, release=False) as (_, client, path, _, _):
        draft = client.post(path + "/catalog-import-preview", json=catalog_payload(data, "docx"))
        assert draft.is_success
        assert "EXTERNAL_RELATIONSHIPS_IGNORED" in draft.json()["warnings"]
