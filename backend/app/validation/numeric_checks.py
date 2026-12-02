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


def _dec(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(",", "."))
    except InvalidOperation:
        return None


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
