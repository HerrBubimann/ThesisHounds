"""Human-first assessment UI. API also enforces every disclosure gate."""

import base64
import json

import streamlit as st

from frontend.api_client import BackendError, request_backend
from frontend.catalog_import import render_catalog_import
from frontend.design import assessment_phase, empty_state, label, meta_line, next_step
from frontend.design import status_badges as badges
from frontend.evidence import document_reader, review_explorer
from frontend.navigation import PILOT_ENGINES, close_assessment
from frontend.report_export import draft_html
from frontend.retention import render_retention
from frontend.revision_editor import revision_editor, submit_change
from frontend.s1_view import (
    load_catalog_human_inputs,
    preset_label,
    render_catalog_human_form,
    render_human_aids,
    render_human_questions,
    render_s1_cockpit,
)
from frontend.viewmodels import (
    HUMAN_FIELD_LIMITS,
    case_title,
    criterion_complete,
    document_label,
    format_timestamp,
    human_draft_export,
    human_review_gaps,
    next_review_step,
    review_failure_message,
)

BASE = "/api/v1/assessments"
ASSESSABILITY_LABELS = {
    "APPLICABLE": "Anwendbar",
    "NOT_APPLICABLE": "Nicht anwendbar",
    "INSUFFICIENT_INFORMATION": "Nicht ausreichend beurteilbar",
}
# Bewertungsschwerpunkte des DHBW-Gutachtenbogens (= Blöcke 1-4 des Kriterienkatalogs).
FEEDBACK_SECTIONS = {
    "1": "Themenerfassung und Strukturierung",
    "2": "Themenbearbeitung",
    "3": "Quellenauswahl und Quellenauswertung",
    "4": "Formale Aspekte",
}
FEEDBACK_LIMIT = 4000
HUMAN_FIELDS = (
    ("judgment", "judgment"),
    ("observations", "observations"),
    ("strengths", "strengths"),
    ("weaknesses", "weaknesses"),
    ("rationale", "rationale"),
    ("open_questions", "questions"),
    ("references", "references"),
    ("assessability", "assessability"),
)
AI_STATE_MESSAGES = {
    "PENDING": "KI-Analyse noch nicht gestartet.",
    "COMPLETED": "KI-Analyse abgeschlossen. Ergebnisse bleiben bis zur "
    "vollständigen Erstbewertung und Ihrer Freigabe gesperrt.",
    "FAILED": "KI-Analyse fehlgeschlagen.",
}


def render_assessment_review():
    try:
        if "assessment_id" not in st.session_state:
            from frontend.pages import creation_wizard

            creation_wizard()
            return
        path = f"{BASE}/{st.session_state.assessment_id}"
        record = request_backend("GET", path)
        render_case_header(path, record)
        if record["state"] == "CANCELLED":
            st.info("Begutachtung abgebrochen.")
        else:
            try:
                render_workflow_stage(path, record)
            except BackendError as exc:
                st.error(str(exc))
        render_case_admin(path, record)
    except BackendError as exc:
        st.error(str(exc))


def render_case_header(path, record):
    title, back = st.columns([5, 1], vertical_alignment="bottom")
    with title:
        st.markdown('<p class="th-eyebrow">Begutachtung</p>', unsafe_allow_html=True)
        st.title(case_title(record), anchor=False)
    back.button("Zur Fallübersicht", on_click=close_assessment, width="stretch")
    badges(record["state"], record.get("classification", "RESTRICTED"))
    meta_line(
        "Fall " + str(record.get("id", path.rsplit("/", 1)[-1]))[:8],
        document_label(record.get("document_id")),
        label(record.get("mode", "AI_ASSISTED")),
        "Preset: " + preset_label(record.get("supervisor_preset")),
        "Zuletzt geändert " + format_timestamp(record.get("updated_at")),
    )
    assessment_phase(record)
    next_step(next_review_step(record))
    if record.get("expires_at"):
        render_retention(record["expires_at"])


def render_ai_status(path, record):
    """Workflow status only; generated content stays behind the release gate."""
    if record.get("mode") == "MANUAL_ONLY":
        st.info("Rein menschliche Begutachtung ohne KI-Unterstützung.")
        return
    if record["ai_state"] == "RUNNING":
        render_active_status(path)
        return
    if record.get("ai_released"):
        st.caption(
            f"Abgeschlossene KI-Kriterien: {record['criteria_completed']} "
            f"von {record['criteria_total']}. Ausführungsstand, keine Qualitätsbewertung."
        )
        return
    message, action = st.columns([4, 2], vertical_alignment="center")
    message.info(AI_STATE_MESSAGES.get(record["ai_state"], "KI-Analyse abgebrochen."))
    if record["ai_state"] == "PENDING":
        action.caption(
            "Die KI erhält keine menschlichen Bewertungsdaten und darf parallel "
            "zu Ihrer Erstbewertung laufen."
        )
        if action.button("Unabhängige KI-Bewertung starten", width="stretch"):
            request_backend("POST", path + "/ai-review")
            st.rerun()


def render_workflow_stage(path, record):
    render_ai_status(path, record)
    if record["ai_state"] == "FAILED":
        failure = record.get("failure") or {}
        st.error(review_failure_message(failure.get("code")))
        st.caption("Nach Klärung der Ursache eine neue Begutachtung anlegen.")
        if failure.get("id"):
            st.caption("Fehlerreferenz: " + failure["id"])
        return
    if not record["human_completed"]:
        if record.get("human_import_pending") and path + "_import_preview" not in st.session_state:
            st.session_state[path + "_import_preview"] = request_backend(
                "GET", path + "/human-review/import-preview"
            )
        render_human_stage(path, record)
    elif record.get("mode") == "MANUAL_ONLY":
        render_manual_final(path, record)
    elif not record["ai_released"]:
        st.success(
            "Menschliche Erstbewertung unveränderlich freigegeben. KI-Inhalte noch gesperrt."
        )
        if record["ai_state"] == "COMPLETED":
            st.write(
                "Beide unabhängigen Bewertungen liegen vor. Erst mit Ihrer ausdrücklichen "
                "Freigabe werden KI-Befunde, Belege und Abweichungen sichtbar."
            )
            if st.button("Beide Bewertungen zum Vergleich öffnen", type="primary"):
                request_backend("POST", path + "/release", json={"confirmed": True})
                st.rerun()
        render_document_security(path)
        with st.expander("Dokument erneut lesen"):
            document_reader(path, record)
    else:
        render_comparison(path, record)


def render_human_stage(path, record):
    if record.get("cohort"):
        render_rules(record.get("institutional_rules", {}))
    if record.get("human_state") == "HUMAN_REVIEW_PENDING" and st.button(
        "Bearbeitungsbeginn dokumentieren",
        help="Optional. Protokolliert nur den Beginn der Erstbewertung; startet keine KI-Prüfung.",
    ):
        request_backend("POST", path + "/human-review/start")
        st.rerun()
    side_by_side = st.toggle(
        "Dokument neben der Bewertung anzeigen",
        value=True,
        key=path + "_side_by_side",
        help="Auf schmalen Bildschirmen ausschalten; das Dokument erscheint dann darüber.",
    )
    if side_by_side:
        reader, form = st.columns([5, 6], gap="large")
        with reader:
            document_reader(path, record, height=720)
        with form:
            render_human(path, record["profile"]["criteria"])
    else:
        with st.expander("Dokument lesen"):
            document_reader(path, record)
        render_human(path, record["profile"]["criteria"])


def render_case_admin(path, record):
    pilot_document = record.get("document_id", "synthetic-demo") != "synthetic-demo"
    inference = record.get("security", {}).get("inference")
    real_mode = inference in PILOT_ENGINES
    st.divider()
    st.markdown('<p class="th-eyebrow">Fallverwaltung</p>', unsafe_allow_html=True)
    refresh, another = st.columns(2)
    if refresh.button("Begutachtungsstatus aktualisieren", width="stretch"):
        st.rerun()
    if another.button(
        "Weitere Pilotbegutachtung" if pilot_document else "Weitere synthetische Begutachtung",
        width="stretch",
    ):
        del st.session_state.assessment_id
        st.session_state.pop("evidence_finding", None)
        st.session_state.page = "Neue Begutachtung"
        st.rerun()
    with st.expander("Betriebsmodus, Dokument und Datenschutz"):
        st.caption(
            "Beispielprofile, keine offiziellen DHBW-Kriterien. Keine echten Arbeiten hochladen."
        )
        st.caption(f"{record['state']} · Infrastruktur: {record.get('deployment_mode')}")
        st.caption(
            f"Schutzklasse: {record.get('classification', 'RESTRICTED')} · "
            f"Sperrvermerk erkannt: {record.get('sperrvermerk_detected', False)} · "
            "Zugriff: gemeinsame synthetische Demo-Identität · Speicherung: zeitlich begrenzt"
        )
        st.caption(
            f"Dokument: {record.get('document_classification', 'PUBLIC')} "
            + (
                "(operatorgeprüfte Pilot-PDF)"
                if pilot_document
                else "(servereigene synthetische Fixture)"
            )
        )
        st.write("Öffentliche Recherche: deaktiviert · KI-Punktevergabe: deaktiviert")
        security = record.get("security", {})
        st.caption(
            (
                "Autorisierte lokale Modellkennungen: "
                if real_mode
                else "Autorisierte Mock-Modellkennungen: "
            )
            + ", ".join(security.get("authorized_demo_models", []))
        )
        st.caption(
            f"Modus: {security.get('mode', 'DEVELOPMENT')} · "
            f"Inferenz: {security.get('endpoint', 'in-process://demo')} · "
            "Lokal importierte öffentliche Metadaten · Hochschulfreigabe ausstehend"
        )
        st.caption(
            f"Inferenzmodus: Lokaler {PILOT_ENGINES[inference]}-Pilot; Laufstatus separat prüfen."
            if real_mode
            else "Inferenzmodus: Mock; keine reale Modellinferenz."
        )
        st.caption(
            "Bewertungen liegen nur im flüchtigen RAM. Ein Neustart verliert den Fall; "
            "Hashes sind kein Nachweis revisionssicherer Archivierung."
        )
    if record["state"] not in {"FINALIZED", "FAILED", "CANCELLED"}:
        with st.expander("Begutachtung abbrechen"):
            confirmed_cancel = st.checkbox(
                "Die laufende Begutachtung wirklich abbrechen", key=path + "_cancel"
            )
            if st.button("Begutachtung abbrechen", disabled=not confirmed_cancel):
                request_backend("POST", path + "/cancel")
                st.rerun()
    with st.expander("Begutachtung aus dem Backend löschen"):
        st.caption(
            "Entfernt diesen flüchtigen Fall und seine Bewertungen. "
            "Der separat verwaltete öffentliche Pilotkatalog bleibt bestehen."
        )
        delete_confirmed = st.checkbox(
            "Diesen Fall einschließlich Bewertungen löschen", key=path + "_delete"
        )
        if st.button("Begutachtung endgültig löschen", disabled=not delete_confirmed):
            request_backend("DELETE", path)
            for name in list(st.session_state):
                if name.startswith(path):
                    del st.session_state[name]
            st.session_state.pop("assessment_id", None)
            st.session_state.pop("evidence_finding", None)
            st.session_state.page = "Dashboard"
            st.rerun()


def render_academic_context(path):
    # Read only on request, never prefetch AI results while the human review is open.
    if st.toggle("Kriterienverständnis und Erwartungen anzeigen", key=path + "_show_context"):
        context = request_backend("GET", path + "/academic-context")
        st.caption(
            "Fachlich freigegebenes Kriterienverständnis"
            if context["status"] == "HUMAN_APPROVED"
            else "Strukturierte Wiedergabe des gewählten Katalogs; keine zusätzliche Fachfreigabe."
        )
        if context["academic_level"] == "UNSPECIFIED_REQUIRES_HUMAN":
            st.caption("Akademisches Anspruchsniveau noch nicht fachlich bestätigt.")
        else:
            st.caption("Anspruchsniveau: " + context["academic_level"])
        st.caption("Kontextversion: " + context["version"])
        for row in context["criteria"]:
            interpretation = row["interpretation"]
            with st.expander(interpretation["criterion_description"]):
                st.text("Kriteriumsquelle: " + interpretation["official_source"])
                for field, title in (
                    ("expected_observations", "Erwartete Beobachtungen"),
                    ("required_evidence", "Erforderliche Belege"),
                    ("interpretation_boundaries", "Interpretationsgrenzen"),
                    ("non_applicable_conditions", "Bedingungen für Nichtanwendbarkeit"),
                    ("common_misinterpretations", "Typische Fehlinterpretationen"),
                ):
                    if interpretation[field]:
                        st.write(title)
                        for item in interpretation[field]:
                            st.text(item)
                for expectation in row["expectations"]:
                    label = (
                        "Methodische Empfehlung (unverbindlich)"
                        if expectation["kind"] == "METHODOLOGICAL_RECOMMENDATION"
                        else "Erwartung zum bestätigten Kriterium"
                    )
                    st.write(label)
                    st.text(expectation["description"])
                    st.caption("Quelle: " + expectation["source"])


def human_row(path, criterion):
    """Current form values of one criterion, as committed to the session state."""
    key = f"{path}_{criterion['id']}"
    assessability = st.session_state.get(key + "assessability") or "APPLICABLE"
    judgment = st.session_state.get(key + "judgment")
    return {
        "criterion_id": criterion["id"],
        "judgment": judgment if assessability == "APPLICABLE" else "NOT_ASSESSABLE",
        "assessability": assessability,
        "observations": st.session_state.get(key + "observations") or "",
        "strengths": st.session_state.get(key + "strengths") or "",
        "weaknesses": st.session_state.get(key + "weaknesses") or "",
        "rationale": st.session_state.get(key + "rationale") or "",
        "open_questions": st.session_state.get(key + "questions") or "",
        "references": st.session_state.get(key + "references") or "",
    }


def render_human_progress(path, criteria):
    required = [c for c in criteria if c.get("required", True)]
    if not required:
        return
    done = sum(criterion_complete(human_row(path, c)) for c in required)
    st.progress(
        done / len(required),
        text=f"{done} von {len(required)} Pflichtkriterien vollständig · Stand der letzten "
        "Speicherung",
    )


def render_human(path, criteria):
    st.subheader("Ihre unabhängige Erstbewertung")
    st.caption(
        "Nur Pflichtkriterien sind erforderlich. Keine Kritik erfinden: 'Keine wesentlichen "
        "Schwächen festgestellt' ist zulässig. Nicht anwendbare oder nicht ausreichend "
        "beurteilbare Aspekte mit eigener Begründung kennzeichnen. Formale Vollständigkeit "
        "beweist weder das Lesen noch das Verständnis der Arbeit."
    )
    render_academic_context(path)
    render_human_questions(path, request_backend)
    preview = st.session_state.get(path + "_import_preview")
    with st.expander(
        "Vorhandene Bewertung importieren (JSON, YAML, PDF, DOCX)", expanded=bool(preview)
    ):
        preview = render_human_import(path)
    with st.expander(
        "Bewertungskatalog als Referenz einlesen (optional, PDF oder Word)",
        expanded=bool(st.session_state.get(path + "_catalog_draft")),
    ):
        render_catalog_import(path, request_backend)
    saved = st.session_state.get(path + "_human_draft", {})
    for criterion in criteria:
        key = f"{path}_{criterion['id']}"
        previous = saved.get(criterion["id"], {})
        for field, suffix in HUMAN_FIELDS:
            if key + suffix not in st.session_state and previous.get(field) is not None:
                st.session_state[key + suffix] = previous[field]
    restore_feedback_draft(path)
    render_human_progress(path, criteria)
    catalog = load_catalog_human_inputs(path, request_backend)
    with st.form(path + "_independent_human_review"):
        catalog_inputs = render_catalog_human_form(path, catalog)
        rows = []
        for index, criterion in enumerate(criteria, 1):
            key = f"{path}_{criterion['id']}"
            required = criterion.get("required", True)
            with st.container(border=True):
                st.markdown(f"**Kriterium {index}**")
                st.text(criterion["description"])
                st.caption(
                    ("Pflichtkriterium" if required else "Optional") + " · " + criterion["id"]
                )
                left, right = st.columns(2)
                assessability = left.selectbox(
                    "Beurteilbarkeit",
                    list(ASSESSABILITY_LABELS),
                    format_func=ASSESSABILITY_LABELS.get,
                    key=key + "assessability",
                )
                judgment = right.selectbox(
                    "Einschätzung",
                    ["POSITIVE", "MIXED", "NEGATIVE", "NOT_ASSESSABLE"],
                    index=None,
                    format_func=label,
                    placeholder="Bitte bewusst wählen",
                    help="Bei nicht anwendbaren Kriterien wird automatisch "
                    "'Nicht bewertbar' gespeichert.",
                    key=key + "judgment",
                )
                left, right = st.columns(2)
                observations = left.text_area(
                    "Beobachtungen",
                    max_chars=HUMAN_FIELD_LIMITS["observations"],
                    help="Pflichtfeld: Was haben Sie in der Arbeit beobachtet?",
                    key=key + "observations",
                )
                rationale = right.text_area(
                    "Begründung",
                    max_chars=HUMAN_FIELD_LIMITS["rationale"],
                    help="Pflichtfeld: Warum kommen Sie zu dieser Einschätzung?",
                    key=key + "rationale",
                )
                with st.expander("Stärken, Kritikpunkte, offene Fragen, Fundstellen (optional)"):
                    left, right = st.columns(2)
                    strengths = left.text_area(
                        "Stärken", max_chars=HUMAN_FIELD_LIMITS["strengths"], key=key + "strengths"
                    )
                    weaknesses = right.text_area(
                        "Kritikpunkte",
                        max_chars=HUMAN_FIELD_LIMITS["weaknesses"],
                        key=key + "weaknesses",
                    )
                    questions = left.text_area(
                        "Offene Fragen",
                        max_chars=HUMAN_FIELD_LIMITS["open_questions"],
                        key=key + "questions",
                    )
                    references = right.text_input(
                        "Relevante Seiten oder Kapitel",
                        max_chars=HUMAN_FIELD_LIMITS["references"],
                        key=key + "references",
                    )
            row = {
                "criterion_id": criterion["id"],
                "judgment": judgment if assessability == "APPLICABLE" else "NOT_ASSESSABLE",
                "assessability": assessability,
                "observations": observations,
                "strengths": strengths,
                "weaknesses": weaknesses,
                "rationale": rationale,
                "open_questions": questions,
                "references": references,
            }
            if required or any(row[field] for field in ("judgment", "observations", "rationale")):
                rows.append(row)
        feedback = render_feedback_fields(path)
        st.caption(
            "Entwurf nur in dieser Sitzung. Vor einem Seitenwechsel speichern;"
            " kein automatischer Backend-Speicher. Beim Sitzungsverlust geht "
            "der Entwurf verloren, sofern Sie ihn nicht als Datei sichern."
        )
        confirmed = st.checkbox(
            "Ich schließe meine unabhängige Erstbewertung ausdrücklich ab.",
            key=path + "_human_confirm",
        )
        import_confirmed = (
            st.checkbox(
                "Import, Kriterienzuordnung und meine ergänzten Bewertungen verbindlich geprüft",
                key=path + "_import_confirmed",
            )
            if preview
            else False
        )
        save, release = st.columns(2)
        if save.form_submit_button("Entwurf in Sitzung speichern", width="stretch"):
            st.session_state[path + "_human_draft"] = {row["criterion_id"]: row for row in rows}
            st.session_state[path + "_feedback_draft"] = feedback
            st.success(
                "Entwurf in dieser Sitzung gespeichert. Noch keine Erstbewertung freigegeben."
            )
        if release.form_submit_button(
            "Erstbewertung unveränderlich freigeben", type="primary", width="stretch"
        ):
            if not confirmed:
                st.warning("Ausdrückliche Freigabe erforderlich.")
                return
            gaps = human_review_gaps(rows)
            if gaps:
                st.warning(
                    "Vor der Freigabe fehlen noch Angaben: "
                    + "; ".join(f"{criterion}: {', '.join(items)}" for criterion, items in gaps)
                    + ". Es werden keine Angaben ergänzt oder vorbelegt."
                )
                return
            payload = {"criteria": rows, "release": True}
            payload.update({k: v for k, v in catalog_inputs.items() if v})
            if feedback:
                payload["feedback"] = feedback
            if preview:
                if not import_confirmed:
                    st.warning("Import ausdrücklich prüfen und bestätigen.")
                    return
                payload.update(import_id=preview["import_id"], import_confirmed=True)
            request_backend("POST", path + "/human-review", json=payload)
            st.session_state.pop(path + "_human_draft", None)
            st.session_state.pop(path + "_feedback_draft", None)
            st.rerun()
    render_draft_backup(path)


def restore_feedback_draft(path):
    saved = st.session_state.get(path + "_feedback_draft") or {}
    values = {"general": saved.get("general", "")}
    values.update({s["section_id"]: s["remarks"] for s in saved.get("sections", [])})
    for key, value in values.items():
        widget = f"{path}_feedback_{key}"
        if widget not in st.session_state and value:
            st.session_state[widget] = value


def render_feedback_fields(path):
    """Optional free text per review-form section; returns None when nothing was entered."""
    st.markdown("**Prüferfeedback (optional)**")
    st.caption(
        "Ihre Bemerkungen je Bewertungsschwerpunkt wie im Gutachtenbogen. Das Feedback ist Teil "
        "Ihrer menschlichen Bewertung, wird mit der Freigabe unveränderlich gespeichert und "
        "nie an die unabhängige KI-Analyse übergeben. Ohne Katalogimport nutzbar."
    )
    sections = []
    for section_id, title in FEEDBACK_SECTIONS.items():
        remarks = st.text_area(
            f"Bemerkungen {section_id}. {title}",
            max_chars=FEEDBACK_LIMIT,
            key=f"{path}_feedback_{section_id}",
        )
        if remarks.strip():
            sections.append({"section_id": section_id, "remarks": remarks.strip()})
    general = st.text_area(
        "Zusammenfassendes Feedback",
        max_chars=FEEDBACK_LIMIT,
        key=f"{path}_feedback_general",
    )
    if not sections and not general.strip():
        return None
    return {"general": general.strip(), "sections": sections}


def render_draft_backup(path):
    saved = st.session_state.get(path + "_human_draft")
    if not saved:
        return
    st.download_button(
        "Entwurf als JSON-Datei sichern",
        human_draft_export(saved.values()),
        file_name=f"erstbewertung-entwurf-{path.rsplit('/', 1)[-1][:8]}.json",
        mime="application/json",
        on_click="ignore",
        key=path + "_draft_backup",
    )
    st.caption(
        "Lokale Sicherung Ihres Sitzungsentwurfs (Schutzklasse RESTRICTED, nicht freigegeben). "
        "Nach einem Neustart über 'Vorhandene Bewertung importieren' wieder einlesen. "
        "Vollständig ausgefüllte Kriterien werden ins Formular übernommen; unvollständige "
        "bleiben aus Sicherheitsgründen leer und stehen im Originaltext der Vorschau. Der "
        "Import muss erneut geprüft und bestätigt werden."
    )


def render_human_import(path):
    uploaded = st.file_uploader(
        "Bereits ausgefüllte Erstbewertung lokal importieren",
        type=["json", "yaml", "pdf", "docx"],
        key=path + "_human_import",
    )
    allowed = st.checkbox(
        "Import enthält ausschließlich synthetische oder autorisierte öffentliche Testdaten",
        key=path + "_import_test_data",
    )
    if st.button("Importvorschau lokal extrahieren", disabled=not uploaded or not allowed):
        preview = request_backend(
            "POST",
            path + "/human-review/import-preview",
            json={
                "format": uploaded.name.rsplit(".", 1)[-1].lower(),
                "content_base64": base64.b64encode(uploaded.getvalue()).decode(),
                "synthetic_or_authorized_public_test_data": True,
            },
        )
        st.session_state[path + "_import_preview"] = preview
        st.session_state[path + "_import_confirmed"] = False
        for entry in preview["mapped"]:
            row = entry.get("form_values", {})
            for field, suffix in HUMAN_FIELDS:
                if field in row and row[field] is not None:
                    st.session_state[f"{path}_{entry['criterion_id']}{suffix}"] = row[field]
        st.rerun()
    preview = st.session_state.get(path + "_import_preview")
    if preview:
        render_import_summary(preview)
        with st.expander("Originaltext und technische Zuordnung"):
            st.text(preview["original_text"])
            st.json(
                {
                    k: preview[k]
                    for k in ("mapped", "unrecognized", "ambiguous", "missing_required", "warnings")
                }
            )
            st.caption("Keine KI-Ergänzung. PDF-/DOCX-Text muss im Formular selbst ergänzt werden.")
        if st.button("Import verwerfen und manuell fortfahren"):
            request_backend("DELETE", path + "/human-review/import-preview")
            for entry in preview["mapped"]:
                prefix = f"{path}_{entry['criterion_id']}"
                for key in list(st.session_state):
                    if key.startswith(prefix):
                        del st.session_state[key]
            st.session_state.pop(path + "_human_draft", None)
            st.session_state.pop(path + "_import_preview", None)
            st.session_state.pop(path + "_import_confirmed", None)
            st.rerun()
    return preview


RESOLUTION_LABELS = {
    "KEEP_HUMAN": "Menschliche Einschätzung beibehalten",
    "ADOPT_AI": "KI-Befund übernehmen",
    "MERGE": "Beide Perspektiven zusammenführen",
    "CORRECT_AI": "KI-Befund korrigieren",
    "REJECT_AI": "KI-Befund verwerfen",
    "FURTHER_REVIEW": "Weitere Prüfung erforderlich",
    "LEAVE_OPEN": "Bewusst offen lassen",
}


def criterion_names(record):
    return {c["id"]: c.get("description", c["id"]) for c in record["profile"]["criteria"]}


def render_saved_decisions(decisions, ids, names):
    saved = {d["criterion_id"]: d for d in decisions}
    st.dataframe(
        [
            {
                "Kriterium": names.get(key, key),
                "Status": "Gespeichert" if key in saved else "Offen",
                "Version": saved.get(key, {}).get("revision") or "–",
                "Schlussfolgerung": saved.get(key, {}).get("conclusion") or "",
            }
            for key in ids
        ],
        hide_index=True,
        width="stretch",
    )
    open_count = sum(key not in saved for key in ids)
    st.caption(
        f"{len(ids) - open_count} von {len(ids)} Schlussentscheidungen gespeichert. "
        "Gespeicherte Entscheidungen bestätigen keine wissenschaftliche Richtigkeit."
    )


def render_finalization(path, record):
    if record["state"] == "FINALIZED":
        render_draft(path, record)
        return
    if record["state"] != "READY_FOR_FINALIZATION":
        empty_state(
            "Gutachtenentwurf noch nicht verfügbar",
            "Zuerst für jedes Kriterium eine eigene Schlussentscheidung speichern. "
            "Danach entsteht der deterministische Entwurf aus Ihren Entscheidungen.",
        )
        return
    render_draft(path, record)
    st.info(
        "Mit der Freigabe wird der Entwurf menschlich abgeschlossen. Danach sind keine "
        "weiteren Entscheidungen in diesem Fall möglich."
    )
    if st.button("Gutachtenentwurf abschließend menschlich freigeben", type="primary"):
        request_backend("POST", path + "/finalize", json={"confirmed": True})
        st.rerun()


def render_manual_final(path, record):
    names = criterion_names(record)
    ids = list(names)
    if record["state"] == "FINALIZED":
        render_draft(path, record)
        return
    decisions = request_backend("GET", path + "/decisions")
    decision_tab, report_tab, more_tab = st.tabs(
        ["Schlussentscheidungen", "Gutachtenentwurf", "Weitere Prüfungen"]
    )
    with decision_tab:
        render_saved_decisions(decisions, ids, names)
        state = revision_editor(
            path,
            "decision",
            {d["criterion_id"]: d for d in decisions},
            ids,
            ["conclusion", "rationale"],
        )
        with st.form(path + "_manual_final"):
            criterion = st.selectbox(
                "Menschliche Entscheidung für",
                ids,
                format_func=lambda key: f"{key} · {names.get(key, key)}",
            )
            conclusion = st.text_area("Menschliche Schlussfolgerung", max_chars=1000)
            rationale = st.text_area("Begründung der Entscheidung", max_chars=1000)
            if st.form_submit_button(
                "Entscheidung versioniert speichern", type="primary"
            ) and submit_change(
                request_backend,
                path,
                "/decisions",
                {
                    "criterion_id": criterion,
                    "include_ai_finding": False,
                    "conclusion": conclusion,
                    "rationale": rationale,
                    "resolution": "KEEP_HUMAN",
                },
                state,
                criterion,
            ):
                st.rerun()
    with report_tab:
        render_finalization(path, record)
    with more_tab:
        render_document_security(path)
        if record.get("cohort"):
            render_rules(record.get("institutional_rules", {}))


@st.fragment(run_every="5s")
def render_active_status(path):
    try:
        current = request_backend("GET", path)
    except BackendError as exc:
        st.error(str(exc))
        return
    st.caption("Aktive Statusabfrage · alle 5 Sekunden · kein erneuter Analyseauftrag")
    if current["ai_state"] != "RUNNING":
        st.rerun()


def readable(value):
    if isinstance(value, dict):
        return ", ".join(f"{key}: {readable(item)}" for key, item in value.items()) or "keine"
    if isinstance(value, list | tuple | set):
        return ", ".join(readable(item) for item in value) or "keine"
    if value is None or value == "":
        return "keine"
    return str(value)


def fact_table(rows):
    st.dataframe(
        [{"Aspekt": title, "Stand": readable(value)} for title, value in rows],
        hide_index=True,
        width="stretch",
    )


def render_coverage(comparison):
    coverage = comparison.get("coverage", {})
    if coverage.get("status") == "INCOMPLETE":
        st.warning("Analyse unvollständig: Abdeckung und offene menschliche Prüfungen beachten.")
    if not coverage.get("status"):
        return
    with st.expander("Abdeckung und offene Prüfungen"):
        fact_table(
            [
                ("Bearbeitete Pflichtkriterien", coverage.get("required_reviewed", [])),
                ("Bearbeitete optionale Kriterien", coverage.get("optional_reviewed", [])),
                ("Nicht bewertbar", coverage.get("not_assessable", [])),
                ("Offene menschliche Entscheidungen", coverage.get("open_human_decisions", [])),
                ("Lokal nicht überprüfbare Quellen", coverage.get("unverifiable_sources", [])),
                ("Teilanalysen mit Fehlern", coverage.get("failed_subanalyses", [])),
                ("Unverarbeitete Textbereiche", coverage.get("unprocessed_regions", [])),
            ]
        )
        st.caption("Ausgewählter Textkontext belegt keine wissenschaftliche Vollständigkeit.")


def render_combined(comparison):
    combined = comparison.get("combined_result", {})
    if not combined:
        return
    with st.expander("Gemeinsames Ergebnis aller Prüfungen"):
        fact_table(
            [
                ("Status", combined.get("status")),
                ("Prüfungen", combined.get("checks", {})),
                ("Widersprüchliche Befunde", combined.get("conflicting_finding_ids", [])),
                ("Nicht bewertbare Kriterien", combined.get("not_assessable_criterion_ids", [])),
                ("Quellenstatus", combined.get("source_status_counts", {})),
                ("Einschränkungen", combined.get("limitations", [])),
            ]
        )
        st.caption(
            "Die fachliche Gesamtbewertung bleibt beim Menschen. "
            "Übereinstimmende Verfahren bestätigen keine wissenschaftliche Richtigkeit."
        )
    with st.expander("Fundstellenvergleich und Zitierformat"):
        st.json(comparison.get("retrieval_comparison", {}))
        st.json(comparison.get("citation_style", {}))


def render_s2_review(path):
    """Read the released run once, even before discussion and after finalization."""
    try:
        run = request_backend("GET", path + "/s2-results")
    except BackendError:
        st.caption("Schicht 2 ist nicht verfügbar oder noch nicht freigegeben.")
        return {}
    spans = run.get("bibliography_spans") or []
    if spans:
        with st.expander(f"Als Literatur eingeordnete Textblöcke ({len(spans)})"):
            st.caption(
                "Als Literatur klassifiziert, in Teilen der Analyse ausgeblendet. "
                "Abschnittsgrenzen am Original prüfen."
            )
            st.text(
                "\n".join(
                    f"Seite {s['page']} · Zeichen {s['start']}–{s['end']} · Block {s['block_id']}"
                    for s in spans
                )
            )
    changes = run.get("gate_changes") or []
    if changes:
        stopped = sum(c["effective_state"] == "GATE2_STOPPED" for c in changes)
        with st.expander(
            "Schicht 2 und Kriterienprüfung · Gate-2-Prüfspur "
            f"({len(changes)} Einträge, {stopped} gestoppt)"
        ):
            st.caption(
                "Maschinelle Prüfung. Gestoppte Befunde bleiben hier einsehbar und sind "
                "nicht übernehmbar. Ein Texttreffer belegt nur den Fundort."
            )
            for change in changes:
                with st.container(border=True):
                    render_s2_change(change)
    rejections = run.get("gate1_rejections") or []
    if rejections:
        raw = {f["finding_id"]: f for f in run.get("findings", [])}
        with st.expander(f"Schicht 2 · in Gate 1 abgelehnt ({len(rejections)})"):
            st.caption(
                "Die deterministische Belegprüfung ist fehlgeschlagen. Nicht übernehmbar, "
                "der KI-Erstbefund bleibt einsehbar."
            )
            for row in rejections:
                st.text(
                    f"Befund {row['source_finding_id']} · {row['reason_code']} · "
                    f"PDF-Seite {row.get('claimed_page') or 'unbekannt'}"
                )
                st.code(row["reason_detail"], language=None, wrap_lines=True)
                original = raw.get(row["source_finding_id"], {})
                if original.get("description"):
                    st.code(original["description"], language=None, wrap_lines=True)
    with st.expander("Schicht 2 · Belegkarte, Fadenkarte, Methoden und Literatur"):
        st.caption(
            "Rohbefunde vor den Gates. Nur freigegebene Befunde sind unter Entscheidungen wählbar."
        )
        # Status reasons are backend values: plain text, never Markdown.
        st.text(f"Laufstatus {run.get('status')} {run.get('reason', '')}".rstrip())
        for report in run.get("agents", []):
            st.text(f"{report['module']} {report['status']} {report.get('reason', '')}".rstrip())
            if report.get("artifact"):
                st.json(report["artifact"], expanded=False)
    return run


def render_s2_change(change):
    original = change["original_finding"]
    status = {
        "GATE2_VERIFIED": (
            "Keine Gegenstelle im Suchumfang gemeldet"
            if change["stage"] == "G2B"
            else "Modell sieht Zitatstützung, keine fachliche Bestätigung"
        ),
        "GATE2_CHALLENGED": "Befund infrage gestellt",
        "GATE2_STOPPED": "Befund vom Filter gestoppt",
        "GATE2_UNAVAILABLE": "Nachprüfung nicht verfügbar",
    }.get(change["effective_state"], "Status nicht übersetzt")
    st.text(f"Befund {original['finding_id']} · Kriterien {', '.join(original['criterion_ids'])}")
    for key, title in (("primary_evidence", "Textstelle"), ("counter_evidence", "Gegenstelle")):
        for ref in change.get(key, []):
            position = f"{title} · PDF-Seite {ref.get('pdf_page') or 'unbekannt'}"
            if ref.get("start") is not None and ref.get("end") is not None:
                position += f" · Zeichen {ref['start']}–{ref['end']}"
            st.text(position)
            st.code(ref["quote"], language=None, wrap_lines=True)
    if not change.get("counter_evidence"):
        st.caption("Keine Gegenstelle hinterlegt. Das schließt Gegenbelege nicht aus.")
    st.text(f"KI-Erstbefund · {original['kind']} · {change['original_state']}")
    st.code(original["description"], language=None, wrap_lines=True)
    if original.get("rationale"):
        st.caption("Begründung des KI-Erstbefunds")
        st.code(original["rationale"], language=None, wrap_lines=True)
    for uncertainty in original.get("uncertainties", []):
        st.text("Unsicherheit des KI-Erstbefunds · " + uncertainty)
    st.text(
        f"Nachprüfung {change['stage']} · {change['outcome']}\n"
        f"Maschineller Status nach Gate 2 · {status} ({change['effective_state']})\n"
        f"Grundcodes · {', '.join(change['reason_codes'])}"
    )
    for stage, scan in change.get("injection_scans", {}).items():
        if scan["signals"]:
            fields = ", ".join(scan["matched_fields"]) or "nur in Kombination"
            st.text(
                f"{stage} · Regelhinweis im Modelltext · {fields} · {', '.join(scan['signals'])}"
            )
    st.caption("Erläuterung zur Nachprüfung (Freitext)")
    st.code(change["reason"], language=None, wrap_lines=True)
    st.text(
        f"Prüfmodell · {change.get('model_id') or 'nicht ausgewiesen'} · "
        f"Digest {change.get('model_digest') or 'nicht ausgewiesen'}\n"
        f"Prüfversion · {change['verifier_version']} · Zeitpunkt {change['timestamp']}"
    )


def s2_adoption_options(run, criterion):
    """Only explicit adoption IDs count. The audit trail never authorizes an action."""
    adoptable = set(run.get("adoptable_finding_ids", []))
    assigned = run.get("assigned_to", {})
    suggested = run.get("suggested_criterion", {})
    rows = [
        f
        for f in run.get("findings", [])
        if f["finding_id"] in adoptable and assigned.get(f["finding_id"], criterion) == criterion
    ]
    # Suggested findings first and marked; nothing is preselected (the reviewer decides).
    rows.sort(key=lambda f: suggested.get(f["finding_id"]) != criterion)
    return {
        f["finding_id"]: ("Vorschlag · " if suggested.get(f["finding_id"]) == criterion else "")
        + f"{f['criterion_ids'][0]} · S. {f.get('page') or '?'} · {f['description'][:140]}"
        for f in rows
    }


def render_decision_workspace(path, record, comparison, s2_run):
    names = criterion_names(record)
    ids = [row["criterion_id"] for row in comparison["criteria"]]
    st.subheader("Schlussentscheidungen")
    render_saved_decisions(comparison.get("decisions", []), ids, names)
    for entry in comparison["discussion"]:
        with st.container(border=True):
            st.text(f"Frage: {entry['question']}\nPrüfung: {entry['answer']}")
    if record["state"] == "FINALIZED":
        return
    with st.expander("Frage oder Gegenargument festhalten", expanded=not comparison["discussion"]):
        with st.form(path + "_criterion_discussion"):
            criterion = st.selectbox(
                "Kriterium für die Diskussion",
                ids,
                format_func=lambda key: f"{key} · {names.get(key, key)}",
            )
            question = st.text_area("Frage / Gegenargument", max_chars=1000)
            if st.form_submit_button("Diskutieren"):
                try:
                    request_backend(
                        "POST",
                        path + "/discussion",
                        json={"criterion_id": criterion, "question": question},
                    )
                except BackendError as exc:
                    st.error(str(exc))
                else:
                    st.rerun()
    if not comparison["discussion"]:
        st.info(
            "Freie Diskussionsfragen und menschliche Bewertungen sind RESTRICTED. "
            "Im Entwicklungsmodus ist die Weitergabe an Modelle gesperrt. Schlussentscheidungen "
            "werden nach einer dokumentierten Prüfung freigeschaltet."
        )
        if st.button("Ohne KI-Diskussion menschlich prüfen", type="primary"):
            request_backend("POST", path + "/manual-review", json={"confirmed": True})
            st.rerun()
        return
    decision_state = revision_editor(
        path,
        "decision",
        {d["criterion_id"]: d for d in comparison["decisions"]},
        ids,
        [
            "conclusion",
            "rationale",
            "include_ai_finding",
            "resolution",
            "include_finding_ids",
            "include_s2_finding_ids",
        ],
    )
    # Outside the form: the supplemental findings below depend on the chosen criterion.
    criterion = st.selectbox(
        "Menschliche Entscheidung für",
        ids,
        format_func=lambda key: f"{key} · {names.get(key, key)}",
        key=path + "_decision_criterion",
    )
    extras = [
        f
        for row in comparison["criteria"]
        for f in (row.get("ai") or {}).get("supplemental", [])
        if f["criterion_id"] == criterion
    ]
    human = next(
        row.get("human") for row in comparison["criteria"] if row["criterion_id"] == criterion
    )
    if human:
        st.caption("Ihre eingefrorene Erstbewertung zum gewählten Kriterium")
        st.text(label(human.get("judgment")))
        st.text(human.get("rationale") or "Keine Begründung hinterlegt.")
    s2_options = s2_adoption_options(s2_run, criterion)
    s2_key = f"{path}_s2_selection_{criterion}"
    suggested = [
        fid for fid in s2_options if s2_run.get("suggested_criterion", {}).get(fid) == criterion
    ][:7]
    # A deliberate click fills the selection; nothing is adopted before the decision is saved.
    if suggested and st.button(
        f"{len(suggested)} vorgeschlagene Schicht-2-Befunde auswählen", key=s2_key + "_fill"
    ):
        st.session_state[s2_key] = suggested
    with st.form(path + "_criterion_decision"):
        left, right = st.columns(2)
        include = left.selectbox(
            "KI-Befund übernehmen?",
            ["Ja", "Nein"],
            index=None,
            placeholder="Bitte bewusst wählen",
        )
        resolution = right.selectbox(
            "Fachliche Konfliktentscheidung (optional)",
            list(RESOLUTION_LABELS),
            index=None,
            format_func=RESOLUTION_LABELS.get,
            placeholder="Keine Angabe",
        )
        selected_extras = st.multiselect(
            "Zusätzliche Befunde des gewählten Kriteriums übernehmen",
            [f["finding_id"] for f in extras],
            format_func=lambda key: next(
                f["criterion_id"] + ": " + f["description"]
                for f in extras
                if f["finding_id"] == key
            ),
            placeholder="Keine zusätzlichen Befunde",
        )
        selected_s2 = st.multiselect(
            "Schicht-2-Befunde diesem Kriterium zuordnen (nur nach Qualitätsfilter)",
            list(s2_options),
            format_func=s2_options.get,
            placeholder="Keine Schicht-2-Befunde",
            max_selections=7,
            key=s2_key,
            help="Die Zuordnung zum Kriterium treffen Sie selbst; jeder Befund nur einmal.",
        )
        conclusion = st.text_area("Menschliche Schlussfolgerung", max_chars=1000)
        rationale = st.text_area("Begründung der Entscheidung", max_chars=1000)
        if st.form_submit_button("Entscheidung versioniert speichern", type="primary"):
            if include is None:
                st.warning("Übernahmeentscheidung ausdrücklich auswählen.")
            elif submit_change(
                request_backend,
                path,
                "/decisions",
                {
                    "criterion_id": criterion,
                    "include_ai_finding": include == "Ja",
                    "conclusion": conclusion,
                    "rationale": rationale,
                    "include_finding_ids": selected_extras,
                    "include_s2_finding_ids": selected_s2,
                    "resolution": resolution,
                },
                decision_state,
                criterion,
            ):
                st.rerun()


def render_comparison(path, record):
    comparison = request_backend("GET", path + "/comparison")
    writable = record["state"] != "FINALIZED"
    overview, evidence, layer1, decisions, report, more = st.tabs(
        [
            "Übersicht",
            "Belege & Befunde",
            "Schicht 1 (Katalog)",
            "Entscheidungen",
            "Gutachten",
            "Weitere Prüfungen",
        ]
    )
    with overview:
        render_review_overview(comparison)
        s2_run = (
            render_s2_review(path)
            if record.get("ai_released") and record.get("mode") != "MANUAL_ONLY"
            else {}
        )
        render_coverage(comparison)
        render_combined(comparison)
    with evidence:
        review_explorer(path, record, comparison)
        render_finding_feedback(path, comparison, writable=writable)
    with layer1:
        render_s1_cockpit(path, record, request_backend)
        render_human_aids(path, record, request_backend)
    with decisions:
        render_decision_workspace(path, record, comparison, s2_run)
        if comparison.get("reviewer_workspace"):
            render_reviewer_workspace(path, comparison, writable=writable)
    with report:
        render_finalization(path, record)
    with more:
        scientific = comparison.get("scientific_evidence")
        if scientific:
            with st.expander("Wissenschaftliche Evidenz, Katalogabdeckung und Prüfprotokoll"):
                render_scientific_evidence(scientific)
        if record.get("cohort"):
            render_academic(path, record)
            render_rules(record.get("institutional_rules", {}))
        render_document_security(path)
        with st.expander("Analyseherkunft und Ressourcen"):
            if st.button("Geschützte Provenance anzeigen"):
                provenance = request_backend("GET", path + "/provenance")
                render_adaptive_planning(provenance.get("adaptive_planning"))
                st.text(json.dumps(provenance, ensure_ascii=False, indent=2))
            if st.button("Menschlichen Entscheidungsverlauf anzeigen"):
                st.json(request_backend("GET", path + "/decision-ledger"))


def render_review_overview(comparison):
    work = comparison.get("review_worklist")
    if not work:
        return
    st.subheader("Was noch zu prüfen ist")
    rows = work["criteria"]
    metrics = {
        "Schlussentscheidungen offen": work["open_decisions"],
        "Belege zu prüfen": sum(len(r["unverified_finding_ids"]) for r in rows),
        "Konfliktbefunde": sum(len(r["conflicting_finding_ids"]) for r in rows),
        "Prüfschritte ohne Modellaufruf": sum(len(r["not_executed_finding_ids"]) for r in rows),
    }
    for column, (title, value) in zip(st.columns(4), metrics.items(), strict=True):
        column.metric(title, value)
    st.caption(
        "Arbeitsstand nach Freigabe. Gespeicherte Entscheidungen bestätigen "
        "keine wissenschaftliche Richtigkeit."
    )
    failed = comparison.get("coverage", {}).get("failed_subanalyses", [])
    if failed:
        st.warning(
            f"{len(failed)} Hinweise auf ausgefallene Teilprüfungen. "
            "Die betroffenen Kriterien unter Abdeckung und offene Prüfungen nachsehen."
        )
    if work["extraction_incomplete"]:
        st.warning("Extraktionslücken vorhanden. Betroffene Stellen am Original prüfen.")
    if work["unverifiable_source_count"]:
        st.info(
            f"{work['unverifiable_source_count']} Quellen sind lokal nicht verifizierbar. "
            "Originalquellen manuell prüfen."
        )
    with st.expander("Arbeitsliste je Kriterium", expanded=True):
        st.dataframe(
            [
                {
                    "Kriterium": r["criterion_id"],
                    "Schlussentscheidung": "Gespeichert" if r["decision_saved"] else "Offen",
                    "Belege prüfen": len(r["unverified_finding_ids"]),
                    "Konflikte": len(r["conflicting_finding_ids"]),
                    "Nicht ausgeführt": len(r["not_executed_finding_ids"]),
                    "Kontextlücken": len(r["context_issues"]),
                }
                for r in rows
            ],
            hide_index=True,
            width="stretch",
        )


def render_scientific_evidence(payload):
    """Evidence precedes optional coarse differences; no model judgment is preselected."""
    st.subheader("Evidenz und offene wissenschaftliche Fragen")
    graph, review = payload["graph"], payload["review"]
    spans = {s["id"]: s for s in graph["spans"]}
    st.caption(
        "Originaltext und Gegenbelege zuerst. Relevanz und Belegsicherheit sind getrennt. "
        "Modellübereinstimmung bestätigt keine wissenschaftliche Wahrheit."
    )
    for number, finding in enumerate(review["findings"], 1):
        # Model text never enters a Markdown label (images/links/directives); plain text only.
        with st.expander(f"Offene Prüfung {number}"):
            st.text(finding["description"])
            for role, key in (("Beleg", "evidence_ids"), ("Gegenbeleg", "counter_evidence_ids")):
                for sid in finding[key]:
                    span = spans[sid]
                    st.caption(
                        f"{role} · PDF-Seite {span['page_index'] + 1} · "
                        f"Zeichen {span['start']}–{span['end']}"
                    )
                    st.text(span["exact_text"])
            st.text(finding["rationale"])
            st.caption(
                f"Relevanz: {finding['relevance']} · Belegsicherheit: "
                f"{finding['evidence_certainty']} · {finding['verification_status']}"
            )
            for uncertainty in finding["uncertainties"]:
                st.text(uncertainty)
    with st.expander("Katalogabdeckung und Extraktionslücken"):
        st.caption(
            "DHBW-Entwurf: 126 Fragen, davon 13 ausschließlich menschlich. "
            "BLOCKED_APPROVAL bedeutet keine ausgeführte Prüfung."
        )
        st.dataframe(payload["question_coverage"], hide_index=True)
        st.json(graph["quality_report"])
        st.json(payload["job_coverage"])
    with st.expander("Wissenschaftliche Beziehungsstruktur und Prüfprotokoll"):
        st.caption("INFERRED bezeichnet Kandidaten; PRECEDES nur die Dokumentreihenfolge.")
        st.json(graph["relations"])
        st.json(review["verification_events"])


def render_draft(path, record=None):
    record = record or {}
    draft = request_backend("GET", path + "/draft")
    finalized = record.get("state") == "FINALIZED"
    st.subheader("Gutachtenentwurf" + (" · menschlich freigegeben" if finalized else " · Vorschau"))
    st.caption(
        "Gliederung aus dem aktiven Bewertungskatalog. Nur menschliche "
        "Entscheidungen und ausdrücklich übernommene Befunde/Anmerkungen. "
        "Überarbeitungen über die versionierten Kriterienentscheidungen "
        "speichern."
    )
    with st.container(border=True, height=520):
        st.text(draft["text"])
    stem = "gutachtenentwurf-" + path.rsplit("/", 1)[-1][:8]
    title = "Gutachtenentwurf · " + (
        case_title(record) if record.get("work_type") else "ThesisHounds"
    )
    # No Markdown export: adopted model text could carry remote-image/link syntax that a
    # Markdown viewer would fetch; TXT carries the identical content without that sink.
    html, text_file = st.columns(2)
    html.download_button(
        "Druckansicht (HTML) herunterladen",
        draft_html(draft["text"], title=title, finalized=finalized),
        file_name=stem + ".html",
        mime="text/html",
        on_click="ignore",
        type="primary",
        width="stretch",
        help="Im Browser öffnen und über Drucken als PDF speichern.",
    )
    text_file.download_button(
        "Text (TXT) herunterladen",
        draft["text"],
        file_name=stem + ".txt",
        mime="text/plain",
        on_click="ignore",
        width="stretch",
    )
    st.caption(
        "Lokaler Export in Ihren Downloadordner. Keine Übermittlung an externe Systeme. "
        "PDF über die Druckfunktion des Browsers aus der Druckansicht; ein direkter "
        "DOCX-Export ist nicht angebunden."
    )


def render_import_summary(preview):
    mapped = [entry["criterion_id"] for entry in preview.get("mapped", [])]
    incomplete = [
        entry["criterion_id"]
        for entry in preview.get("mapped", [])
        if entry.get("requires_manual_completion")
    ]
    if mapped:
        st.success(
            f"{len(mapped)} Kriterien zugeordnet und ins Formular übernommen: " + ", ".join(mapped)
        )
    if incomplete:
        st.warning(
            "Unvollständig übernommen, bitte im Formular selbst ergänzen: " + ", ".join(incomplete)
        )
    if preview.get("missing_required"):
        st.warning(
            "Pflichtkriterien ohne gültige Übernahme: " + ", ".join(preview["missing_required"])
        )
    if preview.get("unrecognized") or preview.get("ambiguous"):
        st.info(
            f"{len(preview.get('unrecognized', []))} nicht erkannte und "
            f"{len(preview.get('ambiguous', []))} mehrdeutige Abschnitte wurden nicht übernommen."
        )
    for warning in preview.get("warnings", []):
        st.caption("Extraktionshinweis: " + str(warning))


def render_reviewer_workspace(path, comparison, *, writable=True):
    workspace = comparison["reviewer_workspace"]
    criteria = [r["criterion_id"] for r in comparison["criteria"]]
    with st.expander("Gutachter-Arbeitsbereich"):
        st.write("Bearbeitungsstand", workspace["progress"])
        groups = workspace["finding_groups"]
        st.write(
            "Befundvorschläge:",
            groups["findings_before"],
            "· Redundanzkandidaten:",
            groups["redundancy_candidates"],
        )
        for group in groups["groups"]:
            if len(group["finding_ids"]) > 1:
                st.write("Mögliche Dublette zu " + group["criterion_id"], group["finding_ids"])
        st.caption(
            "Unterschiedliche Perspektiven und Gegenbelege bleiben erhalten. "
            "Vorschläge sind keine nachgewiesenen Fehler; "
            "eine künstliche Balance wird nicht verlangt."
        )
        time_info = workspace["review_time"]
        st.write(
            "Erfasste Sitzungsdauer nach Freigabe:",
            round(time_info["elapsed_seconds"], 1),
            "Sekunden",
        )
        st.caption(
            "Nur ausdrücklich gestartete Sitzungen; "
            "keine Messung von Aufmerksamkeit oder Zeitersparnis."
        )
        if writable and st.button(
            "Gutachtersitzung beenden" if time_info["active"] else "Gutachtersitzung starten"
        ):
            request_backend(
                "POST",
                path + "/reviewer-time",
                json={"action": "STOP" if time_info["active"] else "START"},
            )
            st.rerun()
        st.write("Reproduzierbarkeit der Dokumentation:", workspace["reproducibility"]["status"])
        for method in workspace["reproducibility"].get("methods", []):
            st.write(method["criterion_id"], method["family"])
            st.write([{"Aspekt": c["label"], "Status": c["status"]} for c in method["checks"]])
            for check in method["checks"]:
                for passage in check["passages"]:
                    st.text(f"Seite {passage['page']}: {passage['context']}")
        st.caption(
            "Textfundstellen belegen keine vollständige Reproduzierbarkeit. "
            "Es werden keine Experimente ausgeführt."
        )
        numerical = workspace["numerical"]
        for row in numerical.get("unparsed_candidates", []):
            st.text(f"Seite {row['page']}: {row['quote']}")
            st.caption(
                "Zahlenschreibweise nicht sicher auswertbar; menschliche Prüfung erforderlich."
            )
        for row in numerical.get("arithmetic", []):
            st.text(f"Seite {row['page']}: {row['quote']} · {row['status']}")
        for row in numerical.get("comparisons", []):
            st.write("Zahlenvergleich", row)
        for item in numerical.get("objects", []):
            st.text(f"{item['kind']} · Seite {item['page']}")
            st.text(item["text"][:6000])
            st.caption("Extrahierter Text; Abbildung oder Tabellenlayout nicht visuell bestätigt.")
        for question in workspace["questions"]:
            st.text(question["criterion_id"] + " · " + question["reason"])
            st.text(question["text"])
            for passage in question["passages"]:
                st.text(f"Seite {passage['page']}: {passage['quote']}")
        for note in workspace["notes"]:
            st.text(note["criterion_id"] + ": " + note["text"])
            st.caption(
                "Für Entwurf freigegeben"
                if note["include_in_draft"]
                else "Nur lokale Gutachteranmerkung"
            )
        if not writable:
            return
        note_state = revision_editor(
            path,
            "note",
            {n["id"]: n for n in workspace["notes"]},
            [n["id"] for n in workspace["notes"]],
            ["text", "include_in_draft"],
        )
        edit_id = st.selectbox(
            "Vorhandene Anmerkung überarbeiten",
            [None, *[n["id"] for n in workspace["notes"]]],
            format_func=lambda key: (
                "Neue Anmerkung"
                if key is None
                else next(n["text"][:80] for n in workspace["notes"] if n["id"] == key)
            ),
            key=path + "_note_edit_id",
        )
        editing = note_state["initial"].get(edit_id)
        criterion = st.selectbox(
            "Anmerkung zu Kriterium", [editing["criterion_id"]] if editing else criteria
        )
        with st.form(path + "_reviewer_workspace_note"):
            questions = [q for q in workspace["questions"] if q["criterion_id"] == criterion]
            question_id = st.selectbox(
                "Bezug zu Rückfrage",
                [None, *[q["id"] for q in questions]],
                format_func=lambda key: (
                    "Eigene Anmerkung"
                    if key is None
                    else next(q["text"] for q in questions if q["id"] == key)
                ),
            )
            text = st.text_area(
                "Gutachteranmerkung / Antwort",
                value=editing["text"] if editing else "",
                key=path + "_note_text_" + (edit_id or "new"),
            )
            include = st.checkbox(
                "Diese Anmerkung für den Gutachtenentwurf freigeben",
                value=editing["include_in_draft"] if editing else False,
                key=path + "_note_include_" + (edit_id or "new"),
            )
            if st.form_submit_button("Gutachteranmerkung speichern"):
                if not text.strip():
                    st.warning("Bitte eine Anmerkung oder Antwort eintragen.")
                else:
                    if submit_change(
                        request_backend,
                        path,
                        "/reviewer-notes",
                        {
                            "criterion_id": criterion,
                            "note_id": edit_id,
                            "question_id": question_id,
                            "text": text,
                            "include_in_draft": include,
                        },
                        note_state,
                        edit_id,
                    ):
                        st.rerun()
        with st.form(path + "_reviewer_applied_method"):
            criterion = st.selectbox("Methodenprüfung zu Kriterium", criteria)
            method_rows: list[dict] = []
            methods_error = False
            try:
                method_rows = list(
                    request_backend("GET", "/api/v1/assessments/methods").get("methods", [])
                )
            except BackendError:
                methods_error = True
            catalog_methods = [row["id"] for row in method_rows if row.get("id")]
            method_labels = {
                row["id"]: (
                    f"{row['id']} — {row.get('display_name') or row['id']} "
                    f"({row.get('approval_status', 'DRAFT')})"
                )
                for row in method_rows
                if row.get("id")
            }
            if methods_error or not catalog_methods:
                st.warning("Methodenkatalog derzeit nicht vom Backend abrufbar.")
            family = st.selectbox(
                "Tatsächlich angewandte Methode",
                catalog_methods,
                index=None,
                format_func=lambda item: method_labels.get(item, item),
            )
            page = st.number_input("Seite des Methodenbelegs", min_value=1, step=1)
            quote = st.text_area("Exaktes Originalzitat zur angewandten Methode")
            if st.form_submit_button("Angewandte Methode mit Originalbeleg bestätigen"):
                if family is None or not quote.strip():
                    st.warning("Methode auswählen und exaktes Originalzitat angeben.")
                else:
                    request_backend(
                        "POST",
                        path + "/review-methods",
                        json={
                            "criterion_id": criterion,
                            "family": family,
                            "evidence": [{"page": int(page), "quote": quote}],
                            "confirmed_applied": True,
                        },
                    )
                    st.rerun()


def render_document_security(path):
    with st.expander("Lokale Dokumentsicherheit"):
        st.caption("Verdacht ist kein Täuschungsnachweis und ändert keine fachliche Bewertung.")
        if st.button("Sicherheitsprüfung nach Erstbewertung öffnen"):
            st.session_state[path + "_security"] = request_backend(
                "GET", path + "/document-security"
            )
        report = st.session_state.get(path + "_security")
        if not report:
            return
        st.text("Verarbeitungsstatus: " + report["state"])
        coverage = report.get("coverage") or {}
        if coverage:
            st.text(
                f"Geprüfte Bereiche: {coverage.get('pages_scanned')} von "
                f"{coverage.get('pages_total')} Seiten · Scanner: {coverage.get('scanner')} · "
                f"Extraktion vollständig: {coverage.get('extraction_complete')}"
            )
        st.caption(
            "Einschränkungen: Regelbasierter Textscan, kein OCR- oder Render-Vergleich, kein "
            "lokaler Modell-Classifier aktiv. Kein Fund beweist Angriffsfreiheit."
        )
        for finding in report["findings"]:
            st.text(f"Seite {finding['page']}: {finding['suspicion_type']} · {finding['method']}")
            st.text(finding["quote"])
            st.text(finding["context"])
        with st.form(path + "_security_form"):
            decision = st.selectbox(
                "Weitere PUBLIC-Verarbeitung",
                ["Gesperrt lassen", "Nach Prüfung zulassen"],
                index=None,
            )
            reason = st.text_area("Begründung der Sicherheitsentscheidung")
            confirmed = st.checkbox(
                "Alle aufgeführten Hinweise geprüft; Datenschutzregeln bleiben bestehen"
            )
            if st.form_submit_button("Sicherheitsentscheidung dokumentieren"):
                if not confirmed or decision is None or not reason.strip():
                    st.warning("Entscheidung, Begründung und Bestätigung erforderlich.")
                else:
                    st.session_state[path + "_security"] = request_backend(
                        "POST",
                        path + "/document-security/review",
                        json={
                            "finding_ids": [f["finding_id"] for f in report["findings"]],
                            "allow_public_processing": decision == "Nach Prüfung zulassen",
                            "rationale": reason,
                            "confirmed": True,
                        },
                    )
                    st.rerun()


def render_adaptive_planning(plan):
    if not plan:
        return
    st.write("Begründung zusätzlicher Prüfungen")
    st.text("Planungsmodus: " + plan.get("mode", "UNKNOWN"))
    st.text("Planungsstatus: " + plan.get("status", "UNKNOWN"))
    if plan.get("mocked"):
        st.info("Simulierte Planung; kein Nachweis tatsächlicher Modellleistung.")
    for method in plan.get("understanding", {}).get("procedures", []):
        st.text("Verfahren: " + method["name"] + " · " + method["use"])
    if not plan.get("proposals"):
        st.text(plan.get("rationale", "Keine zusätzlichen Prüfaufträge erstellt."))
    for proposal in plan.get("proposals", []):
        st.text(proposal["name"])
        st.text("Kriterium: " + proposal.get("criterion_id", proposal.get("category", "offen")))
        st.text(
            proposal.get("rationale", "Regelbasierter Vergleich; keine semantische Begründung.")
        )
        if "task" in proposal:
            st.text("Prüfauftrag: " + proposal["task"])
        for ref in proposal.get("resolved_evidence", []):
            st.text(f"Seite {ref['page']}, Zeichen {ref['start']}–{ref['end']}: {ref['quote']}")
    for execution in plan.get("execution", []):
        st.text("Ausführung: " + execution.get("status", "UNKNOWN"))
        if execution.get("status") == "NOT_EXECUTED_NO_CONTEXT":
            st.warning(
                "Zusatzprüfung ohne nutzbaren Kontext nicht ausgeführt. "
                "Manuelle Belegprüfung erforderlich."
            )
    st.caption("Belegtreffer und Methodeneinordnung beweisen keine fachliche Notwendigkeit.")


def render_finding_feedback(path, comparison, *, writable):
    with st.expander("Strukturiertes Befundfeedback"):
        st.caption(
            "Versioniert und lokal. Kein Training; Befundfeedback ersetzt keine Schlussfreigabe."
        )
        for entry in comparison.get("finding_feedback", []):
            st.text(json.dumps(entry, ensure_ascii=False))
        if not writable:
            return
        findings = [
            f
            for row in comparison["criteria"]
            if row.get("ai")
            for f in [row["ai"], *row["ai"].get("supplemental", [])]
        ]
        if not findings:
            st.info("Keine KI-Befunde für Feedback vorhanden.")
            return
        with st.form(path + "_finding_feedback"):
            finding_id = st.selectbox(
                "Befund",
                [f["finding_id"] for f in findings],
                format_func=lambda key: next(
                    f["criterion_id"] + ": " + f["description"]
                    for f in findings
                    if f["finding_id"] == key
                ),
            )
            actions = {
                "Akzeptieren": "ACCEPT",
                "Ablehnen": "REJECT",
                "Korrigieren": "CORRECT",
                "Ergänzen": "SUPPLEMENT",
                "Nicht relevant": "NOT_RELEVANT",
                "Nicht ausreichend belegt": "INSUFFICIENT_EVIDENCE",
                "Manuelle Prüfung erforderlich": "MANUAL_REVIEW_REQUIRED",
            }
            reasons = {
                "Falsche fachliche Aussage": "WRONG_STATEMENT",
                "Fehlender Kontext": "MISSING_CONTEXT",
                "Unzutreffendes Kriterium": "WRONG_CRITERION",
                "Fehlerhafte Quellenprüfung": "SOURCE_ERROR",
                "Unberechtigte Kritik": "UNJUSTIFIED_CRITICISM",
                "Unzureichende Evidenz": "INSUFFICIENT_EVIDENCE",
                "Doppelter Befund": "DUPLICATE",
                "Fachlicher Fehler bestätigt": "FACTUAL_ERROR",
            }
            action = st.selectbox("Befundaktion", list(actions), index=None)
            reason = st.selectbox("Feedbackgrund", list(reasons), index=None)
            rationale = st.text_area("Feedbackbegründung")
            correction = st.text_area("Korrektur / Ergänzung")
            if st.form_submit_button("Befundfeedback speichern"):
                if action is None:
                    st.warning("Befundaktion ausdrücklich auswählen.")
                else:
                    request_backend(
                        "POST",
                        path + "/finding-feedback",
                        json={
                            "finding_id": finding_id,
                            "action": actions[action],
                            "reason": reasons.get(reason),
                            "rationale": rationale,
                            "correction": correction,
                        },
                    )
                    st.rerun()


def render_rules(resolved):
    with st.expander("DHBW Mosbach: Richtlinien, Herkunft und Gültigkeit"):
        st.warning(
            "Richtlinienvorschau: keine aktivierten offiziellen Bewertungskriterien. "
            "Die Begutachtungsdemo verwendet ausdrücklich Beispielkriterien."
        )
        for source in resolved.get("sources", []):
            st.text(f"{source['title']} · {source['version']} · {source['release']}")
            st.link_button("Öffentliche Originalquelle öffnen", source["original_url"])
        for conflict in resolved.get("conflicts", []):
            st.warning(
                f"Regelkonflikt {conflict['key']}: {conflict['status']} – "
                "menschliche Klärung erforderlich."
            )
        if not resolved.get("profile"):
            st.info(
                "Für diese Kombination aus Studiengang, Jahrgang und Arbeitstyp "
                "liegt kein eindeutiges freigegebenes Profil vor."
            )


def render_academic(path, record):
    checks = request_backend("GET", path + "/academic-checks")
    with st.expander("Lokale Formalien- und Quellenprüfung"):
        st.caption(
            "Erst nach Abschluss der unabhängigen Bewertungen sichtbar. "
            "Keine automatische Notenwirkung. NOT_FOUND betrifft nur lokale Teilbestände."
        )
        rows = checks["formal"]["checks"]
        for row in rows:
            st.text(
                f"{row['criterion_id']}: {row['status']} · {row['reason']} · "
                f"{row['source_id']}, {row['source_location']}"
            )
        references = checks["citations"]["references"]
        for row in references:
            st.text(f"Seite {row['entry']['page']}: {row['entry']['raw']}")
            st.text(", ".join(row["statuses"]))
            if st.button("Originalstelle der Quelle öffnen", key="citation_" + row["finding_id"]):
                document = request_backend("GET", path + "/document")
                entry = row["entry"]
                text = document["pages"].get(str(entry["page"]), "")
                if text[entry["start"] : entry["end"]] == entry["raw"]:
                    st.text(text)
                else:
                    st.warning("Originalstelle nicht mehr eindeutig verifizierbar.")
        if not references:
            st.info(
                "Keine unterstützten Literaturverzeichniseinträge extrahiert; "
                "daraus folgt kein Nachweis fehlender Quellen."
            )
        for decision in checks.get("decisions", []):
            st.text(f"{decision['finding_id']}: {decision['decision']} · {decision['rationale']}")
        if record["state"] not in {"FINALIZED", "CANCELLED", "FAILED"}:
            choices = [r["finding_id"] for r in [*rows, *references]]
            if choices:
                with st.form(path + "_academic_decision"):
                    finding = st.selectbox("Lokalen Prüfbefund auswählen", choices)
                    decision = st.selectbox(
                        "Menschliche Bestätigung", ["ACCEPTED", "REJECTED"], index=None
                    )
                    rationale = st.text_area("Begründung zum lokalen Prüfbefund")
                    if st.form_submit_button("Lokale Prüfentscheidung speichern"):
                        if decision is None or not rationale.strip():
                            st.warning("Entscheidung und eigene Begründung erforderlich.")
                        else:
                            request_backend(
                                "POST",
                                path + "/academic-decisions",
                                json={
                                    "finding_id": finding,
                                    "decision": decision,
                                    "rationale": rationale,
                                },
                            )
                            st.rerun()
