"""Deterministic report rendering from an already authorized assessment."""

from __future__ import annotations

from copy import deepcopy
from typing import TYPE_CHECKING

from app.assessments.comparison import finding_groups
from app.assessments.feedback import feedback_state
from app.assessments.provenance import content_digest
from app.llm.errors import LLMError

if TYPE_CHECKING:
    from app.assessments.record import Assessment


def build_report(record: Assessment, combined_result: dict, *, finalized: bool = False) -> dict:
    """Render selected human decisions without changing the record or calling a model."""
    decisions = {d["criterion_id"]: d for d in record.decisions}
    findings = {f.criterion_id: f for f in record.ai}
    # Deterministic synthesis prevents new LLM criticism appearing at finalization.
    parts = []
    duplicates = {
        key: group["id"]
        for group in finding_groups(record.document, record.ai)["groups"]
        if group["exact_duplicates"]
        for key in group["finding_ids"]
    }
    emitted = set()
    for c in record.profile.criteria:
        if c.id not in decisions:
            continue  # Optional, undecided criteria never acquire invented final content.
        decision, finding = decisions[c.id], findings.get(c.id)
        text = f"{c.id}: {decision['conclusion']}\nBegründung: {decision['rationale']}"
        selected = set(decision.get("include_finding_ids", []))
        if decision["include_ai_finding"]:
            selected.add(finding.finding_id)
        if record.mode == "MANUAL_ONLY":
            text += "\nRein menschliche Begutachtung ohne KI-Unterstützung."
        elif finding is None:
            text += "\nOptionales Kriterium ohne KI-Bearbeitung; menschliche Entscheidung."
        for value in [finding, *finding.supplemental] if finding else []:
            if value.finding_id in selected:
                feedback = feedback_state(record, value.finding_id)
                if feedback["action"] in {
                    "REJECT",
                    "NOT_RELEVANT",
                    "INSUFFICIENT_EVIDENCE",
                    "MANUAL_REVIEW_REQUIRED",
                }:
                    raise LLMError(409, "Befundfeedback vor Finalisierung klären.")
                description = feedback["correction"] or value.description
                representation = (
                    duplicates.get(value.finding_id, value.finding_id),
                    description,
                    tuple(feedback["supplements"]),
                )
                if representation in emitted:
                    text += (
                        "\nIdentischer freigegebener Befund zusammengefasst; "
                        "weitere Original-ID: " + value.finding_id
                    )
                    continue
                emitted.add(representation)
                text += (
                    f"\nFreigegebener Befund: {description}"
                    f"\nOriginalbeleg des Modellvorschlags (Seite {value.page}; "
                    f"Kapitel {value.chapter}): {value.quote}"
                    f"\nEvidenz: {value.evidence_status}; Unsicherheit: {value.uncertainty}"
                    f"\nGegenprüfung: {value.verification_status}; Konflikt: {value.conflict}"
                    f"\nTechnische Qualitätsprüfung: "
                    f"{value.quality_gate.get('status', 'NICHT_GEPRUEFT')}; "
                    "keine Garantie wissenschaftlicher Richtigkeit."
                )
                if feedback["correction"]:
                    text += "\nMenschliche Korrektur; keine automatische Evidenzbestätigung."
                for supplement in feedback["supplements"]:
                    text += "\nMenschliche Ergänzung: " + supplement
        parts.append(text)
    label = "Menschlich freigegeben" if finalized else "Gutachtenentwurf"
    academic = {d["finding_id"]: d for d in record.academic_decisions}
    for note in {n["id"]: n for n in record.reviewer_notes}.values():
        if note["include_in_draft"]:
            parts.append(
                "Freigegebene Gutachteranmerkung zu " + note["criterion_id"] + ": " + note["text"]
            )
    for decision in academic.values():
        if decision["decision"] == "ACCEPTED":
            parts.append(
                "Menschlicher Hinweis zur lokalen Prüfung "
                + decision["finding_id"]
                + ": "
                + decision["rationale"]
            )
    return {
        "label": label,
        "text": label + "\n\n" + "\n\n".join(parts),
        "combined_result": combined_result,
        "classification": record.classification,
    }


def combined_view(record):
    value = {**deepcopy(record.combined_result), "classification": record.classification}
    if record.review_bundle:
        current = record.review_bundle["document_sha256"] == content_digest(
            record.document.pages
        ) and record.review_bundle["profile_sha256"] == content_digest(record.profile.model_dump())
        value["current_document_and_profile_match"] = current
        if not current:
            value["status"] = "STALE_REQUIRES_NEW_REVIEW"
            value["execution_complete"] = False
            value["configured_checks_complete"] = False
            value["limitations"].append(
                {"check": "review_snapshot", "status": "DOCUMENT_OR_PROFILE_CHANGED"}
            )
    return value
