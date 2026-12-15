from datetime import UTC, date, datetime

import pytest
import yaml
from app.assessments.provenance import content_digest
from app.knowledge.reference_library import ReferenceLibrary, ReferenceVersion
from app.knowledge.registry import fingerprint
from app.knowledge.schemas import HumanApproval, SourceDocument
from pydantic import ValidationError


def reference():
    source = SourceDocument(
        id="synthetic-method",
        title="Synthetic licensed method",
        publisher="Synthetic",
        campus="Synthetic",
        faculty="Synthetic",
        programs=["synthetic"],
        work_types=["BA"],
        version="v1",
        original_url="https://example.org/synthetic",
        classification="PUBLIC",
        release="APPROVED",
        hierarchy=6,
        availability="RETRIEVED",
        sha256="a" * 64,
    )
    pages = {1: "Synthetic original source. Limitations apply."}
    return ReferenceVersion(
        id="method",
        revision="v1",
        type="METHOD",
        source=source,
        license="SYNTHETIC_TEST_ONLY",
        scope=["BA"],
        review_due=date(2027, 1, 1),
        original_pages=pages,
        original_text_sha256=content_digest(pages),
    )


def test_unapproved_or_unavailable_original_has_no_egress_SEC_06():
    ref = reference()
    library = ReferenceLibrary([ref])
    result = library.citation_context(
        "method", "v1", 1, "Synthetic", scope="BA", as_of=date(2026, 12, 12)
    )
    assert result["status"] == "NOT_VERIFIABLE" and result["external_requests"] == 0
    assert "original_text" not in result


def test_approved_original_remains_distinct_from_semantic_integrity(tmp_path):
    ref = reference()
    ref.approval = HumanApproval(
        subject_id=ref.id,
        content_sha256=fingerprint(ref),
        reviewer="SYNTHETIC_REVIEWER",
        reviewed_at=datetime.now(UTC),
        applicability_confirmed=True,
        validity_confirmed=True,
        public_provenance_confirmed=True,
    )
    (tmp_path / "reference.yaml").write_text(
        yaml.safe_dump(ref.model_dump(mode="json")), encoding="utf-8"
    )
    library = ReferenceLibrary.load(tmp_path)
    result = library.citation_context(
        "method", "v1", 1, "Limitations apply.", scope="BA", as_of=date(2026, 12, 12)
    )
    assert result["status"] == "ORIGINAL_PASSAGE_AVAILABLE"
    assert result["semantic_support"] == "UNRESOLVED"
    assert result["origin"] == "EXTERNAL_REFERENCE_NOT_THESIS_TEXT"
    for scope, when in [("PA1", date(2026, 12, 12)), ("BA", date(2027, 2, 1))]:
        assert (
            library.citation_context(
                "method", "v1", 1, "Limitations apply.", scope=scope, as_of=when
            )["status"]
            == "NOT_VERIFIABLE"
        )
    changed = ref.model_dump()
    changed["original_pages"][1] = "Changed source"
    with pytest.raises(ValidationError):
        ReferenceVersion.model_validate(changed)
