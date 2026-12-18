"""Standard rule (tendency suggestion) of the question catalog. Pure Python, no I/O.

The rule works only on answers that passed gate 1/2b. It never assigns grades or points.
"unclear" and "not verifiable" are never counted as "no" (G3). Instead the tendency is computed
twice, once with all unclear answers as yes and once as no, and reported as a single value, a
range or "open". The rule is a draft (catalog ``regel_standard`` has status ``vorschlag``).
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import Any

from app.assessments.contracts import Answer
from app.assessments.s1_inputs import FiveValue, to_five_values

RULE_VERSION = "standard-rule.v1"
RANK = {"--": 0, "-": 1, "o": 2, "+": 3, "++": 4}
OPEN = "offen"


class PointsNotApprovedError(ValueError):
    """Points are an optional, disabled last step. TODO(OF-01): not approved by stakeholders."""


class Vote(StrEnum):
    YES = "YES"
    NO = "NO"
    UNCLEAR = "UNCLEAR"
    EXCLUDED = "EXCLUDED"


@dataclass(frozen=True)
class StandardRuleConfig:
    # TODO(OF-10): whether tendencies are shown after release is undecided.
    show_tendency: bool = False
    # TODO(OF-01/OF-03): points stay off. Enabling raises, there is no point computation.
    enable_points: bool = False

    def __post_init__(self):
        if self.enable_points:
            raise PointsNotApprovedError("POINTS_NOT_APPROVED_OF_01")


@dataclass(frozen=True)
class QuestionInput:
    question_id: str
    answer: Answer
    # Only answers that passed gate 1/2b count (P4). Everything else is treated as unclear.
    gate_passed: bool = False
    # Optional numeric measurement, e.g. 4.3-K1 errors per page.
    measurement: float | None = None


@dataclass(frozen=True)
class CriterionResult:
    criterion_id: str
    block_id: int
    rule: str
    status: str  # TENDENCY | RANGE | OPEN | NO_TENDENCY | NOT_RELEVANT | HIDDEN
    tendency: str | None
    low: str | None
    high: str | None
    core_ids: tuple[str, ...]
    excellence_ids: tuple[str, ...]
    excluded: dict[str, str]
    unclear_ids: tuple[str, ...]
    ko_condition: str
    ko_certain: bool
    ko_possible: bool
    notes: tuple[str, ...]
    rule_version: str = RULE_VERSION
    catalog_version: str = ""
    # stufe (one value) | spanne (range) | offen | keine (no suggestion, e.g. findings only)
    form: str = "keine"
    yes_ids: tuple[str, ...] = ()
    no_ids: tuple[str, ...] = ()
    # Counters for hand calculation. "min" counts unclear as no, "max" counts unclear as yes (G3).
    k_n: int = 0
    k_yes_min: int = 0
    k_yes_max: int = 0
    e_n: int = 0
    e_yes_min: int = 0
    e_yes_max: int = 0
    level_if_unclear_yes: str | None = None
    level_if_unclear_no: str | None = None
    counts_text: str = ""
    summary: str = ""


@dataclass(frozen=True)
class BlockResult:
    block_id: int
    candidate_extreme_defect: bool
    reasons: tuple[str, ...]
    # None while tendencies are hidden: the counts would reveal them (G8 b is then withheld).
    rated: int | None
    at_minimum: int | None


@dataclass(frozen=True)
class StandardRuleReport:
    work_type: str
    catalog_version: str
    rule_version: str
    show_tendency: bool
    criteria: tuple[CriterionResult, ...]
    blocks: tuple[BlockResult, ...]
    automatic_grade_effect: bool = False
    points: None = None
    notes: tuple[str, ...] = field(default_factory=tuple)


# ----------------------------------------------------------------------------- building blocks


def vote_for(answer: Answer, *, gate_passed: bool) -> Vote:
    """Map the seven answer states to a vote. nicht prüfbar is never a "no"."""
    if not gate_passed:
        return Vote.UNCLEAR  # includes N/A: an ungated exclusion must not drop a question
    # TODO(W1): the seven states map to five values; only ja/nein/nicht_anwendbar decide.
    five = to_five_values(answer)
    if five == FiveValue.NICHT_ANWENDBAR:
        return Vote.EXCLUDED
    if five == FiveValue.JA:
        return Vote.YES
    if five == FiveValue.NEIN:
        return Vote.NO
    return Vote.UNCLEAR  # unklar and nicht prüfbar are never "no"


def _resolve(vote: Vote, variant: str) -> bool | None:
    """variant 'ja' counts unclear as yes, 'nein' as no. EXCLUDED yields None."""
    if vote == Vote.EXCLUDED:
        return None
    if vote == Vote.UNCLEAR:
        return variant == "ja"
    return vote == Vote.YES


def standard_level(k_yes: int, k_n: int, e_yes: int, e_n: int, ko: bool) -> str:
    """Catalog ``regel_standard``, evaluated from the bottom up."""
    if k_n == 0:
        return OPEN
    share = k_yes / k_n
    if share < 0.5 or ko:
        return "--"
    if share < 1:
        return "-"
    if e_n == 0:
        return "+"  # keine_exzellenzfrage_anwendbar
    excellence = e_yes / e_n
    if excellence < 1 / 3:
        return "o"
    if excellence < 2 / 3:
        return "+"
    return "++"


def level_range(level_yes: str, level_no: str) -> str:
    """G3: equal gives the value, one step apart gives a range, otherwise open."""
    if level_yes == level_no:
        return level_yes
    if OPEN in (level_yes, level_no):
        return OPEN
    low, high = sorted([level_yes, level_no], key=RANK.get)
    return f"{low} bis {high}" if RANK[high] - RANK[low] == 1 else OPEN


def scope_level(deviation: str, consent: str, e1: str) -> str:
    """Own rule of 4.4 (scope). deviation: keine|klein|gross, consent: ja|nein|unbekannt."""
    if deviation != "keine" and consent == "unbekannt":
        return OPEN
    in_range = deviation == "keine" or consent == "ja"
    if not in_range:
        return "-" if deviation == "klein" else "--"
    return "++" if e1 in {"ja", "nicht_anwendbar"} else "+"


_NEIN = re.compile(r"nein\((\d\.\d-[KEVM]\d)\)")
_MEASURE = re.compile(r"messwert\((\d\.\d-[KEVM]\d)\) > (\d+) \* ([a-z_]+)")


def _ko_hit(
    condition: str,
    votes: Mapping[str, Vote],
    measures: Mapping[str, float | None],
    params: Mapping[str, Any],
    variant: str,
) -> bool:
    if condition == "keine":
        return False
    if measure := _MEASURE.fullmatch(condition):
        value, factor, name = measure.group(1), int(measure.group(2)), measure.group(3)
        limit = params.get(name)
        if limit is None or measures.get(value) is None:
            return False  # M10: not measurable is no K.o.; the criterion carries a note instead
        return measures[value] > factor * limit
    terms = _NEIN.findall(condition)
    if not terms or _NEIN.sub("", condition).replace("UND", "").strip():
        raise ValueError(f"Unsupported K.o. condition: {condition}")
    for question_id in terms:
        vote = votes.get(question_id, Vote.UNCLEAR)
        if vote == Vote.EXCLUDED or _resolve(vote, variant) is not False:
            return False
    return True


def _requirement(question: dict, work_type: str) -> str:
    typ = question["typ"]
    return typ[work_type] if isinstance(typ, dict) else typ


# ----------------------------------------------------------------------------- criterion


def _evaluate_criterion(
    criterion: dict,
    work_type: str,
    answers: Mapping[str, QuestionInput],
    params: Mapping[str, Any],
    removed: Mapping[str, str],
    not_relevant: frozenset[str],
    consent: str | None,
    deviation: float | None,
    catalog_version: str,
) -> CriterionResult:
    cid = str(criterion["id"])
    rule = criterion["regel"] if isinstance(criterion["regel"], str) else criterion["regel"]["typ"]
    votes, excluded, measures = {}, {}, {}
    core, excellence = [], []
    for question in criterion["pruefragen"]:
        qid = question["id"]
        if question["methode"] == "MENSCH":
            continue  # G7: human-only questions never enter the AI rule
        if qid in removed:
            excluded[qid] = removed[qid]  # PRESET_ONLY or STYLE_HINT: never counted
            continue
        given = answers.get(qid)
        vote = vote_for(given.answer, gate_passed=given.gate_passed) if given else Vote.UNCLEAR
        measures[qid] = given.measurement if given and given.gate_passed else None
        if vote == Vote.EXCLUDED:
            excluded[qid] = "NOT_APPLICABLE"
            continue
        votes[qid] = vote
        (core if _requirement(question, work_type) == "Kern" else excellence).append(qid)

    condition = criterion["ko"]["bedingung"]
    ko_by_variant = {v: _ko_hit(condition, votes, measures, params, v) for v in ("ja", "nein")}
    notes: list[str] = []
    if measure := _MEASURE.fullmatch(condition):
        if params.get(measure.group(3)) is None:
            notes.append(f"K.o. not measurable: parameter {measure.group(3)} is open")
        elif measures.get(measure.group(1)) is None:
            notes.append(f"K.o. not measurable: no measurement for {measure.group(1)}")

    def share(ids, *, unclear_as_yes):
        return sum(
            votes[q] == Vote.YES or (unclear_as_yes and votes[q] == Vote.UNCLEAR) for q in ids
        )

    stats = dict(
        k_n=len(core),
        k_yes_min=share(core, unclear_as_yes=False),
        k_yes_max=share(core, unclear_as_yes=True),
        e_n=len(excellence),
        e_yes_min=share(excellence, unclear_as_yes=False),
        e_yes_max=share(excellence, unclear_as_yes=True),
    )

    def count_text(low, high, n):
        return f"{low}/{n}" if low == high else f"{low}-{high}/{n}"

    ko_text = (
        "yes"
        if all(ko_by_variant.values())
        else "possible"
        if any(ko_by_variant.values())
        else "no"
    )
    counts_text = (
        f"K {count_text(stats['k_yes_min'], stats['k_yes_max'], stats['k_n'])}, "
        f"E {count_text(stats['e_yes_min'], stats['e_yes_max'], stats['e_n'])}, K.o. {ko_text}"
    )
    base = dict(
        catalog_version=catalog_version,
        yes_ids=tuple(q for q, v in votes.items() if v == Vote.YES),
        no_ids=tuple(q for q, v in votes.items() if v == Vote.NO),
        counts_text=counts_text,
        **stats,
        criterion_id=cid,
        block_id=int(criterion["block"]),
        rule=rule,
        core_ids=tuple(core),
        excellence_ids=tuple(excellence),
        excluded=excluded,
        unclear_ids=tuple(q for q, v in votes.items() if v == Vote.UNCLEAR),
        ko_condition=condition,
        ko_certain=all(ko_by_variant.values()),
        ko_possible=any(ko_by_variant.values()),
    )

    levels: dict[str, str] = {}
    forms = {"TENDENCY": "stufe", "RANGE": "spanne", "OPEN": "offen"}

    def result(status, tendency=None, low=None, high=None):
        shown = f" -> {tendency}" if tendency else " -> no suggestion"
        return CriterionResult(
            **base,
            status=status,
            tendency=tendency,
            low=low,
            high=high,
            notes=tuple(notes),
            form=forms.get(status, "keine"),
            level_if_unclear_yes=levels.get("ja"),
            level_if_unclear_no=levels.get("nein"),
            summary=f"{cid} ({rule}): {counts_text}{shown}",
        )

    if cid in not_relevant:
        notes.append("Set by the human reviewer (G5)")
        return result("NOT_RELEVANT")
    if rule == "nur_befunde":
        notes.append("No tendency: findings only, the human reviewer decides (OF-09)")
        if base["ko_possible"]:
            notes.append("K.o. hint only: human reviewer checks extreme defect for 2.5 (OF-09)")
        base["ko_certain"] = False
        return result("NO_TENDENCY")

    if rule == "eigene":
        scope = _scope_levels(votes, deviation, params, consent, notes)
        if scope is None:
            return result("NO_TENDENCY")
        levels.update(scope)
    else:
        for variant in ("ja", "nein"):
            k_yes = sum(_resolve(votes[q], variant) is True for q in core)
            e_yes = sum(_resolve(votes[q], variant) is True for q in excellence)
            levels[variant] = standard_level(
                k_yes, len(core), e_yes, len(excellence), ko_by_variant[variant]
            )
        if not core:
            notes.append("No applicable core question: no tendency (open)")
        elif not excellence and levels["ja"] == "+":
            notes.append("No applicable excellence question: ++ could not be checked automatically")

    combined = level_range(levels["ja"], levels["nein"])
    if combined == OPEN:
        return result("OPEN", OPEN)
    if " bis " in combined:
        low, high = combined.split(" bis ")
        return result("RANGE", combined, low, high)
    return result("TENDENCY", combined, combined, combined)


def _scope_levels(votes, deviation, params, consent, notes):
    """Rule 4.4: needs 4.4-K1 (text part determinable) and measured deviation if out of range."""
    if votes.get("4.4-K1", Vote.UNCLEAR) != Vote.YES:
        notes.append("Text part not determinable: measurement only, no tendency (OF-07)")
        return None
    tolerance = params.get("umfang_toleranz")
    levels = {}
    for variant in ("ja", "nein"):
        in_range = all(
            _resolve(votes.get(q, Vote.UNCLEAR), variant) is not False for q in ("4.4-K2", "4.4-K3")
        )
        if in_range:
            state = "keine"
        elif deviation is None or tolerance is None:
            levels[variant] = OPEN
            continue
        else:
            state = "klein" if deviation <= tolerance else "gross"
        e1_vote = votes.get("4.4-E1", Vote.EXCLUDED)
        e1 = (
            "nicht_anwendbar"
            if e1_vote == Vote.EXCLUDED
            else ("ja" if _resolve(e1_vote, variant) else "nein")
        )
        levels[variant] = scope_level(state, consent or "unbekannt", e1)
    if consent is None:
        notes.append("Consent of the supervisor (4.4-M1) unknown")
    return levels


# ----------------------------------------------------------------------------- blocks and report


def _blocks(
    criteria: tuple[CriterionResult, ...], *, show_tendency: bool
) -> tuple[BlockResult, ...]:
    """G8 block candidates. G8 b depends on tendencies and is withheld while they are hidden."""
    blocks = []
    for block_id in sorted({c.block_id for c in criteria}):
        members = [c for c in criteria if c.block_id == block_id]
        rated = [c for c in members if c.status == "TENDENCY"]
        at_minimum = [c for c in rated if c.tendency == "--"]
        reasons = []
        if any(c.ko_certain and c.rule != "nur_befunde" for c in members):  # G8 a: certain only
            ids = ", ".join(
                c.criterion_id for c in members if c.ko_certain and c.rule != "nur_befunde"
            )
            reasons.append(f"K.o. met: {ids}")
        if show_tendency and rated and 2 * len(at_minimum) >= len(rated):  # G8 b (OF-04)
            reasons.append(f"At least half of the rated criteria are '--' ({len(at_minimum)})")
        blocks.append(
            BlockResult(
                block_id,
                bool(reasons),
                tuple(reasons),
                len(rated) if show_tendency else None,
                len(at_minimum) if show_tendency else None,
            )
        )
    return tuple(blocks)


def evaluate(
    catalog: Mapping[str, Any],
    work_type: str,
    answers: Mapping[str, QuestionInput],
    *,
    config: StandardRuleConfig | None = None,
    params: Mapping[str, Any] | None = None,
    not_relevant: frozenset[str] = frozenset(),
    preset_only: frozenset[str] = frozenset(),
    style_hints: frozenset[str] = frozenset(),
    consent: str | None = None,
    scope_deviation: float | None = None,
) -> StandardRuleReport:
    """Compute tendencies and extreme-defect candidates for all criteria of ``catalog``.

    ``catalog`` is ``ScientificCatalog.data``. ``consent`` is the human answer to 4.4-M1
    (``ja``/``nein``) or None if unknown. Without ``show_tendency`` all tendency values are masked.
    """
    config = config or StandardRuleConfig()
    if work_type not in catalog["meta"]["arbeitstypen"]:
        raise ValueError("Unsupported work type")
    if params is None:
        params = {n: p.get("wert") for n, p in catalog["parameter"].items()}
    # Palleduhn style hints and preset deviations are findings only and never counted.
    removed = {
        **dict.fromkeys(style_hints, "STYLE_HINT"),
        **dict.fromkeys(preset_only, "PRESET_ONLY"),
    }
    version = catalog["meta"]["version"]
    criteria = tuple(
        _evaluate_criterion(
            c, work_type, answers, params, removed, not_relevant, consent, scope_deviation, version
        )
        for block in catalog["bloecke"]
        for c in block["kriterien"]
    )
    blocks = _blocks(criteria, show_tendency=config.show_tendency)
    if not config.show_tendency:
        criteria = tuple(
            replace(
                c,
                status="HIDDEN" if c.status != "NOT_RELEVANT" else c.status,
                tendency=None,
                low=None,
                high=None,
                level_if_unclear_yes=None,
                level_if_unclear_no=None,
                summary=c.counts_text,
            )
            for c in criteria
        )
    return StandardRuleReport(
        work_type=work_type,
        catalog_version=catalog["meta"]["version"],
        rule_version=RULE_VERSION,
        show_tendency=config.show_tendency,
        criteria=criteria,
        blocks=blocks,
        notes=("Tendency is a suggestion; the human reviewer decides. No grades, no points.",),
    )
