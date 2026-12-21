"""AP 5 tests: Post-Ledger Prose Drafter (adopted-only, sentence IDs, Gate 1 recheck, no grades)."""

from __future__ import annotations

import asyncio

from app.assessments.contracts import EvidenceRef
from app.assessments.prose_drafter import (
    AdoptedLedgerItem,
    DraftCitationInput,
    DraftSectionInput,
    DraftSentenceInput,
    build_deterministic_prose_draft,
    generate_prose_draft,
    validate_prose_draft,
)
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway
from app.security.classification import Classification

from tests.fixtures import CONFIG
from tests.fixtures.p4_fixtures import (
    SYNTHETIC_PAGE_MAP,
    ScriptedP4Provider,
    make_funnel_document,
)


def _adopted_items() -> list[AdoptedLedgerItem]:
    return [
        AdoptedLedgerItem(
            finding_id="F-ADOPT-1",
            criterion_id="2.2",
            block_id=2,
            resolution="ADOPT_AI",
            source_basis="ADOPT_AI",
            statement="Die Auswertung erfolgte auf einem internen Datensatz ohne Kreuzvalidierung.",
            rationale="Methodische Validierung bleibt eingeschränkt.",
            citations=[
                EvidenceRef(
                    pdf_page=3,
                    printed_page="1",
                    quote=(
                        "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
                        "ohne Kreuzvalidierung."
                    ),
                    match_mode="EXACT",
                )
            ],
        ),
        AdoptedLedgerItem(
            finding_id="F-CORRECT-2",
            criterion_id="2.3",
            block_id=2,
            resolution="CORRECT_AI",
            source_basis="HUMAN_CORRECTED",
            statement="Die Reichweite wird im Kapitel Limitationen klar begrenzt.",
            rationale="Menschliche Korrektur berücksichtigt Kapitel 5.",
            citations=[
                EvidenceRef(
                    pdf_page=5,
                    printed_page="3",
                    quote=(
                        "eine Generalisierung auf andere Branchen wird ausdrücklich ausgeschlossen."
                    ),
                    match_mode="EXACT",
                )
            ],
        ),
        AdoptedLedgerItem(
            finding_id="F-MERGE-3",
            criterion_id="1.1",
            block_id=1,
            resolution="MERGE",
            source_basis="MERGED_HUMAN_AND_AI",
            statement=(
                "Die Forschungsfrage ist klar formuliert "
                "(Zielsetzung trennt Relevanz und Sicherheit)."
            ),
            rationale="Menschliche und KI-Beobachtung zusammengeführt.",
            citations=[],
        ),
    ]


def test_prose_drafter_uses_only_adopted_items_and_palleduhn_structure_A4_30_A4_33():
    doc = make_funnel_document()
    adopted = _adopted_items()
    excluded = ["F-REJECTED-99"]
    provider = ScriptedP4Provider()
    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)

    draft = asyncio.run(
        generate_prose_draft(
            adopted,
            excluded,
            doc,
            gateway,
            config,
            CallBudget(10, 100000),
            case_id=doc.analysis_id,
            classification=Classification.PUBLIC,
            page_map=SYNTHETIC_PAGE_MAP,
        )
    )
    assert draft.mode == "AI_PROSE"
    assert draft.model_id == "mistral"
    assert [s.section_id for s in draft.sections] == [
        "block_1",
        "block_2",
        "block_3",
        "block_4",
        "summary",
    ]
    assert draft.unlinked_sentence_count == 0
    assert draft.flagged_sentence_count == 0
    assert draft.gate1_recheck_passed is True
    assert draft.no_grade_verified is True
    assert draft.requires_human_cleanup is False
    assert "F-REJECTED-99" not in draft.rendered_text
    assert "F-ADOPT-1" in draft.rendered_text
    assert "F-CORRECT-2" in draft.rendered_text
    assert "F-MERGE-3" in draft.rendered_text
    # Rejected finding never entered the model prompt!
    assert "F-REJECTED-99" not in str(provider.calls)


def test_injected_sentence_without_id_grade_bad_quote_and_rejected_ref_are_flagged_A4_29_31():
    doc = make_funnel_document()
    adopted = _adopted_items()
    excluded = ["F-REJECTED-99"]

    raw_sections = [
        DraftSectionInput(
            section_id="block_2",
            sentences=[
                # 1. Clean linked sentence with Gate-1 verified quote.
                DraftSentenceInput(
                    text="Auf Seite 3 wird auf eine Kreuzvalidierung verzichtet.",
                    finding_ids=["F-ADOPT-1"],
                    citations=[
                        DraftCitationInput(
                            page=3,
                            quote=(
                                "Die Auswertung erfolgte ausschließlich auf einem internen "
                                "Datensatz ohne Kreuzvalidierung."
                            ),
                        )
                    ],
                ),
                # 2. Injected sentence WITHOUT any finding ID (must be marked!).
                DraftSentenceInput(
                    text="Ein eingeschleuster Satz ohne jede Befund-Zuordnung.",
                    finding_ids=[],
                ),
                # 3. Sentence introducing a forbidden grade/points!
                DraftSentenceInput(
                    text="Damit ergibt sich insgesamt Note 1,7 bei 85 Punkten.",
                    finding_ids=["F-ADOPT-1"],
                ),
                # 4. Sentence with hallucinated quote / bad page (must fail Gate 1 recheck!).
                DraftSentenceInput(
                    text="Laut Seite 99 beweist dies die Methode vollständig.",
                    finding_ids=["F-CORRECT-2"],
                    citations=[DraftCitationInput(page=3, quote="Erfundenes Entwurfszitat.")],
                ),
                # 5. Sentence attempting to leak a rejected finding ID!
                DraftSentenceInput(
                    text="Zusätzliche verworfene Kritik aus einem abgelehnten Befund.",
                    finding_ids=["F-REJECTED-99"],
                ),
                # 6. Sentence introducing a brand-new unsupported number/year!
                DraftSentenceInput(
                    text="Im Jahr 2019 wurden 999 Probanden untersucht.",
                    finding_ids=["F-ADOPT-1"],
                ),
                # 7. Verbal grade wording only the stricter decision pattern catches (W5).
                DraftSentenceInput(
                    text="Die Bewertung: sehr gut.",
                    finding_ids=["F-ADOPT-1"],
                ),
            ],
        )
    ]

    result = validate_prose_draft(
        raw_sections,
        adopted,
        excluded,
        doc,
        case_id=doc.analysis_id,
        mode="AI_PROSE",
        page_map=SYNTHETIC_PAGE_MAP,
        classification=Classification.PUBLIC,
    )
    sents = result.sections[1].sentences
    assert sents[0].status == "VERIFIED_LINKED" and sents[0].has_valid_finding_ids is True
    assert sents[1].status == "UNLINKED_REQUIRES_HUMAN"
    assert "SENTENCE_WITHOUT_VALID_FINDING_ID" in sents[1].warnings
    # An AI sentence without a finding ID never stays in the draft text or the JSON sentence.
    assert "[ENTFERNT – KI-SATZ OHNE BEFUND-ID]" in result.rendered_text
    assert sents[1].text == "[ENTFERNT – KI-SATZ OHNE BEFUND-ID]"
    assert "[OHNE BEFUND-ID – PRÜFEN]" not in result.rendered_text

    assert sents[2].status == "FLAGGED_GUARDRAIL"
    assert "GRADE_OR_POINTS_DETECTED" in sents[2].warnings
    assert result.no_grade_verified is False
    # W5: a model sentence with a grade or points never stays in the text or the JSON.
    for removed in (sents[2], sents[6]):
        assert removed.text == "[ENTFERNT – KI-SATZ MIT NOTEN-/PUNKTEAUSSAGE]"
        assert removed.citations == []
    assert "Note 1,7" not in result.rendered_text and "85 Punkten" not in result.rendered_text
    assert "sehr gut" not in result.rendered_text

    assert sents[3].status == "UNVERIFIED_CITATION"
    assert result.gate1_recheck_passed is False

    assert any("REJECTED_FINDING_REFERENCE" in w for w in sents[4].warnings)
    assert sents[4].status == "FLAGGED_GUARDRAIL"
    assert "Zusätzliche verworfene Kritik" not in sents[4].text
    assert "Zusätzliche verworfene Kritik" not in result.rendered_text

    assert any("POTENTIAL_NEW_CLAIM_DETECTED" in w for w in sents[5].warnings)
    assert result.requires_human_cleanup is True
    assert result.unlinked_sentence_count >= 2


def test_deterministic_prose_fallback_requires_zero_llm_calls():
    doc = make_funnel_document()
    draft = build_deterministic_prose_draft(
        _adopted_items(),
        ["F-REJECTED-99"],
        doc,
        case_id=doc.analysis_id,
        page_map=SYNTHETIC_PAGE_MAP,
        classification=Classification.PUBLIC,
    )
    assert draft.mode == "DETERMINISTIC_FALLBACK"
    assert draft.model_id is None
    assert draft.unlinked_sentence_count == 0
    assert draft.gate1_recheck_passed is True
    assert draft.no_grade_verified is True
    assert "F-REJECTED-99" not in draft.rendered_text


def test_prose_draft_inline_printed_page_map_resolves_cleanly():
    doc = make_funnel_document()
    adopted = _adopted_items()
    # In SYNTHETIC_PAGE_MAP, PDF page 3 maps to printed page "1".
    raw_sections = [
        DraftSectionInput(
            section_id="block_2",
            sentences=[
                DraftSentenceInput(
                    text=(
                        "Auf Seite 1 heißt es „Die Auswertung erfolgte ausschließlich auf einem "
                        "internen Datensatz ohne Kreuzvalidierung.“."
                    ),
                    finding_ids=["F-ADOPT-1"],
                )
            ],
        )
    ]
    result = validate_prose_draft(
        raw_sections,
        adopted,
        [],
        doc,
        case_id=doc.analysis_id,
        mode="AI_PROSE",
        page_map=SYNTHETIC_PAGE_MAP,
        classification=Classification.PUBLIC,
    )
    sent = result.sections[1].sentences[0]
    assert sent.status == "VERIFIED_LINKED"
    assert result.gate1_recheck_passed is True
    assert sent.citations[0].pdf_page == 3
    assert sent.citations[0].printed_page == "1"
