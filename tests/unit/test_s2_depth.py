"""Layer 2 reads whole theses: long documents, backward tracing, chapter reading, literature.

Synthetic text only; the scripted provider stands in for a local model.
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from app.agents.s2 import run_s2_layer
from app.agents.s2.argumentation import (
    _object_target,
    claim_tracing,
    roter_faden,
    sachliche_analyse,
)
from app.agents.s2.literature import literatur_aktualitaet, pflichtliteratur
from app.agents.s2.quality import percent_sum_issues
from app.assessments.gate1 import evaluate_gate1
from app.core.configuration import RuntimeConfig
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget

from tests.fixtures import CONFIG
from tests.fixtures.s2_fixtures import S2_PAGES, ScriptedS2Provider, make_s2_document
from tests.unit.test_s2_agents import FAZIT_CLAIM, make_ctx

run = asyncio.run
FILLER = "Die Auswertung der Daten beschreibt jedoch weitere Ergebnisse, Grenzen und Kontext. "


def link_first(payload):
    return {
        "traces": [
            {
                "claim_id": row["claim_id"],
                "statuses": ["gedeckt"],
                "links": [
                    {
                        "candidate_id": row["candidates"][0]["id"],
                        "base_type": "Daten",
                        "relation": "stuetzt",
                    }
                ],
            }
            for row in payload["claims"]
        ]
    }


# ----------------------------------------------------------------------------- reported bugs


def test_two_page_conclusion_keeps_its_claims_checkable():
    last = "Der Einsatz bleibt auf die synthetische Stichprobe begrenzt."
    pages = {
        **S2_PAGES,
        5: "5 Fazit\n\n" + FAZIT_CLAIM + "\n\n" + FILLER * 28,
        6: FILLER * 28 + "\n\n" + last,
        7: S2_PAGES[6],
    }

    def claims(payload):
        text = " ".join(payload["pages"].values())
        rows = [(FAZIT_CLAIM, 5), (last, 6)]
        return {
            "conclusion_claims": [
                {"statement": quote, "claim_type": "Ergebnis", "page": page, "quote": quote}
                for quote, page in rows
                if quote in text
            ]
        }

    provider = ScriptedS2Provider({"conclusion_claims": claims, "traces": link_first})
    document = make_s2_document().model_copy(update={"pages": pages})
    _, entries, info = run(claim_tracing(make_ctx(provider, document=document)))
    # Both ends of the conclusion were read; no claim is lost to "nicht_pruefbar".
    assert {e.page for e in entries} == {5, 6}
    assert {e.status for e in entries} == {"gedeckt"}
    assert info["coverage"]["complete"] is True


def test_subsections_belong_to_the_conclusion_but_limitations_stay_a_counter_check():
    pages = {
        1: "1 Einleitung\n\nWorum es geht.",
        2: "2 Fazit\n\nKurz.\n\n2.1 Kritische Würdigung\n\n" + FAZIT_CLAIM,
        3: "2.2 Limitationen\n\nNur eine Stichprobe.\n\n3 Glossar\n\nBegriffe.",
    }
    ctx = make_ctx(
        ScriptedS2Provider(), document=make_s2_document().model_copy(update={"pages": pages})
    )
    assert any(FAZIT_CLAIM in b.text for b in ctx.section_blocks("fazit"))
    assert {b.chapter for b in ctx.section_blocks("fazit")} == {"Fazit", "Kritische Würdigung"}
    assert {b.chapter for b in ctx.section_blocks("grenzen")} == {"Limitationen"}


@pytest.mark.parametrize(
    "sentence",
    [
        "Der Anteil der Nutzer stieg von 20 % auf 35 % und auf 52 %.",
        "Die Anteile sanken von 60 % über 40 % auf 25 %.",
        "Insgesamt erhöhte sich die Quote von 12 % auf 18 % und später 31 %.",
        "Der Anteil lag 2021 bei 20 %, 2022 bei 35 % und 2023 bei 52 %.",
        "Insgesamt nutzten 80 % E-Mail, 60 % Chat und 45 % Telefon (Mehrfachnennung möglich).",
    ],
)
def test_percentage_series_is_no_distribution(sentence):
    assert percent_sum_issues({1: sentence}) == []


@pytest.mark.parametrize(
    "sentence",
    [
        "Die Anteile der Gruppen betragen 40 %, 35 % und 20 %.",
        "Die Antworten verteilen sich auf 50 % Ja, 30 % Nein und 30 % Enthaltung.",
        "Zusammen ergeben 40 %, 35 % und 20 % die Stichprobe.",
        "Nach dem Anstieg summieren sich 60 %, 30 % und 20 % auf insgesamt 100 %.",
    ],
)
def test_wrong_distribution_is_still_reported(sentence):
    assert percent_sum_issues({1: sentence})


# ----------------------------------------------------------------------------- backward tracing

TRACE_CLAIM = "Das Verfahren senkte die Bearbeitungszeit im Testbetrieb deutlich."
TRACE_PAGES = {
    1: "1 Einleitung\n\nForschungsfrage: Wie wirkt das Verfahren auf die Bearbeitungszeit?",
    2: (
        "2 Methodik\n\nGrundlage bilden 200 Protokolle aus dem Zeiterfassungssystem. "
        "Das Vorgehen folgt der Fallstudienmethodik nach Berger (2019)."
    ),
    3: (
        "3 Ergebnisse\n\nDie Bearbeitungszeit sank im Testbetrieb, wie Tabelle 4 zeigt. "
        "Das Verfahren wirkte in allen Gruppen."
    ),
    4: "Tabelle 4: Mittelwerte vor und nach Einführung, 42 Minuten gegenüber 31 Minuten.",
    5: "5 Fazit\n\n" + TRACE_CLAIM,
    6: "Literaturverzeichnis\n\nBerger, T. (2019): Fallstudien planen. Bonn.",
}


def trace_context(traces, pages=TRACE_PAGES, **kwargs):
    provider = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": TRACE_CLAIM,
                        "claim_type": "Ergebnis",
                        "page": 5,
                        "quote": TRACE_CLAIM,
                    }
                ]
            },
            "traces": traces,
        }
    )
    document = make_s2_document().model_copy(update={"pages": pages})
    return provider, make_ctx(provider, document=document, **kwargs)


def link(candidate, base_type="Daten", relation="stuetzt"):
    return {"candidate_id": candidate["id"], "base_type": base_type, "relation": relation}


def test_claim_is_traced_back_to_the_table_and_to_the_source():
    rounds = []

    def traces(payload):
        row = payload["claims"][0]
        rounds.append(row)
        by_page = {c["page"]: c for c in row["candidates"]}
        if payload["round"] == 1:
            return {
                "traces": [
                    {
                        "claim_id": "c1",
                        "statuses": ["gedeckt"],
                        "links": [link(by_page[3], "Herleitung")],
                        "follow_up": [
                            {
                                "candidate_id": by_page[3]["id"],
                                "search_terms": "Protokolle Zeiterfassungssystem",
                            }
                        ],
                    }
                ]
            }
        # Round 2: Python brought the referenced table and the requested data basis.
        assert {2, 4} <= set(by_page)
        assert row["linked"][0]["level"] == 1
        return {
            "traces": [
                {
                    "claim_id": "c1",
                    "statuses": ["gedeckt"],
                    "links": [link(by_page[4]), link(by_page[2])],
                }
            ]
        }

    provider, ctx = trace_context(traces)
    _, entries, info = run(claim_tracing(ctx))
    entry = entries[0]
    assert info["status"] == "COMPLETED" and entry.status == "gedeckt"
    assert [step["level"] for step in entry.evidence_chain] == [1, 2, 2]
    assert entry.trace_rounds == 2
    assert entry.follow_up_searches == ["Protokolle Zeiterfassungssystem"]
    assert entry.origin_status == "LOCATED"
    places = {(o["kind"], o["page"]) for o in entry.origins}
    assert {("TABLE", 4), ("DATA_PASSAGE", 2), ("BIBLIOGRAPHY_ENTRY", 6)} == places
    assert any(e.relation_type == "CITES" and e.to_page == 6 for e in ctx.graph_edges)


def test_trace_without_data_or_source_says_so_and_stays_bounded():
    """A model that always asks for more is stopped after three rounds."""
    calls = []

    def traces(payload):
        calls.append(payload["round"])
        row = payload["claims"][0]
        first = row["candidates"][0]
        words = ["Einführung Grundlagen", "Gruppen Vergleich", "Verfahren Wirkung"]
        return {
            "traces": [
                {
                    "claim_id": "c1",
                    "statuses": ["teilweise_gedeckt"],
                    "links": [link(first, "Herleitung", "teilweise")],
                    "follow_up": [
                        {"candidate_id": first["id"], "search_terms": words[payload["round"] - 1]}
                    ],
                }
            ]
        }

    pages = {
        1: "1 Einleitung\n\nDie Einführung beschreibt Grundlagen der Verwaltung.",
        2: "2 Hauptteil\n\nDas Verfahren senkte die Bearbeitungszeit im Betrieb.",
        3: "3 Gruppen\n\nDer Vergleich der Gruppen folgt der Einschätzung im Team.",
        4: "4 Wirkung\n\nDie Wirkung ergibt sich aus der Einschätzung.",
        5: "5 Fazit\n\n" + TRACE_CLAIM,
    }
    _, ctx = trace_context(traces, pages)
    findings, entries, _ = run(claim_tracing(ctx))
    assert calls == [1, 2, 3]
    assert entries[0].origin_status == "NOT_LOCATED" and entries[0].origins == []
    assert "Daten oder Quelle wurden nicht lokalisiert" in findings[0].rationale


def test_invalid_follow_up_answer_keeps_the_first_round():
    def traces(payload):
        row = payload["claims"][0]
        candidate = next(iter(row["candidates"]))
        if payload["round"] > 1:
            candidate = {"id": "erfunden"}
        return {"traces": [{"claim_id": "c1", "statuses": ["gedeckt"], "links": [link(candidate)]}]}

    _, ctx = trace_context(traces)
    _, entries, info = run(claim_tracing(ctx))
    assert entries[0].status == "gedeckt" and entries[0].trace_rounds == 1
    assert (info["status"], info["reason"]) == ("PARTIAL", "FOLLOW_UP_INCOMPLETE")
    assert info["coverage"]["follow_up_incomplete_ids"] == ["c1"]


def test_table_directory_is_not_taken_for_the_table():
    pages = {**TRACE_PAGES, 7: "Tabelle 4: Mittelwerte vor und nach Einführung ........ 31"}
    pages[2], pages[7] = pages[7], pages[2]
    target = _object_target(trace_context({}, pages)[1], "Tabelle", "4", 3)
    assert target["page"] == 4
    assert _object_target(trace_context({}, pages)[1], "Tabelle", "44", 3) is None


# ----------------------------------------------------------------------------- chapter reading


def long_thesis(pages=60, line_breaks=False):
    """A bachelor thesis of normal length; one sentence sits in the middle of chapter 3."""
    text = {}
    for page in range(1, pages + 1):
        chapter = (page - 1) // 10 + 1
        title = f"{chapter} Kapitel {chapter}\n\n" if (page - 1) % 10 == 0 else ""
        body = "".join(f"Satz {page}-{i} beschreibt das synthetische Vorgehen. " for i in range(45))
        if page == 25:
            body = body[:1100] + HIDDEN + " " + body[1100:]
        text[page] = title + (body.replace(". ", ".\n") if line_breaks else body)
    text[1] = "1 Einleitung\n\nForschungsfrage: Wie wirkt das Vorgehen?\n\n" + text[1][14:]
    return make_s2_document().model_copy(update={"pages": text})


HIDDEN = "Wir setzen voraus, dass alle Befragten ehrlich antworten."


def reader(payload):
    page = next((p for p, text in payload["pages"].items() if HIDDEN in text), None)
    if page is None:
        return {}
    return {
        "chapter_notes": [
            {
                "kind": "offener_punkt",
                "category": "STILLE_ANNAHME",
                "criterion_id": "2.3",
                "priority": 1,
                "text": "Ehrliche Antworten werden vorausgesetzt.",
                "page": int(page),
                "quote": HIDDEN,
            }
        ]
    }


def merge_points(payload):
    return {
        "weaknesses": [
            {
                "category": p["category"],
                "criterion_id": p["criterion_id"],
                "priority": p["priority"],
                "description": p["description"],
                "rationale": "Synthetisch.",
                "evidence_ids": [p["id"]],
            }
            for p in payload["open_points"]
        ]
    }


@pytest.mark.parametrize("line_breaks", [False, True])
def test_every_page_is_read_once_and_a_point_in_the_middle_is_found(line_breaks):
    document = long_thesis(line_breaks=line_breaks)
    provider = ScriptedS2Provider({"chapter_notes": reader, "weaknesses": merge_points})
    limits = RuntimeConfig(CONFIG).limits
    ctx = make_ctx(
        provider,
        document=document,
        budget=CallBudget(limits.s2_max_model_calls, limits.s2_max_tokens),
    )
    findings, info = run(sachliche_analyse(ctx, []))
    assert [(f.page, f.quote) for f in findings] == [(25, HIDDEN)]
    assert info["coverage"]["complete"] is True and info["coverage"]["unread_parts"] == []
    sent: dict[int, str] = {}
    for call in provider.calls:
        if call["keys"][0] == "chapter_notes":
            for page, text in json.loads(call["messages"][-1]["content"])["pages"].items():
                sent[int(page)] = sent.get(int(page), "") + " " + text
    for page, text in document.pages.items():
        assert "".join(sent[page].split()) == "".join(text.split()), page
    # Roter Faden merges the same notes and reads nothing again.
    before = len(provider.calls)
    _, thread = run(roter_faden(ctx))
    assert [c["keys"][0] for c in provider.calls[before:]] == ["thread_map"]
    assert thread["coverage"]["complete"] is True


def test_small_budget_reports_unread_parts_and_leaves_calls_for_the_others():
    provider = ScriptedS2Provider({"chapter_notes": reader, "weaknesses": merge_points})
    ctx = make_ctx(provider, document=long_thesis(), budget=CallBudget(16, 740000))

    async def no_plan():
        return None

    result = run(run_s2_layer(ctx, plan_provider=no_plan, cache=None, reference_year=2026))
    reports = {r.module: r for r in result.agents}
    analysis = reports["s2.sachliche_analyse"]
    assert (analysis.status, analysis.reason) == ("PARTIAL", "CONTEXT_TRUNCATED")
    assert 0 < analysis.coverage["parts_read"] < analysis.coverage["parts_total"]
    assert analysis.coverage["unread_parts"]
    assert reports["s2.staerken"].reason != "BUDGET_EXHAUSTED"
    assert reports["s2.roter_faden"].reason != "BUDGET_EXHAUSTED"


def test_reading_stops_before_the_time_limit_and_the_next_agent_continues(monkeypatch):
    # Simulated clock: every model call takes ten seconds, independent of the machine's load.
    now = [0.0]
    clock = SimpleNamespace(monotonic=lambda: now[0])
    monkeypatch.setattr("app.agents.s2.common.time", clock)
    monkeypatch.setattr("app.agents.s2.runner.time", clock)

    class SlowProvider(ScriptedS2Provider):
        async def complete(self, *args, **kwargs):
            now[0] += 10
            return await super().complete(*args, **kwargs)

    provider = SlowProvider({"chapter_notes": reader, "weaknesses": merge_points})
    ctx = make_ctx(provider, document=long_thesis(20), budget=CallBudget(90, 740000))

    async def no_plan():
        return None

    result = run(
        run_s2_layer(
            ctx,
            plan_provider=no_plan,
            cache=None,
            reference_year=2026,
            agent_timeout_seconds=80,
        )
    )
    reports = {r.module: r for r in result.agents}
    analysis, thread = reports["s2.sachliche_analyse"], reports["s2.roter_faden"]
    assert analysis.status == "PARTIAL" and analysis.coverage["parts_read"] > 0
    assert thread.coverage["parts_read"] > analysis.coverage["parts_read"]


def test_unread_parts_never_turn_into_a_broken_announcement():
    announcement = "In Kapitel 2 folgt ein Kostenvergleich."
    script = {
        "thread_map": {
            "announcements": [{"page": 1, "quote": announcement, "redeemed": "nein"}],
        }
    }
    document = long_thesis(20)
    document.pages[1] += "\n" + announcement
    for calls, expected in ((90, "nein"), (12, "unklar")):
        ctx = make_ctx(
            ScriptedS2Provider(script), document=document, budget=CallBudget(calls, 740000)
        )
        findings, info = run(roter_faden(ctx))
        assert [a["redeemed"] for a in info["artifact"]["announcements"]] == [expected]
        assert bool(findings) == (expected == "nein")


def test_busy_model_queue_is_retried_and_costs_no_call(monkeypatch):
    provider = ScriptedS2Provider()
    ctx = make_ctx(provider)
    real, failures = ctx.gateway.complete, iter([True, True])

    async def busy(*args, **kwargs):
        if next(failures, False):
            raise LLMError(429, "MODEL_QUEUE_TIMEOUT")
        return await real(*args, **kwargs)

    monkeypatch.setattr(ctx.gateway, "complete", busy)
    _, info = run(sachliche_analyse(ctx, []))
    assert info["coverage"]["complete"] is True
    assert ctx.calls["s2.sachliche_analyse"] == len(provider.calls) == ctx.budget.calls


# ----------------------------------------------------------------------------- literature

LITERATURE_PAGES = {
    1: "1 Einleitung\n\nUntersucht wird, wie Akzeptanz und Automatisierung zusammenhängen.",
    2: (
        "2 Grundlagen\n\nAkzeptanz beschreibt die Bereitschaft zur Nutzung (Adler, 2021). "
        + FILLER * 6
        + "\n\nDer Grad der Automatisierung bestimmt den Ablauf im Betrieb."
    ),
    3: (
        "Literaturverzeichnis\n\n"
        "Adler, T. (2021): Nutzungsbereitschaft messen. Kiel.\n"
        "Brandt, U. (2009): Betriebliche Abläufe. Ulm.\n"
        "Portal Beispiel: Leitfaden, Zugriff am 03.02.2026."
    ),
}


def literature_context(concepts, pages=LITERATURE_PAGES):
    sentence = pages[1].splitlines()[-1]
    rows = [{"concept": c, "page": 1, "quote": sentence} for c in concepts]
    document = make_s2_document().model_copy(update={"pages": pages})
    return make_ctx(
        ScriptedS2Provider({"core_concepts": {"core_concepts": rows}}), document=document
    )


def test_core_concept_without_a_source_becomes_a_question_without_any_database():
    ctx = literature_context(["Akzeptanz", "Automatisierung", "Quantenrechner"])
    findings, info = run(pflichtliteratur(ctx, None))
    assert info["status"] == "COMPLETED"
    assert info["reason"] == "THESIS_INTERNAL_ONLY_NO_LOCAL_LITERATURE_DB"
    assert info["artifact"]["strict_offline_notice"]
    status = {c["concept"]: c["thesis_sources"]["status"] for c in info["artifact"]["concepts"]}
    assert status == {
        "Akzeptanz": "SOURCE_FOUND",
        "Automatisierung": "NO_SOURCE_FOUND",
        "Quantenrechner": "CONCEPT_NOT_FOUND_IN_TEXT",
    }
    assert [f.kind for f in findings] == ["QUESTION"]
    assert "Automatisierung" in findings[0].description
    assert findings[0].extra_provenance["human_question"] == "3.1-M1"
    assert not findings[0].citation_ids  # no foreign work is named or guessed


def test_unrecognized_citation_style_never_accuses_the_thesis():
    pages = {**LITERATURE_PAGES, 2: LITERATURE_PAGES[2].replace(" (Adler, 2021)", "¹")}
    findings, info = run(pflichtliteratur(literature_context(["Automatisierung"], pages), None))
    assert findings == [] and info["coverage"]["citations_recognized"] is False


def test_age_profile_is_reported_without_threshold_but_not_judged():
    ctx = literature_context([])
    findings, info = run(
        literatur_aktualitaet(ctx, None, reference_year=2026, recent_share_min=None)
    )
    assert info["artifact"]["threshold_active"] is False
    (finding,) = findings
    assert finding.kind == "OBSERVATION" and finding.severity is None
    # The access date 2026 is no publication year.
    assert "2 Einträge" in finding.description and "2009 bis 2021" in finding.description
    assert "50% höchstens zehn" in finding.description
    assert "veraltet" not in finding.description and "ohne Bewertung" in finding.rationale
    assert finding.quote.startswith("Brandt") and finding.model_id == "deterministic"
    assert not evaluate_gate1(findings, ctx.document).rejected_entries
