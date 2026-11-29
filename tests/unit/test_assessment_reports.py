import asyncio
from copy import deepcopy

import pytest
from app.assessments.provenance import content_digest
from app.assessments.schemas import (
    AssessmentRequest,
    CriterionDecision,
    HumanReviewSubmission,
)
from app.llm.errors import LLMError

from tests.fixtures.assessments import human_submission
from tests.fixtures.providers import runtime


@pytest.fixture
def manual_review(tmp_path):
    application = runtime(tmp_path)
    service = application.assessments
    key = service.create(
        AssessmentRequest(
            work_type="PA1",
            profile_id="pa1-example",
            profile_confirmed=True,
            mode="MANUAL_ONLY",
        )
    )["id"]
    service.submit_human(key, HumanReviewSubmission.model_validate(human_submission()))
    for criterion in service.records[key].profile.criteria:
        service.decide(
            key,
            CriterionDecision(
                criterion_id=criterion.id,
                include_ai_finding=False,
                conclusion="SYNTHETIC_HUMAN_CONCLUSION",
                rationale="SYNTHETIC_HUMAN_RATIONALE",
            ),
        )
    try:
        yield service, service.records[key]
    finally:
        asyncio.run(application.close())


def test_draft_is_repeatable_and_does_not_change_review_records(manual_review):
    service, record = manual_review
    before = deepcopy(record)
    first = service.draft(record.id)
    assert first == service.draft(record.id)
    assert first["label"] == "Gutachtenentwurf"
    assert "SYNTHETIC_HUMAN_CONCLUSION" in first["text"]
    assert "HUMAN_PRIVATE_MARKER" not in first["text"]
    assert record == before


def test_final_approval_hashes_exactly_the_returned_report(manual_review):
    service, record = manual_review
    draft = service.draft(record.id)
    finalized = service.finalize(record.id)
    assert finalized["label"] == "Menschlich freigegeben"
    assert finalized["text"].partition("\n")[2] == draft["text"].partition("\n")[2]
    assert record.decision_ledger[-1]["origin"] == "FINAL_HUMAN_APPROVAL"
    assert record.decision_ledger[-1]["content"]["draft_sha256"] == content_digest(
        finalized["text"]
    )
    assert service.draft(record.id) == finalized
    with pytest.raises(LLMError):
        service.finalize(record.id)


def test_failed_finalization_keeps_review_session_and_approval_open(manual_review):
    service, record = manual_review
    record.decisions.pop()
    record.active_review_session = {"at": record.created_at.isoformat(), "monotonic": 0}
    before = deepcopy(record)
    with pytest.raises(LLMError) as error:
        service.finalize(record.id)
    assert error.value.status_code == 409
    assert record == before


def test_document_changes_are_checked_again_after_rendering_a_draft(manual_review):
    service, record = manual_review
    service.draft(record.id)
    record.document.pages[1] = "SYNTHETIC_CHANGED_DOCUMENT"
    with pytest.raises(LLMError) as error:
        service.finalize(record.id)
    assert error.value.status_code == 409
    assert record.terminal is None
    assert record.decision_ledger[-1]["origin"] != "FINAL_HUMAN_APPROVAL"
