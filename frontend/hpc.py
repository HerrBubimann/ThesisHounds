"""HPC Batch page — submit SLURM inference jobs and track their progress."""

import time

import streamlit as st

from frontend import api_client
from frontend.api_client import BackendError
from frontend.design import empty_state, page_header

_BASE = "/api/v1/hpc"
_POLL_INTERVAL = 5  # seconds between auto-refreshes while a job is active

_STATUS_COLOR = {
    "PENDING": "gray",
    "CONNECTING": "blue",
    "UPLOADING": "blue",
    "SUBMITTED": "blue",
    "RUNNING": "orange",
    "COMPLETED": "green",
    "FAILED": "red",
    "CANCELLED": "gray",
}

_GPU_LABELS = {
    "none": "Keine GPU",
    "v100": "Tesla V100 (1×)",
    "v100x4": "Tesla V100 (4×)",
    "a100": "NVIDIA A100 80 GB",
}


def _badge(status: str) -> str:
    color = _STATUS_COLOR.get(status, "gray")
    return f":{color}[**{status}**]"


def _submit_form() -> None:
    st.subheader("Neuen Job einreichen")
    with st.form("hpc_submit"):
        col1, col2 = st.columns(2)
        engine = col1.selectbox("Engine", ["ollama", "vllm", "magnitude"], index=0)
        gpu = col2.selectbox(
            "GPU-Tier",
            list(_GPU_LABELS.keys()),
            format_func=lambda k: _GPU_LABELS[k],
            index=3,
        )
        models_raw = st.text_input(
            "Modelle (Leerzeichen-getrennt)",
            value="qwen3:8b",
            help="Für Ollama z. B. qwen3:8b llama3:8b. Für vLLM/Magnitude eine exakte Modell-ID.",
        )
        col3, col4, col5, col6 = st.columns(4)
        time_limit = col3.text_input("Zeitlimit (HH:MM:SS)", value="01:00:00")
        cpus = col4.number_input("CPUs", min_value=1, max_value=64, value=8)
        mem = col5.text_input("RAM", value="32G", help="Beispiele: 16G, 32000M")
        repeats = col6.number_input("Wiederholungen", min_value=1, max_value=20, value=1)
        prompts = st.text_input(
            "Prompt-Datei (optional)",
            value="",
            help="Relativer Pfad im Projektordner, z. B. data/prompts.jsonl",
        )
        submitted = st.form_submit_button("Job starten", type="primary")

    if submitted:
        models = [m.strip() for m in models_raw.split() if m.strip()]
        if not models:
            st.error("Mindestens ein Modell angeben.")
            return
        payload = {
            "engine": engine,
            "models": models,
            "gpu": gpu,
            "time_limit": time_limit,
            "cpus": int(cpus),
            "mem": mem,
            "repeats": int(repeats),
            "prompts": prompts.strip() or None,
        }
        try:
            job = api_client.request_backend("POST", f"{_BASE}/jobs", json=payload)
            st.success(f"Job eingereicht · ID: `{job['job_id'][:8]}`")
            st.rerun()
        except BackendError as exc:
            st.error(str(exc))


def _job_card(job: dict) -> None:
    status = job["status"]
    with st.container(border=True):
        head, action = st.columns([5, 1])
        with head:
            st.write(
                f"**{job['engine'].upper()} · {', '.join(job['models'])} · `{job['job_id'][:8]}`**"
            )
            st.write(
                f"{_badge(status)}  "
                f"GPU: {_GPU_LABELS.get(job['gpu'], job['gpu'])}  "
                f"Zeit: {job['time_limit']}  "
                f"CPUs: {job['cpus']}  RAM: {job['mem']}"
            )
            if job.get("slurm_job_id"):
                run_id = job.get("run_id", "–")
                st.caption(f"SLURM-Job: {job['slurm_job_id']}  ·  HPC-Lauf: {run_id}")
            if job.get("error"):
                st.error(job["error"])
            if job.get("log_tail"):
                with st.expander("Log-Ausgabe"):
                    st.code("\n".join(job["log_tail"]), language=None)
        with action:
            if status == "COMPLETED":
                if st.button("Ergebnisse", key=f"res_{job['job_id']}", width="stretch"):
                    st.session_state[f"show_results_{job['job_id']}"] = True
            elif status not in ("FAILED", "CANCELLED"):
                if st.button("Abbrechen", key=f"cancel_{job['job_id']}", width="stretch"):
                    try:
                        api_client.request_backend("POST", f"{_BASE}/jobs/{job['job_id']}/cancel")
                        st.rerun()
                    except BackendError as exc:
                        st.error(str(exc))
            if status in ("COMPLETED", "FAILED", "CANCELLED"):
                if st.button("Löschen", key=f"del_{job['job_id']}", width="stretch"):
                    try:
                        api_client.request_backend("DELETE", f"{_BASE}/jobs/{job['job_id']}")
                        st.rerun()
                    except BackendError as exc:
                        st.error(str(exc))

    if st.session_state.get(f"show_results_{job['job_id']}"):
        _render_results(job["job_id"])


def _render_results(job_id: str) -> None:
    try:
        data = api_client.request_backend("GET", f"{_BASE}/jobs/{job_id}/results")
    except BackendError as exc:
        st.error(str(exc))
        return

    with st.expander("Ergebnisse", expanded=True):
        summary = data.get("summary", {})
        entries = data.get("entries", [])
        if summary:
            st.subheader("Zusammenfassung")
            st.json(summary)
        if entries:
            st.subheader(f"{len(entries)} Einträge (results.jsonl)")
            for i, entry in enumerate(entries[:50]):
                with st.container(border=True):
                    model = entry.get("model", "–")
                    prompt_id = entry.get("prompt_id", entry.get("id", i))
                    st.caption(f"Modell: {model}  ·  Prompt: {prompt_id}")
                    if "response" in entry:
                        st.write(entry["response"])
                    else:
                        st.json(entry)
            if len(entries) > 50:
                st.caption(f"… {len(entries) - 50} weitere Einträge nicht angezeigt.")
        elif not summary:
            st.info("Noch keine Ergebnisdateien vorhanden.")


def _serving_section() -> None:
    """On-demand model service used by every KI call in HPC mode (no content shown)."""
    try:
        status = api_client.request_backend("GET", f"{_BASE}/serving")
    except BackendError as exc:
        st.error(str(exc))
        return
    if not status.get("enabled"):
        return
    st.subheader("Modelldienst auf dem Cluster")
    phase = status.get("phase", "")
    text = status.get("message", "")
    if phase == "FAILED":
        st.error(text)
    elif phase == "READY":
        st.success(text)
    else:
        st.info(text)
    if status.get("embargo"):
        st.caption("Während einer unveröffentlichten Erstbewertung werden Jobdetails verborgen.")
        return
    columns = st.columns(4)
    columns[0].metric("Phase", phase or "–")
    columns[1].metric("Knoten", status.get("node") or "–")
    columns[2].metric("Restlaufzeit", status.get("time_left") or "–")
    columns[3].metric("Leerlauf-Ende", f"{status.get('idle_minutes', '–')} min")
    start, stop = st.columns(2)
    if start.button(
        "Modelldienst jetzt starten",
        disabled=phase not in {"OFF", "FAILED"},
        help="Optional: startet den GPU-Job vor einer Analyse, damit sie nicht warten muss.",
    ):
        try:
            api_client.request_backend("POST", f"{_BASE}/serving/start")
        except BackendError as exc:
            st.error(str(exc))
        st.rerun()
    if stop.button(
        "Jetzt beenden (GPU freigeben)",
        disabled=phase in {"OFF", "STOPPING"},
    ):
        try:
            api_client.request_backend("POST", f"{_BASE}/serving/stop")
        except BackendError as exc:
            st.error(str(exc))
        st.rerun()
    st.divider()


def render_hpc_batch() -> None:
    page_header(
        "HPC Batch",
        "SLURM-Inferenzjobs auf dem DHBW-Mosbach-Cluster einreichen und verfolgen.",
        area="Technik",
    )
    _serving_section()

    # Configuration check
    try:
        cfg = api_client.request_backend("GET", f"{_BASE}/config")
    except BackendError as exc:
        st.error(str(exc))
        return

    if not cfg.get("configured"):
        st.warning(
            "HPC nicht konfiguriert. Einmal in einem Terminal ausführen:\n\n"
            "```\npython infrastructure/scripts/hpc_run.py setup\n```\n\n"
            "Danach diese Seite neu laden."
        )
        return

    _submit_form()
    st.divider()
    st.subheader("Laufende und abgeschlossene Jobs")

    try:
        jobs = api_client.request_backend("GET", f"{_BASE}/jobs")
    except BackendError as exc:
        st.error(str(exc))
        return

    if not jobs:
        empty_state("Noch keine Jobs", "Oben einen neuen Job einreichen.")
        return

    for job in jobs:
        _job_card(job)

    # Auto-refresh while any job is active
    active = any(j["status"] not in ("COMPLETED", "FAILED", "CANCELLED") for j in jobs)
    if active:
        st.caption(f"Automatische Aktualisierung alle {_POLL_INTERVAL} s …")
        time.sleep(_POLL_INTERVAL)
        st.rerun()
