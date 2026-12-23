"""Deterministic, in-process DEVELOPMENT provider. No sockets, files or telemetry."""

import json

from app.llm.errors import LLMError
from app.llm.providers.base import Completion
from app.models.schemas import LocalModel
from app.services.document_store import SYNTHETIC_PAGES

# Exact top-level property sets of the layer-2 output schemas (app.agents.s2). Matching whole
# sets keeps reviewer schemas that merely share a key (e.g. "strengths") on their own branch.
S2_OUTPUT_SCHEMAS = frozenset(
    {
        frozenset({"conclusion_claims"}),
        frozenset({"traces", "research_question_coverage"}),
        frozenset({"chapter_notes"}),
        frozenset({"weaknesses"}),
        frozenset({"thread_map", "announcements", "term_drift"}),
        frozenset({"method_memo", "alternatives"}),
        frozenset({"metric_contexts"}),
        frozenset({"strengths"}),
        frozenset({"core_concepts"}),
        frozenset({"core_theses"}),
        frozenset({"items"}),
    }
)


class DemoProvider:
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
        if output_schema is None:
            return Completion(text="MOCK: synthetischer Verbindungstest.", model=model.name)
        properties = output_schema["properties"]
        payload = json.loads(messages[-1]["content"])
        if "answers" in properties:
            data = {
                "answers": [
                    {
                        "question_id": q["question_id"],
                        "result": "unklar",
                        "reasoning": "MOCK: keine fachliche Bewertung.",
                    }
                    for q in payload["questions"]
                ]
            }
        elif "result" in properties and "quote" in properties:
            data = {"result": "unklar", "reasoning": "MOCK: keine fachliche Bewertung."}
        elif "terms" in properties:
            data = {"terms": []}
        elif "verdicts" in properties:
            # S1 gate 2a: never confirms a strength in mock mode.
            data = {
                "verdicts": [
                    {"question_id": i["question_id"], "verdict": "PARTIAL", "reasoning": "MOCK"}
                    for i in payload["items"]
                ]
            }
        elif "items" in properties and "pages" in payload and "items" in payload:
            # S1 gate 2b: no counter-evidence search in mock mode. Checked before the layer-2
            # sets because the S2 dummy agent's schema is also exactly {"items"}.
            data = {
                "items": [
                    {"question_id": i["question_id"], "counter_evidence": "nein"}
                    for i in payload["items"]
                ]
            }
        elif "entries" in properties:
            data = {"entries": []}  # S1 source types: every entry stays UNKLAR
        elif "hauptfragen" in properties and "abgrenzung" in properties:
            # S1 phase 2.3 research_core: empty in mock mode (no fabricated interpretation).
            data = {
                "problem": [],
                "ziel": [],
                "hauptfragen": [],
                "teilfragen": [],
                "abgrenzung": [],
            }
        elif frozenset(properties) in S2_OUTPUT_SCHEMAS:
            # Layer-2 agents: honest empty result, never invented thesis content.
            data = {key: [] for key in properties}
        elif "understanding" in properties:
            data = {
                "understanding": {},
                "agents": [],
                "rationale": "MOCK: Keine semantische Analyse oder fachliche Aussage.",
            }
        elif "observations" in properties:
            data = {
                "observations": [
                    {
                        "criterion_id": c["id"],
                        "observation": {
                            "judgment": "MIXED",
                            "kind": "OPEN_QUESTION",
                            "description": "MOCK: Beobachtung.",
                            "rationale": "MOCK: keine fachliche Bewertung.",
                            "page": 1,
                            "quote": SYNTHETIC_PAGES[1],
                            "uncertainty": "UNKNOWN",
                        },
                    }
                    for c in payload["criteria"]
                ]
            }
        elif "tasks" in properties:
            data = {
                "tasks": [
                    {"supervisor": c, "task": "Synthetische Prüfung", "depends_on": []}
                    for c in ("content", "methodology")
                ]
            }
        elif "agents" in properties:
            data = {
                "agents": [
                    {
                        "agent_id": payload["category"] + "_demo",
                        "name": "MOCK Spezialist",
                        "description": "Synthetische Demonstration",
                        "task": "Prüfe ausschließlich das synthetische Beispieldokument.",
                        "category": payload["category"],
                        "model_id": payload["suggested_model_id"],
                        "supervisor_id": payload["supervisor_id"],
                    }
                ]
            }
        elif "findings" in properties:
            data = {
                "findings": [
                    {
                        "category": payload["category"],
                        "statement": "MOCK: synthetischer Befund.",
                        "kind": "STRENGTH",
                        "page": 1,
                        "quote": SYNTHETIC_PAGES[1],
                        "rationale": "MOCK: keine fachliche Bewertung.",
                    }
                ]
            }
        elif "quote_supports_claim" in properties:
            data = {
                "quote_supports_claim": "PARTIAL",
                "rationale": "MOCK: keine semantische Wahrheitsprüfung.",
                "context_gap": "",
            }
        elif "counter_found" in properties:
            data = {
                "counter_found": False,
                "verdict": "UNCERTAIN",
                "rationale": "MOCK: Gegenbelegsuche nicht durch reales Modell erfolgt.",
                "counter_page": None,
                "counter_quote": "",
                "addresses_s1_requirement": False,
            }
        elif "argument" in properties:
            data = {
                "argument": "MOCK: Rollenperspektive ohne fachliche Prüfung.",
                "caveat": "MOCK: Menschliche Prüfung erforderlich.",
                "cited_page": None,
                "cited_quote": "",
            }
        elif "consensus_text" in properties:
            data = {
                "consensus_text": "MOCK: Perspektiven wurden rein synthetisch zusammengefasst.",
                "dissent_text": "MOCK: Etwaige Einwände sind menschlich zu prüfen.",
                "open_questions": [],
            }
        elif "sections" in properties:
            adopted = payload.get("adopted_items", [])
            fids = [item["finding_id"] for item in adopted[:3]]
            data = {
                "sections": [
                    {
                        "section_id": "summary",
                        "sentences": [
                            {
                                "text": "MOCK: Synthetischer Entwurf aus übernommenen Befunden.",
                                "finding_ids": fids,
                                "citations": [],
                            }
                        ]
                        if fids
                        else [],
                    }
                ]
            }
        elif "verdict" in properties:
            data = {"verdict": "UNCERTAIN", "rationale": "MOCK: menschliche Prüfung erforderlich."}
        elif "summary" in properties:
            data = {"summary": "MOCK: synthetischer Entwurf, keine fachliche Bewertung."}
        elif "judgment" in properties:
            data = {
                "judgment": "MIXED",
                "kind": "OPEN_QUESTION",
                "description": "MOCK: synthetische Beobachtung.",
                "rationale": "MOCK: keine fachliche Bewertung.",
                "page": 1,
                "quote": SYNTHETIC_PAGES[1],
                "uncertainty": "UNKNOWN",
            }
        else:
            raise LLMError(403, "DEMO_SCHEMA_NOT_RELEASED")
        return Completion(
            text=json.dumps(data, ensure_ascii=False),
            model=model.name,
            input_tokens=0,
            output_tokens=0,
        )
