from types import SimpleNamespace

import pytest
from app.assessments.state import AIReviewState, TerminalState, transition_ai
from app.llm.errors import LLMError


@pytest.mark.parametrize(
    "source,target,allowed",
    [
        ("PENDING", "RUNNING", True),
        ("RUNNING", "PENDING", True),
        ("RUNNING", "COMPLETED", True),
        ("RUNNING", "FAILED", True),
        ("RUNNING", "CANCELLED", True),
        ("PENDING", "COMPLETED", False),
        ("COMPLETED", "RUNNING", False),
        ("FAILED", "RUNNING", False),
        ("CANCELLED", "RUNNING", False),
        ("RUNNING", "RUNNING", False),
    ],
)
def test_ai_review_cannot_skip_or_repeat_execution(source, target, allowed):
    record = SimpleNamespace(ai_state=AIReviewState(source), terminal=None)
    if allowed:
        transition_ai(record, AIReviewState(target))
        assert record.ai_state == target
    else:
        with pytest.raises(LLMError) as error:
            transition_ai(record, AIReviewState(target))
        assert error.value.status_code == 409
        assert record.ai_state == source


@pytest.mark.parametrize("terminal", list(TerminalState))
def test_terminal_assessment_cannot_resume_ai_execution(terminal):
    record = SimpleNamespace(ai_state=AIReviewState.PENDING, terminal=terminal)
    with pytest.raises(LLMError):
        transition_ai(record, AIReviewState.RUNNING)
    assert record.ai_state == AIReviewState.PENDING and record.terminal == terminal
