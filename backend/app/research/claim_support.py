"""Seven-aspect source verification: existence is never claim support.

Combines already available local results; it adds no external lookup. A DOI hit or an
abstract alone cannot establish that a source supports a cited claim.
"""

from __future__ import annotations

from typing import Literal

from app.schemas.domain import StrictModel

Status = Literal["VERIFIED", "NOT_VERIFIED", "NOT_CHECKED", "FAILED"]
Level = Literal["UNVERIFIED", "METADATA", "ABSTRACT", "FULLTEXT"]


class SourceClaimVerification(StrictModel):
    exists: Status
    bibliographic_match: Status
    version_match: Status
    retraction_or_correction: Status
    content_available: Status
    claim_supported: Status
    context_considered: Status
    content_level: Level
    limited_verification: bool
    limitations: list[str]


def verify_source_claim(
    *,
    content_level: Level,
    exists: bool | None,
    bibliographic_match: bool | None = None,
    version_match: bool | None = None,
    retracted_or_corrected: bool | None = None,
    nli_label: str | None = None,
    nli_scope: Literal["ABSTRACT", "FULLTEXT"] | None = None,
) -> SourceClaimVerification:
    def flag(value, ok=True):
        return "NOT_CHECKED" if value is None else "VERIFIED" if value is ok else "FAILED"

    limitations = []
    if content_level in {"UNVERIFIED", "METADATA"}:
        limitations.append("CONTENT_NOT_AVAILABLE_CLAIM_SUPPORT_UNCHECKED")
    if content_level == "ABSTRACT":
        limitations.append("ABSTRACT_ONLY_NOT_SUFFICIENT_FOR_ALL_CLAIMS")
    support: Status = "NOT_CHECKED"
    if nli_label is not None and content_level in {"ABSTRACT", "FULLTEXT"}:
        # NLI on the available text supports a hint only; the human decides on support.
        support = "VERIFIED" if nli_label == "ENTAILMENT" else "NOT_VERIFIED"
        if nli_scope != "FULLTEXT":
            limitations.append("NLI_ON_ABSTRACT_ONLY")
    return SourceClaimVerification(
        exists=flag(exists),
        bibliographic_match=flag(bibliographic_match),
        version_match=flag(version_match),
        retraction_or_correction=flag(retracted_or_corrected, ok=False),
        content_available="VERIFIED"
        if content_level in {"ABSTRACT", "FULLTEXT"}
        else "NOT_CHECKED",
        claim_supported=support,
        context_considered="NOT_CHECKED",
        content_level=content_level,
        limited_verification=content_level != "FULLTEXT" or support == "NOT_CHECKED",
        limitations=limitations,
    )
