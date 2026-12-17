"""Program/cohort proposals through the real PDF import, with generated synthetic PDFs only."""

import logging

import pytest

from tests.fixtures.pdf_import import (
    BASE,
    adopt,
    completed,
    cover_pdf,
    import_api,
    upload,
)

TITLE = "SYNTHETISCHE PROJEKTARBEIT 1"
AUTHOR = "Verfasserin: SYNTHETIC_PERSON_7319"
BODY = ["1 Einleitung", "Synthetischer Fliesstext fuer den Importtest."]


def run(tmp_path, cover, *more_pages):
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, cover_pdf(cover, *(more_pages or (BODY,))))
        row = completed(service, client, key)
        document = client.get(BASE + "/" + key + "/document").json()
        return row, document


def test_unambiguous_cover(tmp_path):
    cover = [
        TITLE,
        "Studiengang: Data Science und Kuenstliche Intelligenz",
        "Studienjahrgang: DS23",
        "Kurs: WDS23A",
        AUTHOR,
        "Abgabedatum: 15.06.2026",
    ]
    row, document = run(tmp_path, cover)
    assert row["state"] == "PREVIEW_AVAILABLE"
    detection = row["study_detection"]
    assert detection["program"]["value"] == "data_science_ai"
    assert detection["cohort"]["value"] == "DS23"
    assert detection["program"]["confidence"] == detection["cohort"]["confidence"] == "HIGH"
    assert detection["submission_years"] == [2026]
    assert detection["selection_mismatch"] == []
    # The shipped PA1 candidate is bound to DS25; none exists for PA1/DS23.
    assert detection["profile_suggestion"]["status"] == "NO_PROFILE"
    assert detection["profile_suggestion"]["profile_id"] is None
    # Offsets resolve against the ACL-protected document route; the status carries no text.
    span = next(e for e in detection["cohort"]["evidence"] if e["kind"] == "EXPLICIT_COHORT")
    assert document["pages"][str(span["page"])][span["start"] : span["end"]] == "DS23"
    assert "SYNTHETIC_PERSON_7319" not in str(row)


def test_dhbw_mosbach_template_cover(tmp_path):
    cover = [
        TITLE,
        AUTHOR,
        "Matrikelnummer, Kurs        999999, MOS-DS24",
        "Abgabedatum 15.06.2026",
    ]
    row, document = run(tmp_path, cover)
    detection = row["study_detection"]
    assert (detection["program"]["value"], detection["cohort"]["value"]) == (
        "data_science_ai",
        "DS24",
    )
    assert detection["cohort"]["confidence"] == "HIGH"
    (span,) = detection["cohort"]["evidence"]
    assert document["pages"][str(span["page"])][span["start"] : span["end"]] == "MOS-DS24"
    assert "999999" not in str(row)


def test_missing_information(tmp_path):
    row, _ = run(tmp_path, [TITLE, AUTHOR, "Abgabedatum: 15.06.2026"])
    detection = row["study_detection"]
    assert detection["program"]["status"] == detection["cohort"]["status"] == "MISSING"
    assert detection["program"]["value"] is None and detection["cohort"]["value"] is None
    assert detection["cohort"]["requires_manual_selection"] is True
    assert "SUBMISSION_YEAR_IS_NOT_COHORT" in detection["cohort"]["reasons"]
    assert detection["profile_suggestion"]["status"] == "NOT_APPLICABLE"


@pytest.mark.parametrize(
    "lines",
    [
        ["Studienjahrgang: DS23", "Kurs: WDS24A", "Abgabedatum: 15.06.2026"],
        ["Jahrgang 2025", "Abgabedatum: 15.06.2024"],
    ],
)
def test_contradicting_years(tmp_path, lines):
    cover = [TITLE, "Studiengang: Data Science und Kuenstliche Intelligenz", *lines]
    row, _ = run(tmp_path, cover)
    cohort = row["study_detection"]["cohort"]
    assert cohort["status"] == "CONFLICT"
    assert cohort["value"] is None and cohort["requires_manual_selection"] is True


def test_unknown_program(tmp_path):
    row, _ = run(tmp_path, [TITLE, "Studiengang: Maschinenbau", "Jahrgang 2023"])
    detection = row["study_detection"]
    assert detection["program"]["status"] == "UNKNOWN_PROGRAM"
    assert detection["program"]["value"] is None
    assert detection["cohort"]["value"] is None
    assert detection["profile_suggestion"]["status"] == "NOT_APPLICABLE"


def test_detection_differs_from_form_selection(tmp_path):
    # The fixture form selects data_science_ai / DS23.
    cover = [TITLE, "Studiengang: Wirtschaftsinformatik", "Jahrgang: WI24"]
    row, _ = run(tmp_path, cover)
    assert row["study_detection"]["selection_mismatch"] == ["program", "cohort"]


def test_blank_title_page_is_not_verifiable(tmp_path):
    row, _ = run(tmp_path, None, ["Studiengang: Wirtschaftsinformatik", "Jahrgang 2024"])
    detection = row["study_detection"]
    assert detection["program"]["status"] == "NOT_VERIFIABLE"
    assert detection["cohort"]["status"] == "NOT_VERIFIABLE"


def test_detection_is_bound_to_preview_and_logs_no_content(tmp_path, caplog):
    cover = [TITLE, "Studiengang: Wirtschaftsinformatik", "Jahrgang 2024", AUTHOR]
    caplog.set_level(logging.DEBUG)
    with import_api(tmp_path) as (service, client, root, _):
        key = upload(client, root, cover_pdf(cover, BODY))
        row = completed(service, client, key)
        job = service.pdf_imports[key]
        assert service.import_binding(job) == row["preview_sha256"]
        # A changed proposal invalidates the confirmed preview binding.
        job.detection = job.detection.model_copy(update={"submission_years": [2099]})
        assert adopt(client, key, row).status_code == 409
    logged = "\n".join(r.getMessage() for r in caplog.records)
    for secret in ("SYNTHETIC_PERSON_7319", "Wirtschaftsinformatik", "Jahrgang"):
        assert secret not in logged
