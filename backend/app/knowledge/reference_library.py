"""Offline scientific references extend the existing source/approval registry.

No downloader, executable source path, or automatic institutional promotion is exposed.
"""

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field, model_validator

from app.knowledge.registry import fingerprint
from app.knowledge.schemas import HumanApproval, SourceDocument
from app.schemas.domain import StrictModel


class ReferenceVersion(StrictModel):
    id: str = Field(min_length=1, max_length=100)
    revision: str = Field(min_length=1, max_length=100)
    type: Literal["METHOD", "BACKGROUND", "QUALITY_STANDARD", "INSTITUTIONAL"]
    source: SourceDocument
    license: str = Field(min_length=1, max_length=300)
    scope: list[str] = Field(min_length=1)
    review_due: date
    approval: HumanApproval | None = None
    original_pages: dict[int, str] = Field(default_factory=dict)
    original_text_sha256: str | None = None

    @model_validator(mode="after")
    def original_integrity(self):
        from app.assessments.provenance import content_digest

        if self.original_pages and self.original_text_sha256 != content_digest(self.original_pages):
            raise ValueError("Reference original text hash mismatch")
        return self

    def usable(self, *, as_of):
        return bool(
            self.approval
            and self.approval.subject_id == self.id
            and self.approval.content_sha256
            == fingerprint(self.model_copy(update={"approval": None}))
            and self.approval.public_provenance_confirmed
            and self.source.classification == "PUBLIC"
            and self.review_due >= as_of
            and self.source.release == "APPROVED"
            and (not self.source.valid_from or self.source.valid_from <= as_of)
            and (not self.source.valid_until or self.source.valid_until >= as_of)
        )


class ReferenceLibrary:
    def __init__(self, references=()):
        from app.assessments.provenance import content_digest

        self.references = {
            (r.id, r.revision): ReferenceVersion.model_validate(r.model_dump()) for r in references
        }
        if len(self.references) != len(references):
            raise ValueError("Duplicate reference revision")
        self.version = content_digest([r.model_dump(mode="json") for r in self.references.values()])

    @classmethod
    def load(cls, directory):
        return cls(
            [
                ReferenceVersion.model_validate(yaml.safe_load(p.read_text("utf-8")))
                for p in sorted(Path(directory).glob("*.yaml"))
            ]
        )

    def citation_context(self, reference_id, revision, page, quote, *, scope, as_of):
        ref = self.references.get((reference_id, revision))
        result = {
            "status": "NOT_VERIFIABLE",
            "external_requests": 0,
            "reference_library_version": self.version,
            "semantic_support": "NOT_VERIFIABLE",
        }
        if not ref or not ref.usable(as_of=as_of) or scope not in ref.scope:
            return {**result, "reason": "REFERENCE_UNAVAILABLE_UNAPPROVED_OR_OUT_OF_SCOPE"}
        text = ref.original_pages.get(page, "")
        if not quote or text.count(quote) != 1:
            return {**result, "reason": "ORIGINAL_PASSAGE_NOT_EXACT_OR_AMBIGUOUS"}
        return {
            **result,
            "status": "ORIGINAL_PASSAGE_AVAILABLE",
            "reason": "OFFLINE_ORIGINAL",
            "reference_id": ref.id,
            "revision": ref.revision,
            "page": page,
            "start": text.index(quote),
            "end": text.index(quote) + len(quote),
            "original_text": text,
            "quote": quote,
            "semantic_support": "UNRESOLVED",
            "origin": "EXTERNAL_REFERENCE_NOT_THESIS_TEXT",
        }
