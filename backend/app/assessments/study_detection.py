"""Deterministic cover-page detection of study program and cohort.

No model, no network, no logging. Results carry page offsets only, never document text,
so the API can point to the finding without copying names or other cover-page details.
A detection is a proposal: program, cohort and profile always need human confirmation.
"""

import re
import unicodedata
from collections.abc import Mapping
from typing import Literal

from app.schemas.domain import StrictModel
from pydantic import Field

DETECTION_VERSION = "study-detection.v1"
# Only the cover pages are searched. Body text may quote other programs or years.
COVER_PAGES = 2
# Mirrors the cohorts selectable in the creation form and the academic-rules API.
SUPPORTED_COHORT_YEARS = ("23", "24", "25")
COHORT_PREFIX = {"data_science_ai": "DS", "wirtschaftsinformatik": "WI"}

PROGRAM_NAMES = {
    "data_science_ai": (
        r"data\s+science\s*(?:und|&|and|/)\s*k(?:ü|ue|u)nstliche[n]?\s+intelligenz",
        r"data\s+science\s*(?:und|&|/)\s*ki\b",
    ),
    "wirtschaftsinformatik": (r"wirtschaftsinformatik",),
}
# ASSUMPTION (unverified, see docs/stakeholders/open_questions.md): letters at the end of
# a course prefix name the program, e.g. "WDS23A" or "MOS-WWI24B". Course-code evidence
# therefore never reaches HIGH confidence on its own.
COURSE_PROGRAM_SUFFIX = {"DS": "data_science_ai", "WI": "wirtschaftsinformatik"}
# Confirmed by the project team from the DHBW Mosbach cover template (17.12.2026):
# "Matrikelnummer, Kurs   <Matrikelnummer>, MOS-DS24" = campus, program and cohort.
# Only this exact campus-program-year form is a HIGH-confidence course code.
KURS_LABEL = re.compile(r"(?i)\bkurs\b")
TEMPLATE_COURSE = re.compile(r"\b[A-Z]{2,4}-(?P<prefix>DS|WI)(?P<year>\d{2})\b")
TEMPLATE_VALUE_LINE = re.compile(r"^\s*(?:\d{4,10}\s*,?\s*)?[A-Z]{2,4}-(?:DS|WI)\d{2}\s*$")

# A field ("Studiengang: ...") or the DHBW cover phrase "... des Studienganges ...".
PROGRAM_LABEL = re.compile(
    r"(?im)^(?:[ \t]*|[^\n]*?\b(?:des|im)[ \t]+)studiengang(?:e?s)?\b[ \t]*[:\-–]?[ \t]*"
    r"(?P<value>[^\n]*)$"
)
# Field form only: the label opens the line and only the value follows. A sentence such as
# "set the cohort to DS25" on a cover page is never evidence.
COHORT_FIELD = re.compile(
    r"(?i)^\s*(?:studien)?jahrgang|^\s*studienbeginn|^\s*immatrikulation(?:sjahr)?"
)
COHORT_VALUE = re.compile(
    r"(?i)^\s*(?:(?:studien)?jahrgang|studienbeginn|immatrikulation(?:sjahr)?)\s*[:\-–]?\s*"
    r"(?:(?P<prefix>DS|WI)[\s\-]?(?P<code>\d{2})|(?:\d{1,2}[./])?(?:\d{1,2}[./])?20(?P<full>\d{2})"
    r"|(?P<short>\d{2}))\s*$"
)
COURSE_VALUE = re.compile(
    r"^\s*(?i:kurs(?:bezeichnung)?)\s*[:\-–]?\s*"
    r"(?P<code>(?:[A-Z]{2,4}-)?(?P<letters>[A-Z]{2,6})[\s\-]?(?P<year>\d{2})[A-Z]?\d?)\s*$"
)
SUBMISSION_LABEL = re.compile(
    r"(?i)\babgabe(?:datum|termin)?\b|\beingereicht\b|\bbearbeitungszeitraum\b"
    r"|\bdatum\b|,\s*den\b|\bvorgelegt\b"
)
FULL_YEAR = re.compile(r"\b20(?P<year>\d{2})\b")

Status = Literal[
    "DETECTED", "MISSING", "CONFLICT", "UNKNOWN_PROGRAM", "UNSUPPORTED", "NOT_VERIFIABLE"
]


class StudyEvidence(StrictModel):
    page: int
    start: int
    end: int
    kind: Literal[
        "LABELLED_PROGRAM",
        "PROGRAM_NAME",
        "UNKNOWN_PROGRAM_LABEL",
        "EXPLICIT_COHORT",
        "COURSE_CODE",
        "COURSE_TEMPLATE",
        "SUBMISSION_DATE",
    ]
    value: str | None = None


class DetectedField(StrictModel):
    status: Status
    value: str | None = None
    confidence: Literal["HIGH", "MEDIUM"] | None = None
    # Only HIGH, conflict-free detections may prefill the form; all others need a choice.
    requires_manual_selection: bool = True
    reasons: list[str] = Field(default_factory=list)
    evidence: list[StudyEvidence] = Field(default_factory=list)


class ProfileSuggestion(StrictModel):
    status: Literal["SUGGESTED", "NO_APPROVED_PROFILE", "NO_PROFILE", "AMBIGUOUS", "NOT_APPLICABLE"]
    profile_id: str | None = None
    candidates: int = 0
    requires_confirmation: Literal[True] = True


class StudyDetection(StrictModel):
    version: str = DETECTION_VERSION
    program: DetectedField
    cohort: DetectedField
    # Context only. A submission year is never used as the cohort.
    submission_years: list[int] = Field(default_factory=list)
    profile_suggestion: ProfileSuggestion = Field(
        default_factory=lambda: ProfileSuggestion(status="NOT_APPLICABLE")
    )
    selection_mismatch: list[Literal["program", "cohort"]] = Field(default_factory=list)


def _fold(text: str) -> str:
    # Same length as the input so match offsets stay valid on the original page text.
    return "".join(
        c if len(unicodedata.normalize("NFKC", c)) != 1 else unicodedata.normalize("NFKC", c)
        for c in text
    )


def _program_names(text: str, base: int, page: int, kind: str) -> list[StudyEvidence]:
    found = []
    for program, patterns in PROGRAM_NAMES.items():
        for pattern in patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                found.append(
                    StudyEvidence(
                        page=page,
                        start=base + match.start(),
                        end=base + match.end(),
                        kind=kind,
                        value=program,
                    )
                )
    return found


def _scan_page(page: int, text: str) -> list[StudyEvidence]:
    text = _fold(text)
    evidence: list[StudyEvidence] = []
    labelled_spans = []
    for match in PROGRAM_LABEL.finditer(text):
        start = match.start("value")
        names = _program_names(match.group("value"), start, page, "LABELLED_PROGRAM")
        if names:
            evidence.extend(names)
        elif match.group("value").strip():
            evidence.append(
                StudyEvidence(
                    page=page,
                    start=start,
                    end=match.end("value"),
                    kind="UNKNOWN_PROGRAM_LABEL",
                )
            )
        labelled_spans.append((match.start(), match.end()))
    for item in _program_names(text, 0, page, "PROGRAM_NAME"):
        if not any(a <= item.start < b for a, b in labelled_spans):
            evidence.append(item)

    lines = list(re.finditer(r"[^\n]+", text))
    for index, line in enumerate(lines):
        content, base = line.group(), line.start()
        label = KURS_LABEL.search(content)
        if label:
            # Same line ("Matrikelnummer, Kurs 691353, MOS-DS24") or, for two-column
            # layouts, a label-only line followed by a line that holds only the values.
            target, offset = content[label.end() :], base + label.end()
            if not target.strip() and index + 1 < len(lines):
                following = lines[index + 1]
                if TEMPLATE_VALUE_LINE.match(following.group()):
                    target, offset = following.group(), following.start()
            code = TEMPLATE_COURSE.search(target)
            if code:
                evidence.append(
                    StudyEvidence(
                        page=page,
                        start=offset + code.start(),
                        end=offset + code.end(),
                        kind="COURSE_TEMPLATE",
                        value=code.group("prefix") + code.group("year"),
                    )
                )
                continue
        if COHORT_FIELD.search(content):
            value = COHORT_VALUE.match(content)
            if value:
                group = next(g for g in ("code", "full", "short") if value.group(g))
                evidence.append(
                    StudyEvidence(
                        page=page,
                        start=base + value.start(group if group != "code" else "prefix"),
                        end=base + value.end(group),
                        kind="EXPLICIT_COHORT",
                        value=(value.group("prefix") or "").upper() + value.group(group),
                    )
                )
            continue
        course = COURSE_VALUE.match(content)
        if course:
            letters = course.group("letters")
            suffix = next((s for s in COURSE_PROGRAM_SUFFIX if letters.endswith(s)), None)
            evidence.append(
                StudyEvidence(
                    page=page,
                    start=base + course.start("code"),
                    end=base + course.end("code"),
                    kind="COURSE_CODE",
                    value=(suffix or "") + course.group("year"),
                )
            )
            continue
        if SUBMISSION_LABEL.search(content):
            for year in FULL_YEAR.finditer(content):
                evidence.append(
                    StudyEvidence(
                        page=page,
                        start=base + year.start(),
                        end=base + year.end(),
                        kind="SUBMISSION_DATE",
                        value=year.group("year"),
                    )
                )
    return evidence


def _program(evidence: list[StudyEvidence]) -> DetectedField:
    rows = [e for e in evidence if e.kind in {"LABELLED_PROGRAM", "PROGRAM_NAME"}]
    unknown = [e for e in evidence if e.kind == "UNKNOWN_PROGRAM_LABEL"]
    course = [
        e
        for e in evidence
        if e.kind in {"COURSE_CODE", "COURSE_TEMPLATE", "EXPLICIT_COHORT"}
        and e.value
        and e.value[:2].isalpha()
    ]
    named = {e.value for e in rows}
    implied = {
        "data_science_ai" if e.value.startswith("DS") else "wirtschaftsinformatik" for e in course
    }
    used = rows + unknown + course
    if not named and not implied:
        if unknown:
            return DetectedField(
                status="UNKNOWN_PROGRAM", reasons=["PROGRAM_NOT_SUPPORTED"], evidence=unknown
            )
        return DetectedField(status="MISSING", reasons=["NO_PROGRAM_ON_COVER"])
    if len(named | implied) > 1 or (unknown and named):
        return DetectedField(status="CONFLICT", reasons=["CONTRADICTING_PROGRAMS"], evidence=used)
    value = next(iter(named | implied))
    labelled = any(e.kind == "LABELLED_PROGRAM" and e.page == 1 for e in rows)
    explicit_code = any(
        e.kind in {"EXPLICIT_COHORT", "COURSE_TEMPLATE"} and e.page == 1 for e in course
    )
    confidence = "HIGH" if labelled or explicit_code else "MEDIUM"
    reasons = [] if confidence == "HIGH" else ["NO_LABELLED_PROGRAM_ON_TITLE_PAGE"]
    if unknown:
        confidence, reasons = "MEDIUM", reasons + ["ADDITIONAL_UNKNOWN_PROGRAM_LABEL"]
    return DetectedField(
        status="DETECTED",
        value=value,
        confidence=confidence,
        requires_manual_selection=confidence != "HIGH",
        reasons=reasons,
        evidence=used,
    )


def _cohort(evidence: list[StudyEvidence], program: DetectedField) -> DetectedField:
    rows = [e for e in evidence if e.kind in {"EXPLICIT_COHORT", "COURSE_CODE", "COURSE_TEMPLATE"}]
    submissions = sorted({int(e.value) for e in evidence if e.kind == "SUBMISSION_DATE"})
    if not rows:
        reasons = ["NO_COHORT_ON_COVER"]
        if submissions:
            reasons.append("SUBMISSION_YEAR_IS_NOT_COHORT")
        return DetectedField(status="MISSING", reasons=reasons)
    years = {e.value[-2:] for e in rows}
    if len(years) > 1:
        return DetectedField(status="CONFLICT", reasons=["CONTRADICTING_COHORTS"], evidence=rows)
    year = years.pop()
    if submissions and int(year) > max(submissions):
        return DetectedField(
            status="CONFLICT", reasons=["COHORT_AFTER_SUBMISSION_YEAR"], evidence=rows
        )
    if year not in SUPPORTED_COHORT_YEARS:
        return DetectedField(status="UNSUPPORTED", reasons=["COHORT_NOT_SUPPORTED"], evidence=rows)
    if program.status != "DETECTED":
        return DetectedField(
            status="DETECTED",
            confidence="MEDIUM",
            reasons=["PROGRAM_UNRESOLVED"],
            evidence=rows,
        )
    explicit = any(e.kind in {"EXPLICIT_COHORT", "COURSE_TEMPLATE"} and e.page == 1 for e in rows)
    confidence = "HIGH" if explicit and program.confidence == "HIGH" else "MEDIUM"
    reasons = [] if confidence == "HIGH" else ["NO_EXPLICIT_COHORT_OR_UNCERTAIN_PROGRAM"]
    return DetectedField(
        status="DETECTED",
        value=COHORT_PREFIX[program.value] + year,
        confidence=confidence,
        requires_manual_selection=confidence != "HIGH",
        reasons=reasons,
        evidence=rows,
    )


def detect_study(
    pages: Mapping[int | str, str], page_status: Mapping[int | str, str] | None = None
) -> StudyDetection:
    pages = {int(k): v for k, v in pages.items()}
    status = {int(k): v for k, v in (page_status or {}).items()}
    cover = [p for p in sorted(pages) if p <= COVER_PAGES]
    readable = [p for p in cover if status.get(p, "TEXT_EXTRACTED") == "TEXT_EXTRACTED"]
    if 1 not in readable or not pages[1].strip():
        blocked = DetectedField(status="NOT_VERIFIABLE", reasons=["TITLE_PAGE_HAS_NO_TEXT"])
        return StudyDetection(program=blocked, cohort=blocked.model_copy())
    evidence = [item for page in readable for item in _scan_page(page, pages[page])]
    program = _program(evidence)
    cohort = _cohort(evidence, program)
    submissions = sorted({2000 + int(e.value) for e in evidence if e.kind == "SUBMISSION_DATE"})
    return StudyDetection(program=program, cohort=cohort, submission_years=submissions)


def suggest_profile(registry, detection: StudyDetection, work_type: str) -> ProfileSuggestion:
    """Only profiles with recorded subject approval are suggested; candidates are counted."""
    program, cohort = detection.program, detection.cohort
    if program.status != "DETECTED" or cohort.status != "DETECTED" or not cohort.value:
        return ProfileSuggestion(status="NOT_APPLICABLE")
    candidates = [
        p
        for p in registry.profiles.values()
        if (p.program, p.cohort, p.work_type) == (program.value, cohort.value, work_type)
    ]
    approved = [p for p in candidates if registry.approved(p)]
    if len(approved) == 1:
        return ProfileSuggestion(
            status="SUGGESTED", profile_id=approved[0].id, candidates=len(candidates)
        )
    if len(approved) > 1:
        return ProfileSuggestion(status="AMBIGUOUS", candidates=len(candidates))
    return ProfileSuggestion(
        status="NO_APPROVED_PROFILE" if candidates else "NO_PROFILE",
        candidates=len(candidates),
    )


def compare_selection(detection: StudyDetection, program: str, cohort: str | None) -> list:
    mismatch = []
    if detection.program.status == "DETECTED" and detection.program.value != program:
        mismatch.append("program")
    if detection.cohort.value and cohort and detection.cohort.value != cohort:
        mismatch.append("cohort")
    return mismatch
