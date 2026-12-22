"""Pure frontend projections: formatting, ordering, form gaps, draft backup and print view."""

import base64
import json
from datetime import UTC, datetime
from types import SimpleNamespace

from app.assessments.human_import import extract_review
from app.assessments.schemas import HumanReviewImport

from frontend.evidence import search_hits
from frontend.report_export import draft_html
from frontend.viewmodels import (
    case_title,
    document_label,
    format_timestamp,
    human_draft_export,
    human_review_gaps,
    worklist_order,
)


def complete_row(criterion_id="literature", **changes):
    return {
        "criterion_id": criterion_id,
        "assessability": "APPLICABLE",
        "judgment": "MIXED",
        "observations": "Synthetische Beobachtung",
        "strengths": "",
        "weaknesses": "",
        "rationale": "Synthetische Begründung",
        "open_questions": "",
        "references": "S. 2",
        **changes,
    }


def test_timestamps_are_local_and_unknown_values_stay_visible():
    assert format_timestamp("2026-12-14T12:00:00+00:00") == "14.12.2026 13:00"
    assert format_timestamp("2026-07-01T08:30:00") == "01.07.2026 08:30"
    assert format_timestamp(None) == "Zeitpunkt unbekannt"
    assert format_timestamp("SYNTHETIC_UNPARSEABLE") == "SYNTHETIC_UNPARSEABLE"


def test_worklist_lists_active_cases_first_then_newest_without_content_ranking():
    rows = [
        {"id": "done", "state": "FINALIZED", "updated_at": "2026-12-14T12:00:00"},
        {"id": "old", "state": "PROFILE_SELECTED", "updated_at": "2026-12-01T12:00:00"},
        {"id": "new", "state": "READY_FOR_COMPARISON", "updated_at": "2026-12-13T12:00:00"},
        {"id": "failed", "state": "FAILED", "updated_at": "2026-12-02T12:00:00"},
    ]
    assert [r["id"] for r in worklist_order(rows)] == ["new", "old", "done", "failed"]


def test_case_labels_are_readable_and_fall_back_explicitly():
    record = {"work_type": "PA1", "program": "data_science_ai", "cohort": "DS23"}
    assert case_title(record) == "PA1 · Data Science und KI · DS23"
    assert case_title({"work_type": "BA"}) == "BA · Jahrgang offen"
    assert document_label("synthetic-demo") == "Synthetisches Testdokument"
    assert document_label("pilot-" + "a" * 64) == "Registrierte Pilotdatei"
    assert document_label(None) == "Dokument nicht gewählt"


def test_gaps_name_missing_inputs_and_never_require_a_judgment_for_non_applicable():
    assert human_review_gaps([complete_row()]) == []
    gaps = human_review_gaps(
        [
            complete_row("literature", judgment=None, rationale="  "),
            complete_row("structure", assessability="NOT_APPLICABLE", judgment="NOT_ASSESSABLE"),
            complete_row("method", observations="x" * 1001),
        ]
    )
    assert gaps == [
        ("literature", ["Einschätzung", "Begründung"]),
        ("method", ["Beobachtungen zu lang"]),
    ]


def test_draft_backup_round_trips_complete_rows_and_keeps_incomplete_rows_empty():
    exported = human_draft_export(
        [complete_row("literature"), complete_row("method", judgment=None, rationale="")]
    )
    data = json.loads(exported)
    assert data["status"] == "DRAFT_NOT_RELEASED" and data["classification"] == "RESTRICTED"
    profile = SimpleNamespace(
        criteria=[
            SimpleNamespace(id="literature", description="Literatur", required=True),
            SimpleNamespace(id="method", description="Methode", required=True),
        ]
    )
    preview = extract_review(
        HumanReviewImport(
            format="json",
            content_base64=base64.b64encode(exported.encode()).decode(),
            synthetic_or_authorized_public_test_data=True,
        ),
        profile,
    )
    mapped = {entry["criterion_id"]: entry for entry in preview["mapped"]}
    assert mapped["literature"]["form_values"]["references"] == "S. 2"
    # The existing import policy never turns an incomplete row into widget values.
    assert "form_values" not in mapped["method"] and mapped["method"]["requires_manual_completion"]
    assert preview["missing_required"] == ["method"] and not preview["model_used"]


def test_print_view_escapes_content_and_loads_nothing_external():
    html = draft_html(
        "<script>alert('x')</script>\nKriterium & Begründung",
        title="Gutachtenentwurf <PA1>",
        finalized=False,
        generated_at=datetime(2026, 12, 14, 12, 0, tzinfo=UTC),
    )
    assert "<script" not in html and "&lt;script&gt;" in html
    assert "Kriterium &amp; Begründung" in html and "Gutachtenentwurf &lt;PA1&gt;" in html
    assert "noch nicht menschlich freigegeben" in html and "14.12.2026 13:00" in html
    assert "http://" not in html and "https://" not in html
    assert "src=" not in html and "<link" not in html
    # Even a manipulated copy cannot load anything: the file pins a deny-all CSP.
    assert "content=\"default-src 'none'; style-src 'unsafe-inline'\"" in html
    assert "Menschlich freigegebener" in draft_html("Text", title="T", finalized=True)


def test_document_search_reports_every_page_and_ignores_blank_queries():
    pages = {"1": "Methode und Daten", "2": "Keine Treffer", "3": "methode, METHODE"}
    assert search_hits(pages, "Methode") == {"1": 1, "3": 2}
    assert search_hits(pages, "   ") == {}
