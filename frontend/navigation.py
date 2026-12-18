"""Explicit navigation and session-scoped review selection, no browser persistence."""

import streamlit as st

from frontend import api_client

WORK_PAGES = (
    "Dashboard",
    "Neue Begutachtung",
    "Meine Begutachtungen",
    "Quellenprüfung",
    "DHBW-Richtlinien",
)
TECH_PAGES = (
    "Agent Control Center",
    "Model Center",
    "Evaluation Lab",
    "HPC Batch",
    "Security Center",
    "Systemstatus",
    "Einstellungen",
)
# Backend inference labels of a configured local pilot; anything else is the mock.
PILOT_ENGINES = {
    "LOCAL_OLLAMA_PILOT": "Ollama",
    "LOCAL_VLLM_PILOT": "vLLM",
    "LOCAL_MAGNITUDE_PILOT": "Magnitude",
}


def inference_label(inference):
    if inference == "HPC_VLLM_PILOT":
        return "Modellpilot auf dem HPC-Cluster (vLLM, auf Abruf)"
    engine = PILOT_ENGINES.get(inference)
    return f"lokaler Modellpilot ({engine})" if engine else "Mock-Inferenz"


def navigate(page):
    st.session_state.page = page


def select_assessment(key):
    if st.session_state.get("assessment_id") != key:
        for name in ("evidence_finding", "review_workspace_focus"):
            st.session_state.pop(name, None)
    st.session_state.assessment_id = key
    navigate("Meine Begutachtungen")


def close_assessment():
    """Return to the case list; session drafts of the case stay in this browser session."""
    for name in ("assessment_id", "evidence_finding", "review_workspace_focus"):
        st.session_state.pop(name, None)
    navigate("Meine Begutachtungen")


HPC_PHASE_ICONS = {"READY": "🟢", "FAILED": "🔴", "OFF": "⚪", "HIDDEN": "⚪"}


def hpc_status_caption():
    """One line about the on-demand cluster job; the backend answers from memory."""
    try:
        status = api_client.request_backend("GET", "/api/v1/hpc/serving")
    except api_client.BackendError:
        st.caption("🔴 HPC-Status nicht abrufbar")
        return
    if not status.get("enabled"):
        return
    icon = HPC_PHASE_ICONS.get(status.get("phase"), "🟡")
    st.caption(f"{icon} HPC: {status.get('message', '')}")


def hpc_failure_reason() -> str | None:
    """Reason text of a failed on-demand cluster service, or None. Failures are not
    embargoed by the backend and carry no generated content."""
    try:
        status = api_client.request_backend("GET", "/api/v1/hpc/serving")
    except api_client.BackendError:
        return None
    if status.get("enabled") and status.get("phase") == "FAILED":
        return status.get("message") or None
    return None


def sidebar(security):
    page = st.session_state.get("page", "Dashboard")
    if page not in (*WORK_PAGES, *TECH_PAGES):
        page = "Dashboard"
    with st.sidebar:
        st.markdown('<div class="th-brand">Thesis<span>Hounds</span></div>', unsafe_allow_html=True)
        st.caption("Wissenschaftliche Begutachtung")
        st.divider()
        st.caption("ARBEITSBEREICH")
        for item in WORK_PAGES:
            st.button(
                item,
                key="nav_" + item,
                type="primary" if page == item else "tertiary",
                width="stretch",
                on_click=navigate,
                args=(item,),
            )
        if st.session_state.get("assessment_id"):
            st.caption("Geöffneter Fall · " + str(st.session_state.assessment_id)[:8])
        st.divider()
        with st.expander("Technik & Verwaltung", expanded=page in TECH_PAGES):
            for item in TECH_PAGES:
                st.button(
                    item,
                    key="nav_" + item,
                    type="primary" if page == item else "tertiary",
                    width="stretch",
                    on_click=navigate,
                    args=(item,),
                )
        st.divider()
        if security:
            st.caption("DEVELOPMENT · " + inference_label(security.get("inference")))
            if security.get("inference") == "HPC_VLLM_PILOT":
                hpc_status_caption()
            st.caption("Local-Only · externe Recherche gesperrt")
            st.caption(
                "Gemeinsame Demo-Identität; keine Hochschulanmeldung. Keine vertraulichen Arbeiten."
            )
        else:
            st.caption("Verbindung unterbrochen · Betriebsstatus unbekannt")
        st.caption("Prototyp · kein offizielles DHBW-Produkt")
    return page
