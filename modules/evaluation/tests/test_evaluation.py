import json
from unittest.mock import Mock

import pytest

from evaluation import (
    EvaluationBusinessRuleError,
    QuestionJudgment,
    accuracy_run,
    evaluate_interview,
    evaluate_question,
    service,
)
from evaluation.ollama_provider import (
    EvaluationProviderError,
    ProviderResponse,
)
from evaluation.prompts import (
    QUESTION_PROMPT_VERSION,
    build_question_messages,
)
from evaluation.service import (
    InvalidEvaluationInput,
    InvalidEvaluationResponse,
    STUB_ACCURACY_MATCHED,
    STUB_ACCURACY_TOTAL,
)
from evaluation.interview_prompts import build_interview_summary_messages

@pytest.mark.parametrize("score", [0, 1, 2])
def test_evaluate_question_returns_validated_judgment(
    monkeypatch,
    score: int,
) -> None:
    """Preserve the LLM-assigned score and attach execution metadata."""
    question = "What is overfitting?"
    rubric = "Mentions poor generalization to unseen data."
    answers = ["Candidate answer.", "Additional clarification."]
    summary = "Evaluation based on the candidate answers."

    mocked_provider = Mock(
        return_value=ProviderResponse(
            content=json.dumps({
                "score": score,
                "summary": summary,
            }),
            model="qwen2.5:3b",
        )
    )

    monkeypatch.setattr(
        service,
        "request_question_judgment",
        mocked_provider,
    )

    judgment = evaluate_question(question, rubric, answers)

    assert isinstance(judgment, QuestionJudgment)
    assert judgment.score == score
    assert judgment.summary == summary
    assert judgment.model == "qwen2.5:3b"
    assert judgment.prompt_version == QUESTION_PROMPT_VERSION

    mocked_provider.assert_called_once_with(
        build_question_messages(question, rubric, answers)
    )


@pytest.mark.parametrize(
    "content",
    [
        "Invalid JSON",
        '{"score": 3, "summary": "Invalid score."}',
        '{"score": 1}',
    ],
)
def test_evaluate_question_rejects_invalid_llm_response(
    monkeypatch,
    content: str,
) -> None:
    """Prevent malformed LLM judgments from reaching downstream services."""
    monkeypatch.setattr(
        service,
        "request_question_judgment",
        Mock(
            return_value=ProviderResponse(
                content=content,
                model="qwen2.5:3b",
            )
        ),
    )

    with pytest.raises(InvalidEvaluationResponse):
        evaluate_question(
            "What is overfitting?",
            "Valid evaluation rubric.",
            ["Candidate answer."],
        )


def test_evaluate_question_propagates_provider_failure(
    monkeypatch,
) -> None:
    """Do not convert technical failures into candidate scores."""
    monkeypatch.setattr(
        service,
        "request_question_judgment",
        Mock(
            side_effect=EvaluationProviderError(
                "Provider unavailable."
            )
        ),
    )

    with pytest.raises(EvaluationProviderError):
        evaluate_question(
            "What is overfitting?",
            "Valid evaluation rubric.",
            ["Candidate answer."],
        )


def test_evaluate_question_validates_input_before_inference(
    monkeypatch,
) -> None:
    """Avoid unnecessary inference when the input contract is invalid."""
    mocked_provider = Mock()

    monkeypatch.setattr(
        service,
        "request_question_judgment",
        mocked_provider,
    )

    with pytest.raises(InvalidEvaluationInput):
        evaluate_question(
            "What is overfitting?",
            "",
            ["Candidate answer."],
        )

    mocked_provider.assert_not_called()


def test_evaluate_interview_returns_aggregated_judgment(
    monkeypatch,
):
    judgments = [
        QuestionJudgment(score=2, summary="Correct answer."),
        QuestionJudgment(score=1, summary="Partial answer."),
        QuestionJudgment(score=0, summary="Incorrect answer."),
    ]

    mocked_provider = Mock(
        return_value=ProviderResponse(
            content='{"summary": "Overall interview assessment."}',
            model="qwen2.5:3b",
        )
    )

    monkeypatch.setattr(
        service,
        "request_interview_summary",
        mocked_provider,
    )

    result = evaluate_interview(judgments)

    assert result.score == 50
    assert result.summary == "Overall interview assessment."

    mocked_provider.assert_called_once_with(
        build_interview_summary_messages(judgments)
    )


def test_accuracy_run_returns_reference_agreement() -> None:
    run = accuracy_run()

    assert run.matched == STUB_ACCURACY_MATCHED
    assert run.total == STUB_ACCURACY_TOTAL

@pytest.mark.parametrize("score", [0, 1, 2])
def test_question_judgment_accepts_valid_scores(score: int) -> None:
    """Accept each score defined by the team's evaluation scale."""
    judgment = QuestionJudgment(score=score, summary="Valid evaluation.")

    assert judgment.score == score
    assert judgment.summary == "Valid evaluation."


@pytest.mark.parametrize("score", [-1, 3, True, 1.5, "2", None])
def test_question_judgment_rejects_invalid_scores(score: object) -> None:
    """Reject out-of-range values and incorrectly typed scores."""
    with pytest.raises(ValueError, match="Score must be an integer"):
        QuestionJudgment(score=score, summary="Valid evaluation.")


@pytest.mark.parametrize("summary", ["", "   ", None, 123])
def test_question_judgment_rejects_invalid_summaries(
    summary: object,
) -> None:
    """Reject missing, blank, or non-text evaluation summaries."""
    with pytest.raises(ValueError, match="Summary must be a non-empty"):
        QuestionJudgment(score=1, summary=summary)


def test_evaluate_question_retries_invalid_llm_response(
    monkeypatch,
) -> None:
    """Recover from a contract violation using one corrective retry."""
    mocked_provider = Mock(
        side_effect=[
            ProviderResponse(
                content='{"score": 3, "summary": "Invalid score."}',
                model="qwen2.5:3b",
            ),
            ProviderResponse(
                content='{"score": 2, "summary": "Correct answer."}',
                model="qwen2.5:3b",
            ),
        ]
    )

    monkeypatch.setattr(
        service,
        "request_question_judgment",
        mocked_provider,
    )

    judgment = evaluate_question(
        "What is overfitting?",
        "Valid evaluation rubric.",
        ["Candidate answer."],
    )

    assert judgment.score == 2
    assert judgment.summary == "Correct answer."
    assert judgment.model == "qwen2.5:3b"
    assert judgment.prompt_version == QUESTION_PROMPT_VERSION
    assert mocked_provider.call_count == 2

    initial_messages = mocked_provider.call_args_list[0].args[0]
    retry_messages = mocked_provider.call_args_list[1].args[0]

    assert initial_messages[1:] == retry_messages[1:]
    assert "failed contract validation" in retry_messages[0]["content"]


def test_evaluate_question_stops_after_failed_retry(
    monkeypatch,
) -> None:
    """Propagate the second failure after exactly one corrective retry."""
    mocked_provider = Mock(
        side_effect=[
            ProviderResponse(
                content='{"score": 1, "summary": "   "}',
                model="qwen2.5:3b",
            ),
            ProviderResponse(
                content='{"score": 5, "summary": "Invalid score."}',
                model="qwen2.5:3b",
            ),
        ]
    )
    monkeypatch.setattr(service, "request_question_judgment", mocked_provider)

    with pytest.raises(EvaluationBusinessRuleError):
        evaluate_question(
            "What is overfitting?",
            "Valid evaluation rubric.",
            ["Candidate answer."],
        )

    assert mocked_provider.call_count == 2