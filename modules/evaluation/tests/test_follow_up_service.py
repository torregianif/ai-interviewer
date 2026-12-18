import json
from unittest.mock import Mock

import pytest
from local_llm import ProviderResponse

from evaluation import (
    EvaluationProviderError,
    EvaluationStructureError,
    InvalidEvaluationInput,
    QuestionJudgment,
)
from evaluation import follow_up
from evaluation.follow_up_prompts import FOLLOW_UP_PROMPT_VERSION


QUESTION = "How did you fix the flaky test?"
RUBRIC = "Explain the diagnosis, design decision, and outcome."
ANSWER = "I found a race condition and refactored the installer."
SUMMARY = "The answer does not fully explain the design decision."
FOLLOW_UP = "What led you to separate the installer from the UI?"


def provider_response(question, model="qwen2.5:3b"):
    return ProviderResponse(
        content=json.dumps({"follow_up_question": question}),
        model=model,
    )


@pytest.fixture
def pipeline(monkeypatch):
    judgment = QuestionJudgment(score=1, summary=SUMMARY)

    evaluator = Mock(return_value=judgment)
    generator = Mock(return_value=provider_response(FOLLOW_UP))

    monkeypatch.setattr(follow_up, "evaluate_question", evaluator)
    monkeypatch.setattr(
        follow_up,
        "request_follow_up_question",
        generator,
    )

    return evaluator, generator


def run(remaining=1):
    return follow_up.evaluate_for_follow_up(
        question=QUESTION,
        rubric=RUBRIC,
        answer=ANSWER,
        remaining_follow_ups=remaining,
    )


def test_generates_contextual_follow_up(pipeline):
    evaluator, generator = pipeline

    result = run()

    assert result.initial_judgment.score == 1
    assert result.initial_judgment.summary == SUMMARY
    assert result.follow_up_question == FOLLOW_UP
    assert result.model == "qwen2.5:3b"
    assert result.prompt_version == FOLLOW_UP_PROMPT_VERSION

    evaluator.assert_called_once_with(
        question=QUESTION,
        rubric=RUBRIC,
        answers=[ANSWER],
    )

    generator.assert_called_once()

    messages = generator.call_args.args[0]

    assert json.loads(messages[1]["content"]) == {
        "question": QUESTION,
        "rubric": RUBRIC,
        "answer": ANSWER,
        "initial_summary": SUMMARY,
    }


@pytest.mark.parametrize(
    ("score", "remaining"),
    [
        (0, 1),
        (2, 1),
        (1, 0),
        (0, 0),
        (2, 0),
    ],
)
def test_ineligible_answers_skip_generation(
    pipeline,
    score,
    remaining,
):
    evaluator, generator = pipeline

    judgment = QuestionJudgment(
        score=score,
        summary="Initial assessment.",
    )
    evaluator.return_value = judgment

    result = run(remaining)

    assert result.initial_judgment is judgment
    assert result.follow_up_question is None
    assert result.model is None
    assert result.prompt_version is None

    evaluator.assert_called_once()
    generator.assert_not_called()


def test_generator_can_decline_follow_up(pipeline):
    evaluator, generator = pipeline
    generator.return_value = provider_response("")

    result = run()

    assert result.initial_judgment is evaluator.return_value
    assert result.follow_up_question is None
    assert result.model is None
    assert result.prompt_version is None

    generator.assert_called_once()


def test_corrective_retry_uses_accepted_response(pipeline):
    _, generator = pipeline

    generator.side_effect = [
        ProviderResponse(
            content="not valid json",
            model="failed-model",
        ),
        provider_response(
            "How did you verify the refactor fixed the issue?",
            model="accepted-model",
        ),
    ]

    result = run()

    assert result.follow_up_question == (
        "How did you verify the refactor fixed the issue?"
    )
    assert result.model == "accepted-model"
    assert result.prompt_version == FOLLOW_UP_PROMPT_VERSION
    assert generator.call_count == 2

    first_messages = generator.call_args_list[0].args[0]
    retry_messages = generator.call_args_list[1].args[0]

    assert retry_messages[1] == first_messages[1]
    assert "previous output failed validation" in (
        retry_messages[0]["content"]
    )


def test_invalid_response_after_retry_raises(pipeline):
    _, generator = pipeline

    generator.return_value = ProviderResponse(
        content="invalid json",
        model="qwen2.5:3b",
    )

    with pytest.raises(EvaluationStructureError):
        run()

    assert generator.call_count == 2


def test_provider_error_is_not_retried(pipeline):
    _, generator = pipeline

    generator.side_effect = EvaluationProviderError(
        "Ollama unavailable"
    )

    with pytest.raises(
        EvaluationProviderError,
        match="Ollama unavailable",
    ):
        run()

    generator.assert_called_once()


@pytest.mark.parametrize(
    "remaining",
    [-1, True, 1.5, "1", None],
)
def test_invalid_limit_fails_before_inference(
    pipeline,
    remaining,
):
    evaluator, generator = pipeline

    with pytest.raises(InvalidEvaluationInput):
        run(remaining)

    evaluator.assert_not_called()
    generator.assert_not_called()


def test_public_follow_up_api_exports():
    from evaluation import FollowUpDecision, evaluate_for_follow_up

    assert FollowUpDecision is follow_up.FollowUpDecision
    assert evaluate_for_follow_up is follow_up.evaluate_for_follow_up
