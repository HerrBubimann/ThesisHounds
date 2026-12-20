"""Architecture A answers every criterion in one shared call: budget and output contract.

Regressions from the live HPC pilot with Qwen3-8B:
- a fixed 1024-token budget truncated the three-criterion answer (finish_reason=length,
  3542 tokens needed), so every review failed with 502;
- a free observation list let the model return a strength and a weakness per criterion;
  the coverage gate rejected the duplicates (INCOMPLETE_MANDATORY_COVERAGE).
"""

import json

import pytest
from app.assessments.ai_review import AISecondReviewer, batch_items, batch_observations_type
from app.assessments.profile_registry import ProfileRegistry
from app.core.configuration import RuntimeConfig
from app.llm.gateway import estimate_input_tokens
from pydantic import ValidationError

from tests.fixtures import CONFIG

MESSAGES = [{"role": "system", "content": "x"}, {"role": "user", "content": "y" * 3000}]
PROFILE = ProfileRegistry(CONFIG / "assessment_profiles").get("pa1-example", "PA1")
OUTPUT = batch_observations_type(PROFILE.criteria)


def observation(note="SYNTHETIC"):
    return {
        "judgment": "MIXED",
        "kind": "OPEN_QUESTION",
        "description": note,
        "rationale": note,
        "page": 1,
        "quote": "Synthetisch",
    }


def reviewer(context_length):
    config = RuntimeConfig(CONFIG)
    model = config.models.models["qwen"]
    config.models.models["qwen"] = model.model_copy(update={"context_length": context_length})
    return AISecondReviewer(gateway=None, config=config)


def test_schema_requires_exactly_the_catalog_criteria_once():
    schema = OUTPUT.model_json_schema()
    container = schema["properties"]["observations"]
    assert "BatchCriteria" not in schema["$defs"]  # inlined: fewer reserved tokens
    ids = [c.id for c in PROFILE.criteria]
    assert list(container["properties"]) == ids
    assert container["required"] == ids
    assert container["additionalProperties"] is False


def test_answer_maps_back_to_catalog_order():
    answer = {"observations": {c.id: observation(c.id) for c in reversed(PROFILE.criteria)}}
    parsed = OUTPUT.model_validate_json(json.dumps(answer))
    pairs = batch_items(parsed, PROFILE.criteria)
    assert [(c.id, o.description) for c, o in pairs] == [(c.id, c.id) for c in PROFILE.criteria]


@pytest.mark.parametrize(
    "observations",
    [
        # The former list shape (and with it duplicates) is no longer accepted.
        [{"criterion_id": "literature", "observation": observation()}],
        {"literature": observation(), "methodology": observation()},  # missing criterion
        {**{c.id: observation() for c in PROFILE.criteria}, "unknown": observation()},
    ],
)
def test_duplicate_missing_or_unknown_criteria_cannot_validate(observations):
    with pytest.raises(ValidationError):
        OUTPUT.model_validate({"observations": observations})


def test_batch_budget_grants_configured_output_per_criterion_with_large_context():
    review = reviewer(32768)
    per_call = review.config.limits.max_output_tokens
    assert review._batch_output_tokens("qwen", MESSAGES, OUTPUT, 3) == 3 * per_call


def test_batch_budget_is_bounded_by_remaining_context():
    review = reviewer(16384)
    granted = review._batch_output_tokens("qwen", MESSAGES, OUTPUT, 6)
    assert 1024 < granted < 6 * review.config.limits.max_output_tokens
    used = estimate_input_tokens(MESSAGES, OUTPUT.model_json_schema())
    assert granted + used == 16384


def test_small_context_keeps_former_floor_so_the_gateway_still_rejects():
    assert reviewer(8192)._batch_output_tokens("qwen", MESSAGES, OUTPUT, 3) == 1024
