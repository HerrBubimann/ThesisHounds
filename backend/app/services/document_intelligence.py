"""Local text structure with exact source spans. No PDF/OCR/layout inference or I/O."""

import re
from dataclasses import asdict, dataclass

from app.llm.errors import LLMError

HEADINGS = re.compile(
    r"^(?:(?P<number>\d+(?:\.\d+)*)\s+)?(?P<title>"
    r"Einleitung|Forschungsfrage|Methodik|Methode|Ergebnisse|Diskussion|Fazit|"
    r"Zusammenfassung|Zielsetzung|Theoretische Grundlagen|Theorie|Forschungsstand|"
    r"Datenerhebung|Analyse|Limitationen|Literaturverzeichnis|Literatur|References|"
    r"Conclusion|Introduction|Problemstellung|Durchführung|Hypothesen|Datengrundlage|"
    r"Inhaltsverzeichnis|Anhang|Anhänge|Appendix|Contents)\b[:.]?",
    re.I,
)

# Cues request interpretation; they never establish absence, adequacy or a contradiction.
INTERPRETATION_CUES = re.compile(
    r"\b(?:nicht|kein\w*|ohne|fehlt|fehlen|unklar|unbekannt|undokumentiert|"
    r"not|no|without|missing|unknown|unclear|undocumented|"
    r"wäre\w*|würde\w*|könnte\w*|could|would|might|hypothetisch\w*|hypothetical)\b",
    re.I,
)


@dataclass(frozen=True)
class TextBlock:
    id: str
    page: int
    start: int
    end: int
    text: str
    chapter: str | None
    kind: str = "PARAGRAPH"
    reliable: bool = True


@dataclass(frozen=True)
class DocumentStructure:
    analysis_id: str
    classification: str
    blocks: tuple[TextBlock, ...]
    sections: tuple[dict, ...]
    warnings: tuple[str, ...]
    quotations: tuple[dict, ...] = ()
    objects: tuple[dict, ...] = ()

    def locate(self, page: int | None, quote: str):
        return next((b for b in self.blocks if b.page == page and quote and quote in b.text), None)

    def related(self, first: str, second: str) -> dict:
        def selected(title):
            return [
                asdict(b)
                for b in self.blocks
                if b.chapter and title.casefold() in b.chapter.casefold()
            ]

        return {
            "first": selected(first),
            "second": selected(second),
            "semantic_relation_verified": False,
        }


def paragraph_spans(text, *, split_headings=True):
    """Split on blank lines and heading lines while retaining original character offsets."""
    for paragraph in re.finditer(r"[^\n]+(?:\n(?!\s*\n)[^\n]+)*", text):
        if not split_headings:
            yield paragraph.start(), paragraph.end()
            continue
        start = paragraph.start()
        for line in re.finditer(r"[^\n]+", paragraph.group()):
            value = line.group()
            offset = paragraph.start() + line.start()
            if offset > start and (
                HEADINGS.match(value) or re.match(r"^\d+(?:\.\d+)*\s+[^\n]{1,100}$", value)
            ):
                yield start, offset
                start = offset
        yield start, paragraph.end()


def structure_document(document) -> DocumentStructure:
    if sum(len(text.encode("utf-8")) for text in document.pages.values()) > 2_000_000:
        raise LLMError(413, "DOCUMENT_STRUCTURE_TOO_LARGE")
    blocks, sections, chapter = [], [], None
    warnings = ["TEXT_ONLY: tables, figures, formulas and code have no verified visual extraction"]
    for page, text in sorted(document.pages.items()):
        for index, (start, end) in enumerate(
            paragraph_spans(text, split_headings=document.structure_version == "text-structure.v2")
        ):
            value = text[start:end]
            heading = HEADINGS.match(value)
            numbered = re.match(r"^(\d+(?:\.\d+)*)\s+([^\n]{1,100})(?:\n|$)", value)
            if heading or numbered:
                chapter = heading.group("title") if heading else numbered.group(2)
                number = heading.group("number") if heading else numbered.group(1)
                sections.append(
                    {
                        "title": chapter,
                        "level": (number or "").count(".") + 1,
                        "page": page,
                        "start": start,
                    }
                )
            kind, reliable = "PARAGRAPH", True
            if re.match(r"\s*(Tabelle|Table)\s+\d", value, re.I):
                kind, reliable = "TABLE", False
            elif re.match(r"\s*(Abbildung|Figure|Abb\.)\s*\d", value, re.I):
                kind, reliable = "FIGURE", False
            elif "```" in value:
                kind, reliable = "CODE", False
            elif "$" in value or "\\begin{equation}" in value:
                kind, reliable = "FORMULA", False
            elif chapter and chapter.casefold() in {
                "literaturverzeichnis",
                "literatur",
                "references",
            }:
                kind = "BIBLIOGRAPHY"
            if len(blocks) >= 4096:
                raise LLMError(413, "DOCUMENT_STRUCTURE_TOO_LARGE")
            blocks.append(
                TextBlock(
                    f"p{page}-b{index}",
                    page,
                    start,
                    end,
                    value,
                    chapter,
                    kind,
                    reliable,
                )
            )
    quotations = tuple(
        {
            "page": page,
            "start": match.start(),
            "end": match.end(),
            "text": match.group(),
            "bibliographic_support_verified": False,
        }
        for page, text in sorted(document.pages.items())
        for match in re.finditer(r'„[^“\n]{1,2000}“|“[^”\n]{1,2000}”|"[^"\n]{1,2000}"', text)
    )
    return DocumentStructure(
        document.analysis_id,
        document.classification,
        tuple(blocks),
        tuple(sections),
        tuple(warnings),
        quotations,
        tuple(
            {
                "id": block.id,
                "kind": block.kind,
                "page": block.page,
                "start": block.start,
                "end": block.end,
                "text": block.text,
                "chapter": block.chapter,
                "visual_extraction_verified": False,
                "source": "ORIGINAL_EXTRACTED_TEXT",
                "image_available": False,
            }
            for block in blocks
            if block.kind in {"TABLE", "FIGURE", "FORMULA"}
        ),
    )
