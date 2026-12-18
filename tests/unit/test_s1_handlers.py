"""Every registered S1 handler on a synthetic thesis: located result, justified negative, gaps.

NOT_FULFILLED (B1) needs located evidence or a complete measurement, a search scope, a reason and
the rule version. A failed search stays UNCLEAR; extraction loss is NOT_VERIFIABLE.
"""

import asyncio
from dataclasses import replace

import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.contracts import Answer
from app.assessments.s1_executor import S1Executor
from app.assessments.s1_handlers import (
    REGISTRY,
    HandlerContext,
    LanguageStats,
    bounded_terms,
    run_rule,
)
from app.assessments.s1_inputs import LayoutMetrics, S1Inputs
from app.assessments.s1_source_handlers import classify_entries, submission_year
from app.assessments.s1_subchecks import (
    abstract_subchecks,
    bibliography_subchecks,
    preset_checks,
    style_subchecks,
)
from app.research import citation_mentions as cs
from app.services.pdf_security import inspect_pdf

from tests.fixtures.s1_thesis import BIBLIOGRAPHY, CONTENTS, FIRST, PROSE, thesis

CATALOG = ScientificCatalog()
PARAMS = {name: entry.get("wert") for name, entry in CATALOG.data["parameter"].items()}
FOUNDATIONS = "2 Grundlagen\n2.1 Begriffe\n" + PROSE + " (Beispiel 2023, S. 12) (Zweig 2022, S. 31)"
NO_FIGURES = thesis(**{f"p{FIRST + 3}": FOUNDATIONS, "figures": "Vorbemerkung"})
BOOKS = "Literaturverzeichnis\n" + "\n".join(
    f"{name} ({year}): Monographie {i}. Springer."
    for i, (name, year) in enumerate(
        [("Anders, C.", 2024), ("Beispiel, D.", 2023), ("Muster, A.", 2025), ("Zweig, B.", 2022)]
    )
)
LONG_QUOTE = '"Die Modellfabrik ist ein komplexes und vielschichtiges System aus vielen Teilen."'


def _short():
    pages = dict(NO_FIGURES)
    for page in range(FIRST + 15, FIRST + 26):
        pages.pop(page)
    pages[FIRST + 14] = "3.2 Entwurf\n4 Fazit\n" + PROSE
    pages[FIRST + 15] = BIBLIOGRAPHY
    return pages


def _long():
    pages = dict(NO_FIGURES)
    bibliography = pages.pop(FIRST + 25)
    pages.update({p: PROSE for p in range(FIRST + 25, FIRST + 40)})
    pages[FIRST + 40] = bibliography
    return pages


def _foundations_heavy():
    pages = dict(NO_FIGURES)
    pages[FIRST + 9] = PROSE
    pages[FIRST + 14] = PROSE
    pages[FIRST + 20] = "3 Konzeption\n3.1 Anforderungen\n" + PROSE
    pages[FIRST + 21] = "3.2 Entwurf\n" + PROSE
    return pages


def _single_subsection():
    pages = thesis(contents=CONTENTS.replace("3.2 Entwurf ... 15\n", ""))
    pages[FIRST + 14] = PROSE
    return pages


def page(text):
    return {f"p{FIRST + 1}": text + " " + PROSE}


def _good_layout():
    printed = {3: "II", 4: "III"} | {FIRST + i: str(i + 1) for i in range(26)}
    return LayoutMetrics(
        printed_pages=printed,
        body_font="TimesNewRomanPSMT",
        body_font_family="timesnewroman",
        body_font_share=0.96,
        body_size_pt=12.0,
        body_size_share=0.95,
        line_spacing=1.45,
        margin_left_cm=2.5,
        margin_top_cm=2.5,
        margin_bottom_cm=2.5,
        images_total=1,
        images_framed=1,
        text_run_pages=25,
    )


def _bad_layout():
    printed = {3: "II", 4: "IV"} | {FIRST + i: str(i + 2) for i in range(26)}
    return LayoutMetrics(
        printed_pages=printed,
        body_font="Helvetica",
        body_font_family="helvetica",
        body_font_share=0.6,
        body_size_pt=9.5,
        body_size_share=0.55,
        line_spacing=1.05,
        margin_left_cm=1.0,
        margin_top_cm=1.0,
        margin_bottom_cm=1.0,
        images_total=2,
        images_framed=0,
        text_run_pages=25,
    )


# question id -> (well-formed pages, expected, deviating pages, expected for the deviation)
CASES = {
    "1.2-K1": (
        thesis(**{f"p{FIRST + 1}": "Planungsmodell und Modellfabrik im Detail. " + PROSE}),
        Answer.FULFILLED,
        thesis(cover=thesis()[1].replace("Modellfabrik", "Quantencomputer")),
        Answer.UNCLEAR,
    ),
    "1.3-K2": (thesis(), Answer.FULFILLED, _single_subsection(), Answer.NOT_FULFILLED),
    "1.3-E2": (_short(), Answer.FULFILLED, NO_FIGURES, Answer.NOT_FULFILLED),
    "1.3-E3": (NO_FIGURES, Answer.FULFILLED, _foundations_heavy(), Answer.NOT_FULFILLED),
    "1.3-E4": (NO_FIGURES, Answer.FULFILLED, None, None),
    "1.4-E1": (
        thesis(),
        Answer.FULFILLED,
        thesis(
            **{f"p{FIRST}": "1 Einleitung\n" + PROSE + " (Anders 1995, S. 3)"},
            bibliography=BIBLIOGRAPHY.replace("(2024)", "(1995)"),
        ),
        Answer.NOT_FULFILLED,
    ),
    "2.3-E2": (
        thesis(**{f"p{FIRST + 21}": "Zwischenfazit: Die Konzeption fasst alle Punkte.\n" + PROSE}),
        Answer.FULFILLED,
        _short(),
        Answer.NOT_APPLICABLE,
    ),
    "3.1-K1": (thesis(), Answer.NOT_VERIFIABLE, None, None),  # open parameter
    "3.1-K2": (
        thesis(),
        Answer.FULFILLED,
        thesis(
            bibliography="Literaturverzeichnis\nWikipedia (2024): Modell.\n"
            "Forum (2024): www.forum.example abgerufen am 1.1.2026.\n"
            "Beispiel, D. (2023): Grundlagen. Springer.\n"
        ),
        Answer.NOT_FULFILLED,
    ),
    "3.1-K3": (thesis(), Answer.FULFILLED, None, None),
    "3.1-V1": (thesis(), Answer.FULFILLED, thesis(bibliography=BOOKS), Answer.NOT_FULFILLED),
    "3.1-E1": (
        thesis(),
        Answer.FULFILLED,
        thesis(bibliography=BIBLIOGRAPHY.replace("(20", "(19")),
        Answer.NOT_FULFILLED,
    ),
    "3.1-E2": (thesis(), Answer.FULFILLED, thesis(bibliography=BOOKS), Answer.NOT_FULFILLED),
    "3.3-E2": (
        None,
        None,
        thesis(**{f"p{FIRST + 3}": FOUNDATIONS + " (Beispiel 2023, S. 1)" * 4}),
        Answer.NOT_FULFILLED,
    ),
    "4.1-K1": (
        thesis(),
        Answer.FULFILLED,
        thesis(cover="Duale Hochschule\nProjektarbeit"),
        Answer.PARTIAL,
    ),
    "4.1-K2": (thesis(), Answer.FULFILLED, thesis(declaration="Vorwort"), Answer.UNCLEAR),
    "4.1-K3": (thesis(), Answer.NOT_VERIFIABLE, None, None),  # layout_metrics required
    "4.1-E1": (thesis(), Answer.NOT_VERIFIABLE, None, None),  # layout_metrics required
    "4.1-E2": (thesis(), Answer.NOT_VERIFIABLE, None, None),  # layout_metrics required
    "4.2-K1": (thesis(), Answer.FULFILLED, thesis(contents="Gliederung"), Answer.PARTIAL),
    "4.2-K2": (thesis(), Answer.NOT_VERIFIABLE, None, None),  # layout_metrics required
    "4.2-K3": (thesis(), Answer.FULFILLED, thesis(figures="Vorbemerkung"), Answer.UNCLEAR),
    "4.2-E1": (
        thesis(),
        Answer.PARTIAL,
        thesis(figures="Abbildungsverzeichnis\nAbbildung 1: Anderes Modell ... 5"),
        Answer.NOT_FULFILLED,
    ),
    "4.2-E2": (thesis(), Answer.UNCLEAR, thesis(**page("Das ERP und ERP und MES.")), None),
    "4.2-E3": (
        thesis(**page("Siehe Anhang A."), p31="Anhang A\nDaten"),
        Answer.FULFILLED,
        None,
        None,
    ),
    "4.2-E4": (
        thesis(),
        Answer.FULFILLED,
        thesis(bibliography=BOOKS.replace("Anders, C.", "Zz, C.")),
        Answer.NOT_FULFILLED,
    ),
    "4.3-K1": (thesis(), Answer.FULFILLED, None, None),
    "4.3-E1": (thesis(), Answer.FULFILLED, None, None),
    "4.3-E2": (
        thesis(**page("Er schreibt: " + LONG_QUOTE.replace("Die", "Wir sehen, die"))),
        Answer.FULFILLED,
        thesis(**page("Wir untersuchen das Modell.")),
        Answer.NOT_FULFILLED,
    ),
    "4.4-K1": (thesis(), Answer.FULFILLED, {1: "Keine nummerierten Kapitel."}, Answer.UNCLEAR),
    "4.4-K2": (NO_FIGURES, Answer.FULFILLED, _short(), Answer.NOT_FULFILLED),
    "4.4-K3": (NO_FIGURES, Answer.FULFILLED, _long(), Answer.NOT_FULFILLED),
    "4.5-K1": (
        thesis(),
        Answer.FULFILLED,
        thesis(**page("(Fremd 2020, S. 4)")),
        Answer.NOT_FULFILLED,
    ),
    "4.5-K2": (
        thesis(),
        Answer.FULFILLED,
        thesis(**page("[Anders (2024), S. 4] und [Muster (2025), S. 2]")),
        Answer.NOT_FULFILLED,
    ),
    "4.5-K3": (
        thesis(**page(LONG_QUOTE + " (Anders 2024, S. 3)")),
        Answer.PARTIAL,
        thesis(**page(LONG_QUOTE + " (Anders 2024)")),
        Answer.NOT_FULFILLED,
    ),
    "4.5-E1": (thesis(), Answer.FULFILLED, thesis(**{f"p{FIRST}": PROSE}), None),
    "4.5-E2": (
        thesis(),
        Answer.FULFILLED,
        thesis(**{f"p{FIRST + 3}": FOUNDATIONS + "\nAbbildung 1: Synthetisches Modell"}),
        Answer.UNCLEAR,  # may be own work: candidate only
    ),
    "4.5-E3": (
        thesis(**page("Der Umsatz stieg um 12 Prozent (Anders 2024, S. 3).")),
        Answer.FULFILLED,
        thesis(**page("Der Umsatz stieg um 12 Prozent (Anders 2024).")),
        Answer.NOT_FULFILLED,
    ),
}


def language(errors=0, *, complete=True):
    return LanguageStats(
        "COMPLETED_PAGE_CHECK",
        errors=errors,
        pages_checked=25 if complete else 5,
        pages_total=25,
        complete=complete,
        evidence_ids=(f"s1:{FIRST}:0:1",),
    )


def context(pages, *, errors=0, complete=True, layout_metrics=None):
    source = S1Inputs(pages=pages, extraction_complete=complete, layout_metrics=layout_metrics)
    return HandlerContext(source, PARAMS, language(errors), "PA1")


def test_every_registered_handler_has_synthetic_cases():
    assert set(CASES) == set(REGISTRY)
    assert len(REGISTRY) == 38


@pytest.mark.parametrize("qid", [q for q, case in CASES.items() if case[0] is not None])
def test_well_formed_thesis(qid):
    pages, expected, _, _ = CASES[qid]
    outcome = run_rule(qid, context(pages))
    assert outcome.answer == expected, outcome.rationale
    assert outcome.rule_version == REGISTRY[qid].rule_version
    if expected in {Answer.FULFILLED, Answer.PARTIAL}:
        assert outcome.evidence_ids
        assert outcome.reason is None


@pytest.mark.parametrize("qid", [q for q, case in CASES.items() if case[3] is not None])
def test_deviation(qid):
    _, _, pages, expected = CASES[qid]
    outcome = run_rule(qid, context(pages))
    assert outcome.answer == expected, outcome.rationale
    if expected == Answer.NOT_FULFILLED:
        # B1: justified with scope, reason and rule version; never from a failed search.
        assert outcome.absence_reason and outcome.search_scope and outcome.rule_version
        assert outcome.evidence_ids or outcome.measurement is not None


@pytest.mark.parametrize("qid", [q for q, case in CASES.items() if case[3] == Answer.NOT_FULFILLED])
def test_negative_needs_complete_extraction(qid):
    _, _, pages, _ = CASES[qid]
    outcome = run_rule(qid, context(pages, complete=False))
    assert outcome.answer != Answer.NOT_FULFILLED


@pytest.mark.parametrize("qid", CASES)
def test_extraction_loss_blocks_every_handler_in_the_executor(qid):
    source = S1Inputs(
        pages=thesis(), extraction_complete=False, extraction_warnings=["EXTRACTION_UNRELIABLE"]
    )
    result = asyncio.run(S1Executor(CATALOG).run("synthetic", "PA1", source))
    item = next(r for r in result.results if r.question_id == qid)
    assert item.answer == Answer.NOT_VERIFIABLE
    assert item.not_verifiable_reason == "EXTRACTION_UNRELIABLE"
    assert not item.evidence_ids


def test_language_rate_is_negative_only_for_a_complete_count():
    assert run_rule("4.3-K1", context(thesis(), errors=60)).answer == Answer.NOT_FULFILLED
    partial = replace(context(thesis()), language=language(60, complete=False))
    assert run_rule("4.3-K1", partial).answer == Answer.UNCLEAR
    disabled = replace(context(thesis()), language=LanguageStats("DISABLED"))
    assert run_rule("4.3-K1", disabled).reason == "SERVICE_DISABLED"


def test_cover_ignores_the_student_id_and_reports_missing_fields():
    plain = run_rule("4.1-K1", context(thesis()))
    with_id = run_rule("4.1-K1", context(thesis(cover=thesis()[1] + "\nMatrikelnummer: 1")))
    assert plain.answer == with_id.answer == Answer.FULFILLED
    missing = run_rule("4.1-K1", context(thesis(cover="Duale Hochschule\nProjektarbeit")))
    assert "Kurs" in missing.rationale and missing.measurement == 2


def test_first_person_outside_the_text_part_is_allowed():
    # H3: the declaration ("Ich versichere") and quotations are excluded.
    assert "Ich versichere" in thesis()[2]
    assert run_rule("4.3-E2", context(thesis())).answer == Answer.FULFILLED


def test_term_filter_is_bounded_and_visible():
    # H8: flagged string -> number of findings.
    counts = {"Modelfabrik": 1, "Datenbank": 1, "Lernrate": 1, "Kunde": 1, "zwei Worte": 1}
    kept, note = bounded_terms(counts, list(counts), max_share=0.3)
    assert kept == set() and "dropped" in note  # would remove too much: dropped and reported
    kept, note = bounded_terms(counts, ["Lernrate"], max_share=0.3)
    assert kept == {"Lernrate"} and not note
    kept, note = bounded_terms(counts, ["zwei Worte", "erfunden"], max_share=0.9)
    assert kept == set() and "rejected" in note  # only flagged single words count


def test_amounts_are_no_headings():
    # M6: "2.5 Mio. Euro" at the start of a line is body text, not chapter 2.5.
    from app.assessments.s1_checks import body_headings, is_heading_title

    assert not is_heading_title("Mio. Euro Umsatz wurden erzielt.")
    pages = thesis(**{f"p{FIRST + 1}": "2.5 Mio. Euro Umsatz im Jahr.\n" + PROSE})
    assert "2.5" not in {h.number for h in body_headings(pages)}


def test_mandatory_summary_counts_only_before_the_text_part():
    from app.assessments.s1_subchecks import mandatory_parts

    def summary_found(pages):
        rows = {c.key: c for c in mandatory_parts(pages, True)}
        return rows["part-zusammenfassung"].kind == "OBSERVATION"

    closing = thesis(**{f"p{FIRST + 24}": "Zusammenfassung\n" + PROSE})
    assert not summary_found(closing)  # a closing summary is not the front-matter summary
    front = thesis(declaration=thesis()[2] + "\nZusammenfassung\nKurzfassung der Arbeit.")
    assert summary_found(front)


def test_student_id_is_one_sub_check_and_no_answer_input():
    from app.assessments.s1_subchecks import cover_compliance

    cover = thesis()[1] + "\nMatrikelnummer: 1"
    (check,) = cover_compliance(thesis(cover=cover))
    assert check.kind == "CRITICISM" and check.question_id == "4.1-K1"
    assert cover_compliance(thesis()) == []


def test_perspective_ignores_meinung_unserioes_and_multiline_quotes():
    text = (
        "Nach Meinung der Autoren meint diese Quelle, ein unseriöser Ansatz scheitere.\n"
        "„Wir untersuchen dieses\nmehrzeilige Zitat im Detail.“"
    )
    assert run_rule("4.3-E2", context(thesis(**page(text)))).answer == Answer.FULFILLED


def test_abbreviations_ignore_common_terms_and_find_backmatter_list():
    common = thesis(**page("Die EU, USA, GmbH, PDF, DOI, IT und DHBW erscheinen mehrfach: EU, IT."))
    assert run_rule("4.2-E2", context(common)).answer == Answer.UNCLEAR  # no specialist abbrs left
    with_back_list = thesis(**page("Das ERP und ERP und MES und MES."))
    with_back_list[FIRST + 26] = (
        "Abkürzungsverzeichnis\nERP Enterprise Resource Planning\nMES System"
    )
    assert run_rule("4.2-E2", context(with_back_list)).answer == Answer.FULFILLED


def test_cover_pairs_emails_with_supervisors_not_student():
    cover = thesis()[1].replace(
        "Verfasser: Alex Muster", "Verfasser: Alex Muster\nalex@stud.example"
    )
    # Remove company supervisor e-mail: the student e-mail must not silently fill that slot.
    cover = cover.replace("\nbetrieb@firma.example", "")
    outcome = run_rule("4.1-K1", context(thesis(cover=cover)))
    assert outcome.answer == Answer.PARTIAL and "E-Mail Unternehmensbetreuung" in outcome.rationale


def test_source_classification_rules_recency_bounds_and_submission_year():
    bib = (
        "Literaturverzeichnis\n"
        "Book, A. (2024): Handbuch. Springer, ISBN 978-3-000000-00-0, doi:10.5555/book.\n"
        "Corp, B. (2024): Whitepaper GmbH. https://corp.example/wp abgerufen am 01.01.2026.\n"
    )
    types = classify_entries(cs.bibliography({1: bib}), PARAMS["quellen_negativliste"])
    assert set(types.values()) == {"MONOGRAPHIE", "PRAXISQUELLE"}
    # Title year "Strategie 2030" must not override the cover period date 2026.
    cover_2030 = thesis()[1].replace("Modellfabrik", "Strategie 2030")
    assert submission_year({1: cover_2030}) == 2026
    # Recency upper bound uses pool (sci + unclear) as denominator: 0 recent of 2 sci + 2 unclear
    # has max share 2/4 = 0.5, NOT 2/2 = 1.0.
    mixed_bib = (
        "Literaturverzeichnis\n"
        "Alt1, A. (2010): Altes Buch. Springer.\n"
        "Alt2, B. (2011): Altes Buch 2. Springer.\n"
        "Unklar1, C. (2024): Unbekannter Eintrag.\n"
        "Unklar2, D. (2024): Noch ein Eintrag.\n"
    )
    strict_params = {**PARAMS, "min_anteil_aktuelle_wiss_quellen": 0.6}
    ctx = HandlerContext(
        S1Inputs(pages=thesis(bibliography=mixed_bib), extraction_complete=True),
        strict_params,
        None,
        "PA1",
    )
    assert run_rule("3.1-E1", ctx).answer == Answer.NOT_FULFILLED


def test_list_entries_detects_numbering_gaps_and_verifies_printed_pages():
    pages = thesis(
        figures="Abbildungsverzeichnis\nAbbildung 1: Synthetisches Modell ... 4\n"
        "Abbildung 3: Fehlendes Modell ... 6",
        **{
            f"p{FIRST + 3}": FOUNDATIONS + "\nAbbildung 1: Synthetisches Modell",
            f"p{FIRST + 5}": PROSE + "\nAbbildung 3: Fehlendes Modell",
        },
    )
    assert run_rule("4.2-E1", context(pages)).answer == Answer.NOT_FULFILLED
    # Matching printed page (p{FIRST+3} has printed page "4" in _good_layout) upgrades to FULFILLED.
    aligned = thesis(figures="Abbildungsverzeichnis\nAbbildung 1: Synthetisches Modell ... 4")
    assert (
        run_rule("4.2-E1", context(aligned, layout_metrics=_good_layout())).answer
        == Answer.FULFILLED
    )
    assert (
        run_rule("4.2-E1", context(aligned, layout_metrics=_bad_layout())).answer
        == Answer.NOT_FULFILLED
    )


def test_layout_handlers_measure_when_pypdf_layout_metrics_are_present():
    good_ctx = context(thesis(), layout_metrics=_good_layout())
    bad_ctx = context(thesis(), layout_metrics=_bad_layout())
    for qid in ("4.1-K3", "4.1-E1", "4.1-E2", "4.2-K2"):
        assert run_rule(qid, good_ctx).answer == Answer.FULFILLED, qid
        assert run_rule(qid, bad_ctx).answer == Answer.NOT_FULFILLED, qid


def test_real_pypdf_inspection_extracts_layout_metrics_for_s1():
    import io

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    for printed, heading in [("1", "1 Einleitung"), ("2", "2 Grundlagen")]:
        page = writer.add_blank_page(width=595, height=842)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Times-Roman"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
        )
        # 71 pt ~= 2.5 cm margins; 12 pt font; 18 pt delta = 1.5x spacing; footer page number.
        stream = DecodedStreamObject()
        body_ops = (
            f"BT /F1 12 Tf 71 760 Td ({heading}) Tj\n"
            f"0 -18 Td (Dies ist eine synthetische Zeile Fliesstext fuer die Layoutmessung.) Tj\n"
            f"0 -18 Td (Zweite synthetische Zeile Fliesstext mit Abstand eins fuenf.) Tj\n"
            f"0 -700 Td ({printed}) Tj ET\n"
        ).encode("latin-1")
        stream.set_data(body_ops)
        page[NameObject("/Contents")] = writer._add_object(stream)
    buf = io.BytesIO()
    writer.write(buf)
    pages, inspection = inspect_pdf(buf.getvalue())
    metrics = LayoutMetrics.model_validate(inspection["layout"])
    assert metrics.printed_pages == {1: "1", 2: "2"}
    assert metrics.body_font_family == "times" and metrics.body_size_pt == 12.0
    assert metrics.line_spacing == pytest.approx(1.5, abs=0.05)
    assert metrics.margin_left_cm == pytest.approx(2.5, abs=0.1)
    ctx = context(pages, layout_metrics=metrics)
    assert run_rule("4.1-K3", ctx).answer == Answer.FULFILLED
    assert run_rule("4.1-E1", ctx).answer == Answer.FULFILLED
    assert run_rule("4.1-E2", ctx).answer == Answer.FULFILLED


def test_new_presets_and_advisory_subchecks():
    entry = next(p for p in CATALOG.data["presets"]["eintraege"] if p["id"] == "palleduhn_2026")
    options = {o["id"]: o for o in CATALOG.data["presets"]["fragezeichen_optionen"]["eintraege"]}
    pages = thesis(
        **page("Am 12.05.2026 wurde z. B. ein Test durchgeführt."),
        bibliography=(
            "Literaturverzeichnis\nInternetquellen\n"
            "Prof. Dr. Anders, C. (2024): Studie. Zugriff am 12.05.2026.\n"
            "Prof. Dr. Anders, C. (2024): Studie. Zugriff am 12.05.2026.\n"
        ),
    )
    checks = {
        c.key: c
        for c in preset_checks(
            "palleduhn_2026", entry, pages, options, True, work_type="PA2", layout=_bad_layout()
        )
    }
    assert checks["preset-datumsformat"].kind == "CRITICISM"
    assert checks["preset-quellengruppierung"].kind == "CRITICISM"
    assert checks["preset-abkuerzungsverzeichnis"].kind == "QUESTION"
    assert checks["preset-bildrahmen"].kind == "CRITICISM"
    assert checks["preset-forschungsfrage_pa"].kind == "OBSERVATION"
    bib_checks = {c.key: c for c in bibliography_subchecks(pages)}
    assert {"bib-academic-titles", "bib-duplicates"} <= set(bib_checks)
    # Wrong-language English abstract + long sentences style hint.
    bad_abs = thesis(
        declaration=thesis()[2]
        + "\nAbstract\nDies ist eine deutsche Zusammenfassung die eine falsche Sprache hat "
        + "und mit der Arbeit und dem Modell und das Ergebnis und die Methode beschreibt."
    )
    assert any(c.key == "abstract-lang-abstract" for c in abstract_subchecks(bad_abs, True))
    long_sent = ("Dies ist ein sehr langer synthetischer Satz " * 8).strip() + "."
    styled = thesis(**page("\n\n".join([long_sent] * 3)))
    assert any(c.key == "style-long-sentences" for c in style_subchecks(styled, True))
