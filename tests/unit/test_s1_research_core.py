"""Unit tests for Phase 2.3 research_core extraction and Python offset verification."""

import asyncio

import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.s1_checks import areas
from app.assessments.s1_executor import (
    GatewayAnswerer,
    KiAnswer,
    KiBatch,
    KiBatchItem,
    S1Executor,
)
from app.assessments.s1_inputs import ResearchCore, S1Inputs, Span
from app.assessments.s1_research_core import (
    CoreQuote,
    ResearchCoreDraft,
    build_core_meta,
    select_core_text,
    verify_research_core,
)
from app.core.configuration import RuntimeConfig
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget, LLMGateway
from app.llm.providers.demo import DemoProvider
from app.security.access_control import Principal, current_principal
from app.security.information_flow import InformationLabel

from tests.fixtures import CONFIG
from tests.fixtures.s1_thesis import FIRST, PROSE, thesis

PROBLEM_QUOTE = (
    "In der mittelständischen Fertigung erfolgt die Sichtprüfung bisher rein manuell "
    "und fehleranfällig."
)
GOAL_QUOTE = (
    "Ziel dieser Arbeit ist die Entwicklung und Evaluation eines reproduzierbaren Prüfsystems."
)
QUESTION_QUOTE = (
    "Wie lässt sich die Fehlerrate der Sichtprüfung durch ein lokales Verfahren senken?"
)
SCOPE_QUOTE = (
    "Nicht betrachtet werden wirtschaftliche Investitionsrechnungen sowie Serienanläufe im Werk."
)
CONCLUSION_QUOTE = (
    "Im Fazit zeigt sich eine klare Grenze durch die kleine synthetische Stichprobe dieser Arbeit."
)


def _thesis_pages() -> dict[int, str]:
    pages = thesis(
        **{
            f"p{FIRST}": (
                "1 Einleitung\n"
                f"{PROBLEM_QUOTE}\n"
                f"{GOAL_QUOTE}\n"
                f"{QUESTION_QUOTE}\n"
                f"{SCOPE_QUOTE}\n" + PROSE
            ),
            f"p{FIRST + 22}": f"4 Fazit\n{CONCLUSION_QUOTE} " + PROSE,
        }
    )
    pages[2] = "Kurzfassung\n" + PROBLEM_QUOTE + "\n\nAbstract\nShort synthetic English abstract."
    return pages


def test_select_core_text_prefers_einleitung_and_front_matter_abstract():
    pages = _thesis_pages()
    # A late "Zusammenfassung" after chapter 1 must NOT be selected as front-matter abstract.
    pages[FIRST + 23] = "Zusammenfassung\nSpäte Zusammenfassung am Ende der Arbeit."
    area_map = areas(pages, True)
    selection = select_core_text(pages, area_map, limit=6000)
    assert "einleitung" in selection.source_areas
    assert "abstract" in selection.source_areas
    assert FIRST in selection.pages_text
    assert 2 in selection.pages_text
    assert FIRST + 22 not in selection.pages_text
    assert FIRST + 23 not in selection.pages_text
    assert sum(len(t) for t in selection.pages_text.values()) <= 6050


def test_select_core_text_falls_back_to_front_pages_when_chapters_not_located():
    pages = {
        1: "Ohne Kapitelnummern. " + PROBLEM_QUOTE,
        2: "Weitere Textseite ohne Überschriften. " + GOAL_QUOTE,
    }
    selection = select_core_text(pages, areas(pages, False), limit=4000)
    assert selection.source_areas == ("fallback_front_pages",)
    assert set(selection.pages_text) == {1, 2}


def test_verify_research_core_keeps_exact_offsets_and_drops_unverified_quotes():
    pages = _thesis_pages()
    selection = select_core_text(pages, areas(pages, True), limit=6000)
    draft = ResearchCoreDraft(
        problem=[
            CoreQuote(page=FIRST, quote=PROBLEM_QUOTE),
            # Duplicate of the same quote must be deduplicated.
            CoreQuote(page=FIRST, quote=PROBLEM_QUOTE),
        ],
        ziel=[CoreQuote(page=FIRST, quote=GOAL_QUOTE)],
        hauptfragen=[
            CoreQuote(page=FIRST, quote=QUESTION_QUOTE),
            # Hallucinated quote must be dropped.
            CoreQuote(
                page=FIRST,
                quote="Dieser erfundene Satz steht garantiert nirgendwo in der Arbeit.",
            ),
        ],
        # Quote from Fazit (outside allowed ranges) must be dropped.
        teilfragen=[CoreQuote(page=FIRST + 22, quote=CONCLUSION_QUOTE)],
        abgrenzung=[CoreQuote(page=FIRST, quote=SCOPE_QUOTE)],
    )
    core, verified, rejected = verify_research_core(draft, pages, selection.allowed_ranges)
    assert verified == 4
    assert rejected == 2
    assert len(core.problem) == 1
    assert len(core.ziel) == 1
    assert len(core.hauptfragen) == 1
    assert core.teilfragen == []
    assert len(core.abgrenzung) == 1
    for span in (core.problem[0], core.ziel[0], core.hauptfragen[0], core.abgrenzung[0]):
        assert pages[span.page][span.start : span.end] == span.quote
    meta = build_core_meta(
        core,
        status="VERIFIED",
        source_areas=selection.source_areas,
        verified_spans=verified,
        rejected_quotes=rejected,
    )
    assert meta["provenance"] == "MODEL_INTERPRETATION"
    assert meta["semantic_truth_verified"] is False
    assert meta["verified_spans"] == 4 and meta["rejected_quotes"] == 2


class _CoreScriptedAnswerer:
    def __init__(
        self, draft: ResearchCoreDraft | None = None, *, core_error: Exception | None = None
    ):
        self.draft = draft or ResearchCoreDraft()
        self.core_error = core_error
        self.core_calls = 0
        self.batch_contexts: list[dict] = []
        self.model_calls = 0

    async def extract_research_core(self, pages):
        self.core_calls += 1
        if self.core_error is not None:
            raise self.core_error
        self.model_calls += 1
        return self.draft

    async def answer_many(self, questions, pages, context):
        self.batch_contexts.append(context)
        self.model_calls += 1
        return KiBatch(
            answers=[
                KiBatchItem(question_id=q["id"], **KiAnswer(result="unklar").model_dump())
                for q in questions
            ]
        )


def test_executor_extracts_verifies_and_passes_research_core_to_batches():
    pages = _thesis_pages()
    draft = ResearchCoreDraft(
        problem=[CoreQuote(page=FIRST, quote=PROBLEM_QUOTE)],
        hauptfragen=[
            CoreQuote(page=FIRST, quote=QUESTION_QUOTE),
            CoreQuote(page=FIRST, quote="Frei erfundener Text ohne Vorkommen im Dokument."),
        ],
    )
    answerer = _CoreScriptedAnswerer(draft)
    run = asyncio.run(
        S1Executor(ScientificCatalog(), answerer=answerer).run(
            "case-core", "PA1", S1Inputs(pages=pages, extraction_complete=True)
        )
    )
    assert answerer.core_calls == 1
    assert run.research_core_meta["status"] == "VERIFIED"
    assert run.research_core_meta["provenance"] == "MODEL_INTERPRETATION"
    assert run.research_core_meta["semantic_truth_verified"] is False
    assert run.research_core_meta["verified_spans"] == 2
    assert run.research_core_meta["rejected_quotes"] == 1
    assert any("dropped 1 unverified quote" in note for note in run.notes)
    assert len(run.research_core.problem) == 1
    assert len(run.research_core.hauptfragen) == 1
    # Verified spans reach subsequent criterion batches as context.
    assert answerer.batch_contexts
    assert all(
        ctx["research_core"]["problem"][0]["quote"] == PROBLEM_QUOTE
        for ctx in answerer.batch_contexts
    )
    assert all(
        ctx["research_core"]["hauptfragen"][0]["quote"] == QUESTION_QUOTE
        for ctx in answerer.batch_contexts
    )


def test_executor_preserves_pre_supplied_research_core_without_extra_call():
    pages = _thesis_pages()
    start = pages[FIRST].index(PROBLEM_QUOTE)
    supplied = ResearchCore(
        problem=[Span(page=FIRST, start=start, end=start + len(PROBLEM_QUOTE), quote=PROBLEM_QUOTE)]
    )
    answerer = _CoreScriptedAnswerer()
    run = asyncio.run(
        S1Executor(ScientificCatalog(), answerer=answerer).run(
            "case-supplied",
            "PA1",
            S1Inputs(pages=pages, extraction_complete=True, research_core=supplied),
        )
    )
    assert answerer.core_calls == 0
    assert run.research_core_meta["status"] == "PROVIDED"
    assert run.research_core_meta["verified_spans"] == 1


def test_executor_skips_research_core_on_blocking_extraction_warning():
    answerer = _CoreScriptedAnswerer()
    run = asyncio.run(
        S1Executor(ScientificCatalog(), answerer=answerer).run(
            "case-blocked",
            "PA1",
            S1Inputs(
                pages=_thesis_pages(),
                extraction_complete=True,
                extraction_warnings=["EXTRACTION_UNRELIABLE"],
            ),
        )
    )
    assert answerer.core_calls == 0
    assert run.model_calls == 0 and run.model_call_attempts == 0
    assert run.research_core_meta["status"] == "SKIPPED"


def test_executor_handles_research_core_failure_without_failing_s1():
    answerer = _CoreScriptedAnswerer(core_error=LLMError(503, "MODEL_UNAVAILABLE"))
    run = asyncio.run(
        S1Executor(ScientificCatalog(), answerer=answerer).run(
            "case-fail", "PA1", S1Inputs(pages=_thesis_pages(), extraction_complete=True)
        )
    )
    assert answerer.core_calls == 1
    assert run.research_core_meta["status"] == "FAILED"
    assert run.research_core_meta["note"] == "MODEL_UNAVAILABLE"
    assert any("Research core extraction not run" in note for note in run.notes)
    assert len(run.results) == 113


@pytest.mark.parametrize("bad", ["points", "grade"])
def test_research_core_schema_has_no_grade_or_points_fields(bad):
    assert bad not in ResearchCoreDraft.model_fields
    assert bad not in CoreQuote.model_fields


def test_gateway_extract_research_core_fits_8192_context_window():
    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": DemoProvider()}, config.policy)
    label = InformationLabel("PUBLIC", "case-core-8192", frozenset({"doc-core-8192"}))
    budget = CallBudget(config.limits.s1_max_model_calls, config.limits.s1_max_tokens)
    answerer = GatewayAnswerer(gateway, "qwen", "synthesis", "PUBLIC", budget, label)
    oversized = {1: "Überlanger Einleitungstext mit Umlauten äöüß. " * 400}
    token = current_principal.set(
        Principal("synthetic-test", permissions=frozenset({"read", "process"}))
    )
    try:
        draft = asyncio.run(answerer.extract_research_core(oversized))
    finally:
        current_principal.reset(token)
    assert isinstance(draft, ResearchCoreDraft)
    assert answerer.model_calls == 1 and budget.calls == 1
