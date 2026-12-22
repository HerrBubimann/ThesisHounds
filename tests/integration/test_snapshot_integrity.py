"""PI-06: mutate one input at a time on a synthetic, released assessment."""

import json
from copy import copy, deepcopy

import pytest
from app.assessments.integrity import validate_binding
from app.assessments.provenance import content_digest
from app.llm.errors import LLMError

from tests.fixtures.assessments import assessment


@pytest.fixture(scope="module")
def released_case(tmp_path_factory):
    with assessment(tmp_path_factory.mktemp("snapshot")) as (app, _, _, key, _):
        record = app.state.runtime.assessments.records[key]
        assert record.ai_released and record.scientific_snapshot_hash
        assert record.human_snapshot and record.ai_snapshot
        validate_binding(record)
        yield record


def assert_conflict(record, detail):
    with pytest.raises(LLMError) as error:
        validate_binding(record)
    assert (error.value.status_code, error.value.detail) == (409, detail)


@pytest.mark.parametrize("field", ["human_snapshot", "ai_snapshot"])
@pytest.mark.parametrize(
    "change", ["actor", "content", "assessment_id", "origin", "document_sha256", "catalog_sha256"]
)
def test_independent_snapshot_checks_digest_live_content_and_binding(released_case, field, change):
    record = copy(released_case)
    value = json.loads(getattr(record, field))
    value[change] = "synthetic-change"
    # Isolate the live comparisons from the envelope checksum check.
    if change != "actor":
        del value["integrity_sha256"]
        value["integrity_sha256"] = content_digest(value)
    setattr(record, field, json.dumps(value))
    assert_conflict(
        record,
        "INDEPENDENT_REVIEW_INTEGRITY_FAILED"
        if change in {"actor", "content"}
        else "INDEPENDENT_REVIEW_BINDING_FAILED",
    )


@pytest.mark.parametrize(
    "field", ["scientific_review", "quality_filter", "s1_results", "s2_results"]
)
def test_scientific_snapshot_rejects_changed_projection(released_case, field):
    record = copy(released_case)
    setattr(record, field, {**getattr(record, field), "synthetic-change": True})
    assert_conflict(record, "SCIENTIFIC_SNAPSHOT_INTEGRITY_FAILED")


def test_scientific_snapshot_covers_graph_metadata(released_case):
    record = copy(released_case)
    record.evidence_graph = record.evidence_graph.model_copy(deep=True)
    record.evidence_graph.quality_report["synthetic-change"] = True
    assert_conflict(record, "SCIENTIFIC_SNAPSHOT_INTEGRITY_FAILED")


@pytest.mark.parametrize(
    "field", ["document", "profile", "mode", "academic_context", "institutional_rules"]
)
def test_confirmed_binding_rejects_changed_inputs(released_case, field):
    record = copy(released_case)
    if field == "document":
        record.document = record.document.model_copy(update={"document_id": "synthetic-change"})
    elif field == "profile":
        record.profile = record.profile.model_copy(update={"version": "synthetic-change"})
    else:
        setattr(record, field, "MANUAL_ONLY" if field == "mode" else {"synthetic-change": True})
    assert_conflict(record, "REVIEW_DOCUMENT_OR_PROFILE_CHANGED")


@pytest.mark.parametrize("change", ["content", "previous_sha256", "sequence", "binding"])
def test_ledger_checks_content_and_chain_links(released_case, change):
    record = copy(released_case)
    record.decision_ledger = deepcopy(record.decision_ledger)
    assert len(record.decision_ledger) >= 2
    entry = record.decision_ledger[-1]
    if change == "content":
        entry["content"]["review_id"] = "synthetic-change"
    else:
        entry[change] = 0 if change == "sequence" else None
        del entry["integrity_sha256"]
        entry["integrity_sha256"] = content_digest(entry)
    assert_conflict(record, "LEDGER_INTEGRITY_FAILED")
