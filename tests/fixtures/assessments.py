"""Synthetic assessment responses, not claims about real model quality."""

import asyncio
import json
from contextlib import contextmanager
from unittest.mock import patch

from app.config import Settings
from app.llm.providers.base import Completion
from app.llm.providers.demo import S2_OUTPUT_SCHEMAS
from app.main import create_app
from app.services.document_store import SYNTHETIC_PAGES
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.providers import WorkflowProvider

BASE = "/api/v1/assessments"


class AssessmentProvider(WorkflowProvider):
    def __init__(self, *, fail=False, delay=0):
        super().__init__()
        self.contexts, self.fail, self.delay = [], fail, delay
        self.s2_calls = 0

    async def complete(self, model, messages, output_schema, max_tokens, *, unload):
        self.contexts.append(messages)
        await asyncio.sleep(self.delay)
        if self.fail:
            return Completion(text='{"points": 100}', model=model.name)
        if frozenset(output_schema["properties"]) in S2_OUTPUT_SCHEMAS:
            # Layer 2 runs automatically; the base fixture answers it honestly empty.
            self.s2_calls += 1
            data = {key: [] for key in output_schema["properties"]}
            return Completion(text=json.dumps(data), model=model.name, input_tokens=10)
        if "understanding" in output_schema["properties"]:
            data = {
                "understanding": {},
                "agents": [],
                "rationale": "MOCK: No semantic method inference.",
            }
        elif "verdict" in output_schema["properties"]:
            data = {"verdict": "SUPPORTED", "rationale": "MOCK: synthetic verification only."}
        elif "answer" in output_schema["properties"]:
            data = {"answer": "MOCK: Die Belege sind begrenzt; Gegenargumente sind zu prüfen."}
        else:
            data = {
                "judgment": "MIXED",
                "kind": "OPEN_QUESTION",
                "description": "AI_EMBARGO_MARKER",
                "rationale": "MOCK-Begründung",
                "page": 2,
                "quote": SYNTHETIC_PAGES[2],
                "uncertainty": "HIGH",
            }
        return Completion(
            text=json.dumps(data), model=model.name, input_tokens=100, output_tokens=50
        )


def human_submission():
    return {
        "release": True,
        "criteria": [
            {
                "criterion_id": key,
                "judgment": "MIXED",
                "observations": "HUMAN_PRIVATE_MARKER",
                "rationale": "Unabhängige menschliche Begründung",
            }
            for key in ["literature", "methodology", "structure"]
        ],
    }


@contextmanager
def assessment(tmp_path, *, release=True, ai_transform=None):
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    provider = AssessmentProvider()
    with patch("app.main.create_provider", return_value=provider), TestClient(app) as client:
        key = client.post(
            BASE, json={"work_type": "PA1", "profile_confirmed": True, "profile_id": "pa1-example"}
        ).json()["id"]
        path = BASE + "/" + key
        if ai_transform:
            service = app.state.runtime.assessments
            original = service.reviewer.review

            async def transformed(*args, **kwargs):
                findings = await original(*args, **kwargs)
                ai_transform(findings)
                return findings

            service.reviewer.review = transformed
        client.post(path + "/ai-review")

        async def wait():
            await app.state.runtime.assessments.tasks[key]

        client.portal.call(wait)
        if release:
            client.post(path + "/human-review", json=human_submission())
            client.post(path + "/release", json={"confirmed": True})
        yield app, client, path, key, provider
