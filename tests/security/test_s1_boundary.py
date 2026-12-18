"""Synthetic S1 input, extraction and human-only boundaries."""

import asyncio

import pytest
from app.assessments.catalog import ScientificCatalog
from app.assessments.s1_executor import S1Executor
from app.assessments.s1_inputs import S1Inputs
from pydantic import ValidationError


@pytest.mark.parametrize("field", ["human_review", "human_answers", "layer2_edges"])
def test_s1_input_contract_rejects_human_and_layer2_data(field):
    with pytest.raises(ValidationError):
        S1Inputs.model_validate(
            {"pages": {1: "Synthetische Daten"}, field: {"marker": "synthetic"}}
        )


def test_unreliable_extraction_never_reaches_model_or_language_tool():
    class Denied:
        async def __call__(self, *args, **kwargs):
            raise AssertionError("No model call permitted")

        async def check_pages(self, *args, **kwargs):
            raise AssertionError("No language call permitted")

    source = S1Inputs(
        pages={1: "1 Einleitung\nSynthetischer Text\nLiteraturverzeichnis"},
        extraction_complete=True,
        extraction_warnings=["EXTRACTION_UNRELIABLE"],
    )
    executor = S1Executor(ScientificCatalog(), answerer=Denied(), language_tool=Denied())
    result = asyncio.run(executor.run("synthetic", "PA1", source))
    assert result.model_calls == 0 and result.model_call_attempts == 0
    assert not hasattr(result, "human_prechecks")  # H5: no pre-check of human questions
    assert len(result.results) == 113
    assert all(r.answer == "NOT_VERIFIABLE" for r in result.results)
