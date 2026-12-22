"""Evidence Explorer: extracted coordinates never become invented PDF geometry."""

import streamlit as st

from frontend import api_client
from frontend.api_client import BackendError
from frontend.design import details, empty_state, label, status_badges
from frontend.viewmodels import context_issue_message


def document_reader(path, record, *, height=440):
    render_document_text(path, record, height=height)
    render_original_pdf(path, record.get("source_sha256"))


def search_hits(pages, query):
    """Pages containing the query, case-insensitive; a miss proves no absence."""
    needle = query.casefold().strip()
    if not needle:
        return {}
    return {
        page: text.casefold().count(needle)
        for page, text in pages.items()
        if needle in text.casefold()
    }


@st.fragment
def render_document_text(path, record, height=440):
    try:
        document = api_client.request_backend("GET", path + "/document")
    except BackendError as exc:
        st.error(str(exc))
        return
    pages = document["pages"]
    st.subheader("Dokument")
    st.caption("Verifizierter extrahierter Text · kein Layout- oder OCR-Nachweis")
    selector, finder = st.columns([1, 2])
    page = selector.selectbox(
        "Dokumentseite",
        list(pages),
        key=path + "_page",
        format_func=lambda key: f"Seite {key} von {len(pages)}",
    )
    search = finder.text_input("Im Dokument suchen", key=path + "_document_search", max_chars=200)
    text = pages[page]
    if search:
        hits = search_hits(pages, search)
        count = hits.get(page, 0)
        elsewhere = ", ".join(f"S. {key} ({n})" for key, n in hits.items() if key != page)
        st.caption(
            f"{count} Texttreffer auf dieser Seite"
            + (f" · weitere Treffer: {elsewhere}" if elsewhere else "")
            + ". Kein Treffer beweist keine Abwesenheit."
        )
    with st.container(height=height, border=True):
        st.text(text)
    if document.get("extraction_warnings"):
        st.warning("Extraktionshinweise vorhanden; das Original manuell prüfen.")
        for warning in document["extraction_warnings"]:
            st.text(warning)
    details(
        {
            "document_id": document["document_id"],
            "source_sha256": document.get("source_sha256"),
            "text_version": record.get("document_version"),
            "extraction_version": document.get("extraction_version"),
            "parser_version": document.get("parser_version"),
            "structure_version": document.get("structure_version"),
        },
        title="Dokumentversion und Extraktion",
    )


@st.fragment
def render_original_pdf(path, source_sha):
    show = st.toggle("Original-PDF anzeigen", key=path + "_show_pdf", disabled=not source_sha)
    if not source_sha:
        st.caption(
            "Das synthetische Testdokument besitzt keine Original-PDF. Es wird"
            " keine Ersatzdatei als Original ausgegeben."
        )
    elif show:
        try:
            data = api_client.request_pdf(path + "/original-pdf")
            st.pdf(
                data,
                height=620,
                key=path + "_pdf",
                alt="Registrierte Original-PDF der aktuellen Begutachtung",
            )
            st.caption(
                "Lokaler Viewer · Seite im PDF-Viewer selbst wählen. Keine "
                "automatisch synchronisierten PDF-Markierungen ohne bestätigte "
                "Layoutkoordinaten."
            )
        except BackendError as exc:
            st.warning(str(exc))
            st.caption(
                "PDF-Vorschau nicht freigegeben oder Original geändert. Der "
                "extrahierte Text bleibt separat verfügbar."
            )


def evidence_card(path, finding_id):
    evidence = api_client.request_backend("GET", path + "/findings/" + finding_id + "/evidence")
    st.subheader("Originalbeleg")
    if not evidence["matched"]:
        st.warning(
            "Keine eindeutige verifizierte Originaltextstelle. Keine "
            "Markierung oder Bestätigung möglich."
        )
    else:
        # The chapter title is document text written by the author: plain text, never Markdown.
        st.text(
            f"Seite {evidence['page']} · {evidence.get('chapter') or 'Kapitel nicht bestimmt'} "
            f"· Zeichen {evidence['source_start']}–{evidence['source_end']}"
        )
        st.text("Originalzitat: " + evidence["quote"])
        with st.expander("Textkontext", expanded=True):
            st.text(evidence["original_text"])
    st.caption(
        "Offsets beziehen sich auf den extrahierten Seitentext. Ein "
        "Texttreffer beweist keine fachliche Richtigkeit."
    )
    details(
        {
            k: evidence.get(k)
            for k in (
                "document_id",
                "document_version",
                "source_sha256",
                "block_id",
                "extraction_warnings",
            )
        },
        title="Belegversion und Zuordnung",
    )


def render_quality_gate(finding):
    """Show deterministic checks and open questions; no confidence percentages are invented."""
    gate = finding.get("quality_gate") or {}
    with st.expander("Technische Qualitätsprüfung, NLI und Gegenprüfung"):
        st.caption(
            "Technische Validierung ist kein Nachweis wissenschaftlicher Richtigkeit. "
            "Die menschliche Entscheidung bleibt maßgeblich."
        )
        st.text("Gate-Status: " + gate.get("status", "NICHT_GEPRUEFT"))
        for step in gate.get("steps", []):
            st.text(f"{step['step']}. {step['name']}: {step['status']} · {step['detail']}")
        nli = finding.get("nli") or {}
        st.text(
            "NLI (zusätzliche Evidenz, unkalibriert): "
            + (f"{nli.get('label')} ({nli.get('status')})" if nli else "nicht ausgeführt")
        )
        counter = finding.get("counter_evidence") or {}
        if counter:
            scope = counter.get("scope", {})
            st.text(
                f"Gegenbelegsuche: {len(counter.get('candidates', []))} unverifizierte "
                f"Kandidaten · Seiten untersucht: {scope.get('pages_examined')} von "
                f"{scope.get('pages_total')} · Extraktion vollständig: "
                f"{scope.get('document_extraction_complete')}"
            )
            for candidate in counter.get("candidates", []):
                st.text(f"Seite {candidate['page']}: {candidate['text'][:200]}")
            st.caption("Kein Treffer beweist nicht, dass Information fehlt.")
        blind = finding.get("independent_verification") or {}
        if blind:
            st.text(
                "Blinde unabhängige Gegenprüfung: "
                f"{blind.get('relation')} · Modell {blind.get('model_id', 'n/a')} · "
                "Übereinstimmung ist kein Beweis"
            )
        st.text("Sicherheitsstatus: " + finding.get("security_status", "NOT_EVALUATED"))
        if finding.get("open_questions"):
            st.text("Offene fachliche Fragen: " + ", ".join(finding["open_questions"]))
        if finding.get("error_candidates"):
            st.text(
                "Mögliche Fehlerklassen (Kandidaten): " + ", ".join(finding["error_candidates"])
            )


def finding_card(path, finding, feedback):
    with st.container(border=True):
        status_badges(finding.get("kind"), finding.get("evidence_status"))
        st.text(finding.get("description", "Befund ohne Beschreibung"))
        st.text(finding.get("rationale", "Keine Begründung vorhanden"))
        issue = context_issue_message(finding.get("context_trace", {}))
        if issue:
            st.warning(issue)
        if finding.get("performance", {}).get("semantic_execution") == "NOT_EXECUTED_NO_CONTEXT":
            st.warning("Dieser Prüfschritt wurde ohne Modellaufruf zurückgestellt.")
        st.caption("Unsicherheit: " + label(finding.get("uncertainty", "UNKNOWN")))
        if finding.get("conflict"):
            st.warning("Widersprechende Perspektive vorhanden. Menschliche Klärung erforderlich.")
        st.text(
            f"Seite: {finding.get('page') or 'nicht zugeordnet'} "
            f"· Kriterium: {finding['criterion_id']} · Erzeugendes Modell: "
            f"{finding.get('model_id') or finding.get('model') or 'nicht ausgewiesen'}"
        )
        st.caption(
            "Menschliche Befundaktion: "
            + (feedback.get(finding["finding_id"], {}).get("action") or "noch offen")
        )
        st.caption(
            f"Gegenprüfendes Modell: {finding.get('reviewer_model') or 'nicht ausgewiesen'} "
            f"· Verifikation: {finding.get('verification_status') or 'nicht ausgewiesen'}"
        )
        if st.button("Textbeleg öffnen", key="evidence_" + finding["finding_id"]):
            st.session_state.evidence_finding = finding["finding_id"]
        render_quality_gate(finding)
        support, counter = st.columns(2)
        with support:
            st.markdown("**Beleg**")
            st.text(finding.get("quote") or "Keine Originaltextstelle hinterlegt.")
        with counter:
            st.markdown("**Gegenbelege**")
            passages = finding.get("contradicting_evidence") or finding.get("counterevidence") or []
            if not passages:
                st.caption(
                    "Keine Gegenbelege hinterlegt. Das bestätigt keine Widerspruchsfreiheit."
                )
            for passage in passages:
                st.text(str(passage))
        with st.expander("Gegenbelege, Modellherkunft und Verifikation"):
            for key in (
                "strengths",
                "weaknesses",
                "quote",
                "supporting_passages",
                "counterevidence",
                "verification_rounds",
                "scientific_claims",
                "relationships",
            ):
                if finding.get(key):
                    st.text(key)
                    st.text(str(finding[key]))


def review_explorer(path, record, comparison):
    st.subheader("Wissenschaftlicher Arbeitsbereich")
    layout = st.radio(
        "Arbeitsbereich anzeigen als",
        ["Registerkarten", "Drei Spalten"],
        index=1 if st.session_state.get("workspace_layout") == "Drei Spalten" else 0,
        horizontal=True,
        key=path + "_layout",
    )

    def orientation():
        st.subheader("Orientierung")
        st.caption("Kriterien aus dem aktiven Bewertungskatalog")
        for criterion in record["profile"]["criteria"]:
            st.text(criterion["id"] + " · " + criterion["description"])
        st.caption(
            "Kapitel werden nur anhand extrahierter Textstruktur erkannt. "
            "Keine bestätigte PDF-Inhaltsverzeichnis-Zuordnung."
        )

    @st.fragment
    def review():
        # A fragment rerun must recheck disclosure and read fresh feedback, not its old closure.
        try:
            current = api_client.request_backend("GET", path + "/comparison")
        except BackendError as exc:
            st.error(str(exc))
            return
        rows = current["criteria"]
        show_delta = st.checkbox(
            "Abweichungen zur menschlichen Erstbewertung anzeigen",
            value=False,
            key=path + "_show_delta",
        )
        focus = st.selectbox(
            "Kriterium anzeigen",
            ["Alle", *[r["criterion_id"] for r in rows]],
            key=path + "_review_workspace_focus",
        )
        query = st.text_input("Befunde durchsuchen", key=path + "_finding_search", max_chars=200)
        kinds = sorted(
            {
                f["kind"]
                for r in rows
                if r.get("ai")
                for f in [r["ai"], *r["ai"].get("supplemental", [])]
            }
        )
        kind = st.selectbox("Befundkategorie", ["Alle", *kinds], format_func=label)
        order = st.selectbox("Sortierung", ["Bewertungskatalog", "Seitenfolge"])
        feedback = {f["finding_id"]: f for f in current.get("finding_feedback", [])}
        task = st.selectbox(
            "Arbeitsvorrat",
            [
                "Alle Befunde",
                "Ohne Befundfeedback",
                "Beleg prüfen",
                "Widersprüche",
                "Nicht ausgeführt",
            ],
            key=path + "_review_task",
        )
        undecided_only = st.checkbox(
            "Nur Kriterien ohne Schlussentscheidung", key=path + "_undecided"
        )
        decided = {d["criterion_id"] for d in current.get("decisions", [])}
        visible = []
        for row in rows:
            if undecided_only and row["criterion_id"] in decided:
                continue
            if focus != "Alle" and row["criterion_id"] != focus:
                continue
            with st.expander(
                row["criterion_id"]
                + (" · " + label(row["status"]) if show_delta else " · Evidenz"),
                expanded=focus != "Alle",
            ):
                left, right = st.columns(2)
                with left:
                    st.write("**Menschliche Erstbewertung**")
                    human = row.get("human") or {}
                    if show_delta:
                        status_badges(human.get("judgment", "NOT_ASSESSABLE"))
                    for key in (
                        "observations",
                        "strengths",
                        "weaknesses",
                        "rationale",
                        "open_questions",
                    ):
                        if human.get(key):
                            st.text(human[key])
                    st.caption(
                        "Status vergleicht Bewertungskategorien. Semantische Übereinstimmung "
                        "und wissenschaftliche Qualität sind dadurch nicht nachgewiesen."
                    )
                with right:
                    st.write("**Unabhängige KI-Zweitbewertung**")
                    if row.get("ai"):
                        if show_delta:
                            status_badges(row["ai"]["judgment"])
                        st.text(row["ai"]["description"])
                        st.text(row["ai"]["rationale"])
                    else:
                        st.text("Kein bewertbarer KI-Befund vorhanden.")
            if row.get("ai"):
                visible.extend([row["ai"], *row["ai"].get("supplemental", [])])
        visible = [
            f
            for f in visible
            if (kind == "Alle" or f["kind"] == kind)
            and (
                not query
                or query.casefold() in (f["description"] + " " + f["rationale"]).casefold()
            )
        ]
        visible = [
            f
            for f in visible
            if (
                task == "Alle Befunde"
                or task == "Ohne Befundfeedback"
                and f["finding_id"] not in feedback
                or task == "Beleg prüfen"
                and f.get("evidence_status") != "QUOTE_MATCHED"
                or task == "Widersprüche"
                and f.get("conflict")
                or task == "Nicht ausgeführt"
                and f.get("performance", {}).get("semantic_execution") == "NOT_EXECUTED_NO_CONTEXT"
            )
        ]
        st.caption(
            f"{len(visible)} Befunde im gewählten Arbeitsvorrat. "
            "Filter beeinflussen keine Bewertung."
        )
        if order == "Seitenfolge":
            visible.sort(key=lambda f: (f.get("page") or 10**9, f["criterion_id"]))
        if not visible:
            empty_state(
                "Keine passenden Befunde",
                "Filter ändern. Daraus folgt keine Aussage zur Qualität der Arbeit.",
            )
        for finding in visible:
            finding_card(path, finding, feedback)
        allowed = {
            f["finding_id"]
            for r in rows
            if r.get("ai")
            for f in [r["ai"], *r["ai"].get("supplemental", [])]
        }
        selected = st.session_state.get("evidence_finding")
        if selected in allowed:
            evidence_card(path, selected)
        st.caption(
            "Beide Einschätzungen sind neutral dargestellt. Auch Modellkonsens"
            " belegt keine wissenschaftliche Richtigkeit."
        )

    areas = (
        st.columns([1, 2, 2], gap="medium")
        if layout == "Drei Spalten"
        else st.tabs(["Kriterien & Orientierung", "Dokument & Original", "Vergleich & Befunde"])
    )
    for area, renderer in zip(
        areas, (orientation, lambda: document_reader(path, record), review), strict=True
    ):
        with area:
            renderer()
