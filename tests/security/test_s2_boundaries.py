"""Layer-2 boundaries: ACL, sealed snapshot, MANUAL_ONLY and the honest demo provider."""

from __future__ import annotations

import asyncio

from app.agents.s2 import run_s2_layer
from app.agents.s2.common import S2Context
from app.assessments.catalog import ScientificCatalog
from app.config import Settings
from app.core.configuration import RuntimeConfig
from app.llm.gateway import CallBudget, LLMGateway
from app.llm.providers.demo import DemoProvider
from app.main import create_app
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.assessments import BASE, human_submission
from tests.fixtures.s2_fixtures import make_s2_document, s2_assessment


def test_s2_results_are_sealed_and_acl_scoped(tmp_path):
    with s2_assessment(tmp_path, release=False) as (app, client, path, key, _):
        service = app.state.runtime.assessments
        assert service.records[key].s2_results["findings"]
        # Tampering with sealed layer-2 results blocks release (integrity failure).
        assert client.post(path + "/human-review", json=human_submission()).is_success
        service.records[key].s2_results["automatic_grade_effect"] = True
        assert client.post(path + "/release", json={"confirmed": True}).status_code == 409
        assert not service.records[key].ai_released
        service.access.assignments[key] = frozenset({"other-reviewer"})
        assert client.get(path + "/s2-results").status_code == 404


def test_manual_only_never_exposes_s2_results(tmp_path):
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    with TestClient(app) as client:
        service = app.state.runtime.assessments
        service.config.limits = service.config.limits.model_copy(update={"enable_s2_agents": True})
        key = client.post(
            BASE,
            json={
                "work_type": "PA1",
                "profile_id": "pa1-example",
                "profile_confirmed": True,
                "mode": "MANUAL_ONLY",
            },
        ).json()["id"]
        path = BASE + "/" + key
        assert client.post(path + "/human-review", json=human_submission()).is_success
        assert client.post(path + "/ai-review").status_code in {403, 409}
        assert client.get(path + "/s2-results").status_code == 409
        assert service.records[key].s2_results == {}


def test_demo_provider_answers_s2_schemas_empty_never_inventing_content():
    config = RuntimeConfig(CONFIG)
    gateway = LLMGateway(config.models, {"ollama": DemoProvider()}, config.policy)
    catalog = ScientificCatalog()
    ctx = S2Context(
        gateway=gateway,
        model_id="qwen",
        document=make_s2_document(),
        budget=CallBudget(30, 400000),
        catalog_criteria=frozenset(catalog.criteria),
        catalog_version=catalog.version,
    )

    async def no_plan():
        return None

    result = asyncio.run(run_s2_layer(ctx, plan_provider=no_plan, cache=None, reference_year=2026))
    assert result.status == "COMPLETED"
    assert all(f.model_id == "deterministic" for f in result.findings)
    assert result.model_calls >= 4

    # AP 0 reference dummy_agent also runs cleanly against DemoProvider without inventing content.
    from app.agents.s2 import dummy_agent

    d_findings, d_edges, d_meta = asyncio.run(dummy_agent(ctx))
    assert d_meta["status"] == "COMPLETED"
    assert d_findings == [] and d_edges == []
