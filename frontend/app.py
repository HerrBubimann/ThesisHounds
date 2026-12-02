"""ThesisHounds shell. FastAPI owns workflow and disclosure policy."""

import sys
from pathlib import Path

# Ensure the project root is in sys.path when running locally without Docker.
_project_root = str(Path(__file__).resolve().parents[1])
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import streamlit as st  # noqa: E402

from frontend import api_client, pages  # noqa: E402
from frontend.api_client import BackendError  # noqa: E402
from frontend.assessment_review import render_assessment_review  # noqa: E402
from frontend.control_center import render_control_center  # noqa: E402
from frontend.design import install_design, page_header  # noqa: E402
from frontend.hpc import render_hpc_batch  # noqa: E402
from frontend.navigation import sidebar  # noqa: E402

st.set_page_config(page_title="ThesisHounds · Begutachtung", page_icon="TH", layout="wide")
install_design()
security = {}
connection_error = None
try:
    security = api_client.request_backend("GET", "/api/v1/security/status")
except BackendError as exc:
    connection_error = str(exc)
page = sidebar(security)
st.title("ThesisHounds")
st.caption("Wissenschaftlich prüfen. Belege nachvollziehen. Menschlich entscheiden.")
if security:
    st.info(
        "Testbetrieb · ausschließlich synthetische oder operatorgeprüfte "
        "öffentliche Dokumente. Keine vertraulichen Arbeiten. "
        "Hochschulfreigabe ausstehend."
    )
if connection_error:
    st.error(connection_error)
    st.write(
        "Der aktuelle Bestand kann nicht geladen werden. Bereits "
        "eingegebene Sitzungsentwürfe bleiben bis zum Sitzungsende "
        "erhalten."
    )
    if st.button("Verbindung erneut prüfen"):
        st.rerun()
else:
    try:
        if page == "Dashboard":
            pages.dashboard()
        elif page == "Neue Begutachtung":
            pages.creation_wizard()
        elif page == "Meine Begutachtungen":
            if st.session_state.get("assessment_id"):
                render_assessment_review()
            else:
                page_header(
                    "Meine Begutachtungen", "Zugängliche Fälle des gemeinsamen Demo-Bestands."
                )
                pages.assessment_list(api_client.request_backend("GET", pages.BASE))
        elif page == "Quellenprüfung":
            pages.sources()
        elif page == "DHBW-Richtlinien":
            pages.knowledge()
        elif page == "Agent Control Center":
            page_header(
                "Agent Control Center",
                "Tatsächliche Laufdaten; Legacy-Demo und Assessment getrennt.",
                area="Technik",
            )
            st.info(
                "Diese Live-Graphen gehören zur Legacy-Demo A–D. "
                "Assessment-Herkunft ist nach Vergleichsfreigabe im jeweiligen "
                "Arbeitsbereich verfügbar. Master-/Supervisor-Aktivität wird "
                "daraus nicht abgeleitet."
            )
            render_control_center()
        elif page == "Model Center":
            pages.models()
        elif page == "Evaluation Lab":
            pages.evaluation()
        elif page == "HPC Batch":
            render_hpc_batch()
        elif page == "Security Center":
            pages.security_center(security)
        elif page == "Systemstatus":
            pages.system_status()
        elif page == "Einstellungen":
            pages.settings()
    except BackendError as exc:
        st.error(str(exc))
        st.caption(
            "Aktion nicht abgeschlossen. Keine automatische Wiederholung einer"
            " schreibenden Anfrage. Bei Zeitüberschreitung erst den Status "
            "prüfen."
        )
        if st.button("Ansicht erneut laden"):
            st.rerun()
