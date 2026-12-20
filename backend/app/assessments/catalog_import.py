"""Deterministic catalog import into a per-case DRAFT. No model, no invented values.

A reviewer may read an existing assessment catalog (PDF or DOCX) as a reference for one case.
Only criteria, descriptions and explicitly stated weights are taken from the file. Filled-in
case values (ticks, achieved points, remarks, grades) are ignored. The draft never changes the
confirmed profile, the binding, the snapshots or the independent AI branch, and it stays DRAFT
until an accountable subject approval, which is outside this module.
"""

import base64
import binascii
import io
import re
import unicodedata
import zipfile
from typing import Literal

from app.knowledge.importer import ImportRejected, extract_candidate
from app.schemas.domain import StrictModel
from app.security.injection_detection import detect_injection
from defusedxml import ElementTree
from pydantic import Field

MAX_ENTRIES = 200
MAX_FIELD = 2000
MAX_TEXT = 100_000
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

DraftFlag = Literal[
    "MISSING_DESCRIPTION",
    "WEIGHT_AMBIGUOUS",
    "WEIGHT_UNIT_UNCLEAR",
    "WEIGHT_DIFFERS_FROM_CATALOG",
    "ID_CONFLICT",
    "DUPLICATE_MATCH",
    "SECTION_MISMATCH",
    "POSSIBLE_INSTRUCTION",
]
WeightUnit = Literal["PERCENT", "POINTS", "UNSPECIFIED"]


class CatalogImportRequest(StrictModel):
    format: Literal["pdf", "docx"]
    content_base64: str = Field(min_length=1, max_length=900_000)
    synthetic_or_authorized_public_test_data: Literal[True]


class SourceRef(StrictModel):
    page: int | None = None
    table: int | None = None
    row: int | None = None
    line: int | None = None


class DraftWeight(StrictModel):
    raw: str = Field(max_length=200)
    value: float | None = None
    unit: WeightUnit


class CatalogDraftSection(StrictModel):
    section_key: str
    origin: Literal["MATCHED_EXISTING", "NEW_UNCONFIRMED"]
    title: str
    weight: DraftWeight | None = None
    catalog_max_points: int | None = None
    source: SourceRef | None = None
    flags: list[DraftFlag] = Field(default_factory=list)


class CatalogDraftEntry(StrictModel):
    entry_id: str
    section_key: str | None = None
    origin: Literal["MATCHED_EXISTING", "NEW_UNCONFIRMED", "MANUAL_ADDED"]
    source_number: str | None = None
    title: str | None = None
    description: str | None = None
    weight: DraftWeight | None = None
    catalog_wording: str | None = None
    source: SourceRef | None = None
    flags: list[DraftFlag] = Field(default_factory=list)
    edited_by_human: bool = False
    excluded: bool = False


class PreservedHumanQuestion(StrictModel):
    question_id: str
    criterion_id: str
    question: str


class UnrecognizedText(StrictModel):
    text: str
    source: SourceRef
    flags: list[DraftFlag] = Field(default_factory=list)


class CatalogDraft(StrictModel):
    draft_id: str
    status: Literal["DRAFT"]
    approval: Literal["REQUIRES_SUBJECT_APPROVAL"]
    active: Literal[False]
    model_used: Literal[False]
    classification: Literal["RESTRICTED"]
    format: Literal["pdf", "docx"]
    source_sha256: str
    source_version: str | None
    stated_total: DraftWeight | None
    catalog_version: str
    binding: str
    revision: int
    sections: list[CatalogDraftSection]
    entries: list[CatalogDraftEntry]
    preserved_human_questions: list[PreservedHumanQuestion]
    catalog_criteria_not_in_import: list[str]
    unrecognized: list[UnrecognizedText]
    warnings: list[str]


class EntryEdit(StrictModel):
    entry_id: str = Field(min_length=1, max_length=40)
    title: str | None = Field(default=None, max_length=MAX_FIELD)
    description: str | None = Field(default=None, max_length=MAX_FIELD)
    weight_value: float | None = Field(default=None, ge=0, le=1000)
    weight_unit: WeightUnit | None = None
    excluded: bool = False


class EntryAddition(StrictModel):
    section_key: str | None = Field(default=None, max_length=40)
    title: str | None = Field(default=None, max_length=MAX_FIELD)
    description: str = Field(min_length=1, max_length=MAX_FIELD)
    weight_value: float | None = Field(default=None, ge=0, le=1000)
    weight_unit: WeightUnit | None = None


class CatalogDraftUpdate(StrictModel):
    revision: int = Field(ge=1)
    entries: list[EntryEdit] = Field(default_factory=list, max_length=MAX_ENTRIES)
    additions: list[EntryAddition] = Field(default_factory=list, max_length=50)


# --- text helpers -----------------------------------------------------------------------


def norm(text):
    text = unicodedata.normalize("NFKC", text or "").casefold()
    text = re.sub(r"[‐‑‒–—−]", "-", text).replace("„", '"').replace("“", '"')
    return re.sub(r"\s+", " ", text).strip(" .;:")


def clean(text):
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text or "")).strip()
    # Symbol fonts (e.g. Wingdings arrows) extract as private-use characters.
    if text and unicodedata.category(text[0]) == "Co":
        text = "▶ " + text[1:].lstrip()
    return text


SECTION = re.compile(r"^(\d{1,2})\.\s+([^\W\d_][^\d]{2,150})$")
NUMBERED = re.compile(r"^(\d{1,2}\.\d{1,2})\.?\s+(\S.*)$")
BULLET = re.compile(r"^(?:[▶►•▪■●◆➢➤]\s*|[-–*]\s+(?=[^\W\d_]))(\S.*)$")
MAX_POINTS = re.compile(
    r"(?:maximale|max\.?)\s*punkt(?:zahl|e)\s*:?\s*(\d{1,3}(?:[.,]\d{1,2})?)", re.I
)
ACHIEVED = re.compile(r"erreichte\s+punkt", re.I)
REMARKS = re.compile(r"^bemerkung(?:en)?\s*:\s*(.*)$", re.I)
TOTAL = re.compile(r"(?:in\s+summe|insgesamt)\s+(\d{1,3})\s*punkt", re.I)
VERSION = re.compile(r"\bstand\s*:\s*(\d{1,2}\.\d{1,2}\.\d{4})", re.I)
TRAILING_WEIGHT = re.compile(
    r"\s*\(?\s*(\d{1,3}(?:[.,]\d{1,2})?)\s*(%|prozent|punkte?|pkt\.?)\s*\)?\s*$", re.I
)
WEIGHT_CELL = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*(%|prozent|punkte?|pkt\.?|p\.)?", re.I)
BOILERPLATE = {
    "prüfkriterien",
    "prüfkriterium",
    "bewertungstendenz",
    "(bitte nur ein x je merkmal)",
    "nicht",
    "relevant",
    "nicht relevant",
}
SCALE = re.compile(r"^[-–o+\s]+$")
# A cell or line holding only a tick mark is a filled-in case value, never catalog text.
TICK = re.compile(r"^[xX×✓✔✗✘☒☑]$")


def parse_weight(raw):
    raw = clean(raw)
    if not raw:
        return None, []
    match = WEIGHT_CELL.fullmatch(raw)
    if not match:
        return DraftWeight(raw=raw[:200], unit="UNSPECIFIED"), ["WEIGHT_AMBIGUOUS"]
    unit = (match.group(2) or "").casefold()
    unit = "PERCENT" if unit in {"%", "prozent"} else "POINTS" if unit else "UNSPECIFIED"
    value = float(match.group(1).replace(",", "."))
    return DraftWeight(raw=raw, value=value, unit=unit), (
        ["WEIGHT_UNIT_UNCLEAR"] if unit == "UNSPECIFIED" else []
    )


# --- extraction -------------------------------------------------------------------------


def decode(payload):
    try:
        data = base64.b64decode(payload.content_base64, validate=True)
    except (ValueError, binascii.Error):
        raise ImportRejected("CATALOG_ENCODING_INVALID") from None
    signature = b"%PDF-" if payload.format == "pdf" else b"PK\x03\x04"
    if not data.startswith(signature):
        raise ImportRejected("FILE_TYPE_MISMATCH")
    return data


def pdf_items(data):
    result = extract_candidate(data, ".pdf")
    items, empty = [], []
    for page, text in sorted(result["pages"].items()):
        if not text.strip():
            empty.append(page)
        for number, line in enumerate(text.splitlines(), 1):
            items.append(("line", line, SourceRef(page=page, line=number)))
    return result, items, empty


def cell_text(cell):
    return clean(
        " ".join("".join(t.text or "" for t in p.iter(W + "t")) for p in cell.iter(W + "p"))
    )


def docx_items(data):
    # Validates archive size, macros, embeddings, traversal and content types first.
    result = extract_candidate(data, ".docx")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        tree = ElementTree.fromstring(archive.read("word/document.xml"))
    body = tree.find(W + "body")
    items, table_no = [], 0
    for line_no, child in enumerate(list(body) if body is not None else [], 1):
        if child.tag == W + "p":
            text = "".join(t.text or "" for t in child.iter(W + "t"))
            items.append(("line", text, SourceRef(line=line_no)))
        elif child.tag == W + "tbl":
            table_no += 1
            rows = [
                [cell_text(c) for c in row.findall(W + "tc")] for row in child.findall(W + "tr")
            ]
            items.append(("table", rows, SourceRef(table=table_no)))
    return result, items


HEADERS = {
    "criterion": ("kriterium", "kriterien", "prüfkriterium", "merkmal", "bewertungskriterium"),
    "description": ("beschreibung", "erläuterung", "erlaeuterung", "hinweis", "indikator"),
    "weight": ("gewicht", "gewichtung", "punkte", "punktzahl", "anteil", "%"),
}


def table_header(row):
    columns = {}
    for index, value in enumerate(row):
        value = norm(value)
        for name, words in HEADERS.items():
            if name not in columns and any(w in value for w in words):
                columns[name] = index
                break
    return columns if "criterion" in columns else None


class Parser:
    def __init__(self):
        self.sections, self.entries, self.unrecognized = [], [], []
        self.section, self.entry, self.in_remarks = None, None, False
        self.ignored_case_values = 0
        self.outside = 0

    def new_section(self, title, source, weight=None, flags=()):
        self.entry = None
        self.section = {"title": clean(title), "source": source, "weight": weight}
        self.section["flags"] = list(flags)
        self.sections.append(self.section)
        self.in_remarks = False

    def new_entry(self, text, source, number=None, title=None, weight=None, flags=()):
        self.entry = {
            "section": self.section,
            "number": number,
            "title": clean(title) or None,
            "description": clean(text) or None,
            "weight": weight,
            "flags": list(flags),
            "source": source,
        }
        self.entries.append(self.entry)

    def line(self, raw, source):
        text = clean(raw)
        if not text:
            self.entry = None
            return
        if norm(text) in BOILERPLATE or SCALE.match(text):
            return
        if TICK.match(text):
            self.ignored_case_values += 1
            return
        maximum = MAX_POINTS.search(text)
        if maximum or ACHIEVED.search(text):
            if ACHIEVED.search(text):
                self.ignored_case_values += 1
            if maximum and self.section and self.section["weight"] is None:
                self.section["weight"], flags = parse_weight(maximum.group(1) + " Punkte")
                self.section["raw_max"] = clean(maximum.group(0))
                self.section["flags"].extend(flags)
            # The form closes a section with its points line; later text is outside.
            self.entry, self.in_remarks = None, False
            if self.section is not None:
                self.section["closed"] = True
            return
        remarks = REMARKS.match(text)
        if remarks:
            self.entry, self.in_remarks = None, True
            if remarks.group(1).strip():
                self.ignored_case_values += 1
            return
        heading = SECTION.match(text)
        if heading and not NUMBERED.match(text):
            self.new_section(text, source)
            return
        if self.in_remarks:
            self.ignored_case_values += 1
            return
        if self.section is None or self.section.get("closed"):
            self.outside += 1
            return
        numbered = NUMBERED.match(text)
        bullet = BULLET.match(text)
        if numbered or bullet:
            body = numbered.group(2) if numbered else bullet.group(1)
            self.new_entry(body, source, number=numbered.group(1) if numbered else None)
        elif self.entry is not None:
            previous = self.entry["description"]
            if previous.endswith("-") and text[:1].islower():
                self.entry["description"] = previous[:-1] + text
            else:
                self.entry["description"] = previous + " " + text
        else:
            self.unrecognized.append({"text": text, "source": source})

    def table(self, rows, source):
        columns = table_header(rows[0]) if rows else None
        if not columns:
            for index, row in enumerate(rows, 1):
                for cell in row:
                    self.line(cell, source.model_copy(update={"row": index}))
            return
        self.entry = None
        for index, row in enumerate(rows[1:], 2):
            ref = source.model_copy(update={"row": index})
            cell = {k: (row[i] if i < len(row) else "") for k, i in columns.items()}
            if not any(row):
                continue
            used = set(columns.values())
            self.ignored_case_values += sum(
                1 for i, v in enumerate(row) if i not in used and TICK.match(clean(v))
            )
            weight, flags = parse_weight(cell.get("weight", ""))
            first = cell["criterion"]
            others = [v for k, v in cell.items() if k != "criterion" and k != "weight" and v]
            if SECTION.match(first) and not NUMBERED.match(first) and not others:
                self.new_section(first, ref, weight, flags)
                continue
            if self.section is None:
                self.new_section("Ohne Abschnitt", ref)
                self.section["implicit"] = True
            numbered = NUMBERED.match(first)
            bullet = BULLET.match(first)
            name = numbered.group(2) if numbered else bullet.group(1) if bullet else first
            if "description" in columns:
                self.new_entry(
                    cell["description"], ref, numbered and numbered.group(1), name, weight, flags
                )
            else:
                self.new_entry(name, ref, numbered and numbered.group(1), None, weight, flags)


# --- assembly ---------------------------------------------------------------------------


def split_trailing_weight(entry):
    text = entry["description"] or ""
    if entry["weight"] is None and text:
        found = list(
            re.finditer(r"\d{1,3}(?:[.,]\d{1,2})?\s*(?:%|prozent|punkte?|pkt\.?)", text, re.I)
        )
        match = TRAILING_WEIGHT.search(text)
        if match:
            entry["weight"], flags = parse_weight(match.group(1) + " " + match.group(2))
            entry["description"] = text[: match.start()].strip() or None
            entry["flags"].extend(flags)
            if len(found) > 1:
                entry["flags"].append("WEIGHT_AMBIGUOUS")


def catalog_index(catalog):
    blocks = {str(b["id"]): b for b in catalog.data["bloecke"]}
    by_text = {}
    for cid, criterion in catalog.criteria.items():
        for key in (criterion.get("wortlaut"), criterion.get("kurzname")):
            if key:
                by_text.setdefault(norm(key), cid)
    by_block = {norm(b["name"]): bid for bid, b in blocks.items()}
    return blocks, by_text, by_block


def unique(flags):
    return list(dict.fromkeys(flags))


def build_draft(parser, catalog, *, fmt, sha256, warnings, source_version, stated_total):
    blocks, by_text, by_block = catalog_index(catalog)
    sections, section_keys, used_blocks = [], {}, set()
    for index, section in enumerate(parser.sections, 1):
        title = SECTION.match(section["title"])
        name = title.group(2) if title else section["title"]
        block = by_block.get(norm(name))
        flags = list(section["flags"])
        if block and block not in used_blocks:
            used_blocks.add(block)
            key, origin, maximum = block, "MATCHED_EXISTING", blocks[block].get("max_punkte")
            weight = section["weight"]
            if weight and weight.value is not None and maximum is not None:
                if weight.value != maximum:
                    flags.append("WEIGHT_DIFFERS_FROM_CATALOG")
        else:
            key, origin, maximum = f"draft-s{index}", "NEW_UNCONFIRMED", None
            if block:
                flags.append("DUPLICATE_MATCH")
        section_keys[id(section)] = key
        weight = section["weight"]
        if weight is not None and section.get("raw_max"):
            weight = weight.model_copy(update={"raw": section["raw_max"]})
        sections.append(
            CatalogDraftSection(
                section_key=key,
                origin=origin,
                title=section["title"][:MAX_FIELD],
                weight=weight,
                catalog_max_points=maximum,
                source=section["source"],
                flags=unique(flags),
            )
        )
    entries, used, counter = [], set(), 0
    for item in parser.entries:
        split_trailing_weight(item)
        flags = list(item["flags"])
        section_key = section_keys.get(id(item["section"])) if item["section"] else None
        candidates = {by_text.get(norm(v)) for v in (item["description"], item["title"]) if v}
        candidates.discard(None)
        criterion = next(iter(candidates)) if len(candidates) == 1 else None
        if len(candidates) > 1:
            flags.append("ID_CONFLICT")
        if item["number"] and item["number"] in catalog.criteria and criterion != item["number"]:
            flags.append("ID_CONFLICT")
        if criterion and criterion in used:
            flags.append("DUPLICATE_MATCH")
            criterion = None
        if criterion:
            used.add(criterion)
            entry_id, origin = criterion, "MATCHED_EXISTING"
            expected = str(catalog.criteria[criterion].get("block"))
            if section_key and section_key != expected and not section_key.startswith("draft"):
                flags.append("SECTION_MISMATCH")
            wording = catalog.criteria[criterion].get("wortlaut")
        else:
            counter += 1
            entry_id, origin, wording = f"draft-{counter}", "NEW_UNCONFIRMED", None
        if not item["description"]:
            flags.append("MISSING_DESCRIPTION")
        if detect_injection(" ".join(filter(None, (item["title"], item["description"])))):
            flags.append("POSSIBLE_INSTRUCTION")
        for value in (item["title"], item["description"]):
            if value and len(value) > MAX_FIELD:
                raise ImportRejected("CATALOG_TEXT_LIMIT")
        entries.append(
            CatalogDraftEntry(
                entry_id=entry_id,
                section_key=section_key,
                origin=origin,
                source_number=item["number"],
                title=item["title"],
                description=item["description"],
                weight=item["weight"],
                catalog_wording=wording,
                source=item["source"],
                flags=unique(flags),
            )
        )
    if not entries:
        raise ImportRejected("CATALOG_STRUCTURE_NOT_RECOGNIZED")
    if len(entries) > MAX_ENTRIES:
        raise ImportRejected("CATALOG_ENTRY_LIMIT")
    unrecognized = []
    for row in parser.unrecognized[:MAX_ENTRIES]:
        flags = ["POSSIBLE_INSTRUCTION"] if detect_injection(row["text"]) else []
        unrecognized.append(
            UnrecognizedText(text=row["text"][:MAX_FIELD], source=row["source"], flags=flags)
        )
    if len(parser.unrecognized) > MAX_ENTRIES:
        warnings.append("UNRECOGNIZED_TEXT_LIST_LIMITED")
    if parser.ignored_case_values:
        warnings.append("FILLED_CASE_VALUES_IGNORED")
    if parser.outside:
        warnings.append("TEXT_OUTSIDE_SECTIONS_NOT_IMPORTED")
    weights = [s.weight for s in sections if s.weight and s.weight.value is not None]
    if weights and len(weights) == len(sections) and len({w.unit for w in weights}) == 1:
        total = sum(w.value for w in weights)
        expected = (
            stated_total.value if stated_total else 100 if weights[0].unit == "PERCENT" else None
        )
        if expected is not None and abs(total - expected) > 1e-9:
            warnings.append("WEIGHT_SUM_MISMATCH")
    if any("POSSIBLE_INSTRUCTION" in e.flags for e in entries) or any(
        u.flags for u in unrecognized
    ):
        warnings.append("POSSIBLE_INSTRUCTION_IN_CATALOG")
    if any(not s.weight for s in sections) and not any(e.weight for e in entries):
        warnings.append("WEIGHTS_NOT_STATED")
    preserved = [
        PreservedHumanQuestion(
            question_id=qid, criterion_id=q["criterion_id"], question=clean(q["frage"])
        )
        for qid, q in catalog.questions.items()
        if q["methode"] == "MENSCH"
    ]
    return {
        "format": fmt,
        "source_sha256": sha256,
        "source_version": source_version,
        "stated_total": stated_total,
        "catalog_version": catalog.version,
        "sections": sections,
        "entries": entries,
        "preserved_human_questions": preserved,
        "catalog_criteria_not_in_import": [c for c in catalog.criteria if c not in used],
        "unrecognized": unrecognized,
        "warnings": sorted(set(warnings)),
    }


def extract_catalog(payload, catalog):
    """Returns the draft content without workflow identifiers. Never calls a model."""
    data = decode(payload)
    parser = Parser()
    if payload.format == "pdf":
        result, items, empty = pdf_items(data)
        if len(empty) == len(result["pages"]):
            raise ImportRejected("CATALOG_OCR_REQUIRED")
        warnings = [f"PAGE_{page}:OCR_REQUIRED" for page in empty]
        warnings.append("PDF_TABLE_LAYOUT_UNVERIFIED")
    else:
        result, items = docx_items(data)
        warnings = []
    text = result["text"]
    if len(text) > MAX_TEXT:
        raise ImportRejected("CATALOG_TEXT_LIMIT")
    warnings += [w for w in result["warnings"] if w not in {"CANDIDATE_ONLY"}]
    for kind, value, source in items:
        if kind == "line":
            parser.line(value, source)
        else:
            parser.table(value, source)
    version = VERSION.search(text)
    total = TOTAL.search(text)
    stated_total = parse_weight(total.group(1) + " Punkte")[0] if total else None
    return build_draft(
        parser,
        catalog,
        fmt=payload.format,
        sha256=result["sha256"],
        warnings=warnings,
        source_version=version.group(1) if version else None,
        stated_total=stated_total,
    )


# --- human edits ------------------------------------------------------------------------


def edited_weight(value, unit):
    if value is None:
        return None
    unit = unit or "UNSPECIFIED"
    return DraftWeight(raw="MANUELL", value=value, unit=unit)


def human_flags(entry):
    flags = [f for f in entry.flags if f in {"ID_CONFLICT", "DUPLICATE_MATCH", "SECTION_MISMATCH"}]
    if not entry.description:
        flags.append("MISSING_DESCRIPTION")
    if entry.weight and entry.weight.unit == "UNSPECIFIED":
        flags.append("WEIGHT_UNIT_UNCLEAR")
    if detect_injection(" ".join(filter(None, (entry.title, entry.description)))):
        flags.append("POSSIBLE_INSTRUCTION")
    return unique(flags)


def apply_update(draft: CatalogDraft, update: CatalogDraftUpdate) -> CatalogDraft:
    """Human edits stay inside the draft. Catalog IDs and human-only questions are untouched."""
    entries = {e.entry_id: e for e in draft.entries}
    ids = [e.entry_id for e in update.entries]
    if len(ids) != len(set(ids)) or not set(ids) <= set(entries):
        raise ValueError("CATALOG_DRAFT_ENTRY_UNKNOWN")
    sections = {s.section_key for s in draft.sections}
    for edit in update.entries:
        current = entries[edit.entry_id]
        weight = edited_weight(edit.weight_value, edit.weight_unit)
        if (
            current.weight is not None
            and edit.weight_value == current.weight.value
            and edit.weight_unit in {None, current.weight.unit}
        ):
            weight = current.weight  # unchanged: keep the extracted raw text
        changed = {
            "title": clean(edit.title) or None,
            "description": clean(edit.description) or None,
            "weight": weight,
            "excluded": edit.excluded,
        }
        if any(getattr(current, k) != v for k, v in changed.items()):
            updated = current.model_copy(update={**changed, "edited_by_human": True})
            entries[edit.entry_id] = updated.model_copy(update={"flags": human_flags(updated)})
    manual = sum(e.origin == "MANUAL_ADDED" for e in entries.values())
    for addition in update.additions:
        if addition.section_key is not None and addition.section_key not in sections:
            raise ValueError("CATALOG_DRAFT_SECTION_UNKNOWN")
        manual += 1
        entry = CatalogDraftEntry(
            entry_id=f"manual-{manual}",
            section_key=addition.section_key,
            origin="MANUAL_ADDED",
            title=clean(addition.title) or None,
            description=clean(addition.description),
            weight=edited_weight(addition.weight_value, addition.weight_unit),
            edited_by_human=True,
        )
        entries[entry.entry_id] = entry.model_copy(update={"flags": human_flags(entry)})
    if len(entries) > MAX_ENTRIES:
        raise ValueError("CATALOG_ENTRY_LIMIT")
    return draft.model_copy(
        update={"entries": list(entries.values()), "revision": draft.revision + 1}
    )
