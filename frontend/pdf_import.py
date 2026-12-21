"""Upload staging and human extraction review using the existing workflow endpoints."""

import streamlit as st

from frontend import api_client
from frontend.evidence import document_reader
from frontend.navigation import select_assessment

BASE = "/api/v1/assessments/pdf-imports/"
ACTIVE = {"UPLOADED", "VALIDATING", "QUEUED", "EXTRACTING", "STRUCTURING", "PREPARING"}
STATES = {
    "UPLOADED": "Hochgeladen",
    "VALIDATING": "Validierung läuft",
    "QUEUED": "Warteschlange",
    "EXTRACTING": "Textextraktion läuft",
    "STRUCTURING": "Dokumentstruktur wird analysiert",
    "PREPARING": "Aufbereitung läuft",
    "PREVIEW_AVAILABLE": "Textvorschau verfügbar",
    "PARTIALLY_PROCESSED": "Teilweise verarbeitet",
    "FAILED": "Fehlgeschlagen",
    "CANCELLED": "Abgebrochen",
    "ADOPTED": "Für Begutachtung übernommen",
}
ERRORS = {
    "PDF_SIGNATURE_OR_TRAILER_DENIED": "PDF-Signatur ungültig oder Datei beschädigt.",
    "PDF_PAGE_LIMIT": "Die PDF überschreitet die zugelassene Seitenzahl.",
    "PDF_ENCRYPTED": "Passwortgeschützte und verschlüsselte PDFs sind gesperrt.",
    "PDF_ACTIVE_CONTENT": "Aktive Inhalte oder eingebettete Dateien sind gesperrt.",
    "PDF_EXTRACTION_LIMIT": "Extraktionslimit überschritten; nichts wurde abgeschnitten.",
    "PDF_OPERATION_LIMIT": "Eine Seite überschreitet das technische Verarbeitungslimit.",
    "PDF_IMPORT_TIMEOUT": "Zeitlimit überschritten. Sie können es erneut versuchen.",
    "PDF_IMPORT_CANCELLED": "Verarbeitung abgebrochen. Sie können es erneut versuchen.",
    "PDF_PREPARATION_LIMIT": "Die vollständige Abschnittsaufbereitung überschreitet ein Limit.",
    "PDF_SECURITY_OR_PARSER_REJECTED": "PDF beschädigt oder technisch nicht sicher verarbeitbar.",
    "PDF_SECURITY_OR_PARSER_UNAVAILABLE": "Der begrenzte PDF-Worker ist nicht verfügbar.",
}


@st.fragment(run_every="1s")
def import_progress(key):
    row = import_status(BASE + key)
    if row is None:
        return
    if row["state"] not in ACTIVE:
        st.rerun()
    st.text(STATES[row["state"]])
    total, done = row["total_pages"], row["processed_pages"]
    st.progress(done / total if total else 0, text=f"{done} von {total or '?'} Seiten bearbeitet")
    if st.button("PDF-Verarbeitung abbrechen"):
        api_client.request_backend("POST", BASE + key + "/cancel")
        st.rerun()


def import_preview(key):
    path = BASE + key
    row = import_status(path)
    if row is None:
        return
    st.subheader("PDF-Import prüfen")
    st.text(st.session_state.get("wizard_pdf_name", "Ausgewählte PDF"))
    st.caption(f"{row['size_bytes']:,} Bytes · Versuch {row['attempt']} von 3")
    if row["state"] in ACTIVE:
        import_progress(key)
        return
    st.text(STATES.get(row["state"], "Unbekannter Importzustand"))
    if row["error_code"]:
        st.error(ERRORS.get(row["error_code"], "Die PDF-Verarbeitung wurde abgelehnt."))
    st.write(
        f"Gesamt: {row['total_pages']} Seiten · Bearbeitet: {row['processed_pages']} · "
        f"Mit Text: {row['text_pages']} · Nicht auswertbar: {row['unverifiable_pages']}"
    )
    if row["state"] in {"PREVIEW_AVAILABLE", "PARTIALLY_PROCESSED"}:
        if not row["complete"]:
            st.error(
                "Unvollständige Extraktion: Übernahme gesperrt. Leere/gescannte Seiten "
                "benötigen gegebenenfalls OCR. Eine Teilfreigabe ist nicht zugelassen."
            )
        st.info(
            "Die Vollständigkeitsangabe betrifft extrahierbaren Text. Tabellen, Abbildungen, "
            "Formeln und Layout sind visuell nicht verifiziert. Die spätere KI-Prüfung "
            "verwendet begrenzte Abschnitte und weist verbleibende Kontextlücken aus."
        )
        left, right = st.columns(2)
        with left:
            document_reader(path, {"source_sha256": "present"}, height=400)
        with right:
            st.subheader("Erkannte Kapitelstruktur")
            if row["sections"]:
                st.dataframe(row["sections"], hide_index=True)
            else:
                st.caption("Keine Überschriften erkannt; alle Textabschnitte bleiben verfügbar.")
            st.caption(
                f"{len(row['chunks'])} Analyseabschnitte mit exakten Seiten- und Zeichenreferenzen"
            )
            with st.expander("Seitenstatus und Abschnittsreferenzen"):
                st.dataframe(row["pages"], hide_index=True)
                st.dataframe(row["chunks"], hide_index=True)
        confirmed = st.checkbox(
            "Original und Extraktion geprüft; diese Version zur Begutachtung übernehmen",
            key="wizard_import_confirm_" + row["preview_sha256"],
            disabled=not row["complete"],
        )
        if st.button(
            "PDF für Begutachtung übernehmen",
            type="primary",
            disabled=not confirmed or not row["complete"],
        ):
            record = api_client.request_backend(
                "POST",
                path + "/adopt",
                json={"confirmed": True, "preview_sha256": row["preview_sha256"]},
            )
            finish_import(record["id"])
    if row["state"] in {"FAILED", "CANCELLED"}:
        if st.button("PDF-Verarbeitung erneut versuchen", disabled=row["attempt"] >= 3):
            api_client.request_backend("POST", path + "/retry")
            st.rerun()
    if row["state"] == "ADOPTED":
        if st.button("Übernommene Begutachtung öffnen"):
            finish_import(row["assessment_id"])
    with st.expander("Verarbeitungsvorgänge"):
        st.dataframe(row["history"], hide_index=True)
    adopted = row["state"] == "ADOPTED"
    if adopted:
        st.caption(
            "Das Original gehört jetzt zur Begutachtung. Es wird über die Fallverwaltung gelöscht."
        )
    delete_label = "Importmetadaten entfernen" if adopted else "Import verwerfen und Upload löschen"
    if st.button(delete_label):
        api_client.request_backend("DELETE", path)
        st.session_state.pop("wizard_import_id", None)
        for name in ("wizard_upload", "wizard_pdf_bytes", "wizard_pdf_name"):
            st.session_state.pop(name, None)
        st.session_state.wizard_step = 2
        st.rerun()


def finish_import(key):
    select_assessment(key)
    for name in list(st.session_state):
        if name.startswith("wizard_"):
            del st.session_state[name]
    st.rerun()


def import_status(path):
    try:
        return api_client.request_backend("GET", path)
    except api_client.BackendError as exc:
        st.error(str(exc))
        st.info(
            "Der Importstatus ist nicht verfügbar. Nach einem Backendneustart oder Ablauf "
            "der Aufbewahrungsfrist ist ein erneuter Upload nötig. Bei Verbindungsproblemen "
            "zuerst den Status erneut laden."
        )
        if st.button("Zur PDF-Dateiauswahl zurückkehren"):
            st.session_state.pop("wizard_import_id", None)
            st.session_state.wizard_step = 2
            st.rerun()
        return None
