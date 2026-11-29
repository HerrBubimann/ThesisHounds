import json
import unicodedata
import warnings

import pytest
from app.security.classification import Classification
from app.security.sperrvermerk_detector import detect_sperrvermerk
from app.services.document_store import Document


@pytest.mark.parametrize(
    "level,expected",
    [
        (Classification.PUBLIC, "PUBLIC"),
        ("PUBLIC", "PUBLIC"),
        ("RESTRICTED", "RESTRICTED"),
        ("INVALID_SYNTHETIC_LABEL", "RESTRICTED"),
        (None, "RESTRICTED"),
        (42, "RESTRICTED"),
    ],
)
def test_unvalidated_document_copies_export_canonical_classifications_without_warnings(
    level, expected
):
    document = Document(document_id="synthetic", pages={1: "Synthetic test only"})
    copied = document.model_copy(update={"classification": level})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert copied.model_dump()["classification"] == expected
        assert json.loads(copied.model_dump_json())["classification"] == expected


def test_all_unicode_format_controls_still_cannot_hide_a_restriction_notice():
    controls = "".join(
        chr(code) for code in range(0x110000) if unicodedata.category(chr(code)) == "Cf"
    )
    result = detect_sperrvermerk({1: "Sperr" + controls + "vermerk"})
    assert result.detected and "sperrvermerk" in result.indicators


def test_a_later_document_change_is_scanned_without_reusing_an_old_result():
    pages = {1: "SYNTHETIC PUBLIC TEXT"}
    assert not detect_sperrvermerk(pages).detected
    pages[1] = "Sperr\u200bvermerk: SYNTHETIC TEST ONLY"
    assert detect_sperrvermerk(pages).detected
