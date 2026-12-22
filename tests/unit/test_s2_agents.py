"""Layer 2 (Schicht 2, Phase 3c): agent guards, caps, offline rules and run isolation.

Synthetic text only; the scripted provider stands in for a local model.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest
from app.agents.s2 import S2_AGENT_ORDER, run_s2_layer
from app.agents.s2.argumentation import (
    STATUS_PRIORITY,
    TraceLink,
    claim_tracing,
    resolve_status,
    roter_faden,
    sachliche_analyse,
)
from app.agents.s2.common import CoreSpan, ResearchCoreInput, S2Context
from app.agents.s2.literature import age_profile, gegenpositionen, literatur_aktualitaet
from app.agents.s2.method import methoden_advocatus
from app.agents.s2.quality import percent_sum_issues, staerken, zahlen_konsistenz
from app.assessments.catalog import ScientificCatalog
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway
from app.research.citations import BibliographicEntry

from tests.fixtures import CONFIG
from tests.fixtures.s2_fixtures import S2_PAGES, ScriptedS2Provider, make_s2_document

FAZIT_CLAIM = "Der Qualitätsfilter reduziert Fehlbefunde in allen Gutachten zuverlässig."
RESULT_PASSAGE = (
    "Der Qualitätsfilter reduzierte Fehlbefunde in der synthetischen Stichprobe deutlich."
)
METHOD_PASSAGE = "Die Auswertung erfolgte ohne Kreuzvalidierung."


def make_ctx(provider, *, budget=None, research_core=None, document=None) -> S2Context:
    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)
    catalog = ScientificCatalog()
    return S2Context(
        gateway=gateway,
        model_id="qwen",
        document=document or make_s2_document(),
        budget=budget or CallBudget(30, 400000),
        catalog_criteria=frozenset(catalog.criteria),
        catalog_version=catalog.version,
        research_core=research_core,
    )


def run(coro):
    return asyncio.run(coro)


# ----------------------------------------------------------------------------- Claim-Tracing


def test_status_priority_and_evidence_guards():
    assert STATUS_PRIORITY[0] == "widersprochen" and STATUS_PRIORITY[-1] == "nicht_pruefbar"
    support = TraceLink(candidate_id="c1e1", base_type="Daten", relation="stuetzt")
    counter = TraceLink(candidate_id="c1e2", base_type="Daten", relation="widerspricht")
    literature = TraceLink(candidate_id="c1e1", base_type="Literatur", relation="stuetzt")
    candidates = {"c1e1": {}, "c1e2": {}}
    # Strict priority when several statuses hold.
    assert resolve_status(["gedeckt", "ueberdehnt"], [support], candidates) == "ueberdehnt"
    assert (
        resolve_status(["gedeckt", "widersprochen"], [support, counter], candidates)
        == "widersprochen"
    )
    # A contradiction needs a located counter passage; coverage needs a supporting link.
    assert resolve_status(["widersprochen"], [support], candidates) == "nicht_pruefbar"
    assert resolve_status(["gedeckt"], [], candidates) == "nicht_pruefbar"
    # nur_uebernommen requires literature-only support.
    assert resolve_status(["nur_uebernommen"], [support], candidates) == "nicht_pruefbar"
    assert resolve_status(["nur_uebernommen"], [literature], candidates) == "nur_uebernommen"
    # Failed search (no candidates) never becomes an absence finding.
    assert resolve_status(["ungedeckt", "neu_im_fazit"], [], {}) == "nicht_pruefbar"


def _trace(payload):
    traces = []
    for row in payload["claims"]:
        ids = [c["id"] for c in row["candidates"]]
        traces.append(
            {
                "claim_id": row["claim_id"],
                "statuses": ["gedeckt", "ueberdehnt"],
                "links": [
                    {"candidate_id": ids[0], "base_type": "Daten", "relation": "stuetzt"},
                    *(
                        [{"candidate_id": ids[1], "base_type": "Daten", "relation": "widerspricht"}]
                        if len(ids) > 1
                        else []
                    ),
                ],
                "note": "Synthetische Rückverfolgung.",
            }
        )
    return {"traces": traces, "research_question_coverage": []}


def test_claim_tracing_verifies_quotes_and_keeps_counter_passages_out_of_support():
    provider = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": "Filter reduziert Fehlbefunde in allen Gutachten.",
                        "claim_type": "Verallgemeinerung",
                        "expression_strength": "stark",
                        "page": 5,
                        "quote": FAZIT_CLAIM,
                    },
                    {  # hallucinated quote -> discarded
                        "statement": "Der Filter ist fehlerfrei.",
                        "claim_type": "Ergebnis",
                        "page": 5,
                        "quote": "Der Filter arbeitet vollständig fehlerfrei.",
                    },
                    {  # real quote, but not in the conclusion -> discarded
                        "statement": "Genauigkeit 91,5 %.",
                        "claim_type": "Ergebnis",
                        "page": 3,
                        "quote": "Die Genauigkeit des Filters betrug 91,5 % auf dem Testdatensatz.",
                    },
                ]
            },
            "traces": _trace,
        }
    )
    ctx = make_ctx(provider)
    findings, entries, info = run(claim_tracing(ctx))
    assert info["status"] == "COMPLETED"
    assert [e.claim_id for e in entries] == ["c1"]
    entry = entries[0]
    assert entry.page == 5 and entry.quote == FAZIT_CLAIM
    assert ctx.discarded["s2.claim_tracing"] == 2
    assert ctx.calls["s2.claim_tracing"] <= 3
    # The model did not name "widersprochen": a counter link alone never upgrades the status.
    # An explicit, verified counter passage outranks the proposed overextension.
    assert entry.status == "widersprochen"
    finding = findings[0]
    assert finding.layer == "S2" and finding.claim_tracing_status == entry.status
    assert entry.finding_id == finding.finding_id
    counters = finding.extra_provenance["counter_passages"]
    assert all(c not in finding.supporting_quotes for c in counters)
    assert finding.extra_provenance["human_input"] is False


def test_claim_tracing_without_conclusion_does_not_run():
    pages = {k: v for k, v in S2_PAGES.items() if k != 5}
    document = make_s2_document().model_copy(update={"pages": pages})
    provider = ScriptedS2Provider()
    findings, entries, info = run(claim_tracing(make_ctx(provider, document=document)))
    assert (findings, entries, info["status"]) == ([], [], "NOT_RUN")
    assert provider.calls == []


def test_research_question_coverage_uses_phase_2_3_core():
    core = ResearchCoreInput(
        hauptfragen=[
            CoreSpan(
                page=1,
                quote="Wie verbessert ein mehrstufiger Qualitätsfilter die Nachvollziehbarkeit "
                "synthetischer Gutachten?",
            )
        ]
    )
    provider = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": "Einführung empfohlen.",
                        "claim_type": "Empfehlung",
                        "page": 5,
                        "quote": "Unternehmen sollten den Filter sofort flächendeckend einführen.",
                    }
                ]
            },
            "traces": {
                "traces": [{"claim_id": "c1", "statuses": ["nicht_pruefbar"]}],
                "research_question_coverage": [{"question_index": 0, "answered_by": []}],
            },
        }
    )
    ctx = make_ctx(provider, research_core=core)
    findings, _, info = run(claim_tracing(ctx))
    assert ctx.research_core_view()["source"] == "PHASE_2_3_RESEARCH_CORE"
    assert info["artifact"]["research_question_coverage"]["open_indices"] == [0]
    assert any(f.kind == "QUESTION" and f.page == 1 for f in findings)


# ----------------------------------------------------------------------------- Analyse / Faden


def test_sachliche_analyse_caps_at_five_verified_weaknesses():
    weakness = {
        "category": "STILLE_ANNAHME",
        "description": "Annahme ohne Begründung.",
        "rationale": "Synthetisch.",
        "page": 2,
        "quote": METHOD_PASSAGE,
    }
    script = {
        "weaknesses": {
            "weaknesses": [
                {**weakness, "priority": (i % 5) + 1, "description": f"Lücke {i}"} for i in range(7)
            ]
            + [{**weakness, "priority": 1, "quote": "Nicht im Text."}]
        }
    }
    ctx = make_ctx(ScriptedS2Provider(script))
    findings, info = run(sachliche_analyse(ctx, []))
    assert len(findings) == 5
    assert {f.criterion_ids[0] for f in findings} == {"2.3"}
    assert all(f.kind == "CRITICISM" for f in findings)
    assert info["status"] == "COMPLETED"


def test_roter_faden_break_needs_two_verified_passages():
    script = {
        "thread_map": {
            "thread_map": [
                {
                    "chapter": "Ergebnisse",
                    "role": "bruch",
                    "passages": [{"page": 3, "quote": RESULT_PASSAGE}],
                },
                {
                    "chapter": "Fazit",
                    "role": "bruch",
                    "passages": [
                        {
                            "page": 4,
                            "quote": "Die Ergebnisse gelten ausschließlich für die "
                            "synthetische Stichprobe",
                        },
                        {"page": 5, "quote": FAZIT_CLAIM},
                    ],
                },
            ]
        }
    }
    findings, info = run(roter_faden(make_ctx(ScriptedS2Provider(script))))
    breaks = [f for f in findings if f.kind == "CRITICISM"]
    assert len(breaks) == 1 and breaks[0].page in {4, 5}
    assert len(breaks[0].supporting_quotes) >= 1
    roles = {row["chapter"]: row["role"] for row in info["artifact"]["fadenkarte"]}
    assert roles["Ergebnisse"] != "bruch"


# ----------------------------------------------------------------------------- Track 3


def test_zahlen_konsistenz_is_deterministic_decimal_without_model_call():
    provider = ScriptedS2Provider()
    ctx = make_ctx(provider)
    findings, info = run(zahlen_konsistenz(ctx))
    checks = {f.extra_provenance["check"] for f in findings}
    assert {"ratio", "percent_sum"} <= checks
    assert all(f.model_id == "deterministic" for f in findings)
    assert info["coverage"]["pixels_interpreted"] is False
    assert provider.calls == []


def test_percent_sum_uses_decimal_tolerance():
    issues = percent_sum_issues({1: "Die Anteile betragen 33,3 %, 33,3 % und 33,3 %."})
    assert issues == []
    issues = percent_sum_issues({1: "Die Anteile betragen 40 %, 35 % und 20 %."})
    assert issues and Decimal(issues[0]["sum"]) == Decimal(95)


def test_thousands_separator_and_single_share_raise_no_number_findings():
    """B2/W7: '12 von 1.000 (1,2 %)' is consistent and a single share is no distribution."""
    from app.assessments.gate1 import evaluate_gate1
    from app.validation.numeric_checks import (
        check_percentage_statements,
        verify_calculation_claim,
    )

    consistent = "Es nannten 12 von 1.000 Fällen (1,2 %) das Problem."
    wrong = "Es nannten 12 von 1.000 Fällen (12 %) das Problem."
    assert check_percentage_statements({1: consistent}) == []
    millions = "Es nannten 300 von 1.200.000 Personen (0,025 %)."
    assert check_percentage_statements({1: millions}) == []
    issue = check_percentage_statements({1: wrong})[0]
    assert issue["computed_percent"] == "1.20"
    assert any("mehrdeutig" in a for a in issue["alternatives"])
    ok, _, meta = verify_calculation_claim(
        "ratio_percent", ["12", "1.000"], "1.20", tolerance="0.05", source_text=wrong
    )
    assert ok and meta["operands_read"] == ["12", "1000"] and meta["ambiguous_number_format"]
    assert percent_sum_issues({1: "Der Anteil liegt insgesamt bei 85 %."}) == []
    assert percent_sum_issues({1: "Die Prozentanteile summieren sich auf 107 %."})

    pages = {
        1: "1 Einleitung\n\nForschungsfrage: Wie häufig tritt das Problem auf?",
        2: f"2 Ergebnisse\n\n{consistent} Der Anteil liegt insgesamt bei 85 %. {wrong}",
    }
    doc = make_s2_document("case-zk-b2").model_copy(update={"pages": pages})
    findings, _ = run(zahlen_konsistenz(make_ctx(ScriptedS2Provider(), document=doc)))
    assert not any(f.extra_provenance["check"] == "percent_sum" for f in findings)
    ratios = [f for f in findings if f.extra_provenance["check"] == "ratio"]
    assert len(ratios) == 1 and "(12 %" in ratios[0].quote
    assert "berechnet 1.20 %" in ratios[0].description
    g1 = evaluate_gate1(ratios, doc)
    assert not g1.rejected_entries
    assert g1.findings[0].provenance[0]["calculation_check"]["ok"] is True


def test_staerken_verifies_quotes_and_caps_per_block():
    strength = {"description": "Klare Frage.", "rationale": "Synthetisch.", "page": 1}
    quote = "Forschungsfrage: Wie verbessert ein mehrstufiger Qualitätsfilter die"
    script = {
        "strengths": {
            "strengths": [
                {**strength, "criterion_id": "1.1", "quote": quote},
                {**strength, "criterion_id": "1.2", "quote": quote},
                {**strength, "criterion_id": "1.3", "quote": quote},
                {**strength, "criterion_id": "2.2", "quote": "Erfundenes Zitat."},
            ]
        }
    }
    findings, _ = run(staerken(make_ctx(ScriptedS2Provider(script))))
    assert [f.criterion_ids[0] for f in findings] == ["1.1", "1.2"]
    assert all(f.kind == "STRENGTH" for f in findings)


# ----------------------------------------------------------------------------- Track 4


def test_literature_agents_offline_name_no_foreign_works_and_judge_no_age():
    provider = ScriptedS2Provider()
    ctx = make_ctx(provider)
    findings, info = run(gegenpositionen(ctx, None))
    assert findings == [] and info["status"] == "DISABLED"
    assert info["reason"] == "STRICT_OFFLINE_NO_LOCAL_LITERATURE_DB"
    assert provider.calls == []
    findings, info = run(
        literatur_aktualitaet(ctx, None, reference_year=2026, recent_share_min=None)
    )
    assert info["status"] == "COMPLETED"
    assert [(f.kind, f.model_id) for f in findings] == [("OBSERVATION", "deterministic")]
    profile = info["artifact"]["age_profile"]
    assert profile["with_year"] == 2 and profile["oldest"] == 2001
    assert profile["classics_flagged"] is False
    assert provider.calls == []


def test_age_profile_never_flags_classics():
    entries = [
        BibliographicEntry("a", 6, 0, 1, "Alt, C. (1959): Grundlagen.", None, None, None, None),
        BibliographicEntry("b", 6, 0, 1, "Neu, D. (2024): Aktuell.", None, None, 2024, None),
    ]
    profile = age_profile(entries, 2026)
    assert profile["oldest"] == 1959 and profile["share_last_10_years"] == 0.5
    assert profile["classics_flagged"] is False


# ----------------------------------------------------------------------------- Track 2


def test_methoden_advocatus_requires_validated_planner_diagnosis():
    provider = ScriptedS2Provider()
    ctx = make_ctx(provider)
    findings, info = run(methoden_advocatus(ctx, None, []))
    assert findings == [] and info["reason"] == "NO_VALIDATED_PLANNER_DIAGNOSIS"
    plan = {
        "status": "VALIDATED_PROPOSAL",
        "understanding": {
            "procedures": [
                {
                    "id": "survey",
                    "name": "Umfrage",
                    "family": "survey",
                    "use": "APPLIED",
                    "evidence": [{"quote": "Die Erhebung nutzte eine Umfrage"}],
                }
            ]
        },
    }
    provider.script["method_memo"] = {
        "method_memo": [
            {
                "method_id": "survey",
                "question": "Wie wurde die Stichprobe gezogen?",
                "rationale": "Synthetisch.",
                "page": 2,
                "quote": "Die Erhebung nutzte eine Umfrage mit 40 Teilnehmenden.",
            }
        ],
        "alternatives": [
            {"name": "Interview", "reason": "Tiefe", "question": "Warum keine Interviews?"},
            {"name": "Experiment", "reason": "Kausalität", "question": "Warum kein Test?"},
        ],
    }
    findings, info = run(methoden_advocatus(ctx, plan, []))
    assert info["status"] == "COMPLETED"
    assert [f.kind for f in findings] == ["QUESTION", "QUESTION"]
    assert all(f.criterion_ids == ["2.2"] for f in findings)


# ----------------------------------------------------------------------------- runner


def _no_plan():
    async def provide():
        return None

    return provide


def test_run_isolates_failures_and_reports_every_agent():
    provider = ScriptedS2Provider(fail={"weaknesses"})
    ctx = make_ctx(provider)
    result = run(run_s2_layer(ctx, plan_provider=_no_plan(), cache=None, reference_year=2026))
    reports = {r.module: r for r in result.agents}
    assert set(reports) == {m for m, _ in S2_AGENT_ORDER} | {"s2.methodik_planner"}
    assert reports["s2.sachliche_analyse"].status == "FAILED"
    assert reports["s2.sachliche_analyse"].reason.startswith("MODEL_")
    assert reports["s2.literatur_pflicht"].status == "COMPLETED"
    assert reports["s2.literatur_pflicht"].reason == "THESIS_INTERNAL_ONLY_NO_LOCAL_LITERATURE_DB"
    assert reports["s2.literatur_gegenpositionen"].status == "DISABLED"
    assert reports["s2.methoden_advocatus"].status == "NOT_RUN"
    assert reports["s2.methodik_planner"].status == "NOT_RUN"
    assert reports["s2.roter_faden"].status == "COMPLETED"
    assert result.status == "PARTIAL" and result.automatic_grade_effect is False
    assert all(f.layer == "S2" for f in result.findings)


def test_budget_exhaustion_is_not_run_not_failure():
    ctx = make_ctx(ScriptedS2Provider(), budget=CallBudget(1, 400000))
    result = run(run_s2_layer(ctx, plan_provider=_no_plan(), cache=None, reference_year=2026))
    statuses = {r.module: (r.status, r.reason) for r in result.agents}
    assert statuses["s2.sachliche_analyse"] == ("NOT_RUN", "BUDGET_EXHAUSTED")
    assert result.budget["used_model_calls"] == 1
    assert result.status == "PARTIAL"


def test_finding_outside_dhbw_catalog_is_rejected():
    ctx = make_ctx(ScriptedS2Provider())
    with pytest.raises(ValueError):
        ctx.finding("s2.staerken", "literature", "STRENGTH", "x", "y", 1, "z")


def test_policy_block_is_reported_as_not_run_not_failure():
    from app.agents.s2.runner import _failure
    from app.llm.errors import LLMError

    assert _failure(LLMError(403, "x")) == ("NOT_RUN", "POLICY_BLOCKED_CLASSIFICATION")
    assert _failure(LLMError(429, "x")) == ("NOT_RUN", "BUDGET_EXHAUSTED")
    assert _failure(TimeoutError())[0] == "FAILED"


def test_criterion_suggestion_is_display_only_by_category():
    from types import SimpleNamespace

    from app.assessments.quality_funnel import suggest_profile_criterion

    criteria = [
        SimpleNamespace(id="literature", category="content"),
        SimpleNamespace(id="methodology", category="methodology"),
        SimpleNamespace(id="structure", category="formal"),
    ]
    assert suggest_profile_criterion("2.2", criteria) == "methodology"
    assert suggest_profile_criterion("3.1", criteria) == "literature"
    # Argumentation is content, not form, unless the profile declares it elsewhere.
    assert suggest_profile_criterion("2.3", criteria) == "literature"
    assert suggest_profile_criterion("4.2", criteria) == "structure"
    assert suggest_profile_criterion("1.1", criteria) == "literature"
    assert suggest_profile_criterion("2.2", criteria[:1]) is None


def test_agent_report_provenance_timeout_parser_error_context_budget_and_zero_content_logging(
    caplog,
):
    import logging

    from app.agents.s2.common import S2_AGENT_SPECS
    from app.llm.errors import LLMError

    class BadJsonOrTimeoutProvider(ScriptedS2Provider):
        async def complete(self, model, messages, output_schema, max_tokens, *, unload):
            props = list((output_schema or {}).get("properties", {}))
            key = props[0] if props else ""
            if key == "weaknesses":
                await asyncio.sleep(0.2)
            if key == "thread_map":
                raise ValueError("malformed_json_payload")
            return await super().complete(model, messages, output_schema, max_tokens, unload=unload)

    caplog.set_level(logging.INFO, logger="app.agents.s2")
    ctx = make_ctx(BadJsonOrTimeoutProvider())
    result = run(
        run_s2_layer(
            ctx,
            plan_provider=_no_plan(),
            cache=None,
            reference_year=2026,
            agent_timeout_seconds=0.05,
        )
    )
    reports = {r.module: r for r in result.agents}
    # Timeout and parser errors are cleanly isolated with exact reason codes.
    assert reports["s2.sachliche_analyse"].status == "FAILED"
    assert reports["s2.sachliche_analyse"].reason == "AGENT_TIMEOUT"
    assert reports["s2.roter_faden"].status == "FAILED"
    assert reports["s2.roter_faden"].reason == "MODEL_OUTPUT_INVALID"
    # Every agent report carries prompt_version, model_id, and duration_seconds.
    for mod, rep in reports.items():
        assert rep.prompt_version == S2_AGENT_SPECS[mod].prompt_version
        assert rep.duration_seconds >= 0.0
    assert reports["s2.literatur_aktualitaet"].model_id == "deterministic"
    assert reports["s2.claim_tracing"].model_id == "qwen"

    # Zero-content structured logging: metadata logged, NEVER thesis quotes or text!
    log_text = "\n".join(r.getMessage() for r in caplog.records if r.name == "app.agents.s2")
    assert "s2_agent_run" in log_text
    assert FAZIT_CLAIM not in log_text
    assert METHOD_PASSAGE not in log_text

    # Context-budget overflow raises 422 S2_CONTEXT_EXCEEDED before dispatching a call.
    tiny_ctx = make_ctx(ScriptedS2Provider())
    with pytest.raises(LLMError) as exc:
        run(
            tiny_ctx.ask(
                "s2.staerken",
                "System",
                {"huge": "x" * 100_000},
                type(
                    "Tmp",
                    (),
                    {"model_json_schema": staticmethod(lambda: {"type": "object"})},
                ),
            )
        )
    assert exc.value.status_code == 422


def test_zahlen_konsistenz_canonical_v13_cases_and_gate1_calculation_check():
    from app.agents.s2.quality import entity_count_conflicts
    from app.assessments.gate1 import evaluate_gate1

    # Canonical v1.3 entity-count conflict with adjectives and compound noun.
    pages = {
        1: "1 Methodik\n\nIm Datensatz wurden 120 ausgewertete Kundenservice-Tickets analysiert.",
        2: (
            "2 Ergebnisse\n\n"
            "Insgesamt flossen 150 Tickets in die Bewertung ein. "
            "30 von 40 Teilnehmenden (80,0 %) stimmten zu. "
            "Die Prozentanteile in Abb. 4 betragen 42 %, 38 % und 27 % und "
            "summieren sich auf 107 %."
        ),
        3: "3 Fazit\n\nDie Prozentanteile in Abb. 5 summieren sich auf 107 %.",
    }
    conflicts = entity_count_conflicts(pages)
    assert len(conflicts) == 1 and conflicts[0]["entity"] == "tickets"

    # Year token followed by verb must NOT be confused with entity count.
    assert (
        entity_count_conflicts(
            {
                1: "Im Jahr 2024 wurden 120 Tickets ausgewertet.",
                2: "Insgesamt wurden 120 Tickets geprüft.",
            }
        )
        == []
    )

    doc = make_s2_document("case-zk-v13").model_copy(update={"pages": pages})
    ctx = make_ctx(ScriptedS2Provider(), document=doc)
    findings, _ = run(zahlen_konsistenz(ctx))
    checks = {f.extra_provenance["check"] for f in findings}
    assert {"ratio", "percent_sum", "entity_count_conflict"} <= checks
    assert any(e.relation_type == "CONTRADICTS" for e in ctx.graph_edges)

    # Ratio & percent_sum findings attach CalculationClaim that passes Gate 1 Decimal verification!
    ratio_f = next(f for f in findings if f.extra_provenance["check"] == "ratio")
    sum_f = next(
        f for f in findings if f.extra_provenance["check"] == "percent_sum" and f.calculation
    )
    assert ratio_f.calculation is not None and ratio_f.calculation.operation == "ratio_percent"
    assert sum_f.calculation is not None and sum_f.calculation.operation == "sum_percent"
    g1 = evaluate_gate1([ratio_f, sum_f], doc)
    assert len(g1.findings) == 2 and not g1.rejected_entries
    assert all(f.provenance[0]["calculation_check"]["ok"] is True for f in g1.findings)


def test_claim_tracing_limitations_checked_criteria_and_roter_faden_enhancements():
    from app.agents.s2.literature import pflichtliteratur
    from app.research.provider_registry import LocalResearchCache, MetadataRecord

    # 1. Claim-Tracing sets limitations_checked when limitations chapter exists even without link,
    #    and includes criterion 2.6/2.2 alongside primary 2.3.
    provider = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": "Filter reduziert Fehlbefunde in allen Gutachten.",
                        "claim_type": "Verallgemeinerung",
                        "expression_strength": "stark",
                        "page": 5,
                        "quote": FAZIT_CLAIM,
                    }
                ]
            },
            "traces": lambda p: {
                "traces": [
                    {
                        "claim_id": "c1",
                        "statuses": ["ueberdehnt"],
                        "links": [
                            {
                                "candidate_id": p["claims"][0]["candidates"][0]["id"],
                                "base_type": "Daten",
                                "relation": "stuetzt",
                            }
                        ],
                    }
                ],
                "research_question_coverage": [],
            },
        }
    )
    ctx = make_ctx(provider)
    findings, entries, _ = run(claim_tracing(ctx))
    assert entries[0].limitations_checked is True
    assert findings[0].criterion_ids[0] == "2.3"
    assert {"2.2", "2.3", "2.6"} <= set(findings[0].criterion_ids)

    # 2. Roter Faden accepts numbered chapter labels, enriches fadenkarte, emits term_drift edge.
    rf_script = {
        "thread_map": {
            "thread_map": [
                {
                    "chapter": "2 Methodik",
                    "role": "traegt",
                    "note": "Methodik stützt die Forschungsfrage.",
                    "passages": [{"page": 2, "quote": METHOD_PASSAGE}],
                }
            ],
            "announcements": [],
            "term_drift": [
                {
                    "term": "Qualitätsfilter",
                    "note": "Bedeutungsverschiebung zwischen Ergebnissen und Fazit.",
                    "passages": [
                        {"page": 3, "quote": RESULT_PASSAGE},
                        {"page": 5, "quote": FAZIT_CLAIM},
                    ],
                }
            ],
        }
    }
    rf_ctx = make_ctx(ScriptedS2Provider(rf_script))
    rf_findings, rf_info = run(roter_faden(rf_ctx))
    assert rf_info["artifact"]["fadenkarte"][0]["chapter"] == "Methodik"
    assert rf_info["artifact"]["fadenkarte"][0]["note"] == "Methodik stützt die Forschungsfrage."
    assert len(rf_info["artifact"]["fadenkarte"][0]["passages"]) == 1
    assert any(f.criterion_ids == ["2.1"] for f in rf_findings)
    assert any(
        e.relation_type == "CONTRADICTS" and "term_drift" in e.label for e in rf_ctx.graph_edges
    )

    # 3. Literature DB agents return NOT_RUN without calling LLM when sections are missing.
    from datetime import datetime

    empty_sections_doc = make_s2_document("case-no-sec").model_copy(
        update={"pages": {1: "Nur loser Text ohne Kapitelüberschriften."}}
    )
    lit_prov = ScriptedS2Provider()
    cache = LocalResearchCache(
        records=[
            MetadataRecord(
                provider="local_snapshot",
                provenance="synthetic:local_snapshot",
                title="Testwerk",
                authors=["Autor, A."],
                year=2024,
                doi="10.1000/test-2024",
                snapshot_sha256="e" * 64,
                retrieved_at=datetime(2026, 1, 1),
            )
        ]
    )
    lit_ctx = make_ctx(lit_prov, document=empty_sections_doc)
    pf_f, pf_info = run(pflichtliteratur(lit_ctx, cache))
    gp_f, gp_info = run(gegenpositionen(lit_ctx, cache))
    # Without a bibliography no hint is possible, so the agents stop before any model call.
    assert (pf_f, pf_info["status"], pf_info["reason"]) == ([], "NOT_RUN", "BIBLIOGRAPHY_UNCLEAR")
    assert (gp_f, gp_info["status"], gp_info["reason"]) == ([], "NOT_RUN", "BIBLIOGRAPHY_UNCLEAR")
    assert lit_prov.calls == []


# ----------------------------------------------------------------------------- hardening


def test_unexpected_agent_error_isolated_to_that_agent(monkeypatch):
    """A programming error (KeyError) in one agent never costs the other agents."""
    import app.agents.s2.runner as runner

    async def broken(ctx):
        raise KeyError("missing")

    monkeypatch.setattr(runner, "zahlen_konsistenz", broken)
    ctx = make_ctx(ScriptedS2Provider())
    result = run(run_s2_layer(ctx, plan_provider=_no_plan(), cache=None, reference_year=2026))
    reports = {r.module: r for r in result.agents}
    assert reports["s2.zahlen_konsistenz"].status == "FAILED"
    assert reports["s2.zahlen_konsistenz"].reason == "AGENT_INTERNAL_ERROR"
    assert reports["s2.roter_faden"].status == "COMPLETED"
    assert result.status == "PARTIAL"
    assert "missing" not in result.model_dump_json()


def test_finding_outside_the_module_criteria_is_rejected():
    ctx = make_ctx(ScriptedS2Provider())
    with pytest.raises(ValueError, match="outside the module criteria"):
        ctx.finding(
            "s2.zahlen_konsistenz",
            "3.1",
            "CRITICISM",
            "Synthetische Beschreibung.",
            "Synthetische Begründung.",
            None,
            "",
            claim_type="ABSENCE",
            deterministic=True,
        )


def test_planner_policy_block_is_reported_not_silent():
    findings, info = run(
        methoden_advocatus(
            make_ctx(ScriptedS2Provider()),
            {"status": "DISABLED", "reason": "POLICY_BLOCKED_CLASSIFICATION"},
            [],
        )
    )
    assert findings == []
    assert info == {"status": "NOT_RUN", "reason": "POLICY_BLOCKED_CLASSIFICATION"}


def test_failure_reasons_separate_model_output_contract_and_resources_V4():
    from app.agents.s2.runner import _failure
    from app.llm.errors import LLMError

    assert _failure(LLMError(429, "S2_MODULE_LIMIT")) == ("NOT_RUN", "MODULE_CALL_LIMIT")
    assert _failure(LLMError(429, "budget")) == ("NOT_RUN", "BUDGET_EXHAUSTED")
    assert _failure(ValueError("malformed_json_payload")) == ("FAILED", "MODEL_OUTPUT_INVALID")
    assert _failure(ValueError("UNVERIFIED_S2_EVIDENCE")) == (
        "FAILED",
        "AGENT_CONTRACT_VIOLATION",
    )
    assert _failure(ValueError("S2 finding outside the module criteria: x")) == (
        "FAILED",
        "AGENT_CONTRACT_VIOLATION",
    )
    assert _failure(OSError("disk")) == ("FAILED", "LOCAL_RESOURCE_ERROR")
    assert _failure(KeyError("bug")) == ("FAILED", "AGENT_INTERNAL_ERROR")


def test_planner_bug_never_costs_the_other_agents_and_logs_only_the_type_V4(caplog):
    import logging

    async def broken_plan():
        raise RuntimeError("SECRET_PLANNER_PAYLOAD")

    caplog.set_level(logging.INFO, logger="app.agents.s2")
    result = run(
        run_s2_layer(
            make_ctx(ScriptedS2Provider()),
            plan_provider=broken_plan,
            cache=None,
            reference_year=2026,
        )
    )
    reports = {r.module: r for r in result.agents}
    assert reports["s2.methodik_planner"].status == "NOT_RUN"
    assert reports["s2.methoden_advocatus"].reason == "NO_VALIDATED_PLANNER_DIAGNOSIS"
    assert reports["s2.zahlen_konsistenz"].status in {"COMPLETED", "PARTIAL"}
    assert "error_type=RuntimeError" in caplog.text
    assert "SECRET_PLANNER_PAYLOAD" not in caplog.text


def test_verify_cache_and_normalization_cache_keep_results_identical_V6():
    from app.validation.evidence_validator import check_evidence_tolerant

    ctx = make_ctx(ScriptedS2Provider())
    page, quote = 2, "Die  Auswertung erfolgte ohne\nKreuzvalidierung."
    first = ctx.verify("s2.staerken", page, quote)
    assert first is not None and ctx.verify("s2.staerken", page, quote) is first
    cache: dict = {}
    cases = ((page, quote), (3, quote), (page, "Erfunden ganz und gar"))
    for target_page, target_quote in cases:
        plain = check_evidence_tolerant(ctx.document, target_page, target_quote)
        cached = check_evidence_tolerant(
            ctx.document, target_page, target_quote, normalization_cache=cache
        )
        assert cached == plain
    assert cache  # misses normalized the pages once and reused them


def test_claim_map_says_why_a_claim_is_not_verifiable_V10():
    from app.agents.s2.argumentation import _status_reason

    link = TraceLink(candidate_id="k1", level=2, relation="stuetzt", base_type="Daten")

    def reason(**kw):
        values = dict(document_complete=True, trace_returned=True, links=[])
        return _status_reason("nicht_pruefbar", **{**values, **kw})

    assert (
        _status_reason(
            "gedeckt",
            document_complete=True,
            trace_returned=True,
            links=[],
        )
        == ""
    )
    assert reason(document_complete=False) == "EXTRACTION_INCOMPLETE"
    assert reason(searched=False) == "SEARCH_WITHOUT_HIT"
    assert reason(trace_returned=False) == "NO_TRACE_RETURNED"
    assert reason(links=[link]) == "TRACE_LEVEL_GAP"
    assert reason() == "SEARCH_UNCONFIRMED"


@pytest.mark.parametrize("version", ["text-structure.v1", "text-structure.v2"])
def test_bibliography_classification_is_traceable_across_pages(version):
    # PI-09 remains open. Even a prose prefix currently changes downstream selection.
    for prefix in ("Literatur zeigt Lücken.", "References are discussed.", "Literaturverzeichnis"):
        for count in (1, 7, 41):
            pages = {
                1: prefix + "\n\nErster Text.",
                2: "\n\n".join(f"Folgeabsatz {i}." for i in range(count)),
                3: "Anhang\n\nWeiterer Text.",
            }
            document = make_s2_document().model_copy(
                update={"pages": pages, "structure_version": version}
            )
            ctx = make_ctx(ScriptedS2Provider(), document=document)
            result = run(
                run_s2_layer(ctx, plan_provider=_no_plan(), cache=None, reference_year=2026)
            )
            spans = result.bibliography_spans
            assert len(spans) == count + 2
            assert [pages[s.page][s.start : s.end] for s in spans] == [
                prefix,
                "Erster Text.",
                *(f"Folgeabsatz {i}." for i in range(count)),
            ]
            assert {s.block_id for s in spans} == {
                b.id for b in ctx.structure.blocks if b.kind == "BIBLIOGRAPHY"
            }
