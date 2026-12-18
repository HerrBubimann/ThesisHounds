import importlib.util
import itertools
from pathlib import Path

import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.contracts import Answer
from app.assessments.standard_rule import (
    RANK,
    PointsNotApprovedError,
    QuestionInput,
    StandardRuleConfig,
    Vote,
    evaluate,
    level_range,
    scope_level,
    standard_level,
    vote_for,
)

ROOT = Path(__file__).resolve().parents[2]
SHOW = StandardRuleConfig(show_tendency=True)
CATALOG = ScientificCatalog()


def validator():
    spec = importlib.util.spec_from_file_location(
        "validate_katalog", ROOT / "Prüffragen" / "validate_katalog.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def answers(answer=Answer.FULFILLED, *, gate=True, **overrides):
    rows = {
        q["id"]: QuestionInput(q["id"], overrides.get(q["id"], answer), gate_passed=gate)
        for q in CATALOG.questions.values()
        if q["methode"] != "MENSCH"
    }
    return rows


def criterion(report, cid):
    return next(c for c in report.criteria if c.criterion_id == cid)


def test_reference_oracle_parity_with_validator():
    oracle = validator()
    for k_n, e_n, ko in itertools.product(range(1, 7), range(0, 7), (False, True)):
        for k_yes, e_yes in itertools.product(range(k_n + 1), range(e_n + 1)):
            assert standard_level(k_yes, k_n, e_yes, e_n, ko) == oracle.standard_stufe(
                k_yes, k_n, e_yes, e_n, ko
            )
    ranks = ["--", "-", "o", "+", "++", "offen"]
    for first, second in itertools.product(ranks, ranks):
        assert level_range(first, second) == oracle.spanne(first, second)
    for dev, consent, e1 in itertools.product(
        ["keine", "klein", "gross"], ["ja", "nein", "unbekannt"], ["ja", "nein", "nicht_anwendbar"]
    ):
        assert scope_level(dev, consent, e1) == oracle.umfang_stufe(dev, consent, e1)


@pytest.mark.parametrize("work_type", ["PA1", "PA2", "BA"])
def test_all_fulfilled_after_gate_gives_top_tendency_with_traceable_counts(work_type):
    report = evaluate(CATALOG.data, work_type, answers(), config=SHOW)
    assert report.rule_version == "standard-rule.v1" and report.automatic_grade_effect is False
    c = criterion(report, "1.1")
    assert (c.status, c.tendency) == ("TENDENCY", "++")
    assert c.core_ids and c.excellence_ids and not c.unclear_ids
    assert criterion(report, "2.5").status == "NO_TENDENCY"  # findings only (OF-09)
    assert not any(b.candidate_extreme_defect for b in report.blocks)


def test_human_only_questions_never_enter_the_rule():
    report = evaluate(CATALOG.data, "BA", answers(), config=SHOW)
    counted = {q for c in report.criteria for q in (*c.core_ids, *c.excellence_ids)}
    human = {q for q, v in CATALOG.questions.items() if v["methode"] == "MENSCH"}
    assert len(human) == 13 and not counted & human


def test_ungated_answers_count_as_unclear_never_as_yes_or_no():
    report = evaluate(CATALOG.data, "PA1", answers(gate=False), config=SHOW)
    c = criterion(report, "1.1")
    assert c.tendency == "offen" and set(c.unclear_ids) == {*c.core_ids, *c.excellence_ids}
    assert not c.ko_certain  # a missing gate never triggers a K.o.


@pytest.mark.parametrize("state", [Answer.UNCLEAR, Answer.NOT_VERIFIABLE, Answer.PARTIAL])
def test_unclear_like_states_are_never_no(state):
    assert vote_for(state, gate_passed=True) == Vote.UNCLEAR
    report = evaluate(CATALOG.data, "PA1", answers(state), config=SHOW)
    assert not any(c.ko_certain for c in report.criteria)
    assert not any(b.candidate_extreme_defect for b in report.blocks)


def test_ko_and_extreme_defect_candidate_need_certain_no_answers():
    report = evaluate(
        CATALOG.data,
        "PA1",
        answers(**{"1.1-K1": Answer.NOT_FULFILLED, "1.1-K2": Answer.NOT_FULFILLED}),
        config=SHOW,
    )
    c = criterion(report, "1.1")
    assert c.ko_certain and c.tendency == "--"
    block = next(b for b in report.blocks if b.block_id == 1)
    assert block.candidate_extreme_defect and "1.1" in block.reasons[0]


def test_half_rule_g8_marks_block_but_never_rejects():
    low = {f"{c}-K{n}": Answer.NOT_FULFILLED for c in ("1.2", "1.3") for n in (1, 2, 3, 4)}
    report = evaluate(CATALOG.data, "PA1", answers(**low), config=SHOW)
    block = next(b for b in report.blocks if b.block_id == 1)
    assert block.candidate_extreme_defect and block.at_minimum >= 2
    assert report.automatic_grade_effect is False


def test_measurement_ko_for_language_criterion_uses_threshold_parameter():
    rows = answers()
    rows["4.3-K1"] = QuestionInput(
        "4.3-K1", Answer.NOT_FULFILLED, gate_passed=True, measurement=4.0
    )
    report = evaluate(
        CATALOG.data, "PA1", rows, config=SHOW, params={"fehler_je_seite_grenze": 1.0}
    )
    assert criterion(report, "4.3").ko_certain
    rows["4.3-K1"] = QuestionInput(
        "4.3-K1", Answer.NOT_FULFILLED, gate_passed=True, measurement=2.0
    )
    report = evaluate(
        CATALOG.data, "PA1", rows, config=SHOW, params={"fehler_je_seite_grenze": 1.0}
    )
    assert not criterion(report, "4.3").ko_certain


def test_scope_rule_44_special_cases():
    base = {"4.4-K1": Answer.FULFILLED, "4.4-K2": Answer.FULFILLED, "4.4-K3": Answer.FULFILLED}
    ok = evaluate(CATALOG.data, "BA", answers(**base, **{"4.4-E1": Answer.FULFILLED}), config=SHOW)
    assert criterion(ok, "4.4").tendency == "++"
    over = {**base, "4.4-K3": Answer.NOT_FULFILLED}
    unknown = evaluate(CATALOG.data, "BA", answers(**over), config=SHOW, scope_deviation=0.05)
    assert criterion(unknown, "4.4").tendency == "offen"  # consent unknown
    small = evaluate(
        CATALOG.data, "BA", answers(**over), config=SHOW, scope_deviation=0.05, consent="nein"
    )
    assert criterion(small, "4.4").tendency == "-"
    large = evaluate(
        CATALOG.data, "BA", answers(**over), config=SHOW, scope_deviation=0.4, consent="nein"
    )
    assert criterion(large, "4.4").tendency == "--"
    undetermined = evaluate(CATALOG.data, "BA", answers(**{"4.4-K1": Answer.UNCLEAR}), config=SHOW)
    assert criterion(undetermined, "4.4").status == "NO_TENDENCY"


def test_preset_only_questions_are_excluded_and_not_relevant_is_human_only():
    report = evaluate(
        CATALOG.data,
        "PA1",
        answers(),
        config=SHOW,
        preset_only=frozenset({"1.1-E1"}),
        not_relevant=frozenset({"3.2"}),
    )
    c = criterion(report, "1.1")
    assert c.excluded["1.1-E1"] == "PRESET_ONLY" and "1.1-E1" not in c.excellence_ids
    assert criterion(report, "3.2").status == "NOT_RELEVANT"


def test_tendency_is_hidden_and_points_are_disabled_by_default():
    report = evaluate(CATALOG.data, "PA1", answers())
    assert report.show_tendency is False and report.points is None
    assert all(
        c.tendency is None and c.status == "HIDDEN" for c in report.criteria if c.rule != "x"
    )
    with pytest.raises(PointsNotApprovedError):
        StandardRuleConfig(enable_points=True)


# --------------------------------------------------------------------------- M1 acceptance


def test_validator_and_runtime_use_the_same_functions():
    oracle = validator()
    assert oracle.standard_stufe is standard_level
    assert oracle.spanne is level_range
    assert oracle.umfang_stufe is scope_level
    assert oracle.RANG is RANK


def test_s11_rule_is_complete_unambiguous_and_monotone():
    for k_n, e_n, ko in itertools.product(range(1, 7), range(0, 7), (False, True)):
        for k_yes, e_yes in itertools.product(range(k_n + 1), range(e_n + 1)):
            level = RANK[standard_level(k_yes, k_n, e_yes, e_n, ko)]
            if k_yes < k_n:
                assert RANK[standard_level(k_yes + 1, k_n, e_yes, e_n, ko)] >= level
            if e_yes < e_n:
                assert RANK[standard_level(k_yes, k_n, e_yes + 1, e_n, ko)] >= level


def test_s12_every_level_is_reachable_for_every_question_mix():
    for k_n, e_n in itertools.product(range(2, 7), range(2, 7)):
        reached = {
            standard_level(k, k_n, e, e_n, False) for k in range(k_n + 1) for e in range(e_n + 1)
        }
        assert set(RANK) <= reached


def test_s13_range_examples():
    assert level_range(standard_level(4, 4, 2, 3, False), standard_level(4, 4, 1, 3, False)) == (
        "+ bis ++"
    )
    assert level_range(standard_level(4, 4, 3, 3, False), standard_level(2, 4, 3, 3, False)) == (
        "offen"
    )
    assert level_range("o", "o") == "o" and level_range("--", "o") == "offen"


def test_s14_scope_rule_gives_one_result_per_combination_and_never_o():
    results = {
        combo: scope_level(*combo)
        for combo in itertools.product(
            ["keine", "klein", "gross"],
            ["ja", "nein", "unbekannt"],
            ["ja", "nein", "nicht_anwendbar"],
        )
    }
    assert len(results) == 27 and all(v in {*RANK, "offen"} for v in results.values())
    assert "o" not in results.values()
    assert scope_level("klein", "nein", "ja") == "-" and scope_level("gross", "nein", "ja") == "--"
    assert scope_level("gross", "unbekannt", "ja") == "offen"


def test_nein_without_gate_status_is_not_counted():
    rows = answers(**{"1.1-K1": Answer.NOT_FULFILLED, "1.1-K2": Answer.NOT_FULFILLED})
    rows = {
        q: QuestionInput(q, v.answer, gate_passed=q not in {"1.1-K1", "1.1-K2"})
        for q, v in rows.items()
    }
    c = criterion(evaluate(CATALOG.data, "PA1", rows, config=SHOW), "1.1")
    assert not c.no_ids and {"1.1-K1", "1.1-K2"} <= set(c.unclear_ids)
    assert c.ko_certain is False and c.ko_possible is True  # possible only if they were "no"
    report = evaluate(CATALOG.data, "PA1", rows, config=SHOW)
    assert not next(b for b in report.blocks if b.block_id == 1).candidate_extreme_defect


def test_special_cases_no_core_question_and_no_excellence_question():
    base = criterion(evaluate(CATALOG.data, "PA1", answers(), config=SHOW), "1.1")

    def not_applicable(ids):
        return answers(**{q: Answer.NOT_APPLICABLE for q in ids})

    no_core = criterion(
        evaluate(CATALOG.data, "PA1", not_applicable(base.core_ids), config=SHOW), "1.1"
    )
    assert (no_core.form, no_core.tendency, no_core.k_n) == ("offen", "offen", 0)
    no_excellence = criterion(
        evaluate(CATALOG.data, "PA1", not_applicable(base.excellence_ids), config=SHOW), "1.1"
    )
    assert (no_excellence.tendency, no_excellence.e_n) == ("+", 0)
    assert any("excellence" in note for note in no_excellence.notes)


def test_style_hints_and_preset_deviations_are_never_counted():
    report = evaluate(
        CATALOG.data,
        "PA1",
        answers(),
        config=SHOW,
        style_hints=frozenset({"1.1-E2"}),
        preset_only=frozenset({"1.1-E3"}),
    )
    c = criterion(report, "1.1")
    assert c.excluded["1.1-E2"] == "STYLE_HINT" and c.excluded["1.1-E3"] == "PRESET_ONLY"
    assert not {"1.1-E2", "1.1-E3"} & {*c.excellence_ids, *c.yes_ids, *c.unclear_ids}


def test_one_criterion_can_be_recalculated_by_hand_from_the_output():
    # 1.1 PA1: core K1, K2, K3; excellence V1, V2, E1, E2, E3 (V1/V2 are excellence for PA1).
    rows = answers(
        Answer.NOT_FULFILLED,
        **{
            "1.1-K1": Answer.FULFILLED,
            "1.1-K2": Answer.FULFILLED,
            "1.1-K3": Answer.FULFILLED,
            "1.1-V1": Answer.FULFILLED,
            "1.1-V2": Answer.UNCLEAR,
        },
    )
    c = criterion(evaluate(CATALOG.data, "PA1", rows, config=SHOW), "1.1")
    assert (c.k_n, c.k_yes_min, c.k_yes_max) == (3, 3, 3)  # K = 3/3 = 1
    assert (c.e_n, c.e_yes_min, c.e_yes_max) == (5, 1, 2)  # E = 1/5 or 2/5
    assert c.level_if_unclear_no == "o"  # E = 0.2 < 1/3
    assert c.level_if_unclear_yes == "+"  # 1/3 <= E = 0.4 < 2/3
    assert (c.form, c.tendency) == ("spanne", "o bis +")
    assert c.yes_ids == ("1.1-K1", "1.1-K2", "1.1-K3", "1.1-V1")
    assert c.no_ids == ("1.1-E1", "1.1-E2", "1.1-E3") and c.unclear_ids == ("1.1-V2",)
    assert c.summary == "1.1 (standard): K 3/3, E 1-2/5, K.o. no -> o bis +"
    assert (c.rule_version, c.catalog_version) == ("standard-rule.v1", CATALOG.version)


def test_hidden_tendency_keeps_counts_but_no_levels():
    c = criterion(evaluate(CATALOG.data, "PA1", answers()), "1.1")
    assert c.form == "stufe" and c.tendency is None and c.status == "HIDDEN"
    assert c.level_if_unclear_yes is None and c.summary == c.counts_text
    assert (c.k_n, c.e_n) == (3, 5)


# --------------------------------------------------------------------------- review fixes


@pytest.mark.parametrize(
    "measurement, params",
    [(None, {"fehler_je_seite_grenze": 1.0}), (4.0, {"fehler_je_seite_grenze": None})],
)
def test_ko_without_measurement_or_parameter_is_not_measurable_not_possible(measurement, params):
    # M10: a missing LanguageTool count or an open threshold never raises a K.o.
    rows = answers()
    rows["4.3-K1"] = QuestionInput(
        "4.3-K1", Answer.NOT_VERIFIABLE, gate_passed=True, measurement=measurement
    )
    c = criterion(evaluate(CATALOG.data, "PA1", rows, config=SHOW, params=params), "4.3")
    assert not c.ko_possible and not c.ko_certain
    assert any("K.o. not measurable" in note for note in c.notes)


def test_hidden_tendency_does_not_leak_through_block_marks():
    rows = answers(Answer.UNCLEAR)
    shown = evaluate(CATALOG.data, "PA1", answers(Answer.NOT_FULFILLED), config=SHOW)
    assert any("'--'" in r for b in shown.blocks for r in b.reasons)
    hidden = evaluate(CATALOG.data, "PA1", answers(Answer.NOT_FULFILLED))
    assert all(b.rated is None and b.at_minimum is None for b in hidden.blocks)
    assert not any("'--'" in r for b in hidden.blocks for r in b.reasons)
    assert all(b.rated is None for b in evaluate(CATALOG.data, "PA1", rows).blocks)


def test_findings_only_criterion_2_5_never_triggers_block_ko():
    rows = answers(**{"2.5-K1": Answer.NOT_FULFILLED})
    report = evaluate(CATALOG.data, "PA1", rows, config=SHOW)
    c25 = criterion(report, "2.5")
    assert c25.status == "NO_TENDENCY" and not c25.ko_certain and c25.ko_possible
    block2 = next(b for b in report.blocks if b.block_id == 2)
    assert not block2.candidate_extreme_defect
