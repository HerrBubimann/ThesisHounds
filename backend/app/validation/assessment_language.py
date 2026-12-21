"""Reject grading or relevance decisions in generated review text."""

import re

GRADE_OR_POINTS_PATTERN = re.compile(
    r"(?:"
    r"\b(?:gesamtnote|endnote|note)\s*(?:ist|beträgt|lautet|von|:)?\s*[1-5](?:[.,]\d)?\b"
    r"|\b\d+(?:[.,]\d+)?\s*(?:/\s*\d+\s*)?punkte\w*\b"
    r"|\b(?:nicht\s+)?bestanden\b"
    r"|\btendenz\s*(?:ist|:)?\s*(?:\+\+|--|[+o-])\b"
    r"|\b(?:sehr\s+gut|gut|befriedigend|ausreichend|mangelhaft|ungenügend)\s*\(\s*[1-5][.,]\d\s*\)"
    r")",
    re.I,
)


_DECISION = re.compile(
    r"\b(?:tendenz|gesamttendenz|benotung|notenempfehlung|endnote|gesamtnote|grade|score"
    r"|punktezahl|punktzahl|punkte)"
    r"\s*(?:ist|beträgt|lautet|von|:|=)?\s*(?:[+\-]|\d|sehr gut|gut\b|ausreichend"
    r"|befriedigend|mangelhaft|ungenügend|positiv|negativ)"
    r"|\b\d+(?:[.,]\d+)?\s*(?:(?:von|/|out of)\s*\d+\s*)?(?:punkten?|points?)\b"
    r"|\b(?:scientific[_ ]relevance|wissenschaftliche relevanz)\s*(?:ist|:|=)?\s*(?:high"
    r"|medium|low|hoch|mittel|niedrig|strength)\b"
    r"|\b(?:note|bewertung)\s*(?:ist|:|=)?\s*(?:\d|sehr gut|gut\b|befriedigend|ausreichend"
    r"|mangelhaft|ungenügend)",
    re.I,
)


def has_grade_or_decision(text: str) -> bool:
    """Grade, points, tendency or relevance wording in generated text (both guard patterns)."""
    return bool(GRADE_OR_POINTS_PATTERN.search(text) or _DECISION.search(text))


def check_generated(value):
    """Only verbatim location fields are exempt. They must pass the document matcher."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {
                "scientific_relevance",
                "relevance",
                "grade",
                "tendency",
                "points",
                "s1_answer",
            }:
                raise ValueError("S2_RESERVED_FIELD")
            if key not in {"quote", "linked_quote"}:
                check_generated(item)
    elif isinstance(value, list):
        for item in value:
            check_generated(item)
    elif isinstance(value, str) and (
        GRADE_OR_POINTS_PATTERN.search(value) or _DECISION.search(value)
    ):
        raise ValueError("S2_EVALUATION_FORBIDDEN")
