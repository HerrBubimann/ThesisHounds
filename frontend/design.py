"""Local design system. Only static CSS and escaped labels enter HTML."""

from html import escape

import streamlit as st

TOKENS = {
    "accent": "#9F2338",
    "ink": "#202735",
    "muted": "#526071",
    "canvas": "#F6F7F9",
    "surface": "#FFFFFF",
    "border": "#D5DAE2",
    "sidebar": "#202735",
    "focus": "#245FCC",
}

CSS = """
<style>
:root {--th-accent:#9f2338; --th-accent-soft:#f8e9ec; --th-ink:#202735; --th-muted:#526071;
 --th-border:#d5dae2; --th-surface:#fff; --th-focus:#245fcc; --th-ok:#1d6b45;
 --th-ok-soft:#e5f3ec; --th-warn:#8a5a00; --th-warn-soft:#fdf3dc; --th-bad:#9f2338;
 --th-bad-soft:#f8e9ec; --th-info:#1f4f99; --th-info-soft:#e8effb;}
.stApp {background:#f6f7f9; color:var(--th-ink);}
.block-container {max-width:1540px; padding:1.4rem 2.8rem 4rem;}
h1 {font-size:1.75rem!important; letter-spacing:-.03em; font-weight:700!important;
 padding-top:.1rem!important;}
h2 {font-size:1.35rem!important; letter-spacing:-.02em;}
h3 {font-size:1.08rem!important;}
p, li {line-height:1.6;}
[data-testid="stSidebar"] {background:#202735; color:#f8fafc;}
[data-testid="stSidebar"] .stCaption {color:#c9d0dc;}
[data-testid="stSidebar"] button {justify-content:flex-start; min-height:40px;}
[data-testid="stSidebar"] [data-testid="stExpander"] details {
 background:#202735; color:#f8fafc; border-color:#526071;}
[data-testid="stSidebar"] [data-testid="stExpander"] summary {
 background:#303b4d; color:#f8fafc;}
[data-testid="stSidebar"] [data-testid="stExpanderDetails"] {
 background:#202735; color:#f8fafc;}
[data-testid="stSidebar"] button[kind="tertiary"] {color:#f8fafc; background:transparent;}
[data-testid="stSidebar"] button[kind="tertiary"]:hover {
 color:#fff; background:#303b4d;}
[data-testid="stSidebar"] button[kind="primary"] {
 color:#fff; background:var(--th-accent); border-color:var(--th-accent);}
[data-testid="stSidebar"] button:focus-visible {outline-color:#93c5fd!important;}
[data-testid="stMetric"] {background:#fff; border:1px solid var(--th-border);
 padding:1rem 1.2rem; border-radius:10px;}
[data-testid="stMetricLabel"] {color:var(--th-muted);}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:10px;}
[data-testid="stTabs"] [role="tablist"] {gap:.25rem; border-bottom:1px solid var(--th-border);}
[data-testid="stTabs"] [role="tab"] {padding:.55rem .9rem; font-weight:600;}
[data-testid="stMain"] [data-testid="stExpander"] details {
 border-radius:10px; background:#fff;}
button, input, textarea, select {border-radius:6px!important;}
button:focus-visible, a:focus-visible, input:focus-visible, textarea:focus-visible,
[role="combobox"]:focus-visible, [role="tab"]:focus-visible {
 outline:3px solid var(--th-focus)!important; outline-offset:3px!important;}
button {min-height:40px!important;}
.th-eyebrow {font-size:.72rem; font-weight:700; letter-spacing:.12em; text-transform:uppercase;
 color:#526071; margin:0 0 .1rem;}
.th-subtitle {color:var(--th-muted); margin:-.4rem 0 1rem; font-size:.98rem;}
.th-banner {display:flex; flex-wrap:wrap; gap:.4rem 1rem; align-items:center;
 background:var(--th-warn-soft); border:1px solid #ecd9a6; color:#5c4100; border-radius:8px;
 padding:.45rem .9rem; font-size:.84rem; margin-bottom:1rem;}
.th-banner strong {color:#3d2b00;}
.th-status {display:inline-block; border:1px solid #bdc7d3; border-radius:999px;
 padding:.12rem .6rem; background:#edf0f4; color:#243145; font-size:.78rem; font-weight:600;
 margin:0 .4rem .3rem 0;}
.th-status.ok {background:var(--th-ok-soft); border-color:#a9d3bd; color:var(--th-ok);}
.th-status.warn {background:var(--th-warn-soft); border-color:#ecd9a6; color:var(--th-warn);}
.th-status.bad {background:var(--th-bad-soft); border-color:#e5b5be; color:var(--th-bad);}
.th-status.info {background:var(--th-info-soft); border-color:#b6c9ec; color:var(--th-info);}
.th-empty {padding:1.6rem 2rem; border:1px dashed #aab5c3; border-radius:10px; background:#fff;}
.th-empty p {margin:.3rem 0 0; color:var(--th-muted);}
.th-brand {font-weight:750; font-size:1.45rem; letter-spacing:-.04em; color:#fff;
 margin-bottom:.3rem;}
.th-brand span {color:#ee96a4;}
.th-steps {display:flex; flex-wrap:wrap; gap:.35rem; list-style:none; padding:0;
 margin:.2rem 0 1rem;}
.th-steps li {display:flex; align-items:center; gap:.45rem; padding:.38rem .8rem .38rem .45rem;
 border-radius:999px; border:1px solid var(--th-border); background:#fff; font-size:.85rem;
 color:var(--th-muted); margin:0;}
.th-steps li .n {display:inline-flex; width:1.45rem; height:1.45rem; border-radius:50%;
 align-items:center; justify-content:center; font-size:.75rem; font-weight:700;
 background:#edf0f4; color:#526071;}
.th-steps li.done {color:var(--th-ok); border-color:#a9d3bd; background:var(--th-ok-soft);}
.th-steps li.done .n {background:var(--th-ok); color:#fff;}
.th-steps li.current {color:var(--th-ink); border-color:var(--th-accent); font-weight:650;
 box-shadow:0 0 0 1px var(--th-accent) inset;}
.th-steps li.current .n {background:var(--th-accent); color:#fff;}
.st-key-wizard_steps button {border-radius:999px!important; padding:.35rem .8rem;
 font-size:.85rem; background:#fff; border:1px solid var(--th-border);}
.st-key-wizard_steps button[kind="primary"] {background:#fff; color:var(--th-ink);
 border-color:var(--th-accent); box-shadow:0 0 0 1px var(--th-accent) inset;}
.st-key-wizard_steps button:disabled {color:var(--th-muted); opacity:.55;}
.th-next {border-left:4px solid var(--th-accent); background:#fff; border-radius:8px;
 padding:.8rem 1.1rem; margin:.2rem 0 .8rem; border-top:1px solid var(--th-border);
 border-right:1px solid var(--th-border); border-bottom:1px solid var(--th-border);}
.th-next .label {font-size:.72rem; font-weight:700; letter-spacing:.1em; text-transform:uppercase;
 color:var(--th-accent);}
.th-next .text {font-size:1rem; margin-top:.15rem;}
.th-meta {color:var(--th-muted); font-size:.86rem; margin:-.3rem 0 .7rem;}
.th-meta span + span::before {content:"·"; margin:0 .45rem; color:#9aa5b4;}
[data-testid="stAppDeployButton"] {display:none;}
@media(max-width:1000px) {.block-container {padding:1.2rem 1.2rem 3rem;}}
@media(max-width:700px) {h1 {font-size:1.45rem!important;}
 .block-container {padding:3.5rem .8rem 2rem;}}
@media(prefers-reduced-motion:reduce) {*,*::before,*::after {animation:none!important;
 transition:none!important;}}
</style>
"""

LABELS = {
    "PROFILE_SELECTED": "Erstbewertung offen",
    "INDEPENDENT_REVIEWS_RUNNING": "Unabhängige Prüfungen laufen",
    "AI_REVIEW_COMPLETED": "KI fertig · Inhalte gesperrt",
    "HUMAN_REVIEW_COMPLETED": "Erstbewertung abgeschlossen",
    "READY_FOR_COMPARISON": "Vergleich freigegeben",
    "DISCUSSION_IN_PROGRESS": "Menschliche Prüfung",
    "READY_FOR_FINALIZATION": "Bereit zum Abschluss",
    "FINALIZED": "Menschlich freigegeben",
    "CANCELLED": "Abgebrochen",
    "FAILED": "Fehlgeschlagen",
    "POSITIVE": "Positiv",
    "MIXED": "Gemischt",
    "NEGATIVE": "Kritisch",
    "NOT_ASSESSABLE": "Nicht bewertbar",
    "QUOTE_MATCHED": "Textstelle lokalisiert · Inhalt ungeprüft",
    "AGREEMENT": "Übereinstimmende Einschätzung",
    "PARTIAL_AGREEMENT": "Teilweise übereinstimmend",
    "DISAGREEMENT": "Unterschiedliche Einschätzung",
    "UNVERIFIABLE": "Nicht überprüfbar",
    "STRENGTH": "Wissenschaftliche Stärke",
    "WEAKNESS": "Wissenschaftliche Schwäche",
    "METHOD_CONCERN": "Methodische Auffälligkeit",
    "FORMAL_ISSUE": "Formale Auffälligkeit",
    "SOURCE_ISSUE": "Quellenproblem",
    "OPEN_QUESTION": "Offene Frage",
    "SECURITY_INCIDENT": "Sicherheitsverdacht",
    "IMPROVEMENT_SUGGESTION": "Verbesserungsvorschlag",
    "VERIFIED_METADATA": "Metadaten stimmen mit lokalem Eintrag überein",
    "METADATA_MISMATCH": "Metadatenkonflikt",
    "NOT_FOUND": "Im lokalen Bestand nicht gefunden",
    "INTERNAL_SOURCE": "Als intern gekennzeichnet · kein DOI-Abgleich",
    "RESEARCH_BLOCKED_BY_PRIVACY": "Recherche durch Datenschutz gesperrt",
    "MANUAL_REVIEW_REQUIRED": "Menschliche Prüfung erforderlich",
    "RETRACTED": "Retraktionshinweis vorhanden",
    "PROVIDER_CONFLICT": "Widersprüchliche Metadatenbestände",
    "FUZZY_MATCH_CANDIDATE": "Ähnlicher Eintrag · unbestätigter Kandidat",
    "PARTIAL_METADATA": "Metadaten nur teilweise überprüfbar",
    "LOW": "Niedrig",
    "HIGH": "Hoch",
    "UNKNOWN": "Nicht ausgewiesen",
    "AI_ASSISTED": "Mit unabhängiger KI-Zweitbewertung",
    "MANUAL_ONLY": "Rein menschlich ohne KI",
}

# Tone is presentation only: it never ranks the quality of a thesis.
TONES = {
    "FINALIZED": "ok",
    "READY_FOR_FINALIZATION": "info",
    "READY_FOR_COMPARISON": "info",
    "DISCUSSION_IN_PROGRESS": "info",
    "INDEPENDENT_REVIEWS_RUNNING": "info",
    "QUOTE_MATCHED": "info",
    "VERIFIED_METADATA": "ok",
    "CANCELLED": "warn",
    "FAILED": "bad",
    "DISAGREEMENT": "warn",
    "PARTIAL_AGREEMENT": "warn",
    "UNVERIFIABLE": "warn",
    "METADATA_MISMATCH": "warn",
    "MANUAL_REVIEW_REQUIRED": "warn",
    "RETRACTED": "bad",
    "SECURITY_INCIDENT": "bad",
    "RESTRICTED": "warn",
}


def label(value):
    return LABELS.get(value, value or "Nicht erhoben")


def install_design():
    st.markdown(CSS, unsafe_allow_html=True)


def test_mode_banner():
    st.markdown(
        '<div class="th-banner" role="note"><strong>Testbetrieb</strong>'
        "<span>Nur synthetische oder operatorgeprüfte öffentliche Dokumente</span>"
        "<span>Keine vertraulichen Arbeiten</span>"
        "<span>Hochschulfreigabe ausstehend</span></div>",
        unsafe_allow_html=True,
    )


def page_header(title, subtitle, *, area="Begutachtung"):
    st.markdown(f'<p class="th-eyebrow">{escape(area)}</p>', unsafe_allow_html=True)
    st.title(title, anchor=False)
    st.markdown(f'<p class="th-subtitle">{escape(subtitle)}</p>', unsafe_allow_html=True)


def meta_line(*parts):
    st.markdown(
        '<p class="th-meta">'
        + "".join(f"<span>{escape(str(part))}</span>" for part in parts if part)
        + "</p>",
        unsafe_allow_html=True,
    )


def status_badges(*values):
    st.markdown(
        "".join(
            f'<span class="th-status {TONES.get(v, "")}">{escape(str(label(v)))}</span>'
            for v in values
        ),
        unsafe_allow_html=True,
    )


def empty_state(title, description):
    st.markdown(
        f'<div class="th-empty"><strong>{escape(title)}</strong><p>{escape(description)}</p></div>',
        unsafe_allow_html=True,
    )


def details(data, *, title="Technische Details"):
    with st.expander(title):
        st.json(data)


def stepper(stages):
    """Render (title, done) pairs; the first open stage is marked as current."""
    current = next((index for index, (_, done) in enumerate(stages) if not done), None)
    items = []
    for index, (title, done) in enumerate(stages):
        state = "done" if done else "current" if index == current else ""
        mark = "✓" if done else str(index + 1)
        aria = ' aria-current="step"' if state == "current" else ""
        items.append(
            f'<li class="{state}"{aria}><span class="n" aria-hidden="true">{mark}</span>'
            f"{escape(title)}</li>"
        )
    st.markdown(
        '<ol class="th-steps" aria-label="Fortschritt">' + "".join(items) + "</ol>",
        unsafe_allow_html=True,
    )
    # Screen readers and text assertions get the same progress as plain text.
    st.caption(
        "Fortschritt: " + "   /   ".join(("✓ " if done else "○ ") + title for title, done in stages)
    )


def next_step(text, *, heading="Ihr nächster Schritt"):
    st.markdown(
        f'<div class="th-next" role="status"><div class="label">{escape(heading)}</div>'
        f'<div class="text">{escape(text)}</div></div>',
        unsafe_allow_html=True,
    )


def wizard_stepper(titles, current, completed, reachable, on_select):
    """Native keyboard-accessible buttons; future steps stay disabled until prerequisites pass."""
    with st.container(horizontal=True, gap="small", key="wizard_steps"):
        for index, title in enumerate(titles, 1):
            mark = "✓" if completed.get(index) and index != current else str(index)
            st.button(
                f"{mark} {title}",
                key=f"wizard_nav_{index}",
                type="primary" if index == current else "secondary",
                disabled=index > reachable,
                width="content",
                on_click=on_select,
                args=(index,),
                help="Schritt öffnen"
                if index <= reachable
                else "Zuerst die vorherigen Schritte abschließen",
            )


def review_stages(record):
    stages = [
        ("Angelegt", True),
        ("Menschliche Erstbewertung", bool(record.get("human_completed"))),
        ("Unabhängige KI-Prüfung", record.get("ai_state") == "COMPLETED"),
        ("Vergleich freigegeben", bool(record.get("ai_released"))),
        ("Menschlicher Abschluss", record.get("state") == "FINALIZED"),
    ]
    if record.get("mode") == "MANUAL_ONLY":
        stages = [stages[0], stages[1], stages[-1]]
    return stages


def assessment_phase(record):
    stepper(review_stages(record))
    if record["ai_state"] == "RUNNING":
        st.info(
            "KI-Prüfung läuft. Dauer und Zwischenschritte sind noch nicht "
            "bestimmbar. Inhalte bleiben bis zur Freigabe gesperrt."
        )
