"""Deterministic MENSCH aids: hints only, never answers (synthetic pages)."""

from types import SimpleNamespace

import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.human_aids import (
    build_human_aids,
    consent_aid,
    plagiarism_aid,
    signature_aid,
    task_statement_aid,
)

PAGES = {
    1: "Titel: Synthetische Arbeit über Datenqualität",
    9: "Ehrenwörtliche Erklärung\nIch versichere, die Arbeit selbst verfasst zu haben.",
}


@pytest.mark.parametrize(
    ("layout", "status"),
    [
        (None, "NOT_VERIFIABLE"),
        ({"image_area_by_page": {}}, "NO_IMAGE_FOUND"),
        ({"image_area_by_page": {"9": 0.02}}, "IMAGE_PRESENT"),
        ({"image_area_by_page": {"1": 0.5}}, "NO_IMAGE_FOUND"),
    ],
)
def test_signature_aid_reports_presence_only(layout, status):
    aid = signature_aid(PAGES, layout)
    assert aid["status"] == status and aid["pages"] == [9]
    assert "kein Echtheitsnachweis" in aid["note"]


def test_signature_aid_without_declaration_page():
    assert signature_aid({1: "Nur Text"}, None)["status"] == "DECLARATION_NOT_FOUND"


def test_empty_inputs_yield_no_input_not_an_answer():
    assert task_statement_aid(PAGES, "")["status"] == "NO_INPUT"
    assert consent_aid("  ", None)["status"] == "NO_INPUT"
    assert plagiarism_aid(PAGES, [])["status"] == "NO_INPUT"


def test_plagiarism_match_ignores_whitespace_and_case_but_only_locates():
    aid = plagiarism_aid(PAGES, [{"passage": "ICH  versichere,\n die Arbeit"}])
    assert aid["items"][0]["pages"] == [9] and aid["located_count"] == 1
    assert "nur den Ort" in aid["note"]


def test_build_human_aids_covers_only_mensch_questions():
    catalog = ScientificCatalog()
    document = SimpleNamespace(pages=PAGES, security_inspection={})
    data = build_human_aids(catalog, document, {}, {})
    assert data["model_calls"] == 0 and data["rule_input"] is False
    assert all(catalog.questions[a["question_id"]]["methode"] == "MENSCH" for a in data["aids"])
