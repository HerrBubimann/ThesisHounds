"""Deterministic aids for MENSCH questions (Aufgabe 2). 0 model calls, hints only.

Each aid is a hint for the human reviewer. It never answers a MENSCH question, never enters
the standard rule and never feeds the independent AI branch. The workflow serves the aids
only after release (``released()``). A located passage establishes the location only.
"""

import re
from collections.abc import Mapping

from app.assessments.s1_source_handlers import _DECL_HEADING

AIDS_VERSION = "human-aids.v1"
TASK_SCOPE_PAGES = 5
MAX_LISTED_TERMS = 30
MAX_PASSAGE_ECHO = 200

_WORD = re.compile(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß-]{4,}")
_PAGES_MENTION = re.compile(r"(?i)\b(\d{1,3})\s*(?:Seiten|S\.)")
_STOPWORDS = frozenset(
    {
        "aber",
        "allen",
        "alles",
        "anhand",
        "arbeit",
        "beiden",
        "bereits",
        "dabei",
        "damit",
        "danach",
        "daher",
        "darauf",
        "dass",
        "dessen",
        "diese",
        "diesem",
        "diesen",
        "dieser",
        "dieses",
        "durch",
        "eigene",
        "einem",
        "einen",
        "einer",
        "eines",
        "etwa",
        "hierzu",
        "innerhalb",
        "insbesondere",
        "jedoch",
        "kann",
        "keine",
        "können",
        "mehr",
        "nach",
        "noch",
        "ohne",
        "oder",
        "sich",
        "sind",
        "soll",
        "sollen",
        "sowie",
        "unter",
        "werden",
        "wird",
        "zwischen",
    }
)

DISCLAIMER = (
    "Hinweis für die Gutachter:in, keine Antwort: Die Entscheidung über die MENSCH-Frage trifft "
    "ausschließlich der Mensch. Hinweise fließen weder in die Standardregel noch in die KI."
)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def _terms(text: str) -> set[str]:
    return {w.casefold() for w in _WORD.findall(text)} - _STOPWORDS


def task_statement_aid(pages: Mapping[int, str], task_statement: str) -> dict:
    """1.2-M1: term coverage of the imported task statement in title and introduction."""
    base = {"question_id": "1.2-M1", "aid": "TASK_STATEMENT_TERM_COVERAGE"}
    terms = _terms(task_statement or "")
    if not terms:
        return {**base, "status": "NO_INPUT", "note": "Keine Aufgabenstellung importiert."}
    scope = sorted(pages)[:TASK_SCOPE_PAGES]
    found = _terms(" ".join(pages[p] for p in scope))
    covered = terms & found
    return {
        **base,
        "status": "HINT",
        "scope_pages": scope,
        "term_count": len(terms),
        "covered_count": len(covered),
        "coverage_share": round(len(covered) / len(terms), 3),
        "missing_terms": sorted(terms - found)[:MAX_LISTED_TERMS],
        "note": (
            "Begriffsabdeckung zeigt nur Wortgleichheit auf den ersten Seiten. Sie beweist weder "
            "ein richtiges noch ein falsches Themenverständnis."
        ),
    }


def consent_aid(consent_text: str, human_answer: str | None) -> dict:
    """4.4-M1: whether a consent text was supplied and which page limits it mentions."""
    base = {"question_id": "4.4-M1", "aid": "SUPERVISOR_CONSENT_DOCUMENT"}
    human = {"human_answer": human_answer}
    if not (consent_text or "").strip():
        return {
            **base,
            **human,
            "status": "NO_INPUT",
            "note": "Kein Zustimmungstext importiert.",
        }
    mentions = sorted({int(n) for n in _PAGES_MENTION.findall(consent_text)})
    return {
        **base,
        **human,
        "status": "HINT",
        "page_limits_mentioned": mentions,
        "note": (
            "Ein importierter Text belegt nicht, dass die Zustimmung echt oder ausreichend ist. "
            "Nur die Antwort der Gutachter:in auf 4.4-M1 wirkt nach der Freigabe auf die Regel."
        ),
    }


def plagiarism_aid(pages: Mapping[int, str], items: list[Mapping]) -> dict:
    """4.5-M1: locate passages from an imported plagiarism report by exact normalized match."""
    base = {"question_id": "4.5-M1", "aid": "PLAGIARISM_REPORT_LOCATIONS"}
    if not items:
        return {**base, "status": "NO_INPUT", "note": "Kein Plagiatsbericht importiert."}
    normalized = {p: _normalize(t) for p, t in pages.items()}
    rows = []
    for item in items:
        needle = _normalize(item.get("passage", ""))
        hits = [p for p, text in sorted(normalized.items()) if needle and needle in text]
        rows.append(
            {
                "passage": item.get("passage", "")[:MAX_PASSAGE_ECHO],
                "source": item.get("source", ""),
                "similarity": item.get("similarity"),
                "pages": hits,
                "located": bool(hits),
            }
        )
    return {
        **base,
        "status": "HINT",
        "items": rows,
        "located_count": sum(r["located"] for r in rows),
        "note": (
            "Eine Fundstelle belegt nur den Ort im Dokument, keinen Plagiatsverdacht. "
            "Nicht gefundene Stellen sind UNKLAR (z. B. Extraktionsverlust), kein Freispruch."
        ),
    }


def signature_aid(pages: Mapping[int, str], layout: Mapping | None) -> dict:
    """4.1-M1: is there image content on the declaration page (possible signature)?"""
    base = {"question_id": "4.1-M1", "aid": "DECLARATION_IMAGE_PRESENCE"}
    note = (
        "Eine Bildfläche ist kein Echtheitsnachweis; eine fehlende Bildfläche beweist keine "
        "fehlende Unterschrift (z. B. digitale Signatur oder Scan als Text)."
    )
    declaration = [p for p, text in sorted(pages.items()) if _DECL_HEADING.search(text)]
    if not declaration:
        return {**base, "status": "DECLARATION_NOT_FOUND", "pages": [], "note": note}
    areas = (layout or {}).get("image_area_by_page")
    if not isinstance(areas, Mapping):
        return {**base, "status": "NOT_VERIFIABLE", "pages": declaration, "note": note}
    areas = {int(k): float(v) for k, v in areas.items()}
    with_image = [p for p in declaration if areas.get(p, 0.0) > 0]
    return {
        **base,
        "status": "IMAGE_PRESENT" if with_image else "NO_IMAGE_FOUND",
        "pages": declaration,
        "pages_with_image": with_image,
        "note": note,
    }


def build_human_aids(catalog, document, inputs: Mapping, human_answers: Mapping) -> dict:
    """All aids for one released case. Pure function over document and human material."""
    pages = dict(document.pages)
    layout = (document.security_inspection or {}).get("layout")
    aids = [
        task_statement_aid(pages, inputs.get("task_statement", "")),
        signature_aid(pages, layout if isinstance(layout, Mapping) else None),
        consent_aid(inputs.get("supervisor_consent_text", ""), human_answers.get("4.4-M1")),
        plagiarism_aid(pages, list(inputs.get("plagiarism_report", []))),
    ]
    for aid in aids:
        if catalog.questions[aid["question_id"]]["methode"] != "MENSCH":
            raise ValueError("Aids exist only for MENSCH questions")
    return {
        "version": AIDS_VERSION,
        "catalog_version": catalog.version,
        "aids": aids,
        "disclaimer": DISCLAIMER,
        "ai_answer_allowed": False,
        "rule_input": False,
        "model_calls": 0,
    }
