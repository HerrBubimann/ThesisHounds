"""Keep a form's read revision across reruns until save or explicit reconciliation."""

from copy import deepcopy

import streamlit as st

from frontend.api_client import BackendError

FIELD_LABELS = {
    "conclusion": "Schlussfolgerung",
    "rationale": "Begründung",
    "text": "Anmerkung",
    "include_ai_finding": "KI-Befund übernehmen",
    "include_in_draft": "Für den Gutachtenentwurf freigegeben",
    "resolution": "Fachliche Konfliktentscheidung",
    "include_finding_ids": "Anzahl zusätzlich freigegebener Befunde",
    "include_s2_finding_ids": "Anzahl zugeordneter Schicht-2-Befunde",
}


def revision_editor(path, scope, current, targets, fields):
    key = path + "_" + scope + "_revision_editor"
    if key not in st.session_state:
        st.session_state[key] = {"revisions": {}, "initial": {}}
    state = st.session_state[key]
    for target in targets:
        entry = current.get(target, {})
        if target not in state["revisions"]:
            state["revisions"][target] = entry.get("revision", 0)
            state["initial"][target] = deepcopy(entry)
    changed = [
        target
        for target in targets
        if current.get(target, {}).get("revision", 0) != state["revisions"][target]
    ]
    if changed:
        st.warning(
            "Ein gespeicherter Stand wurde inzwischen geändert. Ihr Entwurf bleibt erhalten. "
            "Vergleichen Sie die Fassungen vor dem erneuten Speichern."
        )
        for target in changed:
            entry = current.get(target, {})
            with st.expander(
                "Neu gespeicherter Stand: " + entry.get("criterion_id", target), expanded=True
            ):
                for field in fields:
                    if field in entry:
                        value = entry[field]
                        if isinstance(value, bool):
                            value = "Ja" if value else "Nein"
                        elif field in {"include_finding_ids", "include_s2_finding_ids"}:
                            value = len(value)
                        elif value is None:
                            value = "Keine Auswahl"
                        st.text(FIELD_LABELS[field] + ": " + str(value))
        if st.button("Vergleich bestätigen und Entwurf behalten", key=key + "_reconcile"):
            for target in changed:
                state["revisions"][target] = current.get(target, {}).get("revision", 0)
            # Keep widget defaults and draft values stable; only the acknowledged basis changes.
            st.rerun()
    return state


def submit_change(send, path, suffix, payload, state, target):
    try:
        result = send(
            "POST",
            path + suffix,
            json={**payload, "expected_revision": state["revisions"].get(target, 0)},
        )
    except BackendError as exc:
        st.error(str(exc))
        return False
    saved_target = result["id"] if suffix == "/reviewer-notes" else target
    state["revisions"][saved_target] = result["revision"]
    state["initial"].setdefault(saved_target, deepcopy(result))
    return True
