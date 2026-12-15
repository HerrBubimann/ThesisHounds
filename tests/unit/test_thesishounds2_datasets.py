import pytest
from app.assessments.provenance import content_digest
from app.evaluation.datasets import DatasetManifest
from pydantic import ValidationError


def case(key, split, group):
    return {
        "id": key,
        "content_sha256": content_digest(key),
        "group_id": group,
        "split": split,
        "kind": "SYNTHETIC",
        "permission_reference": "synthetic-generator.v1",
        "labels": ["known-synthetic-label"],
    }


def test_frozen_test_data_are_rejected_for_prompt_tuning_EVAL_02():
    test = case("test-a", "TEST", "group-a")
    manifest = DatasetManifest(
        id="synthetic",
        version="v1",
        cases=[test, case("dev-a", "DEVELOPMENT", "group-b")],
        frozen_test_sha256=content_digest([test]),
    )
    assert manifest.require_use(["test-a"], purpose="EVALUATION")
    assert manifest.require_use(["dev-a"], purpose="TUNING")
    with pytest.raises(ValueError):
        manifest.require_use(["test-a"], purpose="TUNING")
    manifest.cases[0].labels = ["silently changed labels"]
    with pytest.raises(ValidationError):
        manifest.require_use(["test-a"], purpose="EVALUATION")


def test_group_and_content_leakage_across_splits_are_rejected():
    for duplicate in ["group", "content"]:
        first = case("a", "DEVELOPMENT", "group-a")
        second = case("b", "CALIBRATION", "group-b")
        key = "group_id" if duplicate == "group" else "content_sha256"
        second[key] = first[key]
        with pytest.raises(ValidationError):
            DatasetManifest(id="bad", version="v1", cases=[first, second])
