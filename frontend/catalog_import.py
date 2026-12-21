"""Optional reviewer reference catalog (PDF/DOCX) as an editable per-case draft.

The backend enforces every rule (DRAFT status, ID preservation, AI separation); this page only
shows the extraction, its flags and the human edits.
"""

import base64
import math

import streamlit as st

FLAG_LABELS = {
    "MISSING_DESCRIPTION": "Beschreibung fehlt",
    "WEIGHT_AMBIGUOUS": "Gewichtung unklar",
    "WEIGHT_UNIT_UNCLEAR": "Einheit der Gewichtung unklar",
    "WEIGHT_DIFFERS_FROM_CATALOG": "Gewichtung weicht vom Katalog ab",
    "ID_CONFLICT": "Nummer/ID widerspricht dem Katalog",
    "DUPLICATE_MATCH": "Mehrfach zugeordnet",
    "SECTION_MISMATCH": "Abschnitt passt nicht zum Katalog",
    "POSSIBLE_INSTRUCTION": "Mögliche eingebettete Anweisung",
}
WARNING_LABELS = {
    "FILLED_CASE_VALUES_IGNORED": "Ausgefüllte Fallwerte (Kreuze, Punkte, Bemerkungen) ignoriert.",
    "TEXT_OUTSIDE_SECTIONS_NOT_IMPORTED": (
        "Text außerhalb der Bewertungsabschnitte nicht übernommen."
    ),
    "WEIGHT_SUM_MISMATCH": "Die Summe der Abschnittsgewichte passt nicht zur Gesamtangabe.",
    "WEIGHTS_NOT_STATED": "Nicht für alle Abschnitte ist eine Gewichtung angegeben.",
    "POSSIBLE_INSTRUCTION_IN_CATALOG": "Der Katalog enthält mögliche eingebettete Anweisungen.",
    "PDF_TABLE_LAYOUT_UNVERIFIED": "PDF: Tabellen- und Seitenlayout nicht verifiziert.",
    "TEXT_ONLY_NO_OCR_OR_LAYOUT_GUARANTEE": "Nur Text; keine OCR und keine Layoutgarantie.",
    "TABLE_AND_PAGE_LAYOUT_UNVERIFIED": "Seitenlayout nicht verifiziert.",
    "UNRECOGNIZED_TEXT_LIST_LIMITED": "Liste nicht erkannter Stellen gekürzt angezeigt.",
}
ORIGIN_LABELS = {
    "MATCHED_EXISTING": "Bestehende Katalog-ID",
    "NEW_UNCONFIRMED": "Neu (unbestätigt)",
    "MANUAL_ADDED": "Manuell ergänzt",
}
UNITS = ["POINTS", "PERCENT", "UNSPECIFIED"]


def flags_text(flags):
    return "; ".join(FLAG_LABELS.get(f, f) for f in flags)


def warning_text(code):
    if code.startswith("PAGE_") and code.endswith(":OCR_REQUIRED"):
        return f"Seite {code[5:].split(':')[0]}: kein lesbarer Text (OCR erforderlich)."
    return WARNING_LABELS.get(code)


def render_catalog_import(path, request):
    """`request` is the caller's backend function; rendering alone never calls the backend."""
    key = path + "_catalog_draft"
    draft = st.session_state.get(key)
    st.caption(
        "Optional. Ein eingelesener Bewertungskatalog bleibt ein Entwurf bis zur ausdrücklichen "
        "fachlichen Freigabe. Er ändert weder Ihr Bewertungsprofil noch die Bewertung und wird "
        "nie an die KI-Analyse übergeben. Bestehende Katalog-IDs und ausschließlich menschlich "
        "zu beantwortende Fragen bleiben erhalten."
    )
    if draft:
        render_catalog_draft(path, draft, request)
        return
    uploaded = st.file_uploader(
        "Bewertungskatalog (PDF oder Word)", type=["pdf", "docx"], key=path + "_catalog_file"
    )
    allowed = st.checkbox(
        "Datei enthält ausschließlich synthetische oder autorisierte öffentliche Testdaten",
        key=path + "_catalog_test_data",
    )
    left, right = st.columns(2)
    if left.button(
        "Katalog lokal einlesen",
        disabled=not uploaded or not allowed,
        key=path + "_catalog_extract",
    ):
        st.session_state[key] = request(
            "POST",
            path + "/catalog-import-preview",
            json={
                "format": uploaded.name.rsplit(".", 1)[-1].lower(),
                "content_base64": base64.b64encode(uploaded.getvalue()).decode(),
                "synthetic_or_authorized_public_test_data": True,
            },
        )
        st.rerun()
    if right.button("Gespeicherten Katalogentwurf laden", key=path + "_catalog_load"):
        st.session_state[key] = request("GET", path + "/catalog-import-preview") or None
        if not st.session_state[key]:
            st.info("Für diese Begutachtung liegt kein Katalogentwurf vor.")
        else:
            st.rerun()


def render_catalog_draft(path, draft, request):
    st.warning(
        "ENTWURF · nicht fachlich freigegeben · ohne Wirkung auf Profil und KI-Analyse"
        + (f" · Quelle Stand {draft['source_version']}" if draft.get("source_version") else "")
    )
    for code in draft["warnings"]:
        if text := warning_text(code):
            st.caption(text)
    sections = {s["section_key"]: s for s in draft["sections"]}
    st.dataframe(
        [
            {
                "Abschnitt": s["section_key"],
                "Titel": s["title"],
                "Gewichtung (Dokument)": s["weight"]["raw"] if s["weight"] else "nicht angegeben",
                "Katalog-Maximum": s["catalog_max_points"],
                "Hinweise": flags_text(s["flags"]),
            }
            for s in draft["sections"]
        ],
        hide_index=True,
    )
    rows = [
        {
            "ID": e["entry_id"],
            "Abschnitt": e["section_key"] or "",
            "Herkunft": ORIGIN_LABELS[e["origin"]],
            "Titel": e["title"] or "",
            "Beschreibung": e["description"] or "",
            "Gewicht": e["weight"]["value"] if e["weight"] else None,
            "Einheit": e["weight"]["unit"] if e["weight"] else None,
            "Hinweise": flags_text(e["flags"]),
            "Ausschließen": e["excluded"],
        }
        for e in draft["entries"]
    ]
    edited = st.data_editor(
        rows,
        hide_index=True,
        disabled=["ID", "Abschnitt", "Herkunft", "Hinweise"],
        column_config={
            "Gewicht": st.column_config.NumberColumn(min_value=0, max_value=1000),
            "Einheit": st.column_config.SelectboxColumn(options=UNITS),
        },
        key=path + f"_catalog_editor_{draft['revision']}",
    )
    if draft["unrecognized"]:
        with st.expander(f"Nicht erkannte Stellen ({len(draft['unrecognized'])})"):
            st.dataframe(
                [
                    {
                        "Text": u["text"],
                        "Seite": u["source"].get("page"),
                        "Tabelle": u["source"].get("table"),
                        "Hinweise": flags_text(u["flags"]),
                    }
                    for u in draft["unrecognized"]
                ],
                hide_index=True,
            )
    with st.expander(
        f"Erhaltene, ausschließlich menschliche Prüffragen "
        f"({len(draft['preserved_human_questions'])})"
    ):
        st.dataframe(draft["preserved_human_questions"], hide_index=True)
    if draft["catalog_criteria_not_in_import"]:
        st.caption(
            "Im Import nicht gefunden (bleiben im bestehenden Katalog unverändert): "
            + ", ".join(draft["catalog_criteria_not_in_import"])
        )
    left, right = st.columns(2)
    if left.button("Änderungen im Entwurf speichern", key=path + "_catalog_save"):
        st.session_state[path + "_catalog_draft"] = request(
            "POST",
            path + "/catalog-import-preview/edits",
            json={"revision": draft["revision"], "entries": draft_edits(edited)},
        )
        st.rerun()
    if right.button("Katalogentwurf verwerfen", key=path + "_catalog_discard"):
        request("DELETE", path + "/catalog-import-preview")
        st.session_state[path + "_catalog_draft"] = None
        st.rerun()
    if sections and any(not s["weight"] for s in sections.values()):
        st.caption("Fehlende Gewichtungen werden nicht ergänzt oder berechnet.")


def number(value):
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else value


def draft_edits(rows):
    return [
        {
            "entry_id": row["ID"],
            "title": row["Titel"] or None,
            "description": row["Beschreibung"] or None,
            "weight_value": number(row["Gewicht"]),
            "weight_unit": row["Einheit"] or None,
            "excluded": bool(row["Ausschließen"]),
        }
        for row in rows
    ]
