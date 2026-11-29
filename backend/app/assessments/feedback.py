"""Shared projection of versioned human feedback."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.security.classification import Classification

if TYPE_CHECKING:
    from app.assessments.record import Assessment


def feedback_state(record: Assessment, finding_id: str) -> dict:
    entries = [e for e in record.finding_feedback if e["finding_id"] == finding_id]
    corrections = [e["correction"] for e in entries if e["action"] == "CORRECT"]
    return {
        "action": entries[-1]["action"] if entries else "PENDING",
        "correction": corrections[-1] if corrections else None,
        "supplements": [e["correction"] for e in entries if e["action"] == "SUPPLEMENT"],
        "classification": Classification.RESTRICTED if entries else record.document.classification,
    }
