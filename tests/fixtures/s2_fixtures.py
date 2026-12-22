"""Synthetic layer-2 fixtures and a scripted provider (no real theses, no personal data)."""

from __future__ import annotations

import json
from contextlib import contextmanager
from unittest.mock import patch

from app.config import Settings
from app.llm.providers.base import Completion
from app.main import create_app
from app.models.schemas import LocalModel
from app.services.document_store import Document
from fastapi.testclient import TestClient

from tests.fixtures import CONFIG
from tests.fixtures.assessments import BASE, AssessmentProvider, human_submission

STRENGTH_QUOTE = "Verbessert ein lokales Assistenzsystem die Nachvollziehbarkeit von Gutachten?"
WEAKNESS_QUOTE = "Es gab keine zufällige Zuteilung."
S2_KEYS = {
    "conclusion_claims",
    "traces",
    "chapter_notes",
    "weaknesses",
    "thread_map",
    "method_memo",
    "metric_contexts",
    "strengths",
    "core_concepts",
    "core_theses",
}

S2_PAGES: dict[int, str] = {
    1: (
        "1 Einleitung\n\n"
        "Forschungsfrage: Wie verbessert ein mehrstufiger Qualitätsfilter die "
        "Nachvollziehbarkeit synthetischer Gutachten? In Kapitel 4 wird gezeigt, dass "
        "der Filter Fehlbefunde reduziert."
    ),
    2: (
        "2 Methodik\n\n"
        "Die Erhebung nutzte eine Umfrage mit 40 Teilnehmenden. 30 von 40 Teilnehmenden "
        "(80,0 %) stimmten der Strukturierung zu. Die Anteile der Gruppen betragen 40 %, "
        "35 % und 20 %. Die Auswertung erfolgte ohne Kreuzvalidierung."
    ),
    3: (
        "3 Ergebnisse\n\n"
        "Der Qualitätsfilter reduzierte Fehlbefunde in der synthetischen Stichprobe deutlich. "
        "Die Genauigkeit des Filters betrug 91,5 % auf dem Testdatensatz."
    ),
    4: (
        "4 Limitationen\n\n"
        "Die Ergebnisse gelten ausschließlich für die synthetische Stichprobe; eine "
        "Übertragung auf andere Gutachten ist nicht geprüft."
    ),
    5: (
        "5 Fazit\n\n"
        "Der Qualitätsfilter reduziert Fehlbefunde in allen Gutachten zuverlässig. "
        "Unternehmen sollten den Filter sofort flächendeckend einführen."
    ),
    6: (
        "Literaturverzeichnis\n\n"
        "Müller, A. (2001): Synthetische Bewertungsverfahren. Berlin.\n"
        "Schmidt, B. (2023): Qualitätsfilter in der Praxis. Hamburg."
    ),
}


def make_s2_document(case_id: str = "case-s2", *, complete: bool = True) -> Document:
    return Document(
        document_id="synthetic-s2-doc",
        analysis_id=case_id,
        classification="PUBLIC",
        pages=dict(S2_PAGES),
        complete=complete,
        source_sha256="b" * 64,
    )


class ScriptedS2Provider:
    """Answers layer-2 schemas from a script keyed by the top-level schema property."""

    def __init__(self, script: dict[str, object] | None = None, *, fail: set[str] = frozenset()):
        self.script = script or {}
        self.fail = set(fail)
        self.calls: list[dict] = []

    async def discover(self):
        return [
            LocalModel(name=name, size=1, digest="MOCK")
            for name in ("qwen3:8b", "mistral:7b", "llama3.1:8b")
        ]

    async def resources(self):
        return {"loaded_models": []}

    async def health(self):
        return True

    async def capabilities(self, name):
        return {"capabilities": ["completion"], "mocked": True}

    async def complete(self, model, messages, output_schema, max_tokens, *, unload):
        props = list((output_schema or {}).get("properties", {}))
        self.calls.append({"model": model.id, "keys": props, "messages": messages})
        key = props[0] if props else ""
        if key in self.fail:
            return Completion(text='{"points": 100}', model=model.name)
        value = self.script.get(key, {})
        data = value(json.loads(messages[-1]["content"])) if callable(value) else value
        data = {k: [] for k in props} | dict(data)
        return Completion(
            text=json.dumps(data, ensure_ascii=False),
            model=model.name,
            input_tokens=10,
            output_tokens=10,
        )


class S2WorkflowProvider(AssessmentProvider):
    """Legacy reviewer answers from the base fixture; layer-2 and Gate-2 schemas scripted."""

    async def complete(self, model, messages, output_schema, max_tokens, *, unload):
        props = list(output_schema["properties"]) if output_schema else []
        if props and props[0] in S2_KEYS:
            self.contexts.append(messages)
            data = {key: [] for key in props}
            if props[0] == "strengths":
                data["strengths"] = [
                    {
                        "criterion_id": "1.1",
                        "description": "Klar formulierte Forschungsfrage.",
                        "rationale": "Synthetischer Testbefund.",
                        "page": 1,
                        "quote": STRENGTH_QUOTE,
                    }
                ]
            if props[0] == "weaknesses":
                data["weaknesses"] = [
                    {
                        "category": "STILLE_ANNAHME",
                        "priority": 1,
                        "description": "Zuteilung ohne Randomisierung.",
                        "rationale": "Synthetischer Testbefund.",
                        "page": 2,
                        "quote": WEAKNESS_QUOTE,
                    }
                ]
            return Completion(text=json.dumps(data), model=model.name, input_tokens=5)
        if "quote_supports_claim" in props:
            data = {"quote_supports_claim": "SUPPORTED", "rationale": "MOCK", "context_gap": ""}
            return Completion(text=json.dumps(data), model=model.name, input_tokens=5)
        if "counter_found" in props:
            data = {
                "counter_found": False,
                "verdict": "NO_COUNTER_FOUND",
                "rationale": "MOCK",
                "counter_page": None,
                "counter_quote": "",
                "addresses_s1_requirement": False,
            }
            return Completion(text=json.dumps(data), model=model.name, input_tokens=5)
        return await super().complete(model, messages, output_schema, max_tokens, unload=unload)


@contextmanager
def s2_assessment(tmp_path, *, enabled=True, human_first=False, release=True, provider=None):
    app = create_app(Settings(_env_file=None, config_dir=CONFIG, document_store_dir=tmp_path))
    active_provider = provider or S2WorkflowProvider()
    with patch("app.main.create_provider", return_value=active_provider), TestClient(app) as client:
        service = app.state.runtime.assessments
        service.config.limits = service.config.limits.model_copy(
            update={"enable_s2_agents": enabled}
        )
        key = client.post(
            BASE, json={"work_type": "PA1", "profile_confirmed": True, "profile_id": "pa1-example"}
        ).json()["id"]
        path = BASE + "/" + key
        if human_first:
            assert client.post(path + "/human-review", json=human_submission()).is_success
        client.post(path + "/ai-review")

        async def wait():
            await service.tasks[key]

        client.portal.call(wait)
        if release:
            if not human_first:
                client.post(path + "/human-review", json=human_submission())
            client.post(path + "/release", json={"confirmed": True})
        yield app, client, path, key, active_provider
