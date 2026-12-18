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
from app.assessments.s1_inputs import S1Inputs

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


# question id -> (well-formed pages, expected, deviating pages, expected for the deviation)
CASES = {
    "1.3-K2": (thesis(), Answer.FULFILLED, _single_subsection(), Answer.NOT_FULFILLED),
    "1.3-E2": (_short(), Answer.FULFILLED, NO_FIGURES, Answer.NOT_FULFILLED),
    "1.3-E3": (NO_FIGURES, Answer.FULFILLED, _foundations_heavy(), Answer.NOT_FULFILLED),
    "1.3-E4": (NO_FIGURES, Answer.FULFILLED, None, None),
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
    "4.2-K1": (thesis(), Answer.FULFILLED, thesis(contents="Gliederung"), Answer.PARTIAL),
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


def context(pages, *, errors=0, complete=True):
    source = S1Inputs(pages=pages, extraction_complete=complete)
    return HandlerContext(source, PARAMS, language(errors), "PA1")


def test_every_registered_handler_has_synthetic_cases():
    assert set(CASES) == set(REGISTRY)
    assert len(REGISTRY) == 31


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
