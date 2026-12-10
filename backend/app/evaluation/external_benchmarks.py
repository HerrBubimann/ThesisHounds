"""Adapters for public benchmarks. Data is supplied locally; nothing is downloaded here.

SciFact (Wadden et al., EMNLP 2020, https://aclanthology.org/2020.emnlp-main.609/):
claims_*.jsonl are CC BY 4.0, corpus.jsonl abstracts are ODC-By 1.0 (see the repository's
LICENSE.md). SciFact is English and does not replace a project-specific DHBW benchmark.
BIPIA and AgentDojo are not wired in: both need real model calls and tool environments, which
must run only in isolated test environments with mock tools and no network access.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from app.validation.nli import NLIBackend, check_entailment

GOLD = {"SUPPORT": "ENTAILMENT", "CONTRADICT": "CONTRADICTION"}


def load_scifact_nli_cases(claims: Path, corpus: Path, *, limit: int | None = None) -> list[dict]:
    """Premise = evidence sentences (or the cited abstract for NOT_ENOUGH_INFO)."""
    abstracts = {}
    with corpus.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            abstracts[str(row["doc_id"])] = row["abstract"]
    cases = []
    with claims.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            evidence = row.get("evidence") or {}
            for doc_id, items in evidence.items():
                sentences = abstracts.get(str(doc_id), [])
                for item in items:
                    premise = " ".join(
                        sentences[i] for i in item["sentences"] if i < len(sentences)
                    )
                    if premise:
                        cases.append(
                            {
                                "claim_id": row["id"],
                                "premise": premise,
                                "hypothesis": row["claim"],
                                "gold": GOLD[item["label"]],
                            }
                        )
            if not evidence:
                for doc_id in row.get("cited_doc_ids", [])[:1]:
                    premise = " ".join(abstracts.get(str(doc_id), []))
                    if premise:
                        cases.append(
                            {
                                "claim_id": row["id"],
                                "premise": premise,
                                "hypothesis": row["claim"],
                                "gold": "NEUTRAL",
                            }
                        )
            if limit and len(cases) >= limit:
                return cases[:limit]
    return cases


def evaluate_nli_backend(backend: NLIBackend, cases: list[dict]) -> dict:
    """Confusion matrix; refused or unavailable cases are counted, never silently dropped."""
    confusion, refused = Counter(), 0
    for case in cases:
        result = check_entailment(backend, case["premise"], case["hypothesis"])
        if result.status != "CLASSIFIED":
            refused += 1
            continue
        confusion[(case["gold"], result.label)] += 1
    classified = sum(confusion.values())
    correct = sum(n for (gold, pred), n in confusion.items() if gold == pred)
    return {
        "cases": len(cases),
        "classified": classified,
        "refused_or_unavailable": refused,
        "accuracy": correct / classified if classified else None,
        "confusion": {f"{g}->{p}": n for (g, p), n in sorted(confusion.items())},
        "dataset": "SciFact (englisch); keine Aussage über deutsche DHBW-Arbeiten",
    }
