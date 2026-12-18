"""Layer-1 Cockpit views: pre-release human checklist and post-release S1 catalog results.

Strictly respects human-first and embargo invariants (G7, G11):
- ``render_human_questions`` fetches only static catalog text (13 MENSCH questions, 0 AI content).
- ``render_s1_cockpit`` runs strictly after release and never in MANUAL_ONLY mode; no grades,
  no points and no hidden tendencies are displayed.
"""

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
    _render_s1_findings(path, data.get("findings", []), data.get("sub_checks", []))
    _render_s1_budget(data.get("budget") or {}, data.get("notes") or [])


def _render_s1_header(data: dict) -> None:
    coverage = data.get("question_coverage", [])
    reviewed = sum(row.get("disposition") == "REVIEWED" for row in coverage)
    not_run = sum(row.get("disposition") == "NOT_RUN" for row in coverage)
    human = sum(row.get("disposition") == "HUMAN_REQUIRED" for row in coverage)
    gated = len(data.get("gate_report", []))
    cols = st.columns(4)
    cols[0].metric("Geprüfte Fragen (S1)", reviewed)
    cols[1].metric("Nicht ausgeführt", not_run)
    cols[2].metric("Nur Mensch (G7)", human)
    cols[3].metric("Gate-2-geprüft", gated)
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
        f"Struktur-Extrakt (research_core) · Status: {status} · {verified} verifizierte Stellen",
        expanded=verified > 0,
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
            st.info("Keine verifizierten research_core-Fundstellen vorhanden.")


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
        ko = (
            "Bestätigt (prüfen)"
            if item.get("ko_certain")
            else ("Möglich" if item.get("ko_possible") else "Nein")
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
            }
        )
    if rows:
        with st.expander("Zählung je Kriterium (18 Kriterien, ohne Tendenz)", expanded=False):
            st.dataframe(rows, hide_index=True, width="stretch")


def _finding_card(finding: dict) -> None:
    prov = (finding.get("provenance") or [{}])[0]
    gate = prov.get("gate", "1")
    gate_status = prov.get("gate_status")
    gate_text = f"Gate {gate} ({gate_status})" if gate_status else f"Gate {gate}"
    kind_text = KIND_LABELS.get(finding.get("kind", ""), finding.get("kind", ""))
    st.markdown(f"**{finding['description']}**")
    st.caption(
        f"Kriterium {', '.join(finding.get('criterion_ids', []))} · Modul {finding['module']} · "
        f"Art: {kind_text} · Relevanz: {finding['relevance']} · "
        f"Belegsicherheit: {finding['evidence_certainty']} · {gate_text}"
    )
    st.text(finding.get("rationale", ""))
    if finding.get("evidence_ids"):
        st.caption("Belegstellen: " + ", ".join(finding["evidence_ids"][:8]))
    st.caption("Belegsicherheit: " + finding.get("certainty_reason", ""))
    if finding.get("uncertainties"):
        st.caption("Unsicherheiten / Hinweise: " + ", ".join(finding["uncertainties"]))


def _render_s1_findings(path: str, findings: list[dict], sub_checks: list[dict]) -> None:
    regular = [f for f in findings if not f.get("preset_only")]
    preset_findings = [f for f in findings if f.get("preset_only")]
    preset_subs = [s for s in sub_checks if s.get("preset_only")]
    advisory_subs = [s for s in sub_checks if not s.get("preset_only")]

    st.markdown("**Schicht-1-Befunde (Evidenz zuerst, keine vorausgewählte Übernahme)**")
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
                _finding_card(finding)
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
                _finding_card(finding)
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
