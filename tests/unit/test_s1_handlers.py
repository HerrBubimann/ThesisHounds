"""Synthetic located, deviating and unavailable examples for every registered S1 handler."""

import asyncio
from dataclasses import replace

import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.contracts import Answer
from app.assessments.s1_executor import S1Executor
from app.assessments.s1_handlers import REGISTRY, HandlerContext, LanguageStats, run_rule
from app.assessments.s1_inputs import S1Inputs

CATALOG = ScientificCatalog()
PARAMS = {name: entry.get("wert") for name, entry in CATALOG.data["parameter"].items()}
COVER = "\n".join(PARAMS["deckblatt_pflichtangaben"]) + "\nProjektarbeit"
PROSE = "Das synthetische Verfahren wird anhand einer Modellfabrik untersucht. " * 20
BIB = "Literaturverzeichnis\nMuster, A. (2024): Modell.\nZweig, B. (2025): Beispiel.\n"
BODY = {1: "1 Einleitung\n" + PROSE, 2: "2 Methode\n" + PROSE, 3: BIB}

# The first tuple is a located measurement, the second is a deviation candidate.
# No handler may emit a negative judgment; gross measurements remain UNCLEAR.
CASES = {
    "1.3-K2": (
        {1: "1 Thema\n1.1 Ansatz\n1.2 Ergebnis"},
        {1: "1 Thema\n1.1 Ansatz"},
        Answer.FULFILLED,
    ),
    "1.3-E2": (BODY, {1: "1 Einleitung\n" + PROSE, 2: PROSE, 3: BIB}, Answer.UNCLEAR),
    "1.3-E4": (BODY, {1: "1 Einleitung\n1.1 Kurz\n1.2 Lang\n" + PROSE, 2: BIB}, Answer.UNCLEAR),
    "3.1-K2": (
        {1: BIB},
        {1: "Literaturverzeichnis\nMuster, A. (2024): Wikipedia.\n"},
        Answer.UNCLEAR,
    ),
    "4.1-K1": ({1: COVER}, {1: COVER + "\nMatrikelnummer: SYNTHETISCH"}, Answer.FULFILLED),
    "4.1-K2": ({1: "Ehrenwörtliche Erklärung"}, {1: "Kein passender Titel."}, Answer.FULFILLED),
    "4.2-K1": (
        {1: "Inhaltsverzeichnis\nLiteraturverzeichnis"},
        {1: "Kein passender Titel."},
        Answer.FULFILLED,
    ),
    "4.2-K3": (
        {1: "Abbildungsverzeichnis\nAbbildung 1: Modell"},
        {1: "Abbildung 1: Modell"},
        Answer.FULFILLED,
    ),
    "4.2-E1": (
        {
            1: "Abbildungsverzeichnis\nAbbildung 1: Modell ... 2",
            2: "1 Einleitung\nAbbildung 1: Modell\n" + PROSE,
            3: BIB,
        },
        {
            1: "Abbildungsverzeichnis\nAbbildung 1: Anderes ... 2",
            2: "1 Einleitung\nAbbildung 1: Modell\n" + PROSE,
            3: BIB,
        },
        Answer.PARTIAL,
    ),
    "4.2-E3": (
        {1: "Siehe Anhang A für das Modell.", 2: "Anhang A\nModell"},
        {1: "Text ohne Verweis.", 2: "Anhang A\nModell"},
        Answer.FULFILLED,
    ),
    "4.2-E4": (
        {1: BIB},
        {1: "Literaturverzeichnis\nZweig, B. (2025): Beispiel.\nMuster, A. (2024): Modell.\n"},
        Answer.FULFILLED,
    ),
    "4.3-K1": (BODY, BODY, Answer.FULFILLED),
    "4.3-E1": (BODY, BODY, Answer.FULFILLED),
    "4.3-E2": (
        {1: "Wir prüfen das Verfahren. " + PROSE},
        {1: "Ich prüfe, wir prüfen, man prüft. " + PROSE},
        Answer.FULFILLED,
    ),
    "4.4-K1": (BODY, {1: "Keine nummerierten Kapitel."}, Answer.UNCLEAR),
    "4.4-K2": (BODY, {1: "1 Einleitung\n2 Ende\nLiteraturverzeichnis\n"}, Answer.UNCLEAR),
    "4.4-K3": (
        BODY,
        {1: "1 Einleitung\n" + PROSE, **{p: PROSE for p in range(2, 33)}, 33: BIB},
        Answer.FULFILLED,
    ),
    "4.5-K1": (
        {1: "Die Quelle (Muster 2024) wird genannt.", 2: BIB},
        {1: "Die Quelle (Anders 2024) wird genannt.", 2: BIB},
        Answer.FULFILLED,
    ),
    "4.5-K2": (
        {1: "Die Quelle (Muster 2024) wird genannt."},
        {1: "Die Quelle (Muster 2024) und [1] werden genannt."},
        Answer.FULFILLED,
    ),
    "4.5-E1": (
        {1: "(Muster 2024) und (Zweig 2025)", 2: BIB},
        {1: "Nur (Muster 2024)", 2: BIB},
        Answer.FULFILLED,
    ),
}


def test_every_registered_handler_has_synthetic_cases():
    assert set(CASES) == set(REGISTRY)


@pytest.mark.parametrize("qid", CASES)
def test_located_measurements(qid):
    pages, _, expected = CASES[qid]
    context = HandlerContext(
        S1Inputs(pages=pages, extraction_complete=True),
        PARAMS,
        LanguageStats(
            "COMPLETED_PAGE_CHECK",
            pages_checked=2,
            pages_total=2,
            complete=True,
            evidence_ids=("s1:1:0:1",),
        ),
        "PA1",
    )
    outcome = run_rule(qid, context)
    assert outcome.answer == expected, outcome.rationale
    assert outcome.rule_version == REGISTRY[qid].rule_version
    assert outcome.evidence_ids
    assert outcome.reason is None


@pytest.mark.parametrize("qid", CASES)
def test_deviations_are_candidates_or_unverifiable_and_never_ai_negatives(qid):
    _, pages, _ = CASES[qid]
    stats = LanguageStats(
        "COMPLETED_PAGE_CHECK",
        errors=20,
        pages_checked=2,
        pages_total=2,
        complete=True,
        evidence_ids=("s1:1:0:1",),
    )
    context = HandlerContext(S1Inputs(pages=pages, extraction_complete=True), PARAMS, stats, "PA1")
    outcome = run_rule(qid, context)
    assert outcome.answer in {Answer.UNCLEAR, Answer.PARTIAL, Answer.NOT_VERIFIABLE}
    assert outcome.rationale
    if outcome.answer == Answer.NOT_VERIFIABLE:
        assert outcome.reason


@pytest.mark.parametrize("qid", CASES)
def test_extraction_loss_blocks_every_handler_in_the_executor(qid):
    pages, _, _ = CASES[qid]
    source = S1Inputs(
        pages=pages, extraction_complete=False, extraction_warnings=["EXTRACTION_UNRELIABLE"]
    )
    result = asyncio.run(S1Executor(CATALOG).run("synthetic", "PA1", source))
    item = next(r for r in result.results if r.question_id == qid)
    assert item.answer == Answer.NOT_VERIFIABLE
    assert item.not_verifiable_reason == "EXTRACTION_UNRELIABLE"
    assert not item.evidence_ids


def test_partial_language_sample_cannot_establish_a_low_rate():
    stats = LanguageStats("COMPLETED_PAGE_CHECK", pages_checked=1, pages_total=2, complete=False)
    context = HandlerContext(S1Inputs(pages=BODY, extraction_complete=True), PARAMS, stats, "PA1")
    assert run_rule("4.3-K1", context).answer == Answer.UNCLEAR
    disabled = replace(context, language=LanguageStats("DISABLED"))
    assert run_rule("4.3-K1", disabled).reason == "SERVICE_DISABLED"
