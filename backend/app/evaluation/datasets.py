"""Dataset identity, group-separated splits and a frozen-test tuning boundary."""

from typing import Literal

from app.assessments.provenance import content_digest
from app.schemas.domain import StrictModel
from pydantic import Field, model_validator


class DatasetCase(StrictModel):
    id: str = Field(min_length=1)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    group_id: str = Field(min_length=1)
    split: Literal["DEVELOPMENT", "CALIBRATION", "TEST"]
    kind: Literal["SYNTHETIC", "APPROVED_PUBLIC"]
    permission_reference: str = Field(min_length=1)
    labels: list[str] = Field(default_factory=list)


class DatasetManifest(StrictModel):
    schema_version: Literal["evaluation-dataset.v1"] = "evaluation-dataset.v1"
    id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    cases: list[DatasetCase] = Field(min_length=1)
    frozen_test_sha256: str | None = None

    @model_validator(mode="after")
    def split_isolation(self):
        if len({c.id for c in self.cases}) != len(self.cases):
            raise ValueError("Duplicate dataset case")
        groups, hashes = {}, {}
        for case in self.cases:
            for value, mapping in ((case.group_id, groups), (case.content_sha256, hashes)):
                if value in mapping and mapping[value] != case.split:
                    raise ValueError("Group/content leakage across dataset splits")
                mapping[value] = case.split
        test = [c.model_dump() for c in self.cases if c.split == "TEST"]
        if test and self.frozen_test_sha256 != content_digest(test):
            raise ValueError("Test split must be frozen before evaluation")
        return self

    def require_use(self, case_ids, *, purpose):
        # Revalidate live contents: model_copy and nested mutations cannot bypass the boundary.
        manifest = DatasetManifest.model_validate(self.model_dump())
        if purpose not in {"TUNING", "CALIBRATION", "EVALUATION"}:
            raise ValueError("Unknown dataset purpose")
        selected = {c.id: c for c in manifest.cases}
        if not set(case_ids) <= selected.keys():
            raise ValueError("Unknown dataset case")
        allowed = {
            "TUNING": {"DEVELOPMENT"},
            "CALIBRATION": {"CALIBRATION"},
            "EVALUATION": {"TEST"},
        }[purpose]
        if any(selected[c].split not in allowed for c in case_ids):
            raise ValueError("Frozen test data cannot be used for tuning/calibration")
        return content_digest(manifest.model_dump())
