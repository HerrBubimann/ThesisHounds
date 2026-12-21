"""Controlled, deterministic numeric checks on extracted document text.

Uses `Decimal` only on numbers that actually occur in the document; raw experimental data is
never invented. Results are inconsistency candidates with alternative explanations, not
verdicts about the correctness of the work.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from itertools import islice, product

_NUM = r"\d+(?:[.,]\d+)?"
# A count as written in the text: German thousands groups ("1.000", "1.000.000") or a number.
COUNT_TOKEN = r"\d{1,3}(?:\.\d{3})+(?![\d.,])|\d+(?:[.,]\d+)?"
_RATIO = re.compile(
    rf"(?P<k>{COUNT_TOKEN})\s+(?:von|of)\s+(?:insgesamt\s+)?(?P<n>{COUNT_TOKEN})"
    rf"[^%\n]{{0,60}}?(?P<p>{_NUM})\s?%",
    re.I,
)
_PERCENT = re.compile(rf"(?P<v>{_NUM})\s?%")
_TOKEN_NUMBER = re.compile(r"(?<![\w.,])[-+]?\d+(?:\.\d{3})*(?:[.,]\d+)?")
_THOUSANDS = re.compile(r"[-+]?[1-9]\d{0,2}(?:\.\d{3})+")
# Upper bound for operand-reading combinations checked per calculation claim.
_MAX_READING_COMBINATIONS = 64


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


def number_readings(raw: str) -> list[Decimal]:
    """Readings of a number as written in a German/English text, preferred reading first.

    ``1.200`` is ambiguous: German thousands notation (1200, preferred) or an English decimal
    (1.2). Both readings are kept so a check never reports an inconsistency that only one
    reading produces (B2: "12 von 1.000 (1,2 %)" is consistent).
    """
    cleaned = raw.strip()
    values: list[Decimal] = []
    if _THOUSANDS.fullmatch(cleaned):
        values.append(Decimal(cleaned.replace(".", "")))
    value = _dec(cleaned)
    if value is not None and value not in values:
        values.append(value)
    return values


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
    """Deterministically verify a finding's arithmetic claim with Decimal (A4-08).

    Operands are read as written in the text. An ambiguous token such as ``1.000`` has two
    readings (thousands or decimal); the claim holds when one combination of readings
    reproduces it, and the reading used is reported (``operands_read``).
    """
    operand_options = [number_readings(v) for v in operands]
    claimed = _dec(claimed_value)
    tol = _dec(tolerance)
    if any(not v for v in operand_options) or claimed is None or tol is None or tol < 0:
        return False, "Ungültige numerische Operanden oder Toleranz.", {"error": "INVALID_NUMBERS"}

    if require_operands_in_text and source_text:
        present = extract_numbers_in_text(source_text)
        operand_options = [
            [v for v in options if v.normalize() in present] for options in operand_options
        ]
        missing = [
            raw for raw, options in zip(operands, operand_options, strict=True) if not options
        ]
        if missing:
            return (
                False,
                f"Rechenoperanden nicht im zitierten Seitenkontext belegt: {', '.join(missing)}.",
                {"missing_operands": missing},
            )

    if operation not in {"ratio_percent", "sum_percent", "sum", "difference", "mean"}:
        return False, f"Unbekannte Rechenoperation: {operation}.", {}
    target = None
    if operation == "sum_percent" and expected_total is not None:
        target = _dec(expected_total)
        if target is None:
            return False, "Ungültiger Zielwert für sum_percent.", {}

    results: list[tuple[tuple[Decimal, ...], Decimal]] = []
    error = ""
    for nums in islice(product(*operand_options), _MAX_READING_COMBINATIONS):
        computed, error = _compute(operation, list(nums))
        if computed is not None:
            results.append((nums, computed))
    if not results:
        return False, error, {}
    nums, computed = next(
        ((n, c) for n, c in results if abs(c - claimed) <= tol),
        results[0],
    )
    meta: dict = {
        "computed": str(computed.quantize(Decimal("0.01"))),
        "claimed": str(claimed),
        "operands_read": [format(v.normalize(), "f") for v in nums],
    }
    if any(len(options) > 1 for options in operand_options):
        meta["ambiguous_number_format"] = True
    matched = abs(computed - claimed) <= tol

    if target is not None:
        # Check the claimed sum; the deviation from the expected total is reported separately.
        meta["expected_total"] = str(target)
        if not matched:
            return (
                False,
                f"Berechnete Summe ({meta['computed']} %) weicht vom "
                f"behaupteten Wert ({claimed} %) ab.",
                meta,
            )
        meta["deviates_from_total"] = abs(computed - target) > tol
        return True, f"Prozentsumme deterministisch nachgerechnet ({meta['computed']} %).", meta

    meta["tolerance"] = str(tol)
    if not matched:
        return (
            False,
            f"Rechenwert fehlerhaft: berechnet {meta['computed']}, "
            f"behauptet {claimed} (Toleranz {tol}).",
            meta,
        )
    return True, f"Rechenwert deterministisch bestätigt ({meta['computed']}).", meta


def _compute(operation: str, nums: list[Decimal]) -> tuple[Decimal | None, str]:
    """One Decimal computation; returns ``(None, reason)`` for an invalid operand set."""
    if not nums:
        return None, "Keine Rechenoperanden angegeben."
    if operation == "ratio_percent":
        if len(nums) != 2 or nums[1] == 0:
            return None, "ratio_percent erfordert genau zwei Operanden mit Nenner ≠ 0."
        return nums[0] / nums[1] * Decimal(100), ""
    if operation in {"sum", "sum_percent"}:
        return sum(nums, Decimal(0)), ""
    if operation == "difference":
        if len(nums) != 2:
            return None, "difference erfordert genau zwei Operanden."
        return nums[0] - nums[1], ""
    return sum(nums, Decimal(0)) / Decimal(len(nums)), ""


def check_percentage_statements(pages: dict[int, str]) -> list[dict]:
    """'k von n ... p %' must satisfy p = 100*k/n within the stated rounding precision."""
    issues = []
    for page, text in sorted(pages.items()):
        for match in _RATIO.finditer(text):
            k_options, n_options = number_readings(match["k"]), number_readings(match["n"])
            p = _dec(match["p"])
            pairs = [(k, n) for k in k_options for n in n_options if n != 0]
            if p is None or not pairs:
                continue
            places = (
                len(match["p"].split(",")[-1].split(".")[-1])
                if re.search(r"[.,]", match["p"])
                else 0
            )
            tolerance = Decimal(5) * Decimal(10) ** (-(places + 1))
            # B2: an inconsistency needs every reading of the written numbers to disagree.
            if any(abs(k / n * 100 - p) <= tolerance for k, n in pairs):
                continue
            k, n = pairs[0]  # German thousands reading first
            expected = k / n * 100
            alternatives = [
                "Andere Bezugsgröße für die Prozentangabe",
                "Gewichtung oder Fehlwerte nicht im Satz erwähnt",
            ]
            if len(k_options) > 1 or len(n_options) > 1:
                alternatives.append("Zahlenformat mehrdeutig (Tausender- oder Dezimalpunkt)")
            issues.append(
                {
                    "kind": "NUMERICAL_INCONSISTENCY_CANDIDATE",
                    "page": page,
                    "start": match.start(),
                    "end": match.end(),
                    "stated_percent": str(p),
                    "computed_percent": str(expected.quantize(Decimal("0.01"))),
                    "alternatives": alternatives,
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
