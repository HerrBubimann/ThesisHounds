"""Generated PDF inputs and the real import API, without public/private research data."""

import base64
import io
from contextlib import contextmanager
from datetime import UTC, datetime
from unittest.mock import patch

from app.config import Settings
from app.main import create_app
from app.services.document_store import PilotApproval, approve_test_upload
from fastapi.testclient import TestClient
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    TextStringObject,
)

from tests.fixtures import CONFIG
from tests.fixtures.assessments import AssessmentProvider
from tests.fixtures.pilot import pdf_bytes

BASE = "/api/v1/assessments/pdf-imports"


def multipage_pdf(texts, *, encrypted=False, active=False):
    writer = PdfWriter()
    for text in texts:
        if text is None:
            writer.add_blank_page(width=595, height=842)
        else:
            writer.add_page(PdfReader(io.BytesIO(pdf_bytes(text))).pages[0])
    if encrypted:
        writer.encrypt("SYNTHETIC_TEST_PASSWORD")
    if active:
        writer._root_object[NameObject("/OpenAction")] = DictionaryObject(
            {
                NameObject("/S"): NameObject("/JavaScript"),
                NameObject("/JS"): TextStringObject("SYNTHETIC_NEVER_EXECUTED()"),
            }
        )
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def cover_pdf(*pages):
    """Synthetic multi-line pages; each page is a list of lines or None for a blank page."""
    writer = PdfWriter()
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
            NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
        }
    )
    for lines in pages:
        page = writer.add_blank_page(width=595, height=842)
        if lines is None:
            continue
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        ops = ["BT /F1 12 Tf 16 TL 50 780 Td"]
        for line in lines:
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append("(" + escaped + ") Tj T*")
        ops.append("ET")
        stream = DecodedStreamObject()
        stream.set_data("\n".join(ops).encode("cp1252"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def approval():
    return PilotApproval(
        kind="SYNTHETIC",
        reviewed_by="SYNTHETIC_TEST_OPERATOR",
        reviewed_at=datetime.now(UTC),
        provenance="GENERATED_TEST_INPUT_ONLY",
    )


def sized_pdf(size):
    """Valid PDF with inert comment padding before startxref; never a giant decoded object."""
    data = multipage_pdf(["SYNTHETIC_LARGE_PDF_BOUNDARY"])
    prefix, trailer = data.rsplit(b"startxref", 1)
    padding = size - len(data) - 2
    assert padding >= 0
    return prefix + b"%" + b"x" * padding + b"\nstartxref" + trailer


def payload(data, work_type="PA1", *, mode="AI_ASSISTED"):
    return {
        "assessment": {
            "profile_confirmed": True,
            "work_type": work_type,
            "profile_id": work_type.lower() + "-example",
            "program": "data_science_ai",
            "cohort": "DS23",
            "mode": mode,
        },
        "content_base64": base64.b64encode(data).decode(),
        "synthetic_or_authorized_public_test_data": True,
    }


@contextmanager
def import_api(tmp_path, **settings):
    root = tmp_path / "approved-test-material"
    app = create_app(
        Settings(
            _env_file=None,
            config_dir=CONFIG,
            document_store_dir=tmp_path / "runtime",
            pilot_document_dir=root,
            **settings,
        )
    )
    provider = AssessmentProvider()
    with patch("app.main.create_provider", return_value=provider), TestClient(app) as client:
        yield app.state.runtime.assessments, client, root, provider


def upload(client, root, data, work_type="PA1", *, mode="AI_ASSISTED"):
    approve_test_upload(root, data, approval())
    response = client.post(BASE, json=payload(data, work_type, mode=mode))
    assert response.status_code == 202, response.text
    return response.json()["id"]


def completed(service, client, key):
    async def wait():
        await service.tasks[key]

    client.portal.call(wait)
    return client.get(BASE + "/" + key).json()


def adopt(client, key, row):
    return client.post(
        BASE + "/" + key + "/adopt",
        json={"confirmed": True, "preview_sha256": row["preview_sha256"]},
    )
