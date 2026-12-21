"""AP 3 & AP 4 tests: Gate 3 Cross-Finding, CT-03, Block-Cards 1-4, Kolloquium, optional Panel."""

from __future__ import annotations

import asyncio

import pytest
from app.assessments.contracts import Answer
from app.assessments.gate3 import Gate3Config, sanitize_panel_text, validate_colloquium_fairness
from app.assessments.quality_funnel import run_quality_funnel
from app.assessments.standard_rule_bridge import evaluate_standard_rule_post_gate
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway

from tests.fixtures import CONFIG
from tests.fixtures.p4_fixtures import (
    SYNTHETIC_PAGE_MAP,
    ScriptedP4Provider,
    make_claim_tracing_entries,
    make_funnel_document,
    make_s1_finding,
    make_s2_finding,
)


def _gateway(provider: ScriptedP4Provider) -> tuple[LLMGateway, RuntimeConfig]:
    config = RuntimeConfig(CONFIG)
    return LLMGateway(config.models, {"ollama": provider}, config.policy), config


def test_gate3_merges_s1_s2_duplicates_marks_conflicts_links_ct03_and_builds_4_blocks():
    doc = make_funnel_document()
    # S1 + S2 duplicate pointing to the same missing cross-validation defect on page 3.
    s1_dup = make_s1_finding(
        "s1-dup",
        criterion_id="2.2",
        question_id="2.2-K1",
        is_core=True,
        answer=Answer.NOT_FULFILLED,
        description="Keine Kreuzvalidierung auf dem internen Datensatz dokumentiert",
        page=3,
        quote=(
            "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
            "ohne Kreuzvalidierung."
        ),
    )
    s2_dup = make_s2_finding(
        "s2-dup",
        criterion_ids=["2.2"],
        module="s2.sachliche_analyse",
        description="Fehlende Kreuzvalidierung auf dem internen Datensatz dokumentiert",
        page=3,
        quote=(
            "Die Auswertung erfolgte ausschließlich auf einem internen Datensatz "
            "ohne Kreuzvalidierung."
        ),
    )
    # Contradiction: S1 FULFILLED on 2.3-K4 vs S2 CRITICISM on 2.3 (S2 never overwrites S1!).
    s1_pos = make_s1_finding(
        "s1-23-ok",
        criterion_id="2.3",
        question_id="2.3-K4",
        is_core=True,
        answer=Answer.FULFILLED,
        kind="OBSERVATION",
        description="Fazit deckt sich mit den Ergebnissen.",
        page=4,
        quote=(
            "Die Ergebnisse zeigen eine konsistente Verbesserung in allen vier "
            "untersuchten Blöcken."
        ),
    )
    s2_crit = make_s2_finding(
        "s2-ct-01",
        criterion_ids=["2.3"],
        module="s2.claim_tracing",
        claim_tracing_status="ueberdehnt",
        kind="CRITICISM",
        description="Überdehnte Verallgemeinerung im Fazit auf sämtliche Branchen.",
        page=4,
        quote="Im Fazit wird daraus eine breite Übertragbarkeit auf sämtliche Branchen abgeleitet.",
    )

    provider = ScriptedP4Provider()
    gateway, config = _gateway(provider)
    pkg = asyncio.run(
        run_quality_funnel(
            [s1_dup, s2_dup, s1_pos, s2_crit],
            doc,
            work_type="BA",
            gateway=gateway,
            runtime_config=config,
            budget=CallBudget(20, 100000),
            page_map=SYNTHETIC_PAGE_MAP,
            claim_tracing_entries=make_claim_tracing_entries(),
            gate3_config=Gate3Config(enable_panel=False, show_tendency=False),
        )
    )

    # All 4 Block Cards exist, contain no prose draft, and keep axes separate.
    assert [c.block_id for c in pkg.block_cards] == [1, 2, 3, 4]
    assert all(c.prose_draft_present is False for c in pkg.block_cards)
    assert pkg.prose_draft is None

    # Duplicate S1 + S2 merged into ONE finding preserving BOTH provenances (S1 representative).
    assert pkg.audit_protocol.gate3_merged_duplicates == 1
    block2 = pkg.block_cards[1]
    merged = next(e.finding for e in block2.entries if e.finding.finding_id == "s1-dup")
    assert merged.layer == "S1"
    modules = {p.get("module") for p in merged.provenance if "module" in p}
    assert "s2.sachliche_analyse" in modules and any(m.startswith("s1.") for m in modules)

    # S1/S2 contradiction visible without overwriting either finding!
    block2_ids = {e.finding.finding_id for e in block2.entries}
    assert {"s1-23-ok", "s2-ct-01"} <= block2_ids
    assert any(c.conflict_type == "S1_VS_S2" for c in block2.conflicts)

    # CT-03: Claim-Tracing linked to 2.3-K1/K4/E3 without S1 pre-filling!
    assert len(pkg.claim_tracing_links) == 2
    assert all(link.pre_filled_s1 is False for link in pkg.claim_tracing_links)
    ct01 = next(link for link in pkg.claim_tracing_links if link.claim_id == "CT-01")
    assert "2.3-E3" in ct01.target_question_ids
    assert ct01.s1_conflict_detected is True

    # Standard rule ran post-Gate-1/2b with tendencies hidden (OF-10 Default OFF) and points None.
    assert pkg.standard_rule_summary.show_tendency is False
    assert pkg.standard_rule_summary.tendency_hidden is True
    assert pkg.standard_rule_summary.points is None
    assert all(
        c.status == "HIDDEN" and c.tendency is None for c in pkg.standard_rule_summary.criteria
    )

    # 5-10 is a guideline (RICHTWERT): only grounded questions, never template filler (AP 4).
    assert 1 <= len(pkg.colloquium_questions) <= 10
    if len(pkg.colloquium_questions) < 5:
        assert any(n.startswith("COLLOQUIUM_BELOW_GUIDELINE:") for n in pkg.audit_protocol.notices)
    assert all(q.source_finding_ids for q in pkg.colloquium_questions)
    for q in pkg.colloquium_questions:
        assert q.gate1_rechecked is True
        assert q.fairness_checks_passed is True
        assert q.evidence.pdf_page is not None and q.evidence.quote.strip()
        fair, issues = validate_colloquium_fairness(q.question)
        assert fair, issues

    # Panel OFF -> panel is None and zero panel calls made.
    assert pkg.panel is None


def test_standard_rule_bridge_rejects_points_and_respects_show_tendency_A4_23():
    from app.assessments.finding_interfaces import S1GateStatus

    with pytest.raises(ValueError, match="POINTS_NOT_APPROVED_OF_01"):
        evaluate_standard_rule_post_gate([], work_type="PA1", enable_points=True)

    def st(qid, crit, ans, *, core=True, exc=False, passed=True, ko=False, preset=False):
        return S1GateStatus(
            question_id=qid,
            criterion_id=crit,
            original_answer=ans,
            effective_answer=ans,
            gate="1",
            status="PASSED" if passed else "UNCLEAR",
            gate_passed=passed,
            is_core_question=core,
            is_excellence_question=exc,
            is_ko_trigger=ko,
            preset_only=preset,
            reason="test",
            rule_version="relevance-rules.v2",
        )

    statuses = [
        # Criterion 1.1: K=2/2, E=1/3 + 1 unclear -> "+ bis ++" (RANGE)
        st("1.1-K1", "1.1", Answer.FULFILLED),
        st("1.1-K2", "1.1", Answer.FULFILLED),
        st("1.1-E1", "1.1", Answer.FULFILLED, core=False, exc=True),
        st("1.1-E2", "1.1", Answer.UNCLEAR, core=False, exc=True, passed=False),
        st("1.1-E3", "1.1", Answer.NOT_FULFILLED, core=False, exc=True),
        st("1.1-P1", "1.1", Answer.NOT_FULFILLED, core=True, preset=True),
        # Criterion 2.2: K.o. triggered -> "--" + block_ko_candidates
        st("2.2-K1", "2.2", Answer.NOT_FULFILLED, ko=True),
        st("2.2-K2", "2.2", Answer.NOT_VERIFIABLE),
        # Criterion 3.1: 0/2 core unclear -> OPEN
        st("3.1-K1", "3.1", Answer.UNCLEAR, passed=False),
        st("3.1-K2", "3.1", Answer.UNCLEAR, passed=False),
        # Criterion 2.5 (nur_befunde, OF-09): never emits tendency or block K.o.
        st("2.5-K1", "2.5", Answer.NOT_FULFILLED, ko=True),
        # Criterion 4.1: ungated N/A & NOT_VERIFIABLE count as UNCLEAR (schicht-1 G3 alignment)
        st("4.1-K1", "4.1", Answer.FULFILLED),
        st("4.1-K2", "4.1", Answer.NOT_APPLICABLE, passed=False),
        st("4.1-K3", "4.1", Answer.NOT_VERIFIABLE),
    ]
    hidden = evaluate_standard_rule_post_gate(statuses, work_type="BA", show_tendency=False)
    assert hidden.tendency_hidden is True
    assert all(c.status == "HIDDEN" and c.tendency is None for c in hidden.criteria)

    # The bridge has no rule of its own (A4-23/A4-35): counts, tendencies and K.o. come from P2's
    # standard_rule.evaluate on the catalog. K.o. follows the catalog conditions, not a flag.
    from app.assessments.catalog import default_catalog
    from app.assessments.standard_rule import QuestionInput, StandardRuleConfig, evaluate

    shown = evaluate_standard_rule_post_gate(statuses, work_type="BA", show_tendency=True)
    p2 = evaluate(
        default_catalog().data,
        "BA",
        {
            s.question_id: QuestionInput(s.question_id, s.effective_answer, s.gate_passed)
            for s in statuses
            if not s.preset_only
        },
        config=StandardRuleConfig(show_tendency=True),
        preset_only=frozenset(s.question_id for s in statuses if s.preset_only),
    )
    by_c = {c.criterion_id: c for c in shown.criteria}
    for c in p2.criteria:
        assert (by_c[c.criterion_id].status, by_c[c.criterion_id].tendency) == (
            c.status,
            c.tendency,
        )
        assert by_c[c.criterion_id].k_n == c.k_n
        # V7: the criterion flag and the block list mean the same (certain K.o., G8).
        assert by_c[c.criterion_id].ko_candidate is c.ko_certain
        assert by_c[c.criterion_id].ko_possible is c.ko_possible
    assert by_c["2.5"].tendency is None  # nur_befunde (OF-09) never gets a tendency
    assert shown.block_ko_candidates == {
        b: [c.criterion_id for c in p2.criteria if c.block_id == b and c.ko_certain]
        for b in {c.block_id for c in p2.criteria if c.ko_certain}
    }
    possible_only = [c for c in p2.criteria if c.ko_possible and not c.ko_certain]
    assert shown.block_ko_possible == {
        b: [c.criterion_id for c in possible_only if c.block_id == b]
        for b in {c.block_id for c in possible_only}
    }


def test_colloquium_fairness_rejects_accusatory_or_closed_questions_A4_25():
    fair, _ = validate_colloquium_fairness(
        "Wie begründen Sie die auf Seite 3 gewählte Stichprobengröße?"
    )
    assert fair is True

    bad_closed, issues1 = validate_colloquium_fairness("Haben Sie die Baseline vergessen?")
    assert not bad_closed and "NOT_AN_OPEN_QUESTION" in issues1

    bad_tone, issues2 = validate_colloquium_fairness(
        "Warum haben Sie diese Ergebnisse bewusst verschwiegen und eine Note 5 riskiert?"
    )
    assert not bad_tone and "ACCUSATORY_OR_GRADING_LANGUAGE" in issues2


def test_optional_panel_off_is_noop_and_on_enforces_text_only_dissent_no_vote_counts_A4_27_28():
    doc = make_funnel_document()
    challenged_finding = make_s2_finding(
        "s2-panel-target",
        description="PANEL_TARGET: Überdehnte Verallgemeinerung auf alle Branchen.",
        page=4,
        quote="Im Fazit wird daraus eine breite Übertragbarkeit auf sämtliche Branchen abgeleitet.",
    )
    provider_off = ScriptedP4Provider(
        g2b_by_claim={
            "PANEL_TARGET": {
                "counter_found": True,
                "verdict": "QUALIFIED_BY_CONTEXT",
                "counter_page": 5,
                "counter_quote": (
                    "eine Generalisierung auf andere Branchen wird ausdrücklich ausgeschlossen."
                ),
            }
        }
    )
    gw_off, cfg_off = _gateway(provider_off)
    pkg_off = asyncio.run(
        run_quality_funnel(
            [challenged_finding],
            doc,
            work_type="BA",
            gateway=gw_off,
            runtime_config=cfg_off,
            budget=CallBudget(20, 100000),
            gate3_config=Gate3Config(enable_panel=False),
        )
    )
    assert pkg_off.panel is None
    calls_off = len(provider_off.calls)

    # Now run with enable_panel=True AND deliberate vote-tally output from mock model.
    provider_on = ScriptedP4Provider(
        g2b_by_claim={
            "PANEL_TARGET": {
                "counter_found": True,
                "verdict": "QUALIFIED_BY_CONTEXT",
                "counter_page": 5,
                "counter_quote": (
                    "eine Generalisierung auf andere Branchen wird ausdrücklich ausgeschlossen."
                ),
            }
        },
        panel_with_vote_tally=True,
    )
    gw_on, cfg_on = _gateway(provider_on)
    pkg_on = asyncio.run(
        run_quality_funnel(
            [challenged_finding],
            doc,
            work_type="BA",
            gateway=gw_on,
            runtime_config=cfg_on,
            budget=CallBudget(20, 100000),
            gate3_config=Gate3Config(enable_panel=True),
        )
    )
    assert pkg_on.panel is not None and pkg_on.panel.enabled is True
    assert pkg_on.panel.same_model_role_perspectives is True
    assert pkg_on.panel.independent_reviewers is False
    assert pkg_on.panel.vote_counting_disabled is True
    assert len(provider_on.calls) == calls_off + 4  # 3 perspectives + 1 moderator
    summary = pkg_on.panel.summaries["s2-panel-target"]
    assert set(summary.perspectives) == {"methodik", "praxis", "fach"}
    # Vote counts ("3/3", "2 von 3") were sanitized out!
    combined_panel_text = (
        summary.consensus_text
        + " "
        + summary.dissent_text
        + " "
        + " ".join(summary.perspectives.values())
    )
    assert "3/3" not in combined_panel_text and "2 von 3" not in combined_panel_text
    assert pkg_on.panel.value_add_metrics["vote_tally_sanitizations"] >= 1

    cleaned, had_tally = sanitize_panel_text("Ergebnis 3/3 einstimmig.")
    assert had_tally is True and "3/3" not in cleaned
