"""New topics in the conclusion, relevance by content, skeptic by importance, repeated judgement.

Synthetic text only; the scripted provider stands in for a local model.
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from app.agents.s2.argumentation import claim_tracing, sachliche_analyse
from app.assessments.contracts import FindingState
from app.assessments.gate1 import evaluate_gate1
from app.assessments.gate2 import review_order, run_gate2
from app.assessments.profile_registry import ProfileRegistry
from app.assessments.quality_funnel import suggest_profile_criterion
from app.assessments.research_core import CoreSpan, ResearchCoreInput
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway
from streamlit.testing.v1 import AppTest

from tests.fixtures import CONFIG
from tests.fixtures.p4_fixtures import (
    ScriptedP4Provider,
    make_funnel_document,
    make_s1_finding,
    make_s2_finding,
)
from tests.fixtures.s2_fixtures import S2_PAGES, ScriptedS2Provider, make_s2_document
from tests.unit.test_s2_agents import FAZIT_CLAIM, METHOD_PASSAGE, RESULT_PASSAGE, make_ctx

run = asyncio.run
NEW_TOPIC = "Künftig sollte eine Blockchain die Archivierung absichern."


def one_claim(quote, traces, *, pages=None, claim_type="Empfehlung", strength="mittel", **document):
    pages = {**S2_PAGES, 5: "5 Fazit\n\n" + quote, **(pages or {})}
    provider = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": quote,
                        "claim_type": claim_type,
                        "expression_strength": strength,
                        "page": 5,
                        "quote": quote,
                    }
                ]
            },
            "traces": traces,
        }
    )
    doc = make_s2_document(**document).model_copy(update={"pages": pages})
    return provider, make_ctx(provider, document=doc, budget=CallBudget(130, 1070000))


def answer(status, page=3, relation="stuetzt"):
    def traces(payload):
        row = payload["claims"][0]
        ids = [c["id"] for c in row["candidates"] if c["page"] == page]
        links = [{"candidate_id": i, "base_type": "Daten", "relation": relation} for i in ids[:1]]
        return {
            "traces": [{"claim_id": "c1", "statuses": [status], "links": links if page else []}]
        }

    return traces


# ----------------------------------------------------------------------------- new in conclusion


@pytest.mark.parametrize("model_status", ["nicht_pruefbar", "ungedeckt", "neu_im_fazit"])
def test_topic_that_never_occurs_before_is_new_in_the_conclusion(model_status):
    provider, ctx = one_claim(NEW_TOPIC, answer(model_status, page=0))
    findings, (entry,), _ = run(claim_tracing(ctx))
    assert entry.status == "neu_im_fazit" and entry.status_reason == ""
    assert entry.absent_terms == ["Blockchain", "Archivierung"]
    assert entry.stability == "DETERMINISTIC"
    # The model was told, and the finding says what was compared and what was not.
    sent = json.loads(provider.calls[-1]["messages"][-1]["content"])["claims"][0]
    assert sent["absent_terms"] == ["Blockchain", "Archivierung"]
    assert "Blockchain, Archivierung" in findings[0].rationale
    assert "Synonyme" in findings[0].rationale and findings[0].kind == "QUESTION"
    routed = evaluate_gate1(findings, ctx.document).findings[0]
    assert (routed.scientific_relevance, routed.gate_route) == ("HIGH", "GATE_2AB")


@pytest.mark.parametrize(
    "earlier",
    [
        "4 Exkurs\n\nEine Blockchain wird kurz erwähnt.",
        "4 Exkurs\n\nDer Blockchaineinsatz wird kurz erwähnt.",
        "4 Exkurs\n\nZur Block-\nchain fehlt eine Prüfung.",
    ],
)
def test_topic_mentioned_before_is_not_declared_new(earlier):
    _, ctx = one_claim(NEW_TOPIC, answer("nicht_pruefbar", page=0), pages={4: earlier})
    _, (entry,), _ = run(claim_tracing(ctx))
    assert entry.absent_terms == ["Archivierung"]
    assert entry.status == "nicht_pruefbar"


def test_new_topic_needs_a_complete_text_and_no_supporting_passage():
    _, ctx = one_claim(NEW_TOPIC, answer("nicht_pruefbar", page=0), complete=False)
    _, (entry,), _ = run(claim_tracing(ctx))
    assert (entry.status, entry.status_reason) == ("nicht_pruefbar", "EXTRACTION_INCOMPLETE")

    # The model found the topic under another name: its passage counts, not the word comparison.
    quote = "Künftig senkt der Prüfautomat Fehlbefunde zuverlässig."
    pages = {3: S2_PAGES[3].replace("Fehlbefunde", "fehlbewertungen senkte zuverlässig")}
    for page in (1, 5):
        pages[page] = S2_PAGES[page].replace("Fehlbefunde", "Fehler")
    pages[5] = "5 Fazit\n\n" + quote
    _, ctx = one_claim(quote, answer("teilweise_gedeckt", relation="teilweise"), pages=pages)
    _, (entry,), _ = run(claim_tracing(ctx))
    assert entry.absent_terms == ["Prüfautomat", "Fehlbefunde"]
    assert entry.status == "teilweise_gedeckt"


# ----------------------------------------------------------------------------- repeated judgement


def in_turn(*answers):
    seen = []

    def traces(payload):
        seen.append([c["id"] for c in payload["claims"][0]["candidates"]])
        return answers[len(seen) - 1](payload)

    return traces, seen


def test_two_of_three_runs_decide_and_bring_their_own_passages():
    traces, seen = in_turn(
        answer("gedeckt"), answer("ueberdehnt"), answer("ueberdehnt", relation="teilweise")
    )
    _, ctx = one_claim(FAZIT_CLAIM, traces, claim_type="Antwort")
    ctx.stability_runs = 3
    findings, (entry,), info = run(claim_tracing(ctx))
    assert entry.status == "ueberdehnt" and entry.stability == "STABLE"
    assert entry.observed_statuses == ["gedeckt", "ueberdehnt", "ueberdehnt"]
    assert info["artifact"]["stability"]["completed_runs"] == 3
    assert findings[0].claim_tracing_status == "ueberdehnt"
    # Temperature is 0 and the seed fixed: the repeated question must differ in its order.
    assert sorted(seen[0]) == sorted(seen[1]) == sorted(seen[2])
    assert len({tuple(ids) for ids in seen}) > 1


def test_disagreement_between_runs_stays_visible_as_an_open_question():
    traces, _ = in_turn(
        answer("gedeckt"), answer("ueberdehnt"), answer("widersprochen", relation="widerspricht")
    )
    _, ctx = one_claim(FAZIT_CLAIM, traces, claim_type="Antwort")
    ctx.stability_runs = 3
    findings, (entry,), info = run(claim_tracing(ctx))
    assert (entry.status, entry.stability) == ("nicht_pruefbar", "UNSTABLE")
    assert entry.status_reason == "UNSTABLE_ACROSS_RUNS"
    assert info["artifact"]["stability"]["unstable_claim_ids"] == ["c1"]
    assert findings[0].kind == "QUESTION" and "schwankt" in findings[0].description
    assert "widersprochen" in findings[0].description
    assert not evaluate_gate1(findings, ctx.document).rejected_entries


def test_extra_runs_never_take_the_calls_of_the_chapter_reading():
    provider, ctx = one_claim(FAZIT_CLAIM, answer("gedeckt"))
    ctx.stability_runs, ctx.budget = 3, CallBudget(10, 1070000)
    _, (entry,), info = run(claim_tracing(ctx))
    assert (entry.status, entry.stability) == ("gedeckt", "SINGLE_RUN")
    assert info["artifact"]["stability"] == {
        "requested_runs": 3,
        "completed_runs": 1,
        "unstable_claim_ids": [],
    }
    assert len(provider.calls) == 2


def test_invalid_answer_in_an_extra_run_changes_nothing():
    def invented(payload):
        link = {"candidate_id": "erfunden", "base_type": "Daten", "relation": "stuetzt"}
        return {"traces": [{"claim_id": "c1", "statuses": ["gedeckt"], "links": [link]}]}

    traces, _ = in_turn(answer("ueberdehnt"), invented)
    _, ctx = one_claim(FAZIT_CLAIM, traces)
    ctx.stability_runs = 3
    _, (entry,), _ = run(claim_tracing(ctx))
    assert (entry.status, entry.stability) == ("ueberdehnt", "SINGLE_RUN")


# ----------------------------------------------------------------------------- relevance by content


@pytest.mark.parametrize(
    ("claim_type", "strength", "relevance", "route"),
    [
        ("Antwort", "mittel", "HIGH", "GATE_2AB"),
        ("Verallgemeinerung", "vorsichtig", "HIGH", "GATE_2AB"),
        ("Bewertung", "stark", "HIGH", "GATE_2AB"),
        ("Bewertung", "mittel", "MEDIUM", "DIRECT_GATE_3"),
    ],
)
def test_overextended_main_results_reach_the_skeptic(claim_type, strength, relevance, route):
    _, ctx = one_claim(FAZIT_CLAIM, answer("ueberdehnt"), claim_type=claim_type, strength=strength)
    findings, _, _ = run(claim_tracing(ctx))
    checked = evaluate_gate1(findings, ctx.document).findings[0]
    assert (checked.scientific_relevance, checked.gate_route) == (relevance, route)


@pytest.mark.parametrize(
    ("page", "quote", "core", "relevance"),
    [
        (5, FAZIT_CLAIM, True, "HIGH"),  # conclusion
        (3, RESULT_PASSAGE, True, "HIGH"),  # shares its words with the research question
        (2, METHOD_PASSAGE, True, "MEDIUM"),  # a detail
        (2, METHOD_PASSAGE, False, "HIGH"),  # no research question: unknown stays careful
    ],
)
def test_weakness_relevance_follows_its_place_in_the_argument(page, quote, core, relevance):
    question = "Wie reduziert der Qualitätsfilter Fehlbefunde in der synthetischen Stichprobe?"
    pages = {**S2_PAGES, 1: "1 Einleitung\n\nForschungsfrage: " + question}
    weakness = {
        "category": "GEDANKENSPRUNG",
        "criterion_id": "2.3",
        # The model calls everything central; that never decides the relevance.
        "priority": 1,
        "description": "Zentrale Lücke.",
        "rationale": "Synthetisch.",
        "page": page,
        "quote": quote,
    }
    ctx = make_ctx(
        ScriptedS2Provider({"weaknesses": {"weaknesses": [weakness]}}),
        document=make_s2_document().model_copy(update={"pages": pages}),
        research_core=ResearchCoreInput(hauptfragen=[CoreSpan(page=1, quote=question)])
        if core
        else None,
    )
    findings, _ = run(sachliche_analyse(ctx, []))
    checked = evaluate_gate1(findings, ctx.document).findings[0]
    assert checked.scientific_relevance == relevance
    assert checked.relevance_rule_version == "relevance-rules.v3"


# ----------------------------------------------------------------------------- skeptic


def skeptic(findings, budget, **kwargs):
    config, provider = RuntimeConfig(CONFIG), ScriptedP4Provider()
    gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)
    document = make_funnel_document()
    gate1 = evaluate_gate1(findings, document)
    return provider, gate1, run(run_gate2(gate1, document, gateway, config, budget, **kwargs))


def legacy_strength(key, status="NOT_RUN"):
    return make_s1_finding(
        key,
        question_id="",
        is_core=None,
        is_exc=None,
        answer=None,
        kind="STRENGTH",
        description=f"Stärke {key}",
        extra_provenance={
            "source": "LEGACY_CRITERION_REVIEWER",
            "legacy_verification_status": status,
        },
    )


def test_small_budget_goes_to_the_important_findings_not_to_the_first_ones():
    findings = [
        legacy_strength("alt-1"),
        legacy_strength("alt-2"),
        make_s2_finding("kritik", description="Zentrale Lücke in der Auswertung."),
    ]
    _, _, result = skeptic(findings, CallBudget(2, 100000))
    states = {f.finding_id: f.finding_state for f in result.findings}
    assert states["kritik"] == FindingState.GATE2_VERIFIED
    assert states["alt-1"] == states["alt-2"] == FindingState.GATE2_UNAVAILABLE
    # Only the order of checking changes, not the order of the result.
    assert [f.finding_id for f in result.findings] == ["alt-1", "alt-2", "kritik"]


def test_modules_take_turns_within_one_relevance_level():
    findings = [
        *(make_s2_finding(f"a{i}", module="s2.roter_faden") for i in range(3)),
        make_s2_finding("b0"),
        make_s2_finding("mittel", module="s2.literatur_pflicht"),
    ]
    order = review_order(evaluate_gate1(findings, make_funnel_document()).findings)
    assert [f.finding_id for f in order] == ["a0", "b0", "a1", "a2", "mittel"]


def test_time_limit_reports_unchecked_findings_instead_of_failing():
    provider, _, result = skeptic([make_s2_finding("spät")], CallBudget(9, 90000), max_seconds=0)
    assert provider.calls == []
    assert result.findings[0].finding_state == FindingState.GATE2_UNAVAILABLE
    assert "Zeitlimit" in result.findings[0].certainty_reason


def test_refusal_by_the_old_counter_review_is_not_checked_twice():
    provider, _, result = skeptic([legacy_strength("alt", "CHALLENGED")], CallBudget(9, 90000))
    assert provider.calls == []
    assert result.findings[0].finding_state == FindingState.GATE2_CHALLENGED
    assert result.s2_gate_changes[0].reason_codes == ("PRIOR_COUNTER_REVIEW",)
    # An approval of the old check is no substitute: it saw the generator's rationale.
    provider, _, result = skeptic([legacy_strength("alt", "MODEL_SUPPORTED")], CallBudget(9, 90000))
    assert len(provider.calls) == 2


# ----------------------------------------------------------------------------- assignment


def test_argumentation_is_never_suggested_as_a_matter_of_form():
    plain = [
        SimpleNamespace(id="inhalt", category="content"),
        SimpleNamespace(id="form", category="formal"),
    ]
    assert suggest_profile_criterion("2.3", plain) == "inhalt"
    assert suggest_profile_criterion("4.2", plain) == "form"
    for profile in ProfileRegistry(CONFIG / "assessment_profiles").profiles.values():
        # Its text asks for the "argumentierende Aufbau".
        assert suggest_profile_criterion("2.3", profile.criteria) == "structure"
        assert suggest_profile_criterion("3.1", profile.criteria) == "literature"


def test_suggested_findings_are_selected_only_by_a_click():
    rows = [
        {"finding_id": f"f{i}", "criterion_ids": ["2.3"], "page": 1, "description": f"Befund {i}"}
        for i in range(2)
    ]
    s2_run = {
        "findings": rows,
        "adoptable_finding_ids": ["f0", "f1"],
        "suggested_criterion": {"f0": "structure"},
    }
    comparison = {
        "criteria": [{"criterion_id": "structure"}],
        "discussion": [{"question": "Frage", "answer": "Antwort"}],
        "decisions": [],
    }
    record = {
        "state": "OPEN",
        "profile": {"criteria": [{"id": "structure", "description": "Aufbau"}]},
    }
    ui = AppTest.from_string(
        "from frontend.assessment_review import render_decision_workspace\n"
        f"render_decision_workspace('/case', {record!r}, {comparison!r}, {s2_run!r})"
    ).run()
    assert not ui.exception

    def selection():
        return next(m for m in ui.multiselect if "Schicht-2" in m.label).value

    assert selection() == []
    next(b for b in ui.button if "vorgeschlagene" in b.label).click().run()
    assert not ui.exception and selection() == ["f0"]
