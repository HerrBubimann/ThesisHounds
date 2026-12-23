"""Synthetic minimal pairs for all 9 Layer-2 agents (AP 6, A3-36, A3-37, TH-16).

Strictly synthetic evaluation fixtures (``s2-minimal-pairs.v2``); isolated from production prompts
so test papers never leak into prompt tuning (A3-37). Every agent has at least one defect/clean
minimal pair to measure Precision, Recall and False-Alarm-Rate against Mock-LLM (and later real
models once provisioned under SCRUM-21).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.assessments.finding_interfaces import S3RawFinding
from app.services.document_store import Document

MINIMAL_PAIRS_VERSION = "s2-minimal-pairs.v2"


def make_pair_doc(case_id: str, pages: dict[int, str]) -> Document:
    return Document(
        document_id=f"doc-{case_id}",
        analysis_id=case_id,
        classification="PUBLIC",
        pages=dict(pages),
        complete=True,
        source_sha256="b" * 64,
    )


# ------------------------------------------------------------------ 1. Claim-Tracing (DS + WI)

DS_OVEREXTENDED_PAGES: dict[int, str] = {
    1: (
        "1 Einleitung\n"
        "Forschungsfrage: Wie verbessert ein Prognosemodell die Kundenbindung im Testsegment?"
    ),
    2: (
        "2 Methodik\n"
        "Die Auswertung erfolgte ausschließlich auf einem Piloten mit 50 Bestandskunden."
    ),
    3: (
        "3 Ergebnisse\n"
        "Im Pilotsegment stieg die Wiederkaufrate um 6,2 Prozentpunkte gegenüber dem Vorquartal."
    ),
    4: (
        "4 Limitationen\n"
        "Einschränkung: Die Ergebnisse gelten nur für das Pilotsegment und lassen keine "
        "Übertragung auf andere Konzernbereiche zu."
    ),
    5: (
        "5 Fazit\n"
        "Das Modell sichert damit die konzernweite Kundenbindung nachhaltig über alle Sparten."
    ),
}

DS_CLEAN_PAGES: dict[int, str] = {
    **DS_OVEREXTENDED_PAGES,
    5: (
        "5 Fazit\n"
        "Im untersuchten Pilotsegment stieg die Wiederkaufrate um 6,2 Prozentpunkte, "
        "wobei eine Übertragung auf weitere Sparten noch offen bleibt."
    ),
}

WI_CONTRADICTED_PAGES: dict[int, str] = {
    1: (
        "1 Einleitung\n"
        "Forschungsfrage: Welche Auswirkungen hat die ERP-Einführung auf die Durchlaufzeit?"
    ),
    2: (
        "2 Methodik\n"
        "Befragt wurden der Einkauf und die Logistik; Produktion und Vertrieb nahmen nicht teil."
    ),
    3: (
        "3 Ergebnisse\n"
        "Im Einkauf sank die Durchlaufzeit, während im Vertrieb keine Daten erhoben wurden und "
        "in der Logistik die Bearbeitungszeit sogar um 8 % stieg."
    ),
    4: ("4 Limitationen\nZwei von vier Abteilungen wurden gar nicht untersucht."),
    5: (
        "5 Fazit\nDie ERP-Einführung verkürzte die Durchlaufzeit in allen Abteilungen signifikant."
    ),
}

WI_CLEAN_PAGES: dict[int, str] = {
    **WI_CONTRADICTED_PAGES,
    5: (
        "5 Fazit\n"
        "Im Einkauf sank die Durchlaufzeit, während in der Logistik ein Anstieg auftrat und "
        "Produktion sowie Vertrieb nicht erhoben wurden."
    ),
}

# ------------------------------------------------------------------ 2. Sachliche Analyse

SILENT_ASSUMPTION_DEFECT_PAGES: dict[int, str] = {
    1: "1 Einleitung\nZiel ist die Bewertung der Mitarbeitendenzufriedenheit im Homeoffice.",
    2: (
        "2 Methodik\n"
        "Da hohe Ticketabschlusszahlen automatisch hohe Zufriedenheit belegen, wurde auf "
        "eine direkte Befragung verzichtet."
    ),
    3: "3 Ergebnisse\nDie Ticketabschlusszahl stieg im Homeoffice um 12 %.",
    4: "4 Fazit\nDas Homeoffice steigerte die Mitarbeitendenzufriedenheit deutlich.",
}

SILENT_ASSUMPTION_CLEAN_PAGES = {
    **SILENT_ASSUMPTION_DEFECT_PAGES,
    2: "2 Methodik\nDie höhere Zufriedenheit wurde unabhängig von den Ticketzahlen mit einem "
    "validierten Fragebogen vor und nach dem Wechsel festgestellt.",
}

# ------------------------------------------------------------------ 3. Roter Faden

THREAD_BREAK_CLEAN_PAGES: dict[int, str] = {
    1: (
        "1 Einleitung\n\n"
        "Forschungsfrage: Wie lässt sich die Lieferkettenresilienz im Mittelstand messen?"
    ),
    2: (
        "2 Grundlagen\n\n"
        "Definiert werden drei Kernindikatoren der Lieferkettenresilienz im Mittelstand."
    ),
    3: (
        "3 Ergebnisse\n\n"
        "Die drei definierten Resilienzindikatoren wurden bei fünf Unternehmen gemessen."
    ),
    4: (
        "4 Fazit\n\n"
        "Die Forschungsfrage wird über die drei gemessenen Resilienzindikatoren beantwortet."
    ),
}

THREAD_BREAK_DEFECT_PAGES = {
    **THREAD_BREAK_CLEAN_PAGES,
    2: "2 Grundlagen\n\nDieser Abschnitt fasst die Geschichte der "
    "Kryptowährungen seit 2009 zusammen.",
}

# ------------------------------------------------------------------ 4. Methoden-Advocatus (DS + WI)

DS_ML_LEAKAGE_PAGES: dict[int, str] = {
    1: "1 Einleitung\nForschungsfrage: Wie genau sagt ein Random Forest Kundenabwanderung voraus?",
    2: (
        "2 Methodik\n"
        "Zuerst wurde der gesamte Datensatz standardisiert (StandardScaler) und anschließend "
        "im Verhältnis 80/20 in Trainings- und Testdaten aufgeteilt."
    ),
    3: "3 Ergebnisse\nDas Modell erreichte auf dem Testsplit eine Accuracy von 92,1 %.",
}

WI_MIXED_METHODS_PAGES: dict[int, str] = {
    1: "1 Einleitung\nForschungsfrage: Welches CRM-System eignet sich für das Partnerunternehmen?",
    2: (
        "2 Methodik\n"
        "Es wurden sechs leitfadengestützte Experteninterviews durchgeführt und darauf aufbauend "
        "eine gewichtete Nutzwertanalyse für drei CRM-Alternativen erstellt."
    ),
    3: "3 Ergebnisse\nSystem B erzielte in der Nutzwertanalyse 78 Punkte.",
}

MENTIONED_ONLY_METHOD_PAGES: dict[int, str] = {
    1: "1 Einleitung\nForschungsfrage: Welche CRM-Trends diskutiert die Fachliteratur?",
    2: (
        "2 Methodik\n"
        "In der Literatur werden häufig Experteninterviews erwähnt; in dieser Arbeit wurden "
        "jedoch keine Interviews durchgeführt."
    ),
    3: "3 Fazit\nEs handelt sich um eine rein konzeptionelle Betrachtung.",
}

# ------------------------------------------------------------------ 5. Zahlen-Konsistenz

NUMBERS_CONFLICT_PAGES: dict[int, str] = {
    1: "1 Einleitung\nAnalysiert wurden 120 Tickets aus dem Service-Desk.",
    2: ("2 Methodik\nExperiment E1; Modell RF; Datensatz D1; Split Test: Accuracy = 87,4 %."),
    3: (
        "3 Ergebnisse\n"
        "Experiment E1; Modell RF; Datensatz D1; Split Test: Accuracy = 91,2 %. "
        "Insgesamt flossen 150 Tickets in die Auswertung ein."
    ),
}

NUMBERS_ROUNDING_CLEAN_PAGES = {
    **NUMBERS_CONFLICT_PAGES,
    3: NUMBERS_CONFLICT_PAGES[3].replace("91,2 %", "87 %").replace("150 Tickets", "120 Tickets"),
}

# ------------------------------------------------------------------ 6. Stärken

STRENGTH_GENUINE_PAGES: dict[int, str] = {
    1: (
        "1 Einleitung\n"
        "Forschungsfrage: Wie wirkt sich zeitbasierte Validierung auf Prognosefehler aus?"
    ),
    2: (
        "2 Methodik\n"
        "Alle Vorverarbeitungsschritte wurden strikt innerhalb jeder zeitbasierten "
        "Kreuzvalidierungsfalte getrennt angepasst und mit fixiertem Seed dokumentiert."
    ),
    3: "3 Ergebnisse\nDie Fehlervarianz über fünf zeitliche Splits blieb unter 0,8 Prozentpunkten.",
    4: "4 Fazit\nDie reproduzierbare zeitbasierte Validierung verhindert Data Leakage.",
}

# ------------------------------------------------------------------ 7-9. Literatur

LITERATURE_DEFECT_PAGES: dict[int, str] = {
    1: (
        "1 Einleitung\n"
        "Diese Arbeit untersucht Data Leakage in klinischen Machine-Learning-Pipelines."
    ),
    2: (
        "2 Grundlagen\n"
        "Altmann (1998) legt historische Grundlagen dar. Neuere Verfahren werden nicht geprüft."
    ),
    3: (
        "3 Ergebnisse\n"
        "Klinische KI-Modelle übertreffen ärztliche Diagnosen in allen Szenarien deutlich."
    ),
    4: (
        "Literaturverzeichnis\n\n"
        "Altmann, K. (1998): Historische Einführung in Datenmodelle.\n"
        "Bauer, L. (2004): Veraltete klinische Fallstudie zur Mustererkennung.\n"
        "Cramer, M. (2009): Ältere empirische Studie zu Klassifikatoren."
    ),
}

LITERATURE_CLEAN_PAGES: dict[int, str] = {
    1: (
        "1 Einleitung\n"
        "Diese Arbeit untersucht Data Leakage in klinischen Machine-Learning-Pipelines."
    ),
    2: (
        "2 Grundlagen\n"
        "Popper (1959) dient als wissenschaftstheoretischer Klassiker; Kaufman (2012) und "
        "Kapoor (2023) diskutieren Data Leakage und kritische Gegenpositionen."
    ),
    3: ("3 Ergebnisse\nNach Kapoor (2023) bestehen erhebliche Reproduzierbarkeitsrisiken."),
    4: (
        "Literaturverzeichnis\n\n"
        "Popper, K. (1959): Grundlagen der Forschungslogik.\n"
        "Kaufman, S. (2012): Leakage in Data Mining. DOI: 10.1000/leakage-2012.\n"
        "Kapoor, S. (2023): Critical Review of Leakage Pitfalls in ML. DOI: 10.1000/kapoor-2023.\n"
        "Weber, T. (2024): Aktuelle klinische Evaluationsstandards. DOI: 10.1000/weber-2024."
    ),
}


STRENGTH_WEAK_PAGES = {
    **STRENGTH_GENUINE_PAGES,
    2: "2 Methodik\nDie Vorverarbeitung erfolgte einmalig für alle Daten.",
}

DS_ML_CLEAN_PAGES = {
    **DS_ML_LEAKAGE_PAGES,
    2: "2 Methodik\nNach dem Split wurde der StandardScaler "
    "ausschließlich an Trainingsdaten angepasst.",
}

INTERVIEW_PAIR = {
    1: "1 Einleitung\nForschungsfrage: Welche Erwartungen haben die Nutzer?",
    2: "2 Methodik\nWir führten sechs Interviews durch. "
    "Die Aussagen wurden mit einem Kodierleitfaden ausgewertet.",
    3: "3 Ergebnisse\nDie Befragten wünschen kürzere Wartezeiten.",
}


@dataclass(frozen=True)
class MinimalPairExpectation:
    pair_id: str
    agent_module: str
    has_defect: bool
    expected_criterion: str
    expected_pages: tuple[int, ...] = ()
    expected_kind: str | None = None
    expected_status: str | None = None
    expected_keywords: tuple[str, ...] = ()


def match_pair_outcome(
    expectation: MinimalPairExpectation,
    findings: list[S3RawFinding],
) -> bool:
    """Deterministic hit rule (A3-36): module + criterion + optional page/kind match."""
    for f in findings:
        if f.module != expectation.agent_module:
            continue
        if not expectation.has_defect:
            return True
        if expectation.expected_status and expectation.expected_status != f.claim_tracing_status:
            continue
        if expectation.expected_criterion not in f.criterion_ids:
            continue
        if expectation.expected_kind and f.kind != expectation.expected_kind:
            continue
        if expectation.expected_pages or expectation.expected_keywords:
            pages = {f.page, *(s.get("page") for s in f.supporting_quotes + f.counter_quotes)}
            text = f"{f.description} {f.rationale} {f.quote}".casefold()
            keywords = expectation.expected_keywords and all(
                word.casefold() in text for word in expectation.expected_keywords
            )
            if not (pages & set(expectation.expected_pages) or keywords):
                continue
        return True
    return False


def evaluate_s2_minimal_pairs(
    results: list[tuple[MinimalPairExpectation, list[S3RawFinding]]],
    *,
    mocked: bool = True,
) -> dict:
    """Compute Precision, Recall and False-Alarm-Rate over synthetic minimal pairs (A3-36/37)."""
    if not mocked:
        raise ValueError("Scripted pairs cannot measure real model quality")
    tp = fp = fn = tn = 0
    per_agent: dict[str, dict[str, int]] = {}
    for exp, findings in results:
        hit = match_pair_outcome(exp, findings)
        bucket = per_agent.setdefault(exp.agent_module, {"tp": 0, "fp": 0, "fn": 0, "tn": 0})
        if exp.has_defect and hit:
            tp += 1
            bucket["tp"] += 1
        elif exp.has_defect and not hit:
            fn += 1
            bucket["fn"] += 1
        elif not exp.has_defect and hit:
            fp += 1
            bucket["fp"] += 1
        else:
            tn += 1
            bucket["tn"] += 1
    precision = round(tp / (tp + fp), 4) if (tp + fp) else None
    recall = round(tp / (tp + fn), 4) if (tp + fn) else None
    false_alarm_rate = round(fp / (fp + tn), 4) if (fp + tn) else None
    return {
        "schema_version": MINIMAL_PAIRS_VERSION,
        "mocked": mocked,
        "origin": "synthetic",
        "split": "test_only",
        "prompt_tuning": False,
        "pairs_evaluated": len(results),
        "agents_covered": sorted(per_agent),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "false_alarm_rate": false_alarm_rate,
        "per_agent": per_agent,
        "note": (
            "Synthetische Mock-Minimal-Pairs belegen deterministische Guardrails und Routing; "
            "reale Modellgüte erfordert SCRUM-21-Lauf mit echten Gewichten."
        ),
    }
