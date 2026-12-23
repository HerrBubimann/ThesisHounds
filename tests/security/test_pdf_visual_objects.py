"""PI-03 / PI-08: synthetic visual objects through the real PDF import worker."""

import io

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, read_object

from tests.fixtures.pdf_import import adopt, completed, import_api, multipage_pdf, upload


def visual_pdf(kind):
    writer = PdfWriter()
    writer.clone_document_from_reader(
        PdfReader(io.BytesIO(multipage_pdf(["Synthetic first page", "Synthetic second page"])))
    )
    page = writer.pages[1]
    resources = page["/Resources"]
    if kind == "inline":
        operation = b"BI /W 1 /H 1 /CS /G /BPC 8 ID \x00 EI"
    elif kind == "shading":
        resources[NameObject("/Shading")] = read_object(
            io.BytesIO(
                b"<< /S << /ShadingType 2 /ColorSpace /DeviceGray /Coords [0 0 1 1] "
                b"/Function << /FunctionType 2 /Domain [0 1] /C0 [0] /C1 [1] /N 1 >> >> >>"
            ),
            None,
        )
        operation = b"/S sh"
    else:
        obj = DecodedStreamObject()
        if kind == "form":
            spec = b"<< /Type /XObject /Subtype /Form /BBox [0 0 1 1] /Resources << >> >>"
            obj.set_data(b"0 0 1 1 re f")
        else:
            spec = (
                b"<< /Type /XObject /Subtype /Image /Width 1 /Height 1 "
                b"/ColorSpace /DeviceGray /BitsPerComponent 8 >>"
            )
            obj.set_data(b"\x00")
        obj.update(read_object(io.BytesIO(spec), None))
        resources[NameObject("/XObject")] = DictionaryObject(
            {NameObject("/X"): writer._add_object(obj)}
        )
        operation = b"" if kind == "unused" else b"/X Do"
    stream = DecodedStreamObject()
    stream.set_data(
        page.get_contents().get_data() + b"\nq 20 0 0 20 60 60 cm " + operation + b" Q\n"
    )
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


@pytest.mark.parametrize("kind", ["image", "form", "shading", "inline", "unused"])
def test_visual_object_adoption(tmp_path, kind):
    with import_api(tmp_path) as (service, client, root, provider):
        key = upload(client, root, visual_pdf(kind))
        row = completed(service, client, key)
        response = adopt(client, key, row)
        assert not provider.contexts
        if kind == "unused":
            assert row["complete"] and response.status_code == 200
            return
        assert response.status_code == 409
        assert "PDF_INCOMPLETE_ADOPTION_BLOCKED" in response.text
        assert row["state"] == "PARTIALLY_PROCESSED" and not row["complete"]
        assert "PAGE_2:VISUAL_OBJECT_NOT_VERIFIED" in row["warnings"]
        assert "PAGE_1:VISUAL_OBJECT_NOT_VERIFIED" not in row["warnings"]
        assert not service.records
