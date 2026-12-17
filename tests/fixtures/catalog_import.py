"""Synthetic assessment catalogs (PDF/DOCX) shaped like a review form. No real documents.

Criterion wording of matched entries comes from the repository's own catalog draft; all
other text, all filled-in values and all markers are invented for the tests.
"""

import base64
import io
import zipfile
from xml.sax.saxutils import escape

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

CASE_MARKER = "SYNTHETIC_CASE_REMARK_MARKER"
CATALOG_MARKER = "SYNTHETIC_CATALOG_TEXT_MARKER"

FORM_PAGES = [
    [
        "Beurteilung wissenschaftlicher Arbeiten",
        "Stand: 01.02.2030",
        "Maximal sind ueber die Abschnitte hinweg in Summe 100 Punkte zu erreichen.",
        "Von max. 100 Punkten wurden erreicht: 77",
    ],
    [
        "1. Themenerfassung und Strukturierung",
        "Pruefkriterien",
        "Bewertungstendenz",
        "\u2022 klar und eindeutig formulierte Problemstellung und Zielsetzung der Arbeit",
        "\u2022 logische, aussagekräftige Gliederung mit einer der Themenstellung angemessenen",
        "Tiefe",
        "\u2022 " + CATALOG_MARKER + " erfundenes Zusatzkriterium",
        "Bemerkungen: " + CASE_MARKER,
        "Maximale Punktzahl: 20 Erreichte Punktzahl: 15",
        "2. Synthetischer Zusatzabschnitt",
        "\u2022 Erfundenes Kriterium mit Gewicht 15 %",
        "\u2022 Erfundenes Kriterium ohne Gewicht",
        "Maximale Punktzahl: 80",
    ],
]


def pdf_pages(pages):
    """One text line per PDF line; Helvetica/WinAnsi keeps extraction deterministic."""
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
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        ops = ["BT /F1 9 Tf 14 TL 30 800 Td"]
        for line in lines:
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append("(" + escaped + ") Tj T*")
        ops.append("ET")
        stream.set_data(" ".join(ops).encode("cp1252"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def form_pdf():
    return pdf_pages(FORM_PAGES)


def _paragraph(text):
    return '<w:p><w:r><w:t xml:space="preserve">' + escape(text) + "</w:t></w:r></w:p>"


def _table(rows):
    cells = "".join(
        "<w:tr>" + "".join("<w:tc>" + _paragraph(c) + "</w:tc>" for c in row) + "</w:tr>"
        for row in rows
    )
    return "<w:tbl>" + cells + "</w:tbl>"


def docx_document(blocks, *, extra=None):
    """blocks: str for a paragraph, list of rows for a table."""
    body = "".join(_paragraph(b) if isinstance(b, str) else _table(b) for b in blocks)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
        )
        archive.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body>" + body + "</w:body></w:document>",
        )
        for name, content in (extra or {}).items():
            archive.writestr(name, content)
    return buffer.getvalue()


TABLE_CATALOG = [
    "Bewertungskatalog Stand: 03.04.2030",
    [
        ["Kriterium", "Beschreibung", "Gewichtung"],
        ["1. Themenerfassung und Strukturierung", "", "20 Punkte"],
        ["Problemstellung und Zielsetzung", "Synthetische Beschreibung A", "10 %"],
        ["Erfundene Klarheit", "", "ca. 10-20 %"],
        ["1.2 Erfundener Titel mit fremder Nummer", "Synthetische Beschreibung B", "20"],
        ["2. Synthetische Formalia", "", ""],
        ["Erfundene Zitierregel", "Synthetische Beschreibung C", ""],
    ],
]


def table_docx():
    return docx_document(TABLE_CATALOG)


def catalog_payload(data, fmt):
    return {
        "format": fmt,
        "content_base64": base64.b64encode(data).decode(),
        "synthetic_or_authorized_public_test_data": True,
    }


def reviewer_feedback(marker="SYNTHETIC_FEEDBACK_MARKER"):
    return {
        "general": "Zusammenfassung " + marker,
        "sections": [
            {"section_id": "1", "remarks": "Abschnitt eins " + marker},
            {"section_id": "4", "remarks": "Formales " + marker},
        ],
    }
