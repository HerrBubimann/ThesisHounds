"""Post-Gate-1/2b adapter to P2's standard rule (100 % Python, 0 LLM, A4-23).

There is exactly one standard-rule implementation: ``app.assessments.standard_rule.evaluate``
(P2). This module only converts the Gate 1/2 status of every layer-1 answer into P2's
``QuestionInput`` and projects P2's report onto the S5 ``StandardRuleSummary`` view:

- An answer that failed or is pending Gate 1/2 is passed with ``gate_passed=False``; P2 then
  counts it as UNCLEAR (dual min/max, G3). NOT_VERIFIABLE is never a "no".
- Preset-only and style-only answers are passed as P2 exclusions and never counted.
- While ``show_tendency=False`` (OF-10 default OFF) P2 masks every tendency (``HIDDEN``).
- Points remain permanently blocked (G12 / OF-01).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import Any, Literal

from app.assessments.finding_interfaces import (
    S1GateStatus,
    StandardRuleCriterionView,
    StandardRuleSummary,
    merge_s1_statuses,
)
from app.assessments.standard_rule import (
    QuestionInput,
    StandardRuleConfig,
    evaluate,
)

STANDARD_RULE_BRIDGE_VERSION = "standard-rule-bridge.v2"


def standard_inputs_from_gate(
    s1_statuses: list[S1GateStatus],
) -> tuple[dict[str, QuestionInput], frozenset[str], frozenset[str]]:
    """P2 inputs from Gate 1/2 statuses: answers, preset-only IDs and style-hint IDs.

    A question that appears more than once only counts as gated when every occurrence passed
    with the same answer; a failed, pending or diverging occurrence keeps it UNCLEAR
    (``merge_s1_statuses``).
    """
    preset = frozenset(item.question_id for item in s1_statuses if item.preset_only)
    style = frozenset(item.question_id for item in s1_statuses if item.style_only)
    answers = {
        item.question_id: QuestionInput(
            question_id=item.question_id,
            answer=item.effective_answer,
            gate_passed=item.gate_passed,
            measurement=item.measurement,
        )
        for item in merge_s1_statuses(s1_statuses)
    }
    return answers, preset, style


def evaluate_standard_rule_post_gate(
    s1_statuses: list[S1GateStatus],
    *,
    work_type: Literal["PA1", "PA2", "BA"],
    show_tendency: bool = False,
    enable_points: bool = False,
    catalog: Mapping[str, Any] | None = None,
    scope_deviation: float | None = None,
) -> StandardRuleSummary:
    """Run P2's standard rule on the gated layer-1 answers and project it for the cockpit."""
    if enable_points:
        raise ValueError("POINTS_NOT_APPROVED_OF_01")
    if not s1_statuses:
        # Without layer-1 answers there is nothing to count; P2 would report 18 open criteria.
        return StandardRuleSummary(
            work_type=work_type,
            rule_version=STANDARD_RULE_BRIDGE_VERSION,
            show_tendency=show_tendency,
            tendency_hidden=not show_tendency,
            input_status="NO_LAYER1_INPUT",
        )
    if catalog is None:
        from app.assessments.catalog import default_catalog

        catalog = default_catalog().data
    answers, preset, style = standard_inputs_from_gate(s1_statuses)
    report = evaluate(
        catalog,
        work_type,
        answers,
        config=StandardRuleConfig(show_tendency=show_tendency),
        preset_only=preset,
        style_hints=style,
        scope_deviation=scope_deviation,
    )
    views: list[StandardRuleCriterionView] = []
    block_ko: dict[int, list[str]] = defaultdict(list)
    block_ko_possible: dict[int, list[str]] = defaultdict(list)
    for c in report.criteria:
        # V7: one meaning per field. Certain K.o. = G8 candidate (criterion and block alike);
        # a K.o. that holds only for some unclear answers is reported separately.
        if c.ko_certain:
            block_ko[c.block_id].append(c.criterion_id)
        elif c.ko_possible:
            block_ko_possible[c.block_id].append(c.criterion_id)
        views.append(
            StandardRuleCriterionView(
                criterion_id=c.criterion_id,
                block_id=c.block_id,
                status=c.status,
                tendency=c.tendency,
                low=c.low,
                high=c.high,
                k_n=c.k_n,
                k_yes_min=c.k_yes_min,
                k_yes_max=c.k_yes_max,
                e_n=c.e_n,
                e_yes_min=c.e_yes_min,
                e_yes_max=c.e_yes_max,
                unclear_ids=list(c.unclear_ids),
                ko_candidate=c.ko_certain,
                ko_certain=c.ko_certain,
                ko_possible=c.ko_possible,
                rule=c.rule,
                form=c.form,
                counts_text=c.counts_text,
                notes=list(c.notes),
            )
        )
    return StandardRuleSummary(
        work_type=work_type,
        rule_version=report.rule_version,
        bridge_version=STANDARD_RULE_BRIDGE_VERSION,
        catalog_version=report.catalog_version,
        show_tendency=report.show_tendency,
        tendency_hidden=not report.show_tendency,
        criteria=views,
        block_ko_candidates=dict(block_ko),
        block_ko_possible=dict(block_ko_possible),
        notes=list(report.notes),
    )
