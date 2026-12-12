"""Tests for interview-level input validation."""

from unittest.mock import Mock

import pytest

from evaluation import (
    InvalidEvaluationInput,
    QuestionJudgment,
    evaluate_interview,
    service,
)
from evaluation.interview_prompts import (
    INTERVIEW_SUMMARY_PROMPT_VERSION,
)
from evaluation.ollama_provider import ProviderResponse


@pytest.mark.parametrize(
    "invalid_input",
    [
        None,
        [],
        (),
        "invalid",
        [None],
        [{"score": 1, "summary": "Partial answer."}],
        [
            QuestionJudgment(
                score=1,
                summary="Partial answer.",
            ),
            None,
        ],
    ],
)
def test_evaluate_interview_rejects_invalid_input(
    invalid_input,
    monkeypatch,
):
    provider = Mock()

    monkeypatch.setattr(
        service,
        "request_interview_summary",
        provider,
    )

    with pytest.raises(InvalidEvaluationInput):
        evaluate_interview(invalid_input)

    # Invalid input must never trigger LLM inference.
    provider.assert_not_called()


def test_evaluate_interview_accepts_valid_judgments(monkeypatch):
    provider = Mock(
        return_value=ProviderResponse(
            content='{"summary": "Valid overall summary."}',
            model="qwen2.5:3b",
        )
    )

    monkeypatch.setattr(
        service,
        "request_interview_summary",
        provider,
    )

    judgments = [
        QuestionJudgment(score=0, summary="Incorrect answer."),
        QuestionJudgment(score=1, summary="Partially correct answer."),
        QuestionJudgment(score=2, summary="Correct answer."),
    ]

    result = evaluate_interview(judgments)

    assert result.score == 50
    assert result.summary == "Valid overall summary."
    assert result.model == "qwen2.5:3b"
    assert result.prompt_version == INTERVIEW_SUMMARY_PROMPT_VERSION

    provider.assert_called_once()
