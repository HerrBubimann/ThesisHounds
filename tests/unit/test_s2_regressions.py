"""Synthetic S2 regression cases, no external services or real thesis text."""

import asyncio
import json
from typing import get_args

import pytest
from app.agents.adaptive_assessment import SemanticPlan, validate_semantic_plan
from app.agents.s2.argumentation import (
    ClaimDraft,
    TraceLink,
    _deduplicate_claims,
    resolve_status,
    roter_faden,
)
from app.agents.s2.common import S2_AGENT_SPECS, run_stability_check
from app.agents.s2.method import methoden_advocatus
from app.agents.s2.quality import entity_count_conflicts, percent_sum_issues, staerken
from app.agents.s2.runner import S2_AGENT_ORDER, run_s2_layer
from app.assessments.contracts import FindingState, UnifiedFinding
from app.assessments.evidence_graph import build_graph
from app.assessments.evidence_store import EvidenceStore
from app.assessments.gate1 import evaluate_gate1
from app.assessments.methods import MethodCheck, MethodFamily, MethodRegistry
from app.assessments.profile_registry import ProfileRegistry
from app.assessments.quality_funnel import run_quality_funnel
from app.assessments.research_core import extract_research_core
from app.core.configuration import ExecutionLimits, RuntimeConfig
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget, LLMGateway
from app.services.context_management import LocalContextIndex

from tests.fixtures import CONFIG
from tests.fixtures.p4_fixtures import (
    ScriptedP4Provider,
    make_claim_tracing_entries,
    make_funnel_document,
    make_s2_finding,
)
from tests.fixtures.s2_fixtures import S2_PAGES, ScriptedS2Provider
from tests.fixtures.s2_minimal_pairs import (
    LITERATURE_DEFECT_PAGES,
    MENTIONED_ONLY_METHOD_PAGES,
    THREAD_BREAK_DEFECT_PAGES,
    MinimalPairExpectation,
    make_pair_doc,
    match_pair_outcome,
)
from tests.unit import test_s2_minimal_pairs_and_contracts as m

run = asyncio.run


def funnel(doc, fs, entries, stop=False):
    cfg = RuntimeConfig(CONFIG)
    provider = ScriptedP4Provider(
        g2a_by_claim={"": {"quote_supports_claim": "MISINTERPRETED"}} if stop else {}
    )
    gw = LLMGateway(cfg.models, {"ollama": provider}, cfg.policy)
    return run(
        run_quality_funnel(
            fs,
            doc,
            work_type="BA",
            gateway=gw,
            runtime_config=cfg,
            graph=build_graph(doc),
            claim_tracing_entries=entries,
            local_cache=m._local_cache(),
            budget=CallBudget(50, 300000),
        )
    )


def test_all_nine_agents_share_real_gateway_and_deliver_unweighted_evidence_to_p4():
    pages = dict(S2_PAGES)
    pages[1] += " Data Leakage ist ein zentrales Konzept."
    pages[3] += " Im Test wurden 120 Tickets untersucht."
    pages[5] += " Insgesamt wurden 150 Tickets untersucht."
    pages[6] = LITERATURE_DEFECT_PAGES[4]
    quote = "Der Qualitätsfilter reduziert Fehlbefunde in allen Gutachten zuverlässig."
    method = "Die Erhebung nutzte eine Umfrage mit 40 Teilnehmenden."
    limits = "Die Ergebnisse gelten ausschließlich für die synthetische Stichprobe"
    scripts = {
        "conclusion_claims": {
            "conclusion_claims": [
                dict(statement=quote, quote=quote, claim_type="Verallgemeinerung", page=5)
            ]
        },
        "traces": lambda pl: {
            "research_question_coverage": [dict(question_index=0, answered_by=["c1"])],
            "traces": [
                dict(
                    claim_id="c1",
                    statuses=["ueberdehnt"],
                    links=[
                        dict(
                            candidate_id=pl["claims"][0]["candidates"][0]["id"],
                            base_type="Daten",
                            relation="teilweise",
                        )
                    ],
                )
            ],
        },
        "weaknesses": {
            "weaknesses": [
                dict(
                    category="GEDANKENSPRUNG",
                    criterion_id="1.2",
                    priority=1,
                    description="Ist die Stichprobe zu klein für einen allgemeinen Schluss?",
                    rationale="Begrenzte Fallzahl.",
                    page=2,
                    quote=method,
                )
            ]
        },
        "thread_map": {
            "thread_map": [
                dict(
                    chapter="Fazit",
                    role="bruch",
                    passages=[dict(page=4, quote=limits), dict(page=5, quote=quote)],
                )
            ]
        },
        "method_memo": {
            "method_memo": [
                dict(
                    method_id="survey",
                    question="Wie wurden Ausfälle berücksichtigt?",
                    rationale="Umfrage unter vierzig Personen.",
                    page=2,
                    quote=method,
                )
            ],
            "alternatives": [
                dict(
                    name="Interview",
                    reason="Hintergründe",
                    question="Wie könnten Interviews ergänzen?",
                ),
                dict(
                    name="Experiment",
                    reason="Kontrolle",
                    question="Wie könnte ein Experiment helfen?",
                ),
            ],
        },
        "strengths": {
            "strengths": [
                dict(
                    criterion_id="2.2",
                    description="Die Erhebung benennt ihren Stichprobenumfang.",
                    rationale="40 Teilnehmende werden angegeben.",
                    page=2,
                    quote=method,
                )
            ]
        },
        "core_concepts": {
            "core_concepts": [
                dict(
                    concept="Data Leakage", page=1, quote="Data Leakage ist ein zentrales Konzept."
                )
            ]
        },
        "core_theses": {
            "core_theses": [
                dict(
                    thesis="Data Leakage ist relevant.",
                    search_terms=["Leakage"],
                    page=1,
                    quote="Data Leakage ist ein zentrales Konzept.",
                )
            ]
        },
    }
    p = ScriptedS2Provider(scripts)
    ctx = m._ctx(p, pages, core=extract_research_core(make_pair_doc("pair-1", pages)))
    ctx.budget = CallBudget(16, 120000)
    idx = LocalContextIndex(ctx.document)
    ch = next(c for c in idx.chunks if method in c.text)
    plan = SemanticPlan(
        understanding={
            "procedures": [
                {
                    "id": "survey",
                    "name": "Umfrage",
                    "family": "QUANTITATIVE_SURVEY",
                    "use": "APPLIED",
                    "evidence": [dict(span_id=ch.id, quote=method)],
                }
            ]
        },
        rationale="synthetic",
    )
    pl, _ = validate_semantic_plan(
        plan,
        ctx.document,
        ProfileRegistry(m.CONFIG / "assessment_profiles").get("pa1-example", "PA1"),
        m.RuntimeConfig(m.CONFIG),
        idx,
        {"selection": [{"chunk_id": ch.id}]},
    )
    idx.close()

    async def ready():
        return {"status": "VALIDATED_PROPOSAL", "understanding": pl.understanding.model_dump()}

    res = run(
        run_s2_layer(
            ctx,
            plan_provider=ready,
            cache=m._local_cache(),
            reference_year=2026,
            recent_share_min=0.5,
            profile_statuses={"QUANTITATIVE_SURVEY": "DRAFT"},
        )
    )
    assert res.status == "COMPLETED"
    assert {f.module for f in res.findings} == {name for name, _ in S2_AGENT_ORDER}
    assert len(res.unified_findings) == len(res.findings)
    for raw, uf in zip(res.findings, res.unified_findings, strict=True):
        assert UnifiedFinding.model_validate_json(uf.model_dump_json()) == uf
        assert uf.relevance is uf.scientific_relevance is None
        assert uf.layer == "S2" and uf.finding_state == FindingState.RAW
        assert uf.severity == raw.severity
        # Only an approved method profile supplies a severity; no hidden module default.
        assert (uf.severity is None) == (raw.severity_source == "MODULE_DEFAULT")
        assert uf.primary_evidence and not raw.colloquium_hint
        assert uf.primary_evidence[0].quote == raw.quote
    graph = build_graph(ctx.document)
    new = m.enrich_graph_with_s2(ctx.document, graph, res.graph_edges)
    assert len(new.relations) - len(graph.relations) == len(res.graph_edges)
    store = EvidenceStore()
    try:
        store.put_graph(new)
        loaded = store.graph(ctx.document.analysis_id, new.id)
        assert any(
            r.claim_id == "c1" and r.finding_id == res.claim_tracing[0].finding_id
            for r in loaded.relations
        )
    finally:
        store.close()
    pkg = funnel(ctx.document, res.findings, res.claim_tracing)
    assert pkg.audit_protocol.gate1_rejected == 0
    assert pkg.audit_protocol.gate2_verified == pkg.audit_protocol.gate2_routed > 0
    assert {entry.finding.module for card in pkg.block_cards for entry in card.entries} == {
        name for name, _ in S2_AGENT_ORDER
    }
    assert pkg.claim_tracing_links and all(
        not link.pre_filled_s1 for link in pkg.claim_tracing_links
    )
    assert res.artifacts().method_memo["alternatives_status"] == "COMPLETE"


@pytest.mark.parametrize("stop", [True, False])
def test_rejected_claim_does_not_reenter_gate3_via_side_channel(stop):
    entry = make_claim_tracing_entries()[0].model_copy(update={"status": "widersprochen"})
    f = make_s2_finding(
        entry.finding_id,
        module="s2.claim_tracing",
        criterion_ids=["2.3"],
        page=4,
        quote=entry.quote if stop else "Erfundene Fundstelle",
        claim_tracing_status=entry.status,
    )
    pkg = funnel(make_funnel_document(), [f], [entry], stop)
    assert pkg.audit_protocol.gate2_stopped == int(stop)
    assert pkg.audit_protocol.gate1_rejected == int(not stop)
    assert not pkg.claim_tracing_links
    assert not any(f.finding_id in q.source_finding_ids for q in pkg.colloquium_questions)


def test_mask_before_all_contexts_and_offsets_match_only_original():
    marker = "SYNTHETIC_HEADER_702"
    pages = {
        **S2_PAGES,
        1: "Name: " + marker + "\n" + S2_PAGES[1] + "\nTeilfrage 1: Was ist offen?",
    }
    doc = make_pair_doc("pair-1", pages)
    core = extract_research_core(doc)
    assert len(core.hauptfragen) == len(core.teilfragen) == 1
    for span in core.hauptfragen + core.teilfragen:
        assert pages[span.page][span.start : span.end] == span.quote
    p = ScriptedS2Provider()
    ctx = m._ctx(p, pages, core=core)

    async def ready():
        return None

    run(run_s2_layer(ctx, plan_provider=ready, cache=m._local_cache(), reference_year=2026))
    assert p.calls and marker not in json.dumps(p.calls)
    assert marker in doc.pages[1]
    assert not ctx.verify("s2.staerken", 1, "X" * len(marker))
    assert not ctx.excerpt(("einleitung",), 0).located


@pytest.mark.parametrize(
    "forbidden",
    [
        "Note 1,0 und 95 Punkte.",
        "Tendenz sehr gut",
        "scientific_relevance: HIGH",
        "86 von 100 Punkten",
        "Grade: 2",
    ],
)
def test_grade_in_generated_text_never_reaches_a_finding(forbidden):
    p = ScriptedS2Provider(
        {
            "strengths": {
                "strengths": [
                    dict(
                        description=forbidden,
                        criterion_id="2.2",
                        rationale="Beleg",
                        page=2,
                        quote="Die Erhebung nutzte eine Umfrage",
                    )
                ]
            }
        }
    )
    with pytest.raises(ValueError, match="EVALUATION_FORBIDDEN"):
        run(staerken(m._ctx(p, S2_PAGES)))


def test_evidence_and_unreliable_extraction_do_not_gain_authority():
    f = make_s2_finding(counter_quotes=[{"page": 3, "quote": "Nicht vorhanden"}])
    doc = make_funnel_document()
    assert evaluate_gate1([f], doc).rejected_entries
    f.counter_quotes = [{"page": 4, "quote": make_claim_tracing_entries()[0].quote}]
    checked = evaluate_gate1([f], doc).findings[0]
    assert checked.counter_evidence and set(checked.evidence_ids).isdisjoint(
        checked.counter_evidence_ids
    )
    damaged = doc.model_copy(update={"extraction_warnings": ["LOCKED_APPENDIX"]})
    assert (
        evaluate_gate1([f], damaged).findings[0].finding_state == FindingState.GATE1_NOT_VERIFIABLE
    )


def test_claim_guards_scope_and_stability():
    for relation, level in [("teilweise", 1), ("schraenkt_ein", 1), ("stuetzt", 3)]:
        link = TraceLink(candidate_id="x", level=level, base_type="Daten", relation=relation)
        assert resolve_status(["gedeckt"], [link], {"x": 1}) == "nicht_pruefbar"
    drafts = [
        (ClaimDraft(statement=text, claim_type="Ergebnis", quote="Gemeinsame Stelle", page=1), 1)
        for text in [
            "Umsatz stieg um 20",
            "Umsatz stieg um 40",
            "Umsatz stieg nicht um 20",
            "Umsatz stieg um 20",
        ]
    ]
    assert len(_deduplicate_claims(drafts)) == 3
    runs = iter([{"c": "gedeckt"}, {}, {}])

    async def operation():
        return next(runs)

    report = run(run_stability_check(operation, runs=3))
    assert (
        not report["all_stable"] and report["claims"]["c"]["consensus_status"] == "nicht_pruefbar"
    )

    async def slow():
        await asyncio.sleep(1)

    assert not run(run_stability_check(slow, runs=3, max_runtime_seconds=0.001))["all_stable"]


def test_break_and_term_drift_need_disjoint_locations():
    passage = dict(page=2, quote=THREAD_BREAK_DEFECT_PAGES[2].splitlines()[-1])
    p = ScriptedS2Provider(
        {
            "thread_map": {
                "thread_map": [
                    dict(chapter="Grundlagen", role="bruch", passages=[passage, passage])
                ],
                "term_drift": [dict(term="Sprung", passages=[passage, passage])],
            }
        }
    )
    ctx = m._ctx(p, THREAD_BREAK_DEFECT_PAGES)
    assert not run(roter_faden(ctx))[0] and not ctx.graph_edges
    # The call limit of the module is hard: at the limit no further call is sent.
    ctx.calls["s2.roter_faden"] = S2_AGENT_SPECS["s2.roter_faden"].max_calls_hint
    sent = len(p.calls)
    with pytest.raises(LLMError):
        run(roter_faden(ctx))
    assert len(p.calls) == sent


def test_negated_procedure_and_memo_without_real_alternatives():
    plan = {
        "status": "VALIDATED_PROPOSAL",
        "understanding": {
            "procedures": [
                dict(
                    id="int",
                    family="EXPERT_INTERVIEWS",
                    use="APPLIED",
                    evidence=[dict(page=2, quote="Experteninterviews")],
                )
            ]
        },
    }
    ctx = m._ctx(ScriptedS2Provider(), MENTIONED_ONLY_METHOD_PAGES)
    assert run(methoden_advocatus(ctx, plan, []))[1]["status"] == "NOT_RUN"
    pages = {
        **MENTIONED_ONLY_METHOD_PAGES,
        2: "2 Methodik\nWir führten sechs Experteninterviews durch.",
    }
    alt = dict(name="A", reason="Vergleich", question="Wie wäre der Vergleich?")
    p = ScriptedS2Provider(
        {
            "method_memo": {
                "alternatives": [
                    alt,
                    alt,
                    {**alt, "name": "B", "question": "Die Methode ist falsch."},
                ]
            }
        }
    )
    findings, report = run(methoden_advocatus(m._ctx(p, pages), plan, []))
    assert not findings and report["status"] == "PARTIAL"
    assert report["artifact"]["alternatives_status"] == "INCOMPLETE"


def test_profile_contract_and_freely_configured_threshold():
    assert set(get_args(MethodFamily)) == set(MethodRegistry().method_ids())
    with pytest.raises(ValueError):
        ExecutionLimits(s2_literature_recent_share_min=0.5)
    assert ExecutionLimits(
        s2_literature_recent_share_min=0.5,
        s2_literature_approved_by="synthetic",
        s2_literature_approved_at="2026-01-01",
    )
    check = next(iter(MethodRegistry().profiles.values())).checks[0].model_dump()
    del check["severity"]
    with pytest.raises(ValueError):
        MethodCheck.model_validate(check)


def test_numeric_context_and_prefix_total():
    for first, second in [("Januar", "Februar"), ("2024", "2025"), ("Einkauf", "Vertrieb")]:
        assert not entity_count_conflicts(
            {1: f"Im {first} waren es 120 Tickets.", 2: f"Im {second} waren es 150 Tickets."}
        )
    assert entity_count_conflicts(
        {
            1: "Wir untersuchten 120 Tickets.",
            2: "Wir untersuchten 121 Tickets.",
            3: "Wir untersuchten 150 Tickets.",
        }
    )
    assert not percent_sum_issues(
        {1: "Die Anteile sind insgesamt 100 %: 33,3 %, 33,3 % und 33,4 %."}
    )
    assert percent_sum_issues({1: "Die Anteile sind insgesamt 100 %: 33,3 %, 33,3 % und 39,4 %."})


def test_pair_matching_ignores_wording_but_not_status_or_unexpected_alarm():
    f = make_s2_finding(module="s2.claim_tracing", claim_tracing_status="ungedeckt")
    exp = MinimalPairExpectation(
        "x", f.module, True, "2.2", (4,), "CRITICISM", "ungedeckt", ("Kreuzvalidierung",)
    )
    assert match_pair_outcome(exp, [f])
    assert not match_pair_outcome(exp, [f.model_copy(update={"claim_tracing_status": "gedeckt"})])
    assert match_pair_outcome(MinimalPairExpectation("control", f.module, False, "1.1"), [f])


@pytest.mark.parametrize("defect", [True, False])
def test_interviews_without_coding_pair(defect):
    from tests.fixtures.s2_minimal_pairs import INTERVIEW_PAIR

    pages = dict(INTERVIEW_PAIR)
    if defect:
        pages[2] = pages[2].replace("mit einem Kodierleitfaden", "ohne Kodierung")
    reference = {"page": 2, "quote": "Wir führten sechs Interviews durch."}
    plan = {
        "status": "VALIDATED_PROPOSAL",
        "understanding": {
            "procedures": [
                dict(id="int", family="EXPERT_INTERVIEWS", use="APPLIED", evidence=[reference])
            ]
        },
    }
    quote = pages[2].split(". ")[-1]
    questions = (
        [
            dict(
                method_id="int",
                question="Wie bleibt die Auswertung ohne Kodierung nachvollziehbar?",
                rationale="Die Aussagen wurden nicht kodiert.",
                page=2,
                quote=quote,
            )
        ]
        if defect
        else []
    )
    alternatives = [
        dict(
            name="Inhaltsanalyse",
            reason="Transparenz",
            question="Wie könnten Kategorien entwickelt werden?",
        ),
        dict(
            name="Umfrage",
            reason="Vergleichbarkeit",
            question="Wie wären standardisierte Antworten vergleichbar?",
        ),
    ]
    provider = ScriptedS2Provider(
        {"method_memo": {"method_memo": questions, "alternatives": alternatives}}
    )
    findings, report = run(methoden_advocatus(m._ctx(provider, pages), plan, []))
    assert report["status"] == "COMPLETED"
    assert bool(report["artifact"]["pitfalls"]) == defect
    assert all(f.criterion_ids == ["2.2"] for f in findings)


@pytest.mark.parametrize("defect", [False, True])
def test_missing_support_and_unseen_question_pair(defect):
    from app.agents.s2.argumentation import claim_tracing

    from tests.fixtures.s2_minimal_pairs import DS_CLEAN_PAGES

    pages = dict(DS_CLEAN_PAGES)
    if defect:
        pages[5] = "5 Fazit\nDie Wiederkaufrate stieg im Pilotsegment durch Kundenrabatte."
    text = pages[5].splitlines()[-1]

    def trace(payload):
        selected = next(c for c in payload["claims"][0]["candidates"] if c["page"] == 3)
        return {
            "traces": [
                {
                    "claim_id": "c1",
                    "statuses": ["ungedeckt" if defect else "gedeckt"],
                    "links": []
                    if defect
                    else [dict(candidate_id=selected["id"], base_type="Daten", relation="stuetzt")],
                }
            ]
        }

    script = {
        "conclusion_claims": {
            "conclusion_claims": [dict(statement=text, claim_type="Ergebnis", page=5, quote=text)]
        },
        "traces": trace,
    }
    ctx = m._ctx(
        ScriptedS2Provider(script),
        pages,
        core=extract_research_core(make_pair_doc("pair-1", pages)),
    )
    findings, entries, report = run(claim_tracing(ctx))
    assert entries[0].status == ("ungedeckt" if defect else "gedeckt")
    assert len(findings) == int(defect)
    assert report["artifact"]["research_question_coverage"]["unchecked_indices"] == [0]


@pytest.mark.parametrize("defect", [True, False])
def test_term_shift_pair(defect):
    first = "Erfolg bedeutet hier eine höhere Wiederkaufrate."
    second = "Erfolg bedeutet hier einen höheren Umsatz." if defect else first
    pages = {1: "1 Grundlagen\n\n" + first, 2: "2 Ergebnisse\n\n" + second}
    drift = (
        [dict(term="Erfolg", passages=[dict(page=1, quote=first), dict(page=2, quote=second)])]
        if defect
        else []
    )
    script = {"thread_map": {"term_drift": drift, "thread_map": []}}
    findings, _ = run(roter_faden(m._ctx(ScriptedS2Provider(script), pages)))
    assert bool(findings) == defect


def test_local_source_is_checked_offline_and_bibliography_does_not_prove_engagement():
    from app.agents.s2.literature import gegenpositionen

    pages = dict(LITERATURE_DEFECT_PAGES)
    pages[4] += "\nKapoor, S. (2023): Critical Review. DOI: 10.1000/kapoor-2023."
    script = {
        "core_theses": {
            "core_theses": [
                dict(
                    thesis="Klinische Modelle",
                    page=3,
                    quote=pages[3].splitlines()[-1],
                    search_terms=["Leakage"],
                )
            ]
        }
    }
    cache = m._local_cache()
    ctx = m._ctx(ScriptedS2Provider(script), pages)
    findings, _ = run(gegenpositionen(ctx, cache))
    assert findings and findings[0].citation_ids
    assert not evaluate_gate1(
        findings, ctx.document, local_reference_ids=cache.verified_ids(findings)
    ).rejected_entries
    assert evaluate_gate1(findings, ctx.document).rejected_entries


def test_independent_planner_budget_and_negative_application_evidence():
    from tests.fixtures.semantic_planning import MENTION_ONLY, SemanticProvider
    from tests.unit.test_semantic_planning import review

    parent = CallBudget(2, 50)
    planner = CallBudget(1, 50, parent=parent)
    planner.reserve(10, 10)
    parent.reserve(10, 10)
    assert planner.calls == 1 and parent.calls == 2
    with pytest.raises(LLMError):
        planner.reserve(1, 1)
    findings, *_ = review(SemanticProvider(applied=True), text=MENTION_ONLY)
    plan = findings[0].provenance["adaptive_planning"]
    # W9: the unproven APPLIED claim is downgraded; the rest of the plan stays usable, but no
    # specialist and no method check is derived from a mere mention.
    assert plan["status"] == "VALIDATED_PROPOSAL" and not plan["proposals"]
    assert {p["use"] for p in plan["understanding"]["procedures"]} == {"UNCLEAR"}
    assert plan["context"]["unproven_applied_methods"] == ["comparison"]
    assert not any(item.supplemental for item in findings)


def test_statement_of_method_requires_an_action_and_evidence():
    from app.assessments.methods import procedure_evidence

    for quote in (
        "Die Interviews werden erwähnt.",
        "Wir planten eine Umfrage.",
        "Die Interviews sind geplant.",
        "Gruppenvergleich",
    ):
        assert not procedure_evidence(quote, quote)
    assert procedure_evidence("Die Daten wurden ausgewertet.", "Die Daten wurden ausgewertet.")


def test_shared_core_handles_same_page_conclusion_and_excludes_repeated_questions():
    text = "1 Zielsetzung\nEine Auswertung.\nHauptfrage: Welche Ergebnisse liegen vor?\n"
    text += "2 Fazit\nTeilfrage: Nachtrag?"
    core = extract_research_core(make_pair_doc("core", {1: text}))
    assert core.ziel[0].quote == "Eine Auswertung."
    assert len(core.hauptfragen) == 1 and not core.teilfragen
    core.hauptfragen[0].start = 0
    # A span that no longer matches its offsets is dropped and counted; the layer still runs.
    ctx = m._ctx(ScriptedS2Provider(), {1: text}, core=core)
    assert ctx.research_core_discarded == 1
    assert not ctx.research_core.hauptfragen
    assert ctx.research_core.ziel[0].quote == "Eine Auswertung."


def test_separate_provenance_fields_and_module_names():
    ctx = m._ctx(ScriptedS2Provider(), S2_PAGES)
    for extra in (
        {"scientific_relevance": "HIGH"},
        {"layer1_input": True},
        {"model_id": "invented"},
    ):
        with pytest.raises(ValueError):
            ctx.finding(
                "s2.staerken",
                "1.1",
                "STRENGTH",
                "Präzise Frage",
                "Ziel benannt",
                1,
                "Forschungsfrage",
                extra=extra,
            )
    with pytest.raises(ValueError, match="S2_CANNOT_ANSWER_S1"):
        make_s2_finding(question_id="2.3-K1")


def test_strengths_cover_four_blocks_and_no_free_score_or_hallucinated_location():
    rows = [
        (
            "1.1",
            1,
            "Forschungsfrage: Wie verbessert ein mehrstufiger Qualitätsfilter die",
            "Die Frage benennt den Prüfgegenstand.",
        ),
        (
            "2.2",
            2,
            "Die Erhebung nutzte eine Umfrage mit 40 Teilnehmenden.",
            "Die Stichprobengröße ist angegeben.",
        ),
        (
            "3.1",
            6,
            "Schmidt, B. (2023): Qualitätsfilter in der Praxis. Hamburg.",
            "Der bibliografische Eintrag nennt den Publikationsort.",
        ),
        (
            "4.1",
            3,
            "Die Genauigkeit des Filters betrug 91,5 % auf dem Testdatensatz.",
            "Die Prozentangabe benennt ihren Bezug.",
        ),
    ]
    strengths = [
        dict(
            criterion_id=c,
            page=p,
            quote=q,
            description=d,
            rationale="Ein konkreter Bezug steht im Zitat.",
        )
        for c, p, q, d in rows
    ]
    provider = ScriptedS2Provider({"strengths": {"strengths": strengths}})
    ctx = m._ctx(provider, S2_PAGES)
    findings, _ = run(staerken(ctx))
    assert {f.block_id for f in findings} == {1, 2, 3, 4}
    verified = evaluate_gate1(findings, ctx.document)
    assert len(verified.findings) == 4 and all(
        f.gate_route == "GATE_2AB" for f in verified.findings
    )


def test_three_level_claim_chain_and_announcements_and_exact_check_severity():
    from app.agents.s2.argumentation import claim_tracing

    # 1. Three-level claim chain (level 1 -> 2 -> 3) is accepted and ordered by level;
    #    gaps (e.g. 1 + 3 without 2) fall back conservatively to nicht_pruefbar.
    chain_pages = {
        1: "1 Einleitung\nForschungsfrage: Senkt das Verfahren die Fehlerquote?",
        2: "2 Methodik\nDatenbasis sind 200 dokumentierte Fehlerprotokolle aus dem Testlauf.",
        3: (
            "3 Auswertung\nDie Auswertung der 200 Fehlerprotokolle ergab eine "
            "Fehlerquote von 3,1 %."
        ),
        4: "4 Zwischenergebnis\nDamit sank die Fehlerquote im Testlauf von 8,4 % auf 3,1 %.",
        5: "5 Fazit\nDas Verfahren senkte die Fehlerquote im Testlauf deutlich auf 3,1 %.",
    }
    claim_quote = chain_pages[5].splitlines()[-1]

    def trace_three_levels(payload):
        cands = payload["claims"][0]["candidates"]
        assert len(cands) >= 3
        by_page = {c["page"]: c["id"] for c in cands}
        # Deliberately return levels out of order (3, 1, 2) to verify deterministic level sorting.
        return {
            "traces": [
                {
                    "claim_id": "c1",
                    "statuses": ["gedeckt"],
                    "links": [
                        {
                            "candidate_id": by_page[2],
                            "base_type": "Daten",
                            "level": 3,
                            "relation": "stuetzt",
                        },
                        {
                            "candidate_id": by_page[4],
                            "base_type": "Herleitung",
                            "level": 1,
                            "relation": "stuetzt",
                        },
                        {
                            "candidate_id": by_page[3],
                            "base_type": "Daten",
                            "level": 2,
                            "relation": "stuetzt",
                        },
                    ],
                }
            ],
            "research_question_coverage": [{"question_index": 0, "answered_by": ["c1"]}],
        }

    ct_provider = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    dict(statement=claim_quote, claim_type="Antwort", page=5, quote=claim_quote)
                ]
            },
            "traces": trace_three_levels,
        }
    )
    ct_ctx = m._ctx(
        ct_provider, chain_pages, core=extract_research_core(make_pair_doc("chain-1", chain_pages))
    )
    ct_findings, ct_entries, ct_meta = run(claim_tracing(ct_ctx))
    assert ct_meta["status"] == "COMPLETED"
    assert not ct_findings
    assert ct_entries[0].status == "gedeckt"
    assert [step["level"] for step in ct_entries[0].evidence_chain] == [1, 2, 3]
    assert len(ct_ctx.graph_edges) == 3

    gap_links = [
        TraceLink(candidate_id="a", level=1, base_type="Herleitung", relation="stuetzt"),
        TraceLink(candidate_id="b", level=3, base_type="Daten", relation="stuetzt"),
    ]
    assert resolve_status(["gedeckt"], gap_links, {"a": {}, "b": {}}) == "nicht_pruefbar"

    # 2. Roter Faden: redeemed ('ja') announcement creates no finding; unredeemed ('nein') does.
    ann_pages = {
        1: "1 Einleitung\n\nIn Kapitel 2 wird das Modell vorgestellt.",
        2: "2 Methodik\n\nIn Kapitel 3 folgt ein Kostenvergleich.",
        3: "3 Fazit\n\nDas Modell wurde beschrieben.",
    }
    ann_provider = ScriptedS2Provider(
        {
            "thread_map": {
                "thread_map": [],
                "announcements": [
                    dict(page=1, quote="In Kapitel 2 wird das Modell vorgestellt.", redeemed="ja"),
                    dict(page=2, quote="In Kapitel 3 folgt ein Kostenvergleich.", redeemed="nein"),
                ],
                "term_drift": [],
            }
        }
    )
    ann_findings, ann_meta = run(roter_faden(m._ctx(ann_provider, ann_pages)))
    assert ann_meta["status"] == "COMPLETED"
    assert len(ann_meta["artifact"]["announcements"]) == 2
    assert len(ann_findings) == 1
    assert ann_findings[0].criterion_ids == ["1.3"]
    assert ann_findings[0].page == 2

    # 3. Methoden-Advocatus never inherits a family's HIGH severity without an exact check_id;
    #    unknown check_id is discarded and degrades the agent to PARTIAL.
    pages = {
        1: "1 Einleitung\nForschungsfrage: Wie zuverlässig arbeitet das Modell?",
        2: "2 Methodik\nWir trainierten einen Random Forest auf 500 Datensätzen.",
    }
    method_quote = "Wir trainierten einen Random Forest auf 500 Datensätzen."
    plan = {
        "status": "VALIDATED_PROPOSAL",
        "understanding": {
            "procedures": [
                dict(
                    id="ml_1",
                    family="MACHINE_LEARNING",
                    use="APPLIED",
                    evidence=[dict(page=2, quote=method_quote)],
                )
            ]
        },
    }
    approved_checks = [
        {
            "profile": "MACHINE_LEARNING",
            "version": "approved.v1",
            "checks": [{"id": "data_leakage", "severity": "HIGH"}],
        }
    ]
    alts = [
        dict(name="Logistische Regression", reason="Baseline", question="Wie wirkt eine Baseline?"),
        dict(name="Gradient Boosting", reason="Vergleich", question="Wie wirkt Boosting?"),
    ]
    adv_provider = ScriptedS2Provider(
        {
            "method_memo": {
                "method_memo": [
                    dict(
                        method_id="ml_1",
                        check_id="",
                        question="Wie wurde die Stichprobe bereinigt?",
                        rationale="Offene Rückfrage ohne Check-Bindung.",
                        page=2,
                        quote=method_quote,
                    ),
                    dict(
                        method_id="ml_1",
                        check_id="nonexistent_check",
                        question="Wie wurde eine nicht definierte Regel geprüft?",
                        rationale="Unbekannte Check-ID darf nicht durchkommen.",
                        page=2,
                        quote=method_quote,
                    ),
                ],
                "alternatives": alts,
            }
        }
    )
    adv_findings, adv_meta = run(
        methoden_advocatus(
            m._ctx(adv_provider, pages),
            plan,
            approved_checks,
            profile_statuses={"MACHINE_LEARNING": "APPROVED"},
        )
    )
    assert adv_meta["status"] == "PARTIAL"
    pitfall_findings = [f for f in adv_findings if f.extra_provenance.get("memo_part") == "pitfall"]
    assert len(pitfall_findings) == 1
    # No approved check bound: no severity is shown (never a hidden "low" default).
    assert pitfall_findings[0].severity is None
    assert pitfall_findings[0].severity_source == "MODULE_DEFAULT"

    # 4. Sachliche Analyse records claim_map_available=False and claim_map_status when Claim-Tracing
    #    did not run (no conclusion section).
    no_fazit_pages = {
        1: "1 Einleitung\nForschungsfrage: Wie funktioniert die Prüfung?",
        2: "2 Methodik\nDie Analyse erfolgte anhand von 20 Fällen.",
    }
    sa_ctx = m._ctx(ScriptedS2Provider(), no_fazit_pages)

    async def no_plan():
        return None

    s2_run = run(run_s2_layer(sa_ctx, plan_provider=no_plan, cache=None, reference_year=2026))
    sa_report = next(r for r in s2_run.agents if r.module == "s2.sachliche_analyse")
    assert sa_report.coverage["claim_map_available"] is False
    assert sa_report.coverage["claim_map_status"] == "NOT_RUN"
