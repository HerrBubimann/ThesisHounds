"""AP 0 - AP 6 tests for Layer 2: Dummy agent, graph edges, stability, S4 methods, egress, pairs."""

from __future__ import annotations

import asyncio
from datetime import datetime

import pytest
from app.agents.adaptive_assessment import METHOD_CHECKS
from app.agents.s2 import (
    S2_AGENT_ORDER,
    S2_AGENT_SPECS,
    aggregate_claim_stability,
    dummy_agent,
    run_stability_check,
)
from app.agents.s2.argumentation import (
    CLAIM_TRACING,
    ROTER_FADEN,
    SACHLICHE_ANALYSE,
    claim_tracing,
    roter_faden,
    sachliche_analyse,
)
from app.agents.s2.common import CoreSpan, ResearchCoreInput, S2Context
from app.agents.s2.literature import (
    AKTUALITAET,
    GEGENPOSITIONEN,
    PFLICHTLITERATUR,
    gegenpositionen,
    literatur_aktualitaet,
    pflichtliteratur,
)
from app.agents.s2.method import METHODEN_ADVOCATUS, methoden_advocatus
from app.agents.s2.quality import (
    STAERKEN,
    ZAHLEN_KONSISTENZ,
    entity_count_conflicts,
    is_flattery_only,
    staerken,
    zahlen_konsistenz,
)
from app.assessments.catalog import ScientificCatalog
from app.assessments.evidence_graph import build_graph, enrich_graph_with_s2
from app.assessments.gate1 import evaluate_gate1
from app.assessments.methods import MethodRegistry
from app.config import Settings
from app.core.configuration import RuntimeConfig
from app.llm.errors import LLMError
from app.llm.gateway import CallBudget, LLMGateway
from app.main import create_app
from app.research.gateway import ResearchGateway, ResearchQuery
from app.research.provider_registry import LocalResearchCache, MetadataRecord
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.s2_fixtures import ScriptedS2Provider
from tests.fixtures.s2_minimal_pairs import (
    DS_CLEAN_PAGES,
    DS_ML_CLEAN_PAGES,
    DS_ML_LEAKAGE_PAGES,
    DS_OVEREXTENDED_PAGES,
    LITERATURE_CLEAN_PAGES,
    LITERATURE_DEFECT_PAGES,
    MENTIONED_ONLY_METHOD_PAGES,
    NUMBERS_CONFLICT_PAGES,
    NUMBERS_ROUNDING_CLEAN_PAGES,
    SILENT_ASSUMPTION_CLEAN_PAGES,
    SILENT_ASSUMPTION_DEFECT_PAGES,
    STRENGTH_GENUINE_PAGES,
    STRENGTH_WEAK_PAGES,
    THREAD_BREAK_CLEAN_PAGES,
    THREAD_BREAK_DEFECT_PAGES,
    WI_CLEAN_PAGES,
    WI_CONTRADICTED_PAGES,
    WI_MIXED_METHODS_PAGES,
    MinimalPairExpectation,
    evaluate_s2_minimal_pairs,
    make_pair_doc,
)


def _ctx(provider, pages: dict[int, str], *, case_id="pair-1", work_type="BA", core=None):
    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": provider}, config.policy)
    catalog = ScientificCatalog()
    return S2Context(
        gateway=gateway,
        model_id="qwen",
        document=make_pair_doc(case_id, pages),
        budget=CallBudget(30, 400000),
        catalog_criteria=frozenset(catalog.criteria),
        catalog_version=catalog.version,
        work_type=work_type,
        research_core=core,
    )


def _local_cache() -> LocalResearchCache:
    return LocalResearchCache(
        records=[
            MetadataRecord(
                provider="local_snapshot",
                provenance="synthetic:local_snapshot",
                title="Leakage in Data Mining: Formulation, Detection, and Avoidance",
                authors=["Kaufman, S."],
                year=2012,
                doi="10.1000/leakage-2012",
                snapshot_sha256="c" * 64,
                retrieved_at=datetime(2026, 1, 1),
            ),
            MetadataRecord(
                provider="local_snapshot",
                provenance="synthetic:local_snapshot",
                title="Critical Review of Leakage Pitfalls in Clinical ML Pipelines",
                authors=["Kapoor, S."],
                year=2023,
                doi="10.1000/kapoor-2023",
                abstract="Critical analysis of pitfalls and limitations in clinical ML claims.",
                snapshot_sha256="d" * 64,
                retrieved_at=datetime(2026, 1, 1),
            ),
        ]
    )


# ---------------------------------------------------------- AP 0: Dummy, Specs, Edges, Stability


def test_ap0_dummy_agent_specs_graph_edges_and_stability_A3_01_to_A3_07():
    # Every production agent + planner motor is declared with fixed module name (A3-01, A3-03).
    assert set(S2_AGENT_SPECS) == {m for m, _ in S2_AGENT_ORDER} | {"s2.methodik_planner"}
    assert S2_AGENT_SPECS[SACHLICHE_ANALYSE].depends_on == [CLAIM_TRACING]
    assert S2_AGENT_SPECS[METHODEN_ADVOCATUS].depends_on == ["s2.methodik_planner"]

    # Dummy reference agent produces verified S3RawFinding (valid through Gate 1) + INFERRED edge.
    provider = ScriptedS2Provider(
        {
            "items": {
                "items": [
                    {
                        "criterion_id": "2.3",
                        "description": "Synthetische Referenzbeobachtung aus dem Fazit.",
                        "rationale": "Testvorlage für AP 0.",
                        "page": 5,
                        "quote": (
                            "Das Modell sichert damit die konzernweite Kundenbindung nachhaltig "
                            "über alle Sparten."
                        ),
                        "linked_page": 3,
                        "linked_quote": (
                            "Im Pilotsegment stieg die Wiederkaufrate um 6,2 Prozentpunkte "
                            "gegenüber dem Vorquartal."
                        ),
                    }
                ]
            }
        }
    )
    ctx = _ctx(provider, DS_OVEREXTENDED_PAGES, case_id="dummy-case")
    findings, edges, meta = asyncio.run(dummy_agent(ctx))
    assert meta["status"] == "COMPLETED"
    assert len(findings) == 1 and findings[0].layer == "S2"
    assert len(edges) == 1 and edges[0].status == "INFERRED"

    # Findings validate cleanly through Gate 1 into UnifiedFinding(layer="S2").
    g1 = evaluate_gate1(findings, ctx.document)
    assert len(g1.findings) == 1 and g1.findings[0].layer == "S2"

    # S2 edges enrich EvidenceGraph immutably as INFERRED relations without mutating v1 (A3-07).
    v1 = build_graph(ctx.document)
    v2 = enrich_graph_with_s2(ctx.document, v1, edges)
    assert v2.id != v1.id
    assert len(v2.relations) == len(v1.relations) + 1
    new_rel = next(r for r in v2.relations if r.id not in {x.id for x in v1.relations})
    assert new_rel.status == "INFERRED" and new_rel.type == "SUPPORTS"

    # Stability aggregation (A3-06, A3-12): 2/3 -> STABLE, 1/1/1 -> UNSTABLE -> nicht_pruefbar.
    stable = aggregate_claim_stability(["ueberdehnt", "ueberdehnt", "gedeckt"])
    assert stable["stability"] == "STABLE" and stable["consensus_status"] == "ueberdehnt"
    unstable = aggregate_claim_stability(["gedeckt", "ueberdehnt", "widersprochen"])
    assert unstable["stability"] == "UNSTABLE" and unstable["consensus_status"] == "nicht_pruefbar"

    seq = iter([{"c1": "ueberdehnt"}, {"c1": "ueberdehnt"}, {"c1": "gedeckt"}])

    async def step():
        return next(seq)

    stab_report = asyncio.run(run_stability_check(step, runs=3))
    assert stab_report["executed_runs"] == 3 and stab_report["all_stable"] is True


# ------------------------------------------------------ AP 3: S4 Single Method List & Profiles


def test_ap3_s4_single_method_catalog_and_all_18_draft_profiles_have_severity_A3_20_to_A3_25(
    tmp_path,
):
    registry = MethodRegistry(CONFIG / "method_profiles")
    expected_methods = sorted(k for k in METHOD_CHECKS if k != "UNKNOWN")
    assert registry.method_ids() == expected_methods
    assert len(registry.profiles) == 18
    assert all(p.approval_status == "DRAFT" for p in registry.profiles.values())
    assert all(
        c.severity in {"HIGH", "MEDIUM", "LOW", "INFO"}
        for p in registry.profiles.values()
        for c in p.checks
    )

    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    with TestClient(app) as client:
        resp = client.get("/api/v1/assessments/methods")
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["schema_version"] == "method-catalog.v1"
        assert data["all_draft_unapproved"] is True
        assert [m["id"] for m in data["methods"]] == expected_methods


# -------------------------------------------------------- AP 5: External Egress Blocked Proof


def test_ap5_external_literature_gateway_remains_fail_closed_A3_34():
    gw = ResearchGateway()
    for classification in ("PUBLIC", "CONFIDENTIAL", "RESTRICTED"):
        with pytest.raises(LLMError) as exc:
            asyncio.run(
                gw.search(
                    ResearchQuery(
                        terms="data leakage machine learning",
                        classification=classification,
                        provider="openalex",
                    )
                )
            )
        assert exc.value.status_code == 403


# ---------------------------------------------------- AP 6: Minimal Pairs Across ALL 9 Agents


def test_ap6_all_nine_agents_minimal_pairs_precision_recall_and_zero_false_alarms():
    results: list[tuple[MinimalPairExpectation, list]] = []

    # 1a. Claim-Tracing DS: "konzernweite Kundenbindung" -> ueberdehnt vs clean -> gedeckt
    def _trace_with_status(target_status: str, relation: str = "schraenkt_ein"):
        def _fn(payload):
            traces = []
            for row in payload["claims"]:
                ids = [c["id"] for c in row["candidates"]]
                links = (
                    [{"candidate_id": ids[0], "base_type": "Daten", "relation": "stuetzt"}]
                    + (
                        [{"candidate_id": ids[-1], "base_type": "Daten", "relation": relation}]
                        if len(ids) > 1
                        else []
                    )
                    if ids
                    else []
                )
                traces.append(
                    {
                        "claim_id": row["claim_id"],
                        "statuses": [target_status],
                        "links": links,
                        "note": "Synthetisches Minimal-Pair.",
                    }
                )
            return {"traces": traces, "research_question_coverage": []}

        return _fn

    ds_def_prov = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": "Modell sichert konzernweite Kundenbindung über alle Sparten.",
                        "claim_type": "Verallgemeinerung",
                        "expression_strength": "stark",
                        "page": 5,
                        "quote": (
                            "Das Modell sichert damit die konzernweite Kundenbindung nachhaltig "
                            "über alle Sparten."
                        ),
                    }
                ]
            },
            "traces": _trace_with_status("ueberdehnt", "schraenkt_ein"),
        }
    )
    ds_def_ctx = _ctx(ds_def_prov, DS_OVEREXTENDED_PAGES, case_id="ct-ds-def")
    ds_f, ds_entries, _ = asyncio.run(claim_tracing(ds_def_ctx))
    assert ds_entries[0].status == "ueberdehnt"
    assert ds_def_ctx.graph_edges  # Graph edges emitted!
    results.append(
        (
            MinimalPairExpectation(
                "ct-ds-def", CLAIM_TRACING, True, "2.3", (5,), "QUESTION", "ueberdehnt"
            ),
            ds_f,
        )
    )

    ds_cln_prov = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": (
                            "Im Pilotsegment stieg die Wiederkaufrate um 6,2 Prozentpunkte."
                        ),
                        "claim_type": "Ergebnis",
                        "expression_strength": "vorsichtig",
                        "page": 5,
                        "quote": (
                            "Im untersuchten Pilotsegment stieg die Wiederkaufrate um 6,2 "
                            "Prozentpunkte, wobei eine Übertragung auf weitere Sparten noch offen "
                            "bleibt."
                        ),
                    }
                ]
            },
            "traces": _trace_with_status("gedeckt", "stuetzt"),
        }
    )
    ds_cln_f, ds_cln_entries, _ = asyncio.run(
        claim_tracing(_ctx(ds_cln_prov, DS_CLEAN_PAGES, case_id="ct-ds-clean"))
    )
    assert ds_cln_entries[0].status == "gedeckt"
    results.append((MinimalPairExpectation("ct-ds-clean", CLAIM_TRACING, False, "2.3"), ds_cln_f))

    # 1b. Claim-Tracing WI: "alle Abteilungen" -> widersprochen vs clean -> gedeckt
    wi_def_prov = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": "ERP-Einführung verkürzte Durchlaufzeit in allen Abteilungen.",
                        "claim_type": "Verallgemeinerung",
                        "expression_strength": "stark",
                        "page": 5,
                        "quote": (
                            "Die ERP-Einführung verkürzte die Durchlaufzeit in allen Abteilungen "
                            "signifikant."
                        ),
                    }
                ]
            },
            "traces": _trace_with_status("widersprochen", "widerspricht"),
        }
    )
    wi_f, wi_entries, _ = asyncio.run(
        claim_tracing(_ctx(wi_def_prov, WI_CONTRADICTED_PAGES, case_id="ct-wi-def"))
    )
    assert wi_entries[0].status == "widersprochen"
    results.append(
        (
            MinimalPairExpectation(
                "ct-wi-def", CLAIM_TRACING, True, "2.3", (5,), "CRITICISM", "widersprochen"
            ),
            wi_f,
        )
    )

    wi_cln_prov = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": (
                            "Im Einkauf sank die Durchlaufzeit, in der Logistik stieg sie."
                        ),
                        "claim_type": "Ergebnis",
                        "expression_strength": "vorsichtig",
                        "page": 5,
                        "quote": (
                            "Im Einkauf sank die Durchlaufzeit, während in der Logistik ein "
                            "Anstieg auftrat und Produktion sowie Vertrieb nicht erhoben wurden."
                        ),
                    }
                ]
            },
            "traces": _trace_with_status("gedeckt", "stuetzt"),
        }
    )
    wi_cln_f, _, _ = asyncio.run(
        claim_tracing(_ctx(wi_cln_prov, WI_CLEAN_PAGES, case_id="ct-wi-clean"))
    )
    results.append((MinimalPairExpectation("ct-wi-clean", CLAIM_TRACING, False, "2.3"), wi_cln_f))

    # 2. Sachliche Analyse: silent assumption defect vs clean + anti-duplicate check (A3-16)
    sa_def_prov = ScriptedS2Provider(
        {
            "weaknesses": {
                "weaknesses": [
                    {
                        "category": "STILLE_ANNAHME",
                        "criterion_id": "2.3",
                        "priority": 1,
                        "description": "Gleichsetzung von Ticketzahl und Zufriedenheit.",
                        "rationale": "Stille Kausalannahme ohne Konstruktvalidierung.",
                        "page": 2,
                        "quote": (
                            "Da hohe Ticketabschlusszahlen automatisch hohe Zufriedenheit "
                            "belegen, wurde auf eine direkte Befragung verzichtet."
                        ),
                    }
                ]
            }
        }
    )
    sa_f, _ = asyncio.run(
        sachliche_analyse(_ctx(sa_def_prov, SILENT_ASSUMPTION_DEFECT_PAGES, case_id="sa-def"), [])
    )
    results.append(
        (MinimalPairExpectation("sa-def", SACHLICHE_ANALYSE, True, "2.3", (2,), "CRITICISM"), sa_f)
    )
    sa_cln_f, _ = asyncio.run(
        sachliche_analyse(
            _ctx(
                ScriptedS2Provider({"weaknesses": {"weaknesses": []}}),
                SILENT_ASSUMPTION_CLEAN_PAGES,
            ),
            [],
        )
    )
    results.append((MinimalPairExpectation("sa-clean", SACHLICHE_ANALYSE, False, "2.3"), sa_cln_f))

    # 3. Roter Faden: built-in break (2 quotes) vs clean coherent thread
    rf_def_prov = ScriptedS2Provider(
        {
            "thread_map": {
                "thread_map": [
                    {
                        "chapter": "Grundlagen",
                        "role": "bruch",
                        "note": "Kryptowährungen ohne Bezug zur Lieferkettenresilienz.",
                        "passages": [
                            {
                                "page": 2,
                                "quote": (
                                    "Dieser Abschnitt fasst die Geschichte der Kryptowährungen "
                                    "seit 2009 zusammen."
                                ),
                            },
                            {
                                "page": 3,
                                "quote": (THREAD_BREAK_DEFECT_PAGES[3].splitlines()[-1]),
                            },
                        ],
                    }
                ]
            }
        }
    )
    rf_ctx = _ctx(rf_def_prov, THREAD_BREAK_DEFECT_PAGES, case_id="rf-def")
    rf_f, _ = asyncio.run(roter_faden(rf_ctx))
    assert any(e.relation_type == "CONTRADICTS" for e in rf_ctx.graph_edges)
    results.append(
        (MinimalPairExpectation("rf-def", ROTER_FADEN, True, "2.3", (2, 3), "CRITICISM"), rf_f)
    )

    rf_cln_prov = ScriptedS2Provider(
        {
            "thread_map": {
                "thread_map": [
                    {
                        "chapter": "Grundlagen",
                        "role": "traegt",
                        "passages": [
                            {"page": 2, "quote": THREAD_BREAK_CLEAN_PAGES[2].splitlines()[-1]}
                        ],
                    },
                    {
                        "chapter": "Ergebnisse",
                        "role": "traegt",
                        "passages": [
                            {"page": 3, "quote": THREAD_BREAK_CLEAN_PAGES[3].splitlines()[-1]}
                        ],
                    },
                ]
            }
        }
    )
    rf_cln_f, _ = asyncio.run(
        roter_faden(_ctx(rf_cln_prov, THREAD_BREAK_CLEAN_PAGES, case_id="rf-clean"))
    )
    results.append((MinimalPairExpectation("rf-clean", ROTER_FADEN, False, "2.3"), rf_cln_f))

    # 4. Methoden-Advocatus: DS ML leakage + WI Mixed Methods (APPLIED) vs mentioned-only control
    ml_plan = {
        "status": "VALIDATED_PROPOSAL",
        "understanding": {
            "procedures": [
                {
                    "id": "ml_rf",
                    "name": "Random Forest",
                    "family": "MACHINE_LEARNING",
                    "use": "APPLIED",
                    "evidence": [{"quote": "StandardScaler"}],
                }
            ]
        },
    }
    ml_prov = ScriptedS2Provider(
        {
            "method_memo": {
                "method_memo": [
                    {
                        "method_id": "ml_rf",
                        "check_id": "data_leakage",
                        "question": "Wurde der StandardScaler erst nach dem Split angepasst?",
                        "rationale": "Skalierung vor Split birgt Data-Leakage-Risiko.",
                        "page": 2,
                        "quote": (
                            "Zuerst wurde der gesamte Datensatz standardisiert (StandardScaler) "
                            "und anschließend im Verhältnis 80/20 in Trainings- und Testdaten "
                            "aufgeteilt."
                        ),
                    }
                ],
                "alternatives": [
                    {
                        "name": "Logistische Regression",
                        "reason": "Interpretierbare Baseline",
                        "question": "Wie schneidet eine lineare Baseline ab?",
                    },
                    {
                        "name": "Gradient Boosting",
                        "reason": "Vergleichsmodell für Tabellendaten",
                        "question": "Wurde ein zweites Baumverfahren verglichen?",
                    },
                ],
            }
        }
    )
    ml_core = ResearchCoreInput(
        hauptfragen=[
            CoreSpan(
                page=1,
                quote="Forschungsfrage: Wie genau sagt ein Random Forest Kundenabwanderung voraus?",
            )
        ]
    )
    ml_ctx = _ctx(ml_prov, DS_ML_LEAKAGE_PAGES, case_id="ma-ml", core=ml_core)
    ml_f, ml_meta = asyncio.run(
        methoden_advocatus(
            ml_ctx,
            ml_plan,
            [
                {
                    "profile": "MACHINE_LEARNING",
                    "checks": [{"id": "data_leakage", "severity": "HIGH"}],
                }
            ],
            profile_statuses={"MACHINE_LEARNING": "APPROVED"},
        )
    )
    assert ml_f[0].severity == "HIGH"
    assert any(e.relation_type == "USES" for e in ml_ctx.graph_edges)
    results.append(
        (MinimalPairExpectation("ma-ml", METHODEN_ADVOCATUS, True, "2.2", (2,), "QUESTION"), ml_f)
    )

    wi_plan = {
        "status": "VALIDATED_PROPOSAL",
        "understanding": {
            "procedures": [
                {
                    "id": "int",
                    "name": "Experteninterviews",
                    "family": "EXPERT_INTERVIEWS",
                    "use": "APPLIED",
                    "evidence": [{"quote": "sechs leitfadengestützte Experteninterviews"}],
                },
                {
                    "id": "nwa",
                    "name": "Nutzwertanalyse",
                    "family": "UTILITY_ANALYSIS",
                    "use": "APPLIED",
                    "evidence": [{"quote": "gewichtete Nutzwertanalyse"}],
                },
            ]
        },
    }
    wi_m_prov = ScriptedS2Provider(
        {
            "method_memo": {
                "method_memo": [
                    {
                        "method_id": "nwa",
                        "question": "Wie empfindlich reagiert das Ergebnis auf andere Gewichte?",
                        "rationale": "Nutzwertanalyse ohne Sensitivitätsprüfung.",
                        "page": 2,
                        "quote": (
                            "eine gewichtete Nutzwertanalyse für drei CRM-Alternativen erstellt."
                        ),
                    }
                ],
                "alternatives": [
                    {"name": "AHP", "reason": "Konsistenzprüfung", "question": "Warum kein AHP?"},
                    {
                        "name": "TCO",
                        "reason": "Monetärer Vergleich",
                        "question": "Warum keine TCO?",
                    },
                ],
            }
        }
    )
    wi_m_f, wi_m_meta = asyncio.run(
        methoden_advocatus(
            _ctx(wi_m_prov, WI_MIXED_METHODS_PAGES, case_id="ma-wi"),
            wi_plan,
            [],
            profile_statuses={"EXPERT_INTERVIEWS": "DRAFT", "UTILITY_ANALYSIS": "DRAFT"},
        )
    )
    assert wi_m_meta["artifact"]["mixed_methods_detected"] is True
    assert wi_m_meta["artifact"]["memo_format"] == "open_review_questions"
    assert wi_m_meta["artifact"]["unapproved_or_missing_profiles"] == [
        "EXPERT_INTERVIEWS",
        "UTILITY_ANALYSIS",
    ]
    results.append(
        (MinimalPairExpectation("ma-wi", METHODEN_ADVOCATUS, True, "2.2", (2,), "QUESTION"), wi_m_f)
    )

    # A3-22: non-APPLIED states (MENTIONED, PLANNED, PARTIAL, COMBINED, IMPLICIT, UNCLEAR)
    # never trigger Methoden-Advocatus.
    for non_applied in ("MENTIONED", "PLANNED", "PARTIAL", "COMBINED", "IMPLICIT", "UNCLEAR"):
        non_applied_plan = {
            "status": "VALIDATED_PROPOSAL",
            "understanding": {
                "procedures": [
                    {
                        "id": "int_only",
                        "name": "Experteninterviews",
                        "family": "EXPERT_INTERVIEWS",
                        "use": non_applied,
                        "evidence": [{"quote": "häufig Experteninterviews erwähnt"}],
                    }
                ]
            },
        }
        na_f, na_meta = asyncio.run(
            methoden_advocatus(
                _ctx(ScriptedS2Provider(), MENTIONED_ONLY_METHOD_PAGES), non_applied_plan, []
            )
        )
        assert na_f == [] and na_meta["status"] == "NOT_RUN", non_applied
    results.append((MinimalPairExpectation("ma-mentioned", METHODEN_ADVOCATUS, False, "2.2"), na_f))
    # A legitimate alternatives memo on the clean paper is not a pitfall.
    clean_provider = ScriptedS2Provider(
        {
            "method_memo": {
                "method_memo": [],
                "alternatives": ml_prov.script["method_memo"]["alternatives"],
            }
        }
    )
    clean_memo, meta = asyncio.run(
        methoden_advocatus(_ctx(clean_provider, DS_ML_CLEAN_PAGES), ml_plan, [])
    )
    assert meta["status"] == "COMPLETED" and clean_memo
    results.append(
        (
            MinimalPairExpectation("ma-clean", METHODEN_ADVOCATUS, False, "2.2"),
            [f for f in clean_memo if f.extra_provenance["memo_part"] == "pitfall"],
        )
    )

    # 5. Zahlen-Konsistenz: 87,4% vs 91,2% AND 120 vs 150 Tickets vs rounding-only control!
    z_def_f, _ = asyncio.run(
        zahlen_konsistenz(_ctx(ScriptedS2Provider(), NUMBERS_CONFLICT_PAGES, case_id="zk-def"))
    )
    checks_found = {f.extra_provenance["check"] for f in z_def_f}
    assert {"metric_conflict", "entity_count_conflict"} <= checks_found
    assert entity_count_conflicts(NUMBERS_CONFLICT_PAGES)
    results.append(
        (
            MinimalPairExpectation(
                "zk-def", ZAHLEN_KONSISTENZ, True, "2.3", (1, 2, 3), "CRITICISM"
            ),
            z_def_f,
        )
    )

    z_cln_f, _ = asyncio.run(
        zahlen_konsistenz(
            _ctx(ScriptedS2Provider(), NUMBERS_ROUNDING_CLEAN_PAGES, case_id="zk-clean")
        )
    )
    assert z_cln_f == []
    results.append((MinimalPairExpectation("zk-clean", ZAHLEN_KONSISTENZ, False, "2.3"), z_cln_f))

    # 6. Stärken: genuine evidenced strength vs flattery-only control (A3-28, A3-29)
    assert is_flattery_only("Sehr gute Arbeit.", "Gut gemacht.") is True
    st_def_prov = ScriptedS2Provider(
        {
            "strengths": {
                "strengths": [
                    {
                        "criterion_id": "2.2",
                        "description": (
                            "Strikte Trennung der Vorverarbeitung je zeitbasierter Falte "
                            "verhindert Data Leakage."
                        ),
                        "rationale": (
                            "Seed-Fixierung und Fold-Isolation sind nachvollziehbar belegt."
                        ),
                        "page": 2,
                        "quote": (
                            "Alle Vorverarbeitungsschritte wurden strikt innerhalb jeder "
                            "zeitbasierten Kreuzvalidierungsfalte getrennt angepasst und mit "
                            "fixiertem Seed dokumentiert."
                        ),
                    }
                ]
            }
        }
    )
    st_f, _ = asyncio.run(staerken(_ctx(st_def_prov, STRENGTH_GENUINE_PAGES, case_id="st-pos")))
    assert len(st_f) == 1 and st_f[0].kind == "STRENGTH"
    results.append(
        (MinimalPairExpectation("st-pos", STAERKEN, True, "2.2", (2,), "STRENGTH"), st_f)
    )

    st_flattery_prov = ScriptedS2Provider(
        {
            "strengths": {
                "strengths": [
                    {
                        "criterion_id": "2.2",
                        "description": "Sehr gute Arbeit.",
                        "rationale": "Alles sehr gut.",
                        "page": 2,
                        "quote": STRENGTH_WEAK_PAGES[2].splitlines()[-1],
                    }
                ]
            }
        }
    )
    st_cln_f, st_cln_meta = asyncio.run(
        staerken(_ctx(st_flattery_prov, STRENGTH_WEAK_PAGES, case_id="st-flat"))
    )
    assert st_cln_f == [] and st_cln_meta["artifact"]["rejected_flattery"] == 1
    results.append((MinimalPairExpectation("st-flat", STAERKEN, False, "2.2"), st_cln_f))

    # 7-9. Spur 4 Literatur: Pflichtliteratur, Aktualität (roles + classics), Gegenpositionen
    cache = _local_cache()
    pl_prov = ScriptedS2Provider(
        {
            "core_concepts": {
                "core_concepts": [
                    {
                        "concept": "Data Leakage",
                        "page": 1,
                        "quote": (
                            "Diese Arbeit untersucht Data Leakage in klinischen "
                            "Machine-Learning-Pipelines."
                        ),
                    }
                ]
            }
        }
    )
    pl_def_f, _ = asyncio.run(
        pflichtliteratur(_ctx(pl_prov, LITERATURE_DEFECT_PAGES, case_id="pl-def"), cache)
    )
    pl_cln_f, _ = asyncio.run(
        pflichtliteratur(
            _ctx(
                pl_prov,
                {**LITERATURE_DEFECT_PAGES, 4: LITERATURE_CLEAN_PAGES[4]},
                case_id="pl-clean",
            ),
            cache,
        )
    )
    results.append(
        (
            MinimalPairExpectation("pl-def", PFLICHTLITERATUR, True, "3.1", (1,), "QUESTION"),
            pl_def_f,
        )
    )
    results.append((MinimalPairExpectation("pl-clean", PFLICHTLITERATUR, False, "3.1"), pl_cln_f))

    ak_def_f, ak_def_meta = asyncio.run(
        literatur_aktualitaet(
            _ctx(ScriptedS2Provider(), LITERATURE_DEFECT_PAGES, case_id="ak-def"),
            None,
            reference_year=2026,
            recent_share_min=0.5,
        )
    )
    assert ak_def_meta["artifact"]["role_distribution"]
    assert ak_def_meta["artifact"]["strict_offline_notice"]
    ak_cln_f, ak_cln_meta = asyncio.run(
        literatur_aktualitaet(
            _ctx(
                ScriptedS2Provider(),
                {**LITERATURE_DEFECT_PAGES, 4: LITERATURE_CLEAN_PAGES[4]},
                case_id="ak-clean",
            ),
            None,
            reference_year=2026,
            recent_share_min=0.5,
        )
    )
    assert ak_cln_meta["artifact"][
        "classics_recognized"
    ]  # Popper (1959) recognized, never flagged!
    results.append(
        (MinimalPairExpectation("ak-def", AKTUALITAET, True, "3.1", (4,), "QUESTION"), ak_def_f)
    )
    results.append((MinimalPairExpectation("ak-clean", AKTUALITAET, False, "3.1"), ak_cln_f))

    gp_prov = ScriptedS2Provider(
        {
            "core_theses": {
                "core_theses": [
                    {
                        "thesis": "Klinische ML-Pipelines übertreffen ärztliche Diagnosen.",
                        "search_terms": ["Leakage", "Clinical"],
                        "page": 3,
                        "quote": (
                            "Klinische KI-Modelle übertreffen ärztliche Diagnosen in allen "
                            "Szenarien deutlich."
                        ),
                    }
                ]
            }
        }
    )
    gp_cln_prov = ScriptedS2Provider(
        {
            "core_theses": {
                "core_theses": [
                    {
                        "thesis": "Klinische ML-Pipelines bergen Reproduzierbarkeitsrisiken.",
                        "search_terms": ["Leakage", "Clinical"],
                        "page": 3,
                        "quote": (
                            "Nach Kapoor (2023) bestehen erhebliche Reproduzierbarkeitsrisiken."
                        ),
                    }
                ]
            }
        }
    )
    gp_def_f, _ = asyncio.run(
        gegenpositionen(_ctx(gp_prov, LITERATURE_DEFECT_PAGES, case_id="gp-def"), cache)
    )
    gp_cln_f, _ = asyncio.run(
        gegenpositionen(
            _ctx(
                gp_cln_prov,
                {**LITERATURE_DEFECT_PAGES, 3: LITERATURE_CLEAN_PAGES[3]},
                case_id="gp-clean",
            ),
            cache,
        )
    )
    results.append(
        (MinimalPairExpectation("gp-def", GEGENPOSITIONEN, True, "3.3", (3,), "QUESTION"), gp_def_f)
    )
    results.append((MinimalPairExpectation("gp-clean", GEGENPOSITIONEN, False, "3.3"), gp_cln_f))

    # Verify ALL 9 agents covered with Precision=1.0, Recall=1.0, False-Alarm-Rate=0.0 on Mocks!
    metrics = evaluate_s2_minimal_pairs(results, mocked=True)
    assert set(metrics["agents_covered"]) == {m for m, _ in S2_AGENT_ORDER}
    assert (metrics["tp"], metrics["tn"], metrics["fp"], metrics["fn"]) == (11, 11, 0, 0)
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["false_alarm_rate"] == 0.0
    assert metrics["mocked"] is True


def test_s2_audit_hardenings_quotes_roles_abbreviations_and_rules():
    """Verify regression guards from the S2 audit: ca./thousands/n=, role-aware freshness,
    tolerant S2 graph anchoring, tolerant method locate, BA claim cap prompt, Track 4 rule IDs,
    and frontend container isolation (zero backend app imports).
    """
    from pathlib import Path

    from app.agents.s2.common import S2GraphEdge
    from app.agents.s2.quality import entity_count_conflicts
    from app.assessments.evidence_graph import Entity
    from app.assessments.finding_interfaces import S3RawFinding
    from app.assessments.relevance_rules import assign_relevance

    # 1. Abbreviation-safe sentence splitter: "ca." must NOT split away from "120 Tickets"!
    assert (
        entity_count_conflicts(
            {
                2: "Es wurden ca. 120 Tickets ausgewertet.",
                5: "Insgesamt wurden 150 Tickets geprüft.",
            }
        )
        == []
    )
    assert (
        entity_count_conflicts(
            {
                2: "In Phase 1 wurden 120 Tickets bearbeitet.",
                4: "In Phase 2 wurden 150 Tickets bearbeitet.",
            }
        )
        == []
    )
    # German thousands separator & academic sample-size (n = ...) conflicts are caught.
    thousands = entity_count_conflicts(
        {
            2: "Im Korpus lagen 1.200 Datensätze vor.",
            5: "Insgesamt wurden 1.500 Datensätze analysiert.",
        }
    )
    assert len(thousands) == 1 and thousands[0]["entity"] == "datensaetze"
    sample_n = entity_count_conflicts(
        {
            2: "Die endgültige Stichprobe umfasst n = 120.",
            5: "Die Auswertung basierte auf n = 150.",
        }
    )
    assert len(sample_n) == 1 and sample_n[0]["entity"] == "stichprobe (n)"

    # 2. Role-aware literature freshness: classics/norms/methods never trigger outdated warning.
    classic_heavy_pages = {
        1: "1 Einleitung\n\nNach Neumaier (2025) steigen lokale Modelle stark an.",
        2: "2 Methodik\n\nDie Fallstudie folgt Yin (1994) und der Norm DIN ISO 27001 (2005).",
        3: (
            "Literaturverzeichnis\n\n"
            "Popper, K. (1959): Logik der Forschung Grundlagen.\n"
            "Yin, R. (1994): Case Study Research.\n"
            "DIN ISO 27001 (2005): Informationssicherheit.\n"
            "Neumaier, L. (2025): Lokale Sprachmodelle im Praxiseinsatz."
        ),
    }
    ak_f, ak_meta = asyncio.run(
        literatur_aktualitaet(
            _ctx(ScriptedS2Provider(), classic_heavy_pages, case_id="ak-role-aware"),
            None,
            reference_year=2026,
            recent_share_min=0.5,
        )
    )
    assert ak_meta["artifact"]["age_profile"]["share_last_10_years"] == 0.25
    assert ak_meta["artifact"]["dynamic_age_profile"]["share_last_10_years"] == 1.0
    assert ak_f == []  # 0 false alarms because classics/norms/methods are excluded!

    # 3. Tolerant PDF anchoring in enrich_graph_with_s2 & structural entity preference.
    pdf_pages = {
        1: "1 Einleitung\n\nDie Kunden-\nabwanderung wurde im Modell untersucht.",
        2: "2 Fazit\n\nDie „Ergebnisse“ zeigen stabile Effekte.",
    }
    pdf_doc = _ctx(ScriptedS2Provider(), pdf_pages, case_id="s2-graph-tolerant").document
    base_graph = build_graph(pdf_doc)
    # Simulate enrich_graph() adding a claim entity on the same span before enrich_graph_with_s2.
    first_span_id = base_graph.spans[0].id
    with_claim = base_graph.model_copy(
        update={
            "entities": [
                *base_graph.entities,
                Entity(
                    id="claim:synthetic_override_check",
                    type="CLAIM",
                    attributes={"statement": "synthetic"},
                    evidence_ids=[first_span_id],
                    provenance="test",
                ),
            ]
        }
    )
    edge = S2GraphEdge(
        edge_id="s2edge:norm1",
        module=CLAIM_TRACING,
        relation_type="SUPPORTS",
        from_page=1,
        from_quote="Die Kundenabwanderung wurde im Modell untersucht.",
        to_page=2,
        to_quote='Die "Ergebnisse" zeigen stabile Effekte.',
        provenance="s2-layer.v1:test",
    )
    enriched = enrich_graph_with_s2(pdf_doc, with_claim, [edge])
    added_rels = [r for r in enriched.relations if r.provenance == "s2-layer.v1:test"]
    assert len(added_rels) == 1
    assert added_rels[0].from_id.startswith("entity:")
    assert added_rels[0].to_id.startswith("entity:")

    # 4. Tolerant _locate() in methoden_advocatus handles PDF line-break hyphenation.
    ml_hyphen_pages = {
        1: "1 Einleitung\n\nForschungsfrage: Wie genau ist das Modell?",
        2: "2 Methodik\n\nDer Datensatz wurde zur Daten-\nbereinigung vorver-\narbeitet.",
    }
    hyphen_plan = {
        "status": "VALIDATED_PROPOSAL",
        "understanding": {
            "procedures": [
                {
                    "id": "ml1",
                    "name": "ML",
                    "family": "MACHINE_LEARNING",
                    "use": "APPLIED",
                    "evidence": [{"page": 2, "quote": "zur Datenbereinigung vorverarbeitet."}],
                }
            ]
        },
    }
    hyphen_prov = ScriptedS2Provider({"method_memo": {"method_memo": [], "alternatives": []}})
    _, hyphen_meta = asyncio.run(
        methoden_advocatus(
            _ctx(hyphen_prov, ml_hyphen_pages, case_id="ma-hyphen"),
            hyphen_plan,
            [],
            profile_statuses={"MACHINE_LEARNING": "DRAFT"},
        )
    )
    assert hyphen_meta["status"] == "PARTIAL" and hyphen_meta["reason"] == "INCOMPLETE_METHOD_MEMO"
    assert hyphen_meta["artifact"]["methods"][0]["family"] == "MACHINE_LEARNING"

    # 5. Claim-Tracing BA prompt carries work_type cap (15) & updated hybrid search provenance.
    ba_prov = ScriptedS2Provider(
        {
            "conclusion_claims": {
                "conclusion_claims": [
                    {
                        "statement": "Kundenbindung steigt konzernweit.",
                        "claim_type": "Verallgemeinerung",
                        "expression_strength": "stark",
                        "page": 5,
                        "quote": (
                            "Das Modell sichert damit die konzernweite Kundenbindung "
                            "nachhaltig über alle Sparten."
                        ),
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
                                "relation": "schraenkt_ein",
                            }
                        ],
                    }
                ],
                "research_question_coverage": [],
            },
        }
    )
    ba_ctx = _ctx(ba_prov, DS_OVEREXTENDED_PAGES, case_id="ct-ba-cap", work_type="BA")
    ba_findings, _, _ = asyncio.run(claim_tracing(ba_ctx))
    assert "Return at most 15 claims." in ba_prov.calls[0]["messages"][0]["content"]
    assert ba_findings[0].extra_provenance["search"] == "HYBRID_FTS5_KEYWORD_AND_LIMITATIONS"

    # 6. Track 4 QUESTION findings receive exact auditable Gate-1 rule IDs.
    for mod, expected_rule in (
        (PFLICHTLITERATUR, "R8_S2_LITERATUR_PFLICHT"),
        (AKTUALITAET, "R8_S2_LITERATUR_AKTUALITAET"),
        (GEGENPOSITIONEN, "R8_S2_LITERATUR_GEGENPOSITIONEN"),
    ):
        raw = S3RawFinding(
            finding_id=f"f-{mod}",
            case_id="c",
            layer="S2",
            module=mod,
            criterion_ids=["3.1"],
            kind="QUESTION",
            description="Test",
            rationale="Test",
            page=1,
            quote="Zitat",
        )
        decision = assign_relevance(raw)
        assert decision.relevance == "MEDIUM" and decision.rule_id == expected_rule

    # 7. Frontend container isolation: zero `from app` / `import app` in frontend/.
    frontend_root = Path(__file__).resolve().parents[2] / "frontend"
    offenders = [
        p.name
        for p in frontend_root.rglob("*.py")
        if "from app." in p.read_text(encoding="utf-8")
        or "import app." in p.read_text(encoding="utf-8")
    ]
    assert offenders == []
