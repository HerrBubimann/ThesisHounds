"""Controlled, deterministic numeric checks on extracted document text.

Uses `Decimal` only on numbers that actually occur in the document; raw experimental data is
never invented. Results are inconsistency candidates with alternative explanations, not
verdicts about the correctness of the work.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_NUM = r"\d+(?:[.,]\d+)?"
_RATIO = re.compile(
    rf"(?P<k>{_NUM})\s+(?:von|of)\s+(?:insgesamt\s+)?(?P<n>{_NUM})"
    rf"[^%\n]{{0,60}}?(?P<p>{_NUM})\s?%",
    re.I,
)
_PERCENT = re.compile(rf"(?P<v>{_NUM})\s?%")
_TOKEN_NUMBER = re.compile(r"(?<![\w.,])[-+]?\d+(?:\.\d{3})*(?:[.,]\d+)?")


def _dec(raw: str) -> Decimal | None:
    cleaned = raw.strip()
    if "," in cleaned and "." in cleaned:
        # German thousands separator '.' with decimal ','
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _token_readings(raw: str) -> frozenset[Decimal]:
    """Return plausible Decimal interpretations of a formatted German/English number."""
    options = []
    if "," in raw:
        options.append(raw.replace(".", "").replace(",", "."))
    else:
        options.append(raw)
        if re.fullmatch(r"[-+]?[1-9]\d{0,2}(?:\.\d{3})+", raw):
            options.append(raw.replace(".", ""))
    readings = set()
    for option in options:
        try:
            readings.add(Decimal(option).normalize())
        except InvalidOperation:
            continue
    return frozenset(readings)


def extract_numbers_in_text(text: str) -> set[Decimal]:
    values: set[Decimal] = set()
    for token in _TOKEN_NUMBER.findall(text):
        values.update(_token_readings(token))
    return values


def verify_calculation_claim(
    operation: str,
    operands: list[str],
    claimed_value: str,
    *,
    expected_total: str | None = None,
    tolerance: str = "0.5",
    source_text: str = "",
    require_operands_in_text: bool = True,
) -> tuple[bool, str, dict]:
    """Deterministically verify a finding's arithmetic claim with Decimal (A4-08)."""
    parsed_operands = [_dec(v) for v in operands]
    claimed = _dec(claimed_value)
    tol = _dec(tolerance)
    if any(v is None for v in parsed_operands) or claimed is None or tol is None or tol < 0:
        return False, "Ungültige numerische Operanden oder Toleranz.", {"error": "INVALID_NUMBERS"}

    nums = [v for v in parsed_operands if v is not None]
    if require_operands_in_text and source_text:
        present = extract_numbers_in_text(source_text)
        missing = [
            raw for raw, val in zip(operands, nums, strict=True) if val.normalize() not in present
        ]
        if missing:
            return (
                False,
                f"Rechenoperanden nicht im zitierten Seitenkontext belegt: {', '.join(missing)}.",
                {"missing_operands": missing},
            )

    if operation == "ratio_percent":
        if len(nums) != 2 or nums[1] == 0:
            return False, "ratio_percent erfordert genau zwei Operanden mit Nenner ≠ 0.", {}
        computed = (nums[0] / nums[1]) * Decimal(100)
    elif operation == "sum_percent":
        computed = sum(nums, Decimal(0))
        if expected_total is not None:
            target = _dec(expected_total)
            if target is None:
                return False, "Ungültiger Zielwert für sum_percent.", {}
            # Check both claimed sum and whether the stated sum matches claimed_value.
            if abs(computed - claimed) > tol:
                return (
                    False,
                    f"Berechnete Summe ({computed.quantize(Decimal('0.01'))} %) weicht vom "
                    f"behaupteten Wert ({claimed} %) ab.",
                    {
                        "computed": str(computed.quantize(Decimal("0.01"))),
                        "claimed": str(claimed),
                        "expected_total": str(target),
                    },
                )
            return (
                True,
                (
                    "Prozentsumme deterministisch nachgerechnet "
                    f"({computed.quantize(Decimal('0.01'))} %)."
                ),
                {
                    "computed": str(computed.quantize(Decimal("0.01"))),
                    "claimed": str(claimed),
                    "expected_total": str(target),
                    "deviates_from_total": abs(computed - target) > tol,
                },
            )
    elif operation == "sum":
        computed = sum(nums, Decimal(0))
    elif operation == "difference":
        if len(nums) != 2:
            return False, "difference erfordert genau zwei Operanden.", {}
        computed = nums[0] - nums[1]
    elif operation == "mean":
        computed = sum(nums, Decimal(0)) / Decimal(len(nums))
    else:
        return False, f"Unbekannte Rechenoperation: {operation}.", {}

    diff = abs(computed - claimed)
    if diff > tol:
        return (
            False,
            f"Rechenwert fehlerhaft: berechnet {computed.quantize(Decimal('0.01'))}, "
            f"behauptet {claimed} (Toleranz {tol}).",
            {
                "computed": str(computed.quantize(Decimal("0.01"))),
                "claimed": str(claimed),
                "tolerance": str(tol),
            },
        )
    return (
        True,
        f"Rechenwert deterministisch bestätigt ({computed.quantize(Decimal('0.01'))}).",
        {
            "computed": str(computed.quantize(Decimal("0.01"))),
            "claimed": str(claimed),
            "tolerance": str(tol),
        },
    )


def check_percentage_statements(pages: dict[int, str]) -> list[dict]:
    """'k von n ... p %' must satisfy p = 100*k/n within the stated rounding precision."""
    issues = []
    for page, text in sorted(pages.items()):
        for match in _RATIO.finditer(text):
            k, n, p = _dec(match["k"]), _dec(match["n"]), _dec(match["p"])
            if None in (k, n, p) or n == 0:
                continue
            places = (
                len(match["p"].split(",")[-1].split(".")[-1])
                if re.search(r"[.,]", match["p"])
                else 0
            )
            tolerance = Decimal(5) * Decimal(10) ** (-(places + 1))
            expected = k / n * 100
            if abs(expected - p) > tolerance:
                issues.append(
                    {
                        "kind": "NUMERICAL_INCONSISTENCY_CANDIDATE",
                        "page": page,
                        "start": match.start(),
                        "end": match.end(),
                        "stated_percent": str(p),
                        "computed_percent": str(expected.quantize(Decimal("0.01"))),
                        "alternatives": [
                            "Andere Bezugsgröße für die Prozentangabe",
                            "Gewichtung oder Fehlwerte nicht im Satz erwähnt",
                        ],
                    }
                )
    return issues


def find_metric_conflicts(
    pages: dict[int, str], terms: tuple[str, ...], *, window: int = 80
) -> list[dict]:
    """Different percentages reported near the same metric term on different locations."""
    results = []
    for term in terms:
        pattern = re.compile(re.escape(term), re.I)
        values: dict[Decimal, list[dict]] = {}
        for page, text in sorted(pages.items()):
            for hit in pattern.finditer(text):
                near = text[hit.end() : hit.end() + window]
                percent = _PERCENT.search(near)
                value = _dec(percent["v"]) if percent else None
                if value is not None:
                    values.setdefault(value, []).append(
                        {"page": page, "start": hit.start(), "end": hit.end() + percent.end()}
                    )
        if len(values) > 1:
            results.append(
                {
                    "kind": "METRIC_VALUE_CONFLICT_CANDIDATE",
                    "term": term,
                    "values": {str(v): locations for v, locations in sorted(values.items())},
                    "alternatives": [
                        "Unterschiedliche Datensätze, Modelle oder Zeitpunkte",
                        "Trainings- statt Testwert",
                        "Gerundete Darstellung in Text und Tabelle",
                    ],
                }
            )
    return results
