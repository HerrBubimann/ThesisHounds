"""A local countdown displays the backend deadline without extending retention."""

import math
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import streamlit as st


def retention_notice(expires_at: str, *, current_time: datetime | None = None) -> tuple[str, str]:
    deadline = datetime.fromisoformat(expires_at)
    seconds = (deadline - (current_time or datetime.now(UTC))).total_seconds()
    local_deadline = deadline.astimezone(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M %Z")
    if seconds <= 0:
        return "warning", (
            "Die Aufbewahrungsfrist ist abgelaufen. Der Fall kann bereits bereinigt sein. "
            "Bitte den Begutachtungsstatus aktualisieren."
        )
    minutes = max(1, math.ceil(seconds / 60))
    if seconds <= 300:
        return "warning", (
            f"Die Aufbewahrungsfrist endet in {minutes} Minute(n), am {local_deadline}. "
            "Bitte die Begutachtung rechtzeitig abschließen und den Entwurf "
            "bei Bedarf lokal exportieren."
        )
    return "caption", (
        f"Automatische Bereinigung ab {local_deadline} · noch etwa {minutes} Minuten. "
        "Laufende Verarbeitung kann die Bereinigung verzögern."
    )


@st.fragment(run_every="30s")
def render_retention(expires_at: str):
    level, message = retention_notice(expires_at)
    if level == "warning":
        st.warning(message)
    else:
        st.caption(message)
