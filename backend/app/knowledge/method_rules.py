"""Methodological review rules.

These are methodological recommendations from the cited literature, NOT binding DHBW Mosbach
assessment rules. Every rule starts as `PENDING_EXPERT_CONFIRMATION`; only a named human
expert may set `CONFIRMED`, and unconfirmed rules are never used to criticize a thesis.
No rule imposes a universal minimum sample size.
"""

from __future__ import annotations

from typing import Literal

from app.schemas.domain import StrictModel

Methodology = Literal[
    "QUANTITATIVE",
    "QUALITATIVE",
    "EXPERT_INTERVIEWS",
    "LITERATURE_REVIEW",
    "MACHINE_LEARNING",
    "STATISTICS",
    "SOFTWARE_ENGINEERING",
    "ECONOMIC_ANALYSIS",
    "EXPERIMENTAL",
]


class MethodRule(StrictModel):
    rule_id: str
    methodology: Methodology
    statement: str
    source: str
    scope: str
    prerequisites: str
    limitations: str
    typical_misreadings: str
    criterion_category: Literal["content", "methodology", "literature", "structure", "language"]
    binding_for_dhbw: Literal[False] = False
    confirmation_status: Literal["PENDING_EXPERT_CONFIRMATION", "CONFIRMED"] = (
        "PENDING_EXPERT_CONFIRMATION"
    )
    confirmed_by: str = ""


METHOD_RULES: tuple[MethodRule, ...] = (
    MethodRule(
        rule_id="ml-leakage-separation",
        methodology="MACHINE_LEARNING",
        statement="Evaluationsdaten sollen nicht in Training oder Hyperparameterwahl einfließen.",
        source="Hastie, Tibshirani, Friedman: The Elements of Statistical Learning, Kap. 7",
        scope="Überwachtes Lernen mit Generalisierungsaussage",
        prerequisites="Die Arbeit macht Aussagen über Leistung auf ungesehenen Daten.",
        limitations="Bei reiner Datenexploration ohne Generalisierungsanspruch nicht anwendbar.",
        typical_misreadings="Fehlende Erwähnung im Text ist kein Beleg für tatsächliches Leakage.",
        criterion_category="methodology",
    ),
    MethodRule(
        rule_id="stats-pvalue-interpretation",
        methodology="STATISTICS",
        statement="p-Werte sind nicht die Wahrscheinlichkeit, dass die Nullhypothese wahr ist.",
        source="Wasserstein & Lazar (2016): ASA Statement on p-Values, The American Statistician",
        scope="Frequentistische Signifikanztests",
        prerequisites="Die Arbeit berichtet p-Werte oder Signifikanz.",
        limitations="Gilt nicht für Bayes'sche Posterior-Wahrscheinlichkeiten.",
        typical_misreadings="Kurzformulierungen sind nicht automatisch Interpretationsfehler.",
        criterion_category="methodology",
    ),
    MethodRule(
        rule_id="slr-protocol-transparency",
        methodology="LITERATURE_REVIEW",
        statement="Systematische Reviews dokumentieren Suchstrategie und Auswahlkriterien.",
        source="Kitchenham & Charters (2007): Guidelines for performing Systematic Literature "
        "Reviews in Software Engineering, EBSE-2007-01",
        scope="Arbeiten, die sich als systematisches Review bezeichnen",
        prerequisites="Anspruch auf Systematik wird erhoben.",
        limitations="Narrative Übersichten haben diesen Anspruch nicht.",
        typical_misreadings="Ein narratives Review ist kein fehlerhaftes systematisches Review.",
        criterion_category="literature",
    ),
    MethodRule(
        rule_id="qual-coding-transparency",
        methodology="QUALITATIVE",
        statement="Qualitative Auswertung benennt das Analyseverfahren und die Kodierlogik.",
        source="Mayring (2015): Qualitative Inhaltsanalyse, Beltz; Braun & Clarke (2006): "
        "Using thematic analysis in psychology, Qualitative Research in Psychology",
        scope="Kodierende qualitative Verfahren",
        prerequisites="Textmaterial wird systematisch ausgewertet.",
        limitations="Andere qualitative Traditionen definieren Qualität anders.",
        typical_misreadings="Kleine Fallzahlen sind in qualitativer Forschung nicht per se Mangel.",
        criterion_category="methodology",
    ),
    MethodRule(
        rule_id="interview-sampling-rationale",
        methodology="EXPERT_INTERVIEWS",
        statement="Die Auswahl der Expertinnen und Experten wird begründet.",
        source="Bogner, Littig, Menz (2014): Interviews mit Experten, Springer VS",
        scope="Experteninterviews",
        prerequisites="Interviews tragen zur Beantwortung der Forschungsfrage bei.",
        limitations="Keine feste Mindestanzahl; sie hängt vom Erkenntnisinteresse ab.",
        typical_misreadings="Geringe Anzahl ist kein Fehler, wenn die Auswahl begründet ist.",
        criterion_category="methodology",
    ),
    MethodRule(
        rule_id="exp-comparison-baseline",
        methodology="EXPERIMENTAL",
        statement="Verbesserungsbehauptungen benötigen einen benannten Vergleich.",
        source="Montgomery: Design and Analysis of Experiments, Wiley",
        scope="Experimentelle Vergleiche und Wirksamkeitsaussagen",
        prerequisites="Die Arbeit behauptet eine Verbesserung oder Wirkung.",
        limitations="Explorative Studien ohne Wirkungsbehauptung sind ausgenommen.",
        typical_misreadings="Ein Vergleich kann in einem anderen Kapitel stehen; Suche erweitern.",
        criterion_category="methodology",
    ),
)


def rules_for(methodology: str, *, confirmed_only: bool = True) -> list[MethodRule]:
    """Rules usable for assessment. Unconfirmed rules are hidden unless explicitly requested."""
    return [
        r
        for r in METHOD_RULES
        if r.methodology == methodology
        and (not confirmed_only or r.confirmation_status == "CONFIRMED")
    ]
