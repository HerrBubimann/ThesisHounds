"""Post-Gate-1/2b standard-rule bridge (100 % Python, 0 LLM, A4-23).

Runs strictly AFTER Gate 1 and Gate 2b on verified S1GateStatus entries:
- Preset-only and style-only items never enter the rule.
- NOT_VERIFIABLE is excluded (nicht_pruefbar != nein, G3).
- Any answer that failed or is pending Gate 1/2b counts as UNCLEAR (dual min/max G3).
- While ``show_tendency=False`` (OF-10 Default OFF), tendency levels/ranges are suppressed
  (``status="HIDDEN"``, ``tendency=None``) and only transparent counters are returned.
- Points remain permanently blocked (G12 / OF-01).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Literal

from app.assessments.contracts import Answer
from app.assessments.finding_interfaces import (
    S1GateStatus,
    StandardRuleCriterionView,
    StandardRuleSummary,
)
from app.assessments.relevance_rules import infer_block_id

STANDARD_RULE_BRIDGE_VERSION = "standard-rule-bridge.v1"
RANK = {"--": 0, "-": 1, "o": 2, "+": 3, "++": 4}


def _standard_level(k_yes: int, k_n: int, e_yes: int, e_n: int, ko: bool) -> str:
    """Exact catalog regel_standard (bottom-up G4); identical to validate_katalog.py."""
    if k_n == 0:
        return "offen"
    k_ratio = k_yes / k_n
    if k_ratio < 0.5 or ko:
        return "--"
    if k_ratio < 1.0:
        return "-"
    if e_n == 0:
        return "+"
    e_ratio = e_yes / e_n
    if e_ratio < 1 / 3:
        return "o"
    if e_ratio < 2 / 3:
        return "+"
    return "++"


def evaluate_standard_rule_post_gate(
    s1_statuses: list[S1GateStatus],
    *,
    work_type: Literal["PA1", "PA2", "BA"],
    show_tendency: bool = False,
    enable_points: bool = False,
) -> StandardRuleSummary:
    """Compute per-criterion counts and (optionally hidden) tendencies after Gate 1/2b."""
    if enable_points:
        raise ValueError("POINTS_NOT_APPROVED_OF_01")

    by_criterion: dict[str, list[S1GateStatus]] = defaultdict(list)
    for item in s1_statuses:
        if item.preset_only or item.style_only:
            continue
        by_criterion[item.criterion_id].append(item)

    criteria_views: list[StandardRuleCriterionView] = []
    block_ko: dict[int, list[str]] = defaultdict(list)

    for criterion_id in sorted(by_criterion):
        entries = by_criterion[criterion_id]
        block_id = infer_block_id([criterion_id], entries[0].question_id)
        k_n = k_yes = k_unclear = 0
        e_n = e_yes = e_unclear = 0
        unclear_ids: list[str] = []
        ko_certain = False
        ko_possible = False
        notes: list[str] = []

        for entry in entries:
            ans = entry.effective_answer
            # Aligned with schicht-1 standard_rule.vote_for(): an ungated answer (including N/A)
            # never silently drops a question; NOT_VERIFIABLE stays UNCLEAR in the min/max range
            # (G3: nicht_pruefbar != nein, and never shrinks k_n artificially).
            if not entry.gate_passed:
                vote = "UNCLEAR"
                unclear_ids.append(entry.question_id)
                if ans == Answer.NOT_VERIFIABLE:
                    notes.append(
                        f"{entry.question_id}: nicht prüfbar (G3: nie als nein, "
                        "in min/max-Spanne geführt)."
                    )
                if entry.is_ko_trigger:
                    ko_possible = True
            elif ans == Answer.NOT_APPLICABLE:
                continue
            elif ans == Answer.NOT_VERIFIABLE:
                vote = "UNCLEAR"
                unclear_ids.append(entry.question_id)
                notes.append(
                    f"{entry.question_id}: nicht prüfbar (G3: nie als nein, "
                    "in min/max-Spanne geführt)."
                )
                if entry.is_ko_trigger:
                    ko_possible = True
            elif ans in {
                Answer.UNCLEAR,
                Answer.PARTIAL,
                Answer.CONTRADICTORY,
            }:
                vote = "UNCLEAR"
                unclear_ids.append(entry.question_id)
                if entry.is_ko_trigger:
                    ko_possible = True
            elif ans == Answer.FULFILLED:
                vote = "YES"
            else:
                vote = "NO"
                if entry.is_ko_trigger:
                    ko_certain = True

            if entry.is_core_question:
                k_n += 1
                if vote == "YES":
                    k_yes += 1
                elif vote == "UNCLEAR":
                    k_unclear += 1
            elif entry.is_excellence_question:
                e_n += 1
                if vote == "YES":
                    e_yes += 1
                elif vote == "UNCLEAR":
                    e_unclear += 1

        k_yes_min = k_yes
        k_yes_max = k_yes + k_unclear
        e_yes_min = e_yes
        e_yes_max = e_yes + e_unclear

        is_findings_only = criterion_id == "2.5"
        if is_findings_only:
            # OF-09 / schicht-1: criterion 2.5 (Eigenständigkeit) is nur_befunde, never tendency.
            ko_certain = False
            notes.append(
                "Kriterium 2.5 (nur_befunde, OF-09): kein Tendenzvorschlag; "
                "menschliche Entscheidung maßgeblich."
            )

        level_min = _standard_level(k_yes_min, k_n, e_yes_min, e_n, ko_certain or ko_possible)
        level_max = _standard_level(k_yes_max, k_n, e_yes_max, e_n, ko_certain)

        ko_candidate = ko_certain or ko_possible
        if ko_certain and not is_findings_only:
            # G8 a (aligned with schicht-1): block K.o. candidate only on certain K.o.
            block_ko[block_id].append(criterion_id)
            notes.append("Kandidat extremer Mangel (G8): erfordert menschliche Prüfung.")
        elif ko_possible:
            notes.append(
                "Möglicher K.o.-Hinweis (unklarer/offener Gate-Status): "
                "erfordert menschliche Prüfung."
            )

        if not show_tendency:
            # OF-10 Default OFF: suppress tendencies/ranges so cockpit stays evidence-first.
            criteria_views.append(
                StandardRuleCriterionView(
                    criterion_id=criterion_id,
                    block_id=block_id,
                    status="HIDDEN",
                    tendency=None,
                    low=None,
                    high=None,
                    k_n=k_n,
                    k_yes_min=k_yes_min,
                    k_yes_max=k_yes_max,
                    e_n=e_n,
                    e_yes_min=e_yes_min,
                    e_yes_max=e_yes_max,
                    unclear_ids=unclear_ids,
                    ko_candidate=ko_candidate,
                    notes=notes,
                )
            )
            continue

        if is_findings_only:
            status: Literal["TENDENCY", "RANGE", "OPEN", "NO_TENDENCY", "HIDDEN"] = "NO_TENDENCY"
            tendency = low = high = None
        elif k_n == 0:
            status = "OPEN"
            tendency = low = high = None
        elif level_min == level_max and level_min != "offen":
            status = "TENDENCY"
            tendency = low = high = level_min
        elif (
            level_min != "offen"
            and level_max != "offen"
            and abs(RANK[level_max] - RANK[level_min]) == 1
        ):
            status = "RANGE"
            low, high = sorted([level_min, level_max], key=RANK.__getitem__)
            tendency = f"{low} bis {high}"
        else:
            status = "OPEN"
            tendency = None
            low = level_min if level_min != "offen" else None
            high = level_max if level_max != "offen" else None

        criteria_views.append(
            StandardRuleCriterionView(
                criterion_id=criterion_id,
                block_id=block_id,
                status=status,
                tendency=tendency,
                low=low,
                high=high,
                k_n=k_n,
                k_yes_min=k_yes_min,
                k_yes_max=k_yes_max,
                e_n=e_n,
                e_yes_min=e_yes_min,
                e_yes_max=e_yes_max,
                unclear_ids=unclear_ids,
                ko_candidate=ko_candidate,
                notes=notes,
            )
        )

    return StandardRuleSummary(
        work_type=work_type,
        rule_version=STANDARD_RULE_BRIDGE_VERSION,
        show_tendency=show_tendency,
        tendency_hidden=not show_tendency,
        points=None,
        criteria=criteria_views,
        block_ko_candidates=dict(block_ko),
    )
