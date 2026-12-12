"""Tests for interview-level evaluation orchestration."""

from unittest.mock import Mock

import pytest

from evaluation import (
    EvaluationProviderError,
    EvaluationStructureError,
    QuestionJudgment,
    evaluate_interview,
    service,
)
from evaluation.interview_prompts import (
    INTERVIEW_SUMMARY_PROMPT_VERSION,
    build_interview_summary_messages,
)
from evaluation.ollama_provider import ProviderResponse


def sample_judgments():
    return [
        QuestionJudgment(score=2, summary="Strong technical answer."),
        QuestionJudgment(score=1, summary="Partially correct answer."),
        QuestionJudgment(score=0, summary="Incorrect answer."),
    ]


def provider_response(content):
    return ProviderResponse(
        content=content,
        model="qwen2.5:3b",
    )


def test_interview_retries_invalid_summary_once(monkeypatch):
    judgments = sample_judgments()

    provider = Mock(
        side_effect=[
            ProviderResponse(
                content='{"summary": "   "}',
                model="first-attempt-model",
            ),
            ProviderResponse(
                content='{"summary": "Overall assessment."}',
                model="retry-model",
            ),
        ]
    )

    monkeypatch.setattr(
        service,
        "request_interview_summary",
        provider,
    )

    result = evaluate_interview(judgments)

    assert result.score == 50
    assert result.summary == "Overall assessment."
    assert provider.call_count == 2

    original_messages = build_interview_summary_messages(judgments)
    first_messages = provider.call_args_list[0].args[0]
    retry_messages = provider.call_args_list[1].args[0]

    assert first_messages == original_messages

    # The candidate evidence must remain unchanged.
    assert retry_messages[1:] == first_messages[1:]

    # Only the system instructions receive corrective guidance.
    assert "failed contract validation" in retry_messages[0]["content"]
    assert "Do not include a score" in retry_messages[0]["content"]

    assert result.model == "retry-model"
    assert result.prompt_version == INTERVIEW_SUMMARY_PROMPT_VERSION


def test_interview_stops_after_second_invalid_summary(monkeypatch):
    provider = Mock(
        side_effect=[
            provider_response("not-json"),
            provider_response(
                '{"summary": "Valid text.", "score": 100}'
            ),
        ]
    )

    monkeypatch.setattr(
        service,
        "request_interview_summary",
        provider,
    )

    with pytest.raises(EvaluationStructureError):
        evaluate_interview(sample_judgments())

    assert provider.call_count == 2


def test_interview_propagates_provider_failure_without_retry(
    monkeypatch,
):
    provider = Mock(
        side_effect=EvaluationProviderError(
            "Ollama unavailable."
        )
    )

    monkeypatch.setattr(
        service,
        "request_interview_summary",
        provider,
    )

    with pytest.raises(
        EvaluationProviderError,
        match="Ollama unavailable",
    ):
        evaluate_interview(sample_judgments())

    provider.assert_called_once()


def test_interview_propagates_provider_failure_during_retry(
    monkeypatch,
):
    provider = Mock(
        side_effect=[
            provider_response('{"summary": ""}'),
            EvaluationProviderError("Ollama timeout."),
        ]
    )

    monkeypatch.setattr(
        service,
        "request_interview_summary",
        provider,
    )

    with pytest.raises(
        EvaluationProviderError,
        match="Ollama timeout",
    ):
        evaluate_interview(sample_judgments())

    assert provider.call_count == 2


def test_interview_returns_provider_metadata(monkeypatch):
    provider = Mock(
        return_value=ProviderResponse(
            content='{"summary": "Overall assessment."}',
            model="qwen2.5:3b",
        )
    )
    monkeypatch.setattr(
        service,
        "request_interview_summary",
        provider,
    )

    result = evaluate_interview(sample_judgments())

    assert result.score == 50
    assert result.summary == "Overall assessment."
    assert result.model == "qwen2.5:3b"
    assert result.prompt_version == INTERVIEW_SUMMARY_PROMPT_VERSION
    provider.assert_called_once()
