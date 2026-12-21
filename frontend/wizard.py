"""Session-only navigation for the creation form; authorization stays in the backend."""

import streamlit as st


def initialize_progress(step):
    # Existing browser sessions reached their current step through the former Next gates.
    if "wizard_completed" not in st.session_state:
        st.session_state.wizard_completed = {index: True for index in range(1, step)}


def reachable_step():
    completed = st.session_state.get("wizard_completed", {})
    return next((index for index in range(1, 5) if not completed.get(index)), 5)


def select_step(step):
    if 1 <= step <= reachable_step():
        st.session_state.wizard_step = step


def record_step(step, values, valid, payload):
    previous = dict(st.session_state.get("wizard_step_values", {}))
    completed = dict(st.session_state.get("wizard_completed", {}))
    changed = step in previous and previous[step] != values
    if changed or not valid:
        completed = {index: done for index, done in completed.items() if index < step}
    if changed:
        if step <= 2:
            payload.pop("profile_id", None)
            st.session_state.pop("wizard_profile", None)
            st.session_state.wizard_privacy_confirmed = False
            st.session_state.pop("wizard_privacy", None)
        if step == 1:
            payload.pop("document_id", None)
            st.session_state.pop("wizard_document", None)
            st.session_state.wizard_required_profile_id = None
        if step < 5:
            st.session_state.wizard_final_confirmed = False
            st.session_state.pop("wizard_confirm", None)
    previous[step], completed[step] = values, bool(valid)
    st.session_state.wizard_step_values = previous
    st.session_state.wizard_completed = completed


def clear_pdf_selection():
    for key in ("wizard_upload", "wizard_pdf_bytes", "wizard_pdf_name", "wizard_pdf_sha256"):
        st.session_state.pop(key, None)


def pdf_selection_changed():
    if st.session_state.get("wizard_upload") is None:
        clear_pdf_selection()
