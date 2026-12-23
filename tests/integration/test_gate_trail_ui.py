"""The released filter log is visible independently of adoption and card filters."""

from itertools import product
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from frontend.design import TONES, label


def test_text_match_only_labels_location():
    assert label("QUOTE_MATCHED") == "Textstelle lokalisiert · Inhalt ungeprüft"
    assert TONES["QUOTE_MATCHED"] != "ok"
    assert "kein DOI-Abgleich" in label("INTERNAL_SOURCE")


def test_s2_trail_keeps_every_original_as_plain_text_without_granting_adoption():
    fragments = ("<img src=x>", "![x](https://example.invalid)", ":green[OK]", "公式")
    values = [a + b for a, b in product(fragments, repeat=2)]
    changes = [
        {
            "original_finding": {
                "finding_id": str(i),
                "criterion_ids": ["method"],
                "kind": "CRITICISM",
                "description": "Original " + value,
            },
            "original_state": "GATE1_PASSED",
            "effective_state": "GATE2_STOPPED",
            "stage": "G2A",
            "outcome": "MISINTERPRETED",
            "reason_codes": ["MISINTERPRETED_QUOTE"],
            "reason": "Grund " + value,
            "timestamp": "2026-12-22T13:00:00Z",
            "model_id": "test-model",
            "model_digest": "test-digest",
            "verifier_version": "test-version",
            "primary_evidence": [{"pdf_page": 2, "quote": "Zitat " + value}],
            "counter_evidence": [{"pdf_page": 4, "quote": "Gegenstelle " + value}],
        }
        for i, value in enumerate(values)
    ]
    run = {"gate_changes": changes, "findings": [c["original_finding"] for c in changes]}
    with patch("frontend.assessment_review.request_backend", return_value=run) as backend:
        ui = AppTest.from_string(
            "from frontend.assessment_review import render_s2_review, s2_adoption_options\n"
            "assert not s2_adoption_options(render_s2_review('/case'), 'method')"
        ).run()
    backend.assert_called_once_with("GET", "/case/s2-results")
    assert not ui.exception
    assert f"{len(values)} gestoppt" in ui.expander[0].label
    assert [item.value for item in ui.code] == [
        prefix + value
        for value in values
        for prefix in ("Zitat ", "Gegenstelle ", "Original ", "Grund ")
    ]
    text = "\n".join(item.value for item in ui.text)
    for field in (
        "GATE1_PASSED",
        "GATE2_STOPPED",
        "MISINTERPRETED_QUOTE",
        "test-version",
        "test-digest",
        "2026-12-22",
        "PDF-Seite 4",
    ):
        assert text.count(field) == len(values)
    assert not ui.markdown


def test_s1_trail_is_visible_even_without_a_finding_card():
    data = {
        "gate_changes": [
            {
                "question_id": "1.1-K1",
                "pre_gate_answer": "NOT_FULFILLED",
                "post_gate_answer": "UNCLEAR",
                "reason_codes": ["S1_G2B_COUNTER_QUOTE_LOCATED"],
            }
        ]
    }
    ui = AppTest.from_string(
        "from frontend.s1_view import render_s1_cockpit\n"
        f"render_s1_cockpit('/case', {{'ai_released':True}}, lambda *args: {data!r})"
    ).run()
    ui.toggle[0].set_value(True).run()
    assert not ui.exception
    text = "\n".join(item.value for item in ui.text)
    assert all(
        term in text for term in ("1.1-K1", "nein", "unklar", "S1_G2B_COUNTER_QUOTE_LOCATED")
    )


def test_unrouted_answers_stopped_by_the_shared_filter_are_visible():
    data = {
        "question_coverage": [
            {"question_id": "4.4-K1", "answer": "FULFILLED"},
            {"question_id": "4.4-K2", "answer": "UNCLEAR"},
            {"question_id": "4.4-K3", "answer": "FULFILLED"},
        ],
        "quality_filter_gate_report": [
            {"question_id": "4.4-K1", "status": "REJECTED"},
            {"question_id": "4.4-K2", "status": "REJECTED"},
            {"question_id": "4.4-K3", "status": "PASSED"},
        ],
    }
    ui = AppTest.from_string(
        "from frontend.s1_view import render_s1_cockpit\n"
        f"render_s1_cockpit('/case', {{'ai_released':True}}, lambda *args: {data!r})"
    ).run()
    ui.toggle[0].set_value(True).run()
    assert not ui.exception
    shown = [item.value for item in ui.text if "gespeicherte Antwort" in item.value]
    assert shown == ["4.4-K1 · gespeicherte Antwort: ja"]


def test_gate1_rejections_of_layer2_are_named_with_the_original_as_plain_text():
    run = {
        "findings": [{"finding_id": "f-1", "description": "![x](https://example.invalid)"}],
        "gate1_rejections": [
            {
                "source_finding_id": "f-1",
                "reason_code": "UNKNOWN_CITATION_ID",
                "reason_detail": "<b>Quelle unbekannt</b>",
                "claimed_page": 2,
            }
        ],
    }
    with patch("frontend.assessment_review.request_backend", return_value=run):
        ui = AppTest.from_string(
            "from frontend.assessment_review import render_s2_review\nrender_s2_review('/case')"
        ).run()
    assert not ui.exception and not ui.markdown
    assert "in Gate 1 abgelehnt (1)" in ui.expander[0].label
    assert ui.text[0].value == "Befund f-1 · UNKNOWN_CITATION_ID · PDF-Seite 2"
    assert [c.value for c in ui.code] == [
        "<b>Quelle unbekannt</b>",
        "![x](https://example.invalid)",
    ]
