"""Small typed projections of the backend contract; never a second workflow engine."""

import json
from datetime import datetime
from typing import TypedDict
from zoneinfo import ZoneInfo

TERMINAL_STATES = {"FINALIZED", "CANCELLED", "FAILED"}
PROGRAMS = {
    "data_science_ai": "Data Science und KI",
    "wirtschaftsinformatik": "Wirtschaftsinformatik",
}
# Mirrors CriterionReview so the form reports limits before the backend has to reject them.
HUMAN_FIELD_LIMITS = {
    "observations": 1000,
    "rationale": 1000,
    "strengths": 600,
    "weaknesses": 600,
    "open_questions": 600,
    "references": 600,
}
HUMAN_FIELD_LABELS = {
    "judgment": "Einschätzung",
    "observations": "Beobachtungen",
    "rationale": "Begründung",
    "strengths": "Stärken",
    "weaknesses": "Kritikpunkte",
    "open_questions": "Offene Fragen",
    "references": "Fundstellen",
}
DRAFT_EXPORT_FIELDS = (
    "criterion_id",
    "assessability",
    "judgment",
    "observations",
    "strengths",
    "weaknesses",
    "rationale",
    "open_questions",
    "references",
)


class AssessmentSummary(TypedDict):
    id: str
    state: str
    work_type: str
    program: str
    cohort: str | None
    created_at: str
    updated_at: str
    document_id: str
    human_completed: bool
    ai_state: str
    ai_released: bool
    classification: str


def next_review_step(record):
    """Only public workflow states; never inspect generated content before release."""
    if record["state"] == "FINALIZED":
        return "Begutachtung abgeschlossen. Den menschlich freigegebenen Entwurf herunterladen."
    if record["state"] in {"FAILED", "CANCELLED"} or record.get("ai_state") == "FAILED":
        return "Abbruchursache prüfen. Bei Bedarf eine neue Begutachtung anlegen."
    if not record.get("human_completed"):
        return (
            "Original lesen, alle Kriterien unabhängig bearbeiten und die Erstbewertung einfrieren."
        )
    if record.get("mode") == "MANUAL_ONLY":
        return "Menschliche Schlussentscheidungen speichern und den Gutachtenentwurf prüfen."
    if not record.get("ai_released"):
        if "mode" not in record:
            return "Begutachtung öffnen und den nächsten freigegebenen Schritt prüfen."
        if record.get("ai_state") == "COMPLETED":
            return "Die unabhängigen Bewertungen ausdrücklich zum Vergleich freigeben."
        return "Den KI-Laufstatus prüfen; die Erstbewertung bleibt unveränderlich gespeichert."
    if record["state"] == "READY_FOR_FINALIZATION":
        return "Gutachtenentwurf lesen und den Abschluss ausdrücklich menschlich freigeben."
    return (
        "Originalbelege und Gegenbelege prüfen, offene Fragen klären "
        "und Schlussentscheidungen speichern."
    )


def context_issue_message(trace):
    messages = {
        "NO_RETRIEVAL_HITS": (
            "Keine passende Passage gefunden. Die Originalstelle manuell suchen; "
            "fehlende Treffer beweisen keine Abwesenheit."
        ),
        "CONTEXT_BYTE_LIMIT": (
            "Passagen überschreiten das Kontextbudget. "
            "Die erforderliche Originalstelle manuell prüfen."
        ),
        "MODEL_CONTEXT_LIMIT": (
            "Passagen wurden wegen des Modellfensters entfernt. "
            "Der Prüfschritt benötigt eine manuelle Belegprüfung."
        ),
    }
    if trace.get("extraction_incomplete"):
        return (
            "Extraktion unvollständig oder unsicher: am Original prüfen. "
            "Der betroffene Inhalt ist nicht verifizierbar."
        )
    if trace.get("empty"):
        return messages.get(
            trace.get("empty_reason"), "Kein nutzbarer Kontext. Originalbeleg manuell prüfen."
        )
    if trace.get("byte_budget_dropped_chunks") or trace.get("model_budget_dropped_chunks"):
        return (
            "Nur ein Teil des gefundenen Kontexts passte ins Budget. "
            "Weitere Originalpassagen können relevant sein."
        )
    return None


def review_failure_message(code: str | None) -> str:
    return {
        "REVIEW_TIMEOUT": "Die KI-Prüfung hat das Zeitlimit überschritten.",
        "REVIEW_RESOURCE_LIMIT": "Ein Ressourcenlimit oder Modellbudget wurde erreicht.",
        "REVIEW_POLICY_BLOCKED": "Die KI-Prüfung wurde durch die Datenschutzrichtlinie gesperrt.",
        "REVIEW_INVALID_REQUEST": "Die Anfrage zur KI-Prüfung ist ungültig oder überschreitet "
        "das Kontextbudget.",
        "REVIEW_INVALID_OUTPUT": "Die Modellantwort entspricht nicht dem erforderlichen Format.",
        "REVIEW_MODEL_ERROR": "Der lokale Modelldienst hat eine fehlerhafte Antwort geliefert.",
        "REVIEW_MODEL_UNAVAILABLE": "Der lokale Modelldienst oder das Modell ist nicht verfügbar.",
        "REVIEW_INTEGRITY_FAILED": "Die Bindung an Dokument oder Bewertungen ist ungültig.",
        "REVIEW_MULTIPLE_FAILURES": "Mehrere Teilprüfungen sind fehlgeschlagen.",
        "REVIEW_INTERNAL_ERROR": "Die KI-Prüfung ist durch einen internen Fehler abgebrochen.",
    }.get(code, "KI-Bewertung fehlgeschlagen. Modelle und Ressourcen prüfen.")


def filter_assessments(rows: list[AssessmentSummary], search: str, state: str, work_type: str):
    query = search.casefold().strip()
    return [
        r
        for r in rows
        if (
            not query
            or query
            in " ".join(
                str(r.get(k) or "") for k in ("id", "work_type", "cohort", "document_id")
            ).casefold()
        )
        and (state == "Alle" or r["state"] == state)
        and (work_type == "Alle" or r["work_type"] == work_type)
    ]


def program_label(value: str | None) -> str:
    return PROGRAMS.get(value, value or "Studiengang offen")


def document_label(document_id: str | None) -> str:
    if not document_id:
        return "Dokument nicht gewählt"
    if document_id.startswith("upload-"):
        return "Hochgeladene Test-PDF"
    return (
        "Synthetisches Testdokument"
        if document_id == "synthetic-demo"
        else "Registrierte Pilotdatei"
    )


def case_title(record) -> str:
    parts = [record.get("work_type")]
    if record.get("program"):
        parts.append(program_label(record["program"]))
    parts.append(record.get("cohort") or "Jahrgang offen")
    return " · ".join(part for part in parts if part)


def format_timestamp(value: str | None) -> str:
    """Render a backend ISO timestamp in German local time; unknown input stays visible."""
    if not value:
        return "Zeitpunkt unbekannt"
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return value
    if moment.tzinfo is None:
        return moment.strftime("%d.%m.%Y %H:%M")
    return moment.astimezone(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M")


def worklist_order(rows):
    """Active cases first, most recently changed first; no content-based ranking."""
    newest_first = sorted(rows, key=lambda r: r.get("updated_at") or "", reverse=True)
    return sorted(newest_first, key=lambda r: r["state"] in TERMINAL_STATES)


def human_review_gaps(rows):
    """List missing mandatory inputs per criterion; never fills or infers a judgment."""
    gaps = []
    for row in rows:
        missing = []
        if row.get("assessability", "APPLICABLE") == "APPLICABLE" and not row.get("judgment"):
            missing.append(HUMAN_FIELD_LABELS["judgment"])
        for field in ("observations", "rationale"):
            if not str(row.get(field) or "").strip():
                missing.append(HUMAN_FIELD_LABELS[field])
        too_long = [
            field
            for field, limit in HUMAN_FIELD_LIMITS.items()
            if len(str(row.get(field) or "")) > limit
        ]
        missing.extend(f"{HUMAN_FIELD_LABELS[field]} zu lang" for field in too_long)
        if missing:
            gaps.append((row["criterion_id"], missing))
    return gaps


def criterion_complete(row) -> bool:
    return not human_review_gaps([row])


def human_draft_export(rows) -> str:
    """Session draft in the format the existing human-review JSON import reads back."""
    return json.dumps(
        {
            "format": "thesishounds-human-review-draft",
            "status": "DRAFT_NOT_RELEASED",
            "classification": "RESTRICTED",
            "criteria": [
                {field: row.get(field) for field in DRAFT_EXPORT_FIELDS if field in row}
                for row in rows
            ],
        },
        ensure_ascii=False,
        indent=2,
    )


def dashboard_counts(rows):
    terminal = TERMINAL_STATES
    return {
        "Aktive Begutachtungen": sum(r["state"] not in terminal for r in rows),
        "Erstbewertungen offen": sum(
            not r["human_completed"] and r["state"] not in terminal for r in rows
        ),
        "Vergleiche freigegeben": sum(
            r["ai_released"] and r["state"] not in terminal for r in rows
        ),
        "Menschlich abgeschlossen": sum(r["state"] == "FINALIZED" for r in rows),
    }
