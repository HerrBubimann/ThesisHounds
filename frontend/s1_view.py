"""Layer-1 Cockpit views: pre-release human checklist and post-release S1 catalog results.

Strictly respects human-first and embargo invariants (G7, G11):
- ``render_human_questions`` fetches only static catalog text (13 MENSCH questions, 0 AI content).
- ``render_s1_cockpit`` runs strictly after release and never in MANUAL_ONLY mode; no grades,
  no points and no hidden tendencies are displayed.
"""

import json
from collections import OrderedDict

import streamlit as st

from frontend.api_client import BackendError

PRESET_LABELS = {
    "neutral": "Neutral (Standard)",
    "palleduhn_2026": "Palleduhn 2026 (streng)",
    "individuell": "Individuell",
}

CORE_FIELD_LABELS = (
    ("problem", "Problemstellung"),
    ("ziel", "Zielsetzung"),
    ("hauptfragen", "Hauptforschungsfrage(n)"),
    ("teilfragen", "Teilfragen"),
    ("abgrenzung", "Abgrenzung"),
)

KIND_LABELS = {
    "CRITICISM": "Kritik / Abweichung",
    "STRENGTH": "Stärkenkandidat",
    "QUESTION": "Offene Frage / unklar",
    "OBSERVATION": "Beobachtung",
}

RELEVANCE_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}

# Gate-2 trail labels: fixed maps only, unknown codes are shown as "nicht übersetzt" (never raw).
ANSWER_LABELS = {
    "FULFILLED": "ja",
    "NOT_FULFILLED": "nein",
    "PARTIAL": "teilweise",
    "UNCLEAR": "unklar",
    "NOT_VERIFIABLE": "nicht prüfbar (Extraktion)",
    "NOT_APPLICABLE": "nicht anwendbar",
    "CONTRADICTORY": "widersprüchlich",
}
GATE_VERDICT_LABELS = {
    "SUPPORTED": "Prüfmodell hält die Deutung des Zitats für gestützt (Modellurteil, kein Beweis)",
    "PARTIAL": "Prüfmodell hält die Deutung nur für teilweise gestützt (Modellurteil)",
    "MISINTERPRETED": "Prüfmodell hält das Zitat für fehlgedeutet (Modellurteil)",
    "NLI_CONTRADICTION": "NLI-Modell meldet Widerspruch zum Zitat",
    "COUNTER_LOCATED": "Gegenstelle im Dokument lokalisiert (nur Fundort, Deutung ungeprüft)",
    "NO_COUNTER_IN_SENT_TEXT": "Im gesendeten Textausschnitt keine Gegenstelle gefunden "
    "(keine Abwesenheitsgarantie)",
    "NOT_RUN": "Gate 2 nicht ausgeführt (ausstehend)",
    "NOT_RECORDED": "Ergebnis vor Einführung der Typfelder gespeichert, Verdikt nicht erfasst",
}
GATE_REASON_LABELS = {
    "S1_G2A_PARTIAL": "2a: laut Prüfmodell nur teilweise gestützt",
    "S1_G2A_MISINTERPRETED": "2a: laut Prüfmodell fehlgedeutet",
    "S1_G2A_NLI_CONTRADICTION": "2a: NLI-Widerspruch",
    "S1_G2B_COUNTER_QUOTE_LOCATED": "2b: Gegenstelle lokalisiert",
    "S1_G2A_REJECTED_VERDICT_NOT_RECORDED": "2a: abgelehnt, Verdikt nicht erfasst (Altbestand)",
    "S1_GATE_2_NOT_RUN": "Gate 2 nicht ausgeführt",
    "QUALITY_FILTER_GATE_NOT_PASSED": "gemeinsamer Qualitätsfilter: nicht bestanden",
    "ANSWER_CHANGED_WITHOUT_GATE_CODE": "Antwort geändert ohne Gate-Code",
}
GATE_PROCESS_LABELS = {"S1_GATE_2A": "Gate 2a", "S1_GATE_2B": "Gate 2b"}
UNTRANSLATED = "nicht übersetzt"


def preset_label(preset: str | None) -> str:
    return PRESET_LABELS.get(preset or "neutral", str(preset or "neutral"))


def render_human_questions(path: str, request_backend) -> None:
    """Static checklist of the 13 MENSCH questions; safe before release (0 AI content)."""
    if not st.toggle(
        "13 Gutachter-Leitfragen anzeigen (nur Mensch, ohne KI)",
        key=path + "_show_human_questions",
        help="Statischer Katalogauszug der 13 rein menschlichen Prüffragen (MENSCH). "
        "Enthält keinerlei KI-Ausgaben.",
    ):
        return
    try:
        payload = request_backend("GET", path + "/human-questions")
    except BackendError as exc:
        st.info(str(exc))
        return
    questions = payload.get("questions", [])
    st.caption(
        f"Katalog {payload.get('catalog_version', '')} · Arbeitstyp "
        f"{payload.get('work_type', '')} · {len(questions)} rein menschliche Prüffragen (G7). "
        "Diese Fragen werden niemals von der KI beantwortet."
    )
    grouped: OrderedDict[str, tuple[str, list[dict]]] = OrderedDict()
    for item in questions:
        cid = item["criterion_id"]
        if cid not in grouped:
            grouped[cid] = (item.get("criterion_name", cid), [])
        grouped[cid][1].append(item)
    for cid, (cname, rows) in grouped.items():
        with st.expander(f"{cid} · {cname} ({len(rows)})", expanded=False):
            for row in rows:
                st.markdown(f"**{row['question_id']}:** {row['question']}")
                if row.get("not_applicable_if"):
                    st.caption("Nicht anwendbar, wenn: " + row["not_applicable_if"])


HUMAN_ANSWER_LABELS = {
    "ja": "Ja",
    "nein": "Nein",
    "unklar": "Unklar",
    "nicht_anwendbar": "Nicht anwendbar",
}
TENDENCIES = ["--", "-", "o", "+", "++"]


def load_catalog_human_inputs(path: str, request_backend) -> dict | None:
    """Opt-in (outside the form): load static catalog text for the layer-1 human inputs."""
    if not st.toggle(
        "Schicht 1 mit erfassen: 13 MENSCH-Fragen und 18 DHBW-Kriterien (optional)",
        key=path + "_s1_human_inputs",
        help="Ihre Antworten bleiben Teil der unabhängigen Erstbewertung. Die KI sieht sie nie; "
        "erst nach der Freigabe wirken 'nicht relevant' (G5) und 4.4-M1 auf die Zählung.",
    ):
        return None
    try:
        return request_backend("GET", path + "/human-questions")
    except BackendError as exc:
        st.info(str(exc))
        return None


def render_catalog_human_form(path: str, catalog: dict | None) -> dict:
    """Inside the human form: optional answers to MENSCH questions and the 18 criteria."""
    if not catalog:
        return {"question_answers": [], "catalog_criteria": []}
    answers, criteria = [], []
    with st.expander("Schicht 1 · 13 MENSCH-Fragen (nur Mensch, G7)", expanded=False):
        for question in catalog.get("questions", []):
            qid = question["question_id"]
            options = [
                o
                for o in HUMAN_ANSWER_LABELS
                if o != "nicht_anwendbar" or question.get("not_applicable_if")
            ]
            choice = st.selectbox(
                f"{qid}: {question['question']}",
                options,
                index=None,
                format_func=HUMAN_ANSWER_LABELS.get,
                placeholder="Nicht beantwortet",
                key=f"{path}_m_{qid}",
            )
            if choice:
                answers.append({"question_id": qid, "answer": choice})
    with st.expander("Schicht 1 · 18 DHBW-Kriterien (optional, ohne Note)", expanded=False):
        st.caption(
            "Eigene Tendenz je Kriterium (--, -, o, +, ++) und 'nicht relevant' nur dort, wo "
            "der Katalog es zulässt (G5). Keine Punkte und keine Note."
        )
        for criterion in catalog.get("criteria", []):
            cid = criterion["criterion_id"]
            left, right = st.columns([3, 2])
            tendency = left.selectbox(
                f"{cid} · {criterion['name']}",
                TENDENCIES,
                index=None,
                placeholder="Keine Angabe",
                key=f"{path}_c_{cid}",
            )
            not_relevant = (
                right.checkbox(
                    "Nicht relevant",
                    key=f"{path}_nr_{cid}",
                    help=criterion.get("not_relevant_condition") or None,
                )
                if criterion.get("not_relevant_allowed")
                else False
            )
            if tendency or not_relevant:
                criteria.append(
                    {"criterion_id": cid, "tendency": tendency, "not_relevant": not_relevant}
                )
    return {"question_answers": answers, "catalog_criteria": criteria}


def render_human_aids(path: str, record: dict, request_backend) -> None:
    """Post-release hints for MENSCH questions (deterministic, never an answer)."""
    if not record.get("ai_released") or record.get("mode") == "MANUAL_ONLY":
        return
    st.subheader("Hilfen zu den MENSCH-Fragen (Hinweise, keine Antworten)")
    with st.expander("Material importieren (Aufgabenstellung, Zustimmung, Plagiatsbericht)"):
        with st.form(path + "_human_aid_inputs"):
            task = st.text_area("Aufgabenstellung (Text)", max_chars=8000, key=path + "_aid_task")
            consent = st.text_area(
                "Zustimmung der Betreuer:in zur Umfangsabweichung (Text)",
                max_chars=4000,
                key=path + "_aid_consent",
            )
            report = st.text_area(
                "Plagiatsbericht (JSON-Liste mit passage, source, similarity)",
                max_chars=60000,
                key=path + "_aid_report",
            )
            confirmed = st.checkbox(
                "Nur synthetisches oder autorisiertes öffentliches Testmaterial",
                key=path + "_aid_confirm",
            )
            if st.form_submit_button("Material speichern"):
                try:
                    items = json.loads(report) if report.strip() else []
                except json.JSONDecodeError:
                    st.warning("Plagiatsbericht ist kein gültiges JSON.")
                    items = None
                if items is not None and not confirmed:
                    st.warning("Bitte bestätigen, dass nur zulässiges Testmaterial genutzt wird.")
                elif items is not None:
                    try:
                        request_backend(
                            "PUT",
                            path + "/human-aids/inputs",
                            json={
                                "task_statement": task,
                                "supervisor_consent_text": consent,
                                "plagiarism_report": items,
                                "synthetic_or_authorized_public_test_data": True,
                            },
                        )
                        st.success("Material gespeichert.")
                    except BackendError as exc:
                        st.info(str(exc))
    if not st.toggle("Hilfen laden", key=path + "_show_human_aids"):
        return
    try:
        data = request_backend("GET", path + "/human-aids")
    except BackendError as exc:
        st.info(str(exc))
        return
    st.caption(data.get("disclaimer", ""))
    for aid in data.get("aids", []):
        with st.container(border=True):
            st.markdown(f"**{aid['question_id']}** · {aid['aid']} · Status: {aid['status']}")
            details = {
                k: v
                for k, v in aid.items()
                if k not in {"question_id", "aid", "status", "note", "items"}
            }
            if details:
                st.json(details, expanded=False)
            for item in aid.get("items", []):
                where = ", ".join(map(str, item["pages"])) or "nicht gefunden (UNKLAR)"
                # Passages and source names come from the thesis/report text: plain text only.
                st.text(f"„{item['passage']}“ · Quelle: {item['source']} · Seiten: {where}")
            if aid.get("note"):
                st.caption(aid["note"])


def render_s1_cockpit(path: str, record: dict, request_backend) -> None:
    """Post-release Layer-1 view: evidence first, counts only, no grades or points."""
    if not record.get("ai_released") or record.get("mode") == "MANUAL_ONLY":
        return
    st.subheader("Schicht 1 · Strukturierter Prüffragenkatalog (Entwurf)")
    st.caption(
        "Aktives Betreuer-Preset: "
        + preset_label(record.get("supervisor_preset"))
        + " · Entwurf ohne Fachfreigabe, keine automatische Notenwirkung, keine Punkte, "
        "Tendenzen bleiben ausgeblendet (OF-10)."
    )
    if not st.toggle(
        "Schicht-1-Ergebnisse (Katalog 4/18/126) laden",
        key=path + "_show_s1_results",
        help="Lädt die im unabhängigen KI-Lauf gespeicherten Schicht-1-Ergebnisse "
        "(read-only nach Freigabe).",
    ):
        return
    try:
        data = request_backend("GET", path + "/s1-results")
    except BackendError as exc:
        st.info(str(exc))
        return
    _render_s1_header(data)
    _render_research_core(data.get("research_core") or {})
    _render_standard_rule(data.get("standard_rule"), data.get("standard_rule_status", ""))
    adjusted = data.get("human_adjusted_rule")
    if adjusted:
        inputs = adjusted.get("human_inputs") or {}
        st.markdown("**Neu gezählt mit Ihren Angaben nach Freigabe (G5, 4.4-M1)**")
        st.caption(
            "Nicht relevant: "
            + (", ".join(inputs.get("not_relevant") or []) or "—")
            + " · Zustimmung 4.4-M1: "
            + (inputs.get("consent_4_4_m1") or "unbekannt")
            + " · Das unabhängige KI-Ergebnis oben bleibt unverändert."
        )
        _render_standard_rule(adjusted, "AFTER_RELEASE_HUMAN_INPUTS")
    trail = data.get("gate_changes") or []
    if trail:
        # A question may have no visible card (filters, display limit, preset or no finding).
        with st.expander(f"Alle Gate-2-Prüfungen unabhängig vom Befundfilter ({len(trail)})"):
            for row in trail:
                st.text(row["question_id"])
                _gate_trail(row)
    changes = {row["question_id"]: row for row in trail}
    _render_uncounted_answers(data, changes)
    _render_s1_findings(path, data.get("findings", []), data.get("sub_checks", []), changes)
    _render_s1_budget(data.get("budget") or {}, data.get("notes") or [])


def _render_uncounted_answers(data: dict, changes: dict) -> None:
    """Answers the shared filter did not pass although they never took a gate-2 route."""
    answers = {row["question_id"]: row.get("answer") for row in data.get("question_coverage", [])}
    rows = [
        (row["question_id"], answers.get(row["question_id"]))
        for row in data.get("quality_filter_gate_report", [])
        if row.get("status") != "PASSED"
        and row["question_id"] not in changes
        and answers.get(row["question_id"]) not in {None, "UNCLEAR", "NOT_VERIFIABLE"}
    ]
    if not rows:
        return
    with st.expander(f"Antworten ohne bestandene Belegprüfung im gemeinsamen Filter ({len(rows)})"):
        st.caption(
            "Die gespeicherte Antwort bleibt sichtbar, gilt in der Standardregel aber nicht als "
            "bestanden (maschinelle Prüfung, kein menschliches Urteil)."
        )
        for question_id, answer in rows:
            st.text(
                f"{question_id} · gespeicherte Antwort: {ANSWER_LABELS.get(answer, UNTRANSLATED)}"
            )


def _render_s1_header(data: dict) -> None:
    coverage = data.get("question_coverage", [])
    reviewed = sum(row.get("disposition") == "REVIEWED" for row in coverage)
    not_run = sum(row.get("disposition") == "NOT_RUN" for row in coverage)
    human = sum(row.get("disposition") == "HUMAN_REQUIRED" for row in coverage)
    report = data.get("gate_report", [])
    evaluated = sum(row.get("status") != "PENDING" for row in report)
    cols = st.columns(5)
    cols[0].metric("Von KI beantwortete Fragen (S1)", reviewed)
    cols[1].metric("Nicht ausgeführt", not_run)
    cols[2].metric("Nur Mensch (G7)", human)
    cols[3].metric("Gate 2 ausgewertet", evaluated)
    cols[4].metric("Gate 2 ausstehend", len(report) - evaluated)
    gate_model = data.get("gate_model_id") or "ausstehend (kein Zweitmodell)"
    st.caption(
        f"Katalog {data.get('catalog_version', '')} (Entwurf, Fachfreigabe ausstehend) · "
        f"Arbeitstyp {data.get('work_type', '')} · "
        f"Preset: {preset_label(data.get('supervisor_preset'))} · "
        f"Arbeitsmodell: {data.get('model_id', '')} · Gate 2: {gate_model}"
    )


def _render_research_core(core_meta: dict) -> None:
    if not core_meta:
        return
    status = core_meta.get("status", "EMPTY")
    verified = core_meta.get("verified_spans", 0)
    rejected = core_meta.get("rejected_quotes", 0)
    with st.expander(
        f"Struktur-Extrakt (research_core) · Status: {status} · {verified} im Text lokalisierte "
        "Stellen",
        expanded=False,
    ):
        st.caption(
            f"Herkunft: {core_meta.get('provenance', 'MODEL_INTERPRETATION')} · "
            "Semantische Richtigkeit nicht verifiziert; nur Zitat-Offsets deterministisch in "
            f"Python geprüft. Verworfene Zitate: {rejected}."
        )
        if core_meta.get("source_areas"):
            st.caption("Suchbereiche: " + ", ".join(core_meta["source_areas"]))
        if core_meta.get("note"):
            st.caption("Hinweis: " + str(core_meta["note"]))
        fields = core_meta.get("fields") or {}
        any_span = False
        for key, title in CORE_FIELD_LABELS:
            spans = fields.get(key) or []
            if not spans:
                continue
            any_span = True
            st.markdown(f"**{title}**")
            for span in spans:
                st.caption(
                    f"PDF-Seite {span['page']} · Zeichen {span['start']}–{span['end']} · "
                    "MODEL_INTERPRETATION"
                )
                st.text(span["quote"])
        if not any_span:
            st.info("Keine lokalisierten research_core-Fundstellen vorhanden.")


def _render_standard_rule(rule: dict | None, rule_status: str) -> None:
    if not rule:
        return
    st.markdown("**Kriterien-Zählung nach Gate 2 (Standardregel, ohne Tendenz und ohne Punkte)**")
    st.caption(
        f"Status: {rule_status} · Regelversion: {rule.get('rule_version', '')} · "
        "Tendenzen ausgeblendet (OF-10), Punktevergabe deaktiviert (G12), "
        "keine automatische Notenwirkung."
    )
    for block in rule.get("blocks", []):
        if block.get("candidate_extreme_defect"):
            reasons = ", ".join(block.get("reasons") or [])
            st.warning(
                f"Kandidat extremer Mangel (Block {block['block_id']}): {reasons or 'K.o.-Hinweis'}"
                " — keine automatische Ablehnung, menschliche Prüfung und Begründung erforderlich."
            )
    rows = []
    for item in rule.get("criteria", []):
        k_n = item.get("k_n", 0)
        e_n = item.get("e_n", 0)
        k_text = f"{item.get('k_yes_min', 0)}–{item.get('k_yes_max', 0)} / {k_n}" if k_n else "—"
        e_text = f"{item.get('e_yes_min', 0)}–{item.get('e_yes_max', 0)} / {e_n}" if e_n else "—"
        # Deterministic rule on model answers, not a human confirmation.
        ko = (
            "Regelkandidat in jeder Lesart (menschlich prüfen)"
            if item.get("ko_certain")
            else ("Regelkandidat nur bei unklaren Antworten" if item.get("ko_possible") else "Nein")
        )
        rows.append(
            {
                "Kriterium": item["criterion_id"],
                "Block": item["block_id"],
                "Kern erfüllt (min–max)": k_text,
                "Exzellenz erfüllt (min–max)": e_text,
                "Unklar": len(item.get("unclear_ids") or []),
                "Ausgeschlossen": len(item.get("excluded") or {}),
                "K.o.-Kandidat": ko,
                "Status": item.get("status", ""),
            }
        )
        if item.get("tendency"):  # only when OF-10 is switched on locally
            rows[-1]["Tendenz (Vorschlag)"] = item["tendency"]
    if rows:
        with st.expander("Zählung je Kriterium (18 Kriterien, ohne Tendenz)", expanded=False):
            st.dataframe(rows, hide_index=True, width="stretch")


def _finding_card(finding: dict, change: dict | None = None) -> None:
    prov = (finding.get("provenance") or [{}])[0]
    gate = prov.get("gate", "1")
    gate_status = prov.get("gate_status")
    gate_text = f"Gate {gate} ({gate_status})" if gate_status else f"Gate {gate}"
    kind_text = KIND_LABELS.get(finding.get("kind", ""), finding.get("kind", ""))
    # Description and certainty reason may carry model or document text: plain text, never Markdown.
    st.text(finding["description"])
    st.text(
        f"Kriterium {', '.join(finding.get('criterion_ids', []))} · Modul {finding['module']} · "
        f"Art: {kind_text} · Relevanz: {finding['relevance']} · "
        f"Belegsicherheit: {finding['evidence_certainty']} · {gate_text}"
    )
    if change:
        _gate_trail(change)
    st.caption("Modellbegründung inkl. Systemzusatz (Freitext, nicht maßgeblich):")
    st.text(finding.get("rationale", ""))
    if finding.get("evidence_ids"):
        st.text("Belegstellen: " + ", ".join(finding["evidence_ids"][:8]))
    st.text("Belegsicherheit: " + finding.get("certainty_reason", ""))
    if finding.get("uncertainties"):
        st.text("Unsicherheiten / Hinweise: " + ", ".join(finding["uncertainties"]))


def _gate_trail(change: dict) -> None:
    """Machine gate-2 trail: frozen original, gate result, stored answer, fixed reason codes.

    Built from fixed label maps; the counter passage is document text and stays plain text.
    """
    original = ANSWER_LABELS.get(change.get("pre_gate_answer"), UNTRANSLATED)
    if change.get("pre_gate_answer_source") == "ROUTE_INVARIANT":
        original += " (aus der Gate-Route abgeleitet)"
    stored = ANSWER_LABELS.get(change.get("post_gate_answer"), UNTRANSLATED)
    reasons = [GATE_REASON_LABELS.get(c, UNTRANSLATED) for c in change.get("reason_codes", [])]
    st.caption("Maschinelle Prüfspur Gate 2 (kein menschliches Urteil):")
    st.text(
        f"Ursprüngliche Modellantwort (vor Gate 2, eingefroren): {original}\n"
        f"{GATE_PROCESS_LABELS.get(change.get('process'), UNTRANSLATED)}: "
        f"{GATE_VERDICT_LABELS.get(change.get('verdict'), UNTRANSLATED)}\n"
        f"Systemstatus nach Gate 2 (maschinell): {stored} · zählt in der Standardregel: "
        f"{'ja' if change.get('rule_gate_passed') else 'nein'}\n"
        f"Änderungsgrund: {', '.join(reasons) or 'keine Änderung'} "
        f"[{', '.join(change.get('reason_codes', [])) or '-'}]\n"
        f"Prüfmodell: {change.get('gate_model_id') or 'ausstehend'} · Gate-Version: "
        f"{change.get('gate_version') or '-'} · Zeitpunkt: {change.get('decided_at') or '-'}"
    )
    for text in dict.fromkeys(
        (change.get("pre_gate_rationale"), change.get("pre_gate_absence_reason"))
    ):
        if text:
            st.caption("Begründung vor Gate 2 (Modelltext)")
            st.code(text, language=None, wrap_lines=True)
    counter = change.get("counter_evidence")
    if counter:
        st.caption(
            "Gegenstelle aus dem Dokument: nur Fundort gefunden; ob sie die Frage beantwortet, "
            "ist nicht geprüft."
        )
        st.text(
            f"PDF-Seite {counter.get('page')} · Zeichen {counter.get('start')}–{counter.get('end')}"
        )
        st.code(counter.get("quote", ""), language=None, wrap_lines=True)


def _render_s1_findings(
    path: str, findings: list[dict], sub_checks: list[dict], changes: dict | None = None
) -> None:
    changes = changes or {}
    regular = [f for f in findings if not f.get("preset_only")]
    preset_findings = [f for f in findings if f.get("preset_only")]
    preset_subs = [s for s in sub_checks if s.get("preset_only")]
    advisory_subs = [s for s in sub_checks if not s.get("preset_only")]

    st.markdown("**Schicht-1-Befunde (keine vorausgewählte Übernahme)**")
    left, right = st.columns(2)
    rel_filter = left.selectbox(
        "Relevanz filtern", ["Alle", "HIGH", "MEDIUM", "LOW"], key=path + "_s1_rel"
    )
    kind_filter = right.selectbox(
        "Befundart filtern",
        ["Alle", "CRITICISM", "STRENGTH", "QUESTION", "OBSERVATION"],
        format_func=lambda v: "Alle" if v == "Alle" else KIND_LABELS.get(v, v),
        key=path + "_s1_kind",
    )
    filtered = [
        f
        for f in regular
        if (rel_filter == "Alle" or f.get("relevance") == rel_filter)
        and (kind_filter == "Alle" or f.get("kind") == kind_filter)
    ]
    filtered.sort(
        key=lambda f: (
            RELEVANCE_ORDER.get(f.get("relevance", "LOW"), 9),
            f.get("question_id") or "",
        )
    )
    primary = [
        f
        for f in filtered
        if f.get("verification_status") != "NOT_VERIFIABLE"
        and (f.get("relevance") in {"HIGH", "MEDIUM"} or f.get("kind") == "STRENGTH")
    ]
    secondary = [f for f in filtered if f not in primary]

    if primary:
        st.caption(f"{len(primary)} relevante Befunde, offene Fragen oder Stärkenkandidaten:")
        for finding in primary[:30]:
            with st.container(border=True):
                _finding_card(finding, changes.get(finding.get("question_id")))
        if len(primary) > 30:
            st.caption(f"Weitere {len(primary) - 30} Befunde über die Filter eingrenzen.")
    else:
        st.info("Keine Befunde für die gewählte Filterkombination.")

    if secondary:
        with st.expander(
            f"Unsichere, nicht prüfbare und niedrig priorisierte Prüffragen ({len(secondary)})",
            expanded=False,
        ):
            for finding in secondary:
                _finding_card(finding, changes.get(finding.get("question_id")))
                st.divider()

    all_preset = [*preset_findings, *preset_subs]
    if all_preset:
        with st.expander(
            f"Preset-Abweichungen ({len(all_preset)} · nur Betreuer-Preset, ohne Regelwirkung)",
            expanded=False,
        ):
            for item in all_preset:
                _finding_card(item)
                st.divider()

    if advisory_subs:
        with st.expander(
            f"Hinweisende Sub-Checks ({len(advisory_subs)} · Pflichtteile, Deckblatt, "
            "Literatur, Stil · ohne Regelwirkung)",
            expanded=False,
        ):
            for item in advisory_subs:
                _finding_card(item)
                st.divider()


def _render_s1_budget(budget: dict, notes: list[str]) -> None:
    with st.expander("Budgetverbrauch & Laufhinweise (vorläufig bis SCRUM-21)", expanded=False):
        if budget:
            st.caption(
                f"S1-Modellaufrufe: {budget.get('used_model_calls', 0)} / "
                f"{budget.get('max_model_calls', 0)} · "
                f"Reservierte Tokens: {budget.get('reserved_tokens', 0)} / "
                f"{budget.get('max_tokens', 0)} · "
                f"Gate-2-Aufrufe: {budget.get('gate_used_model_calls', 0)} / "
                f"{budget.get('gate_max_model_calls', 0)} · "
                f"Status: {budget.get('status', '')}"
            )
        if notes:
            for note in notes:
                st.text(note)
        else:
            st.caption("Keine Laufhinweise.")
