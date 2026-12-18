from unittest.mock import Mock

import pytest
from local_llm import LocalLLMProviderError, ProviderResponse

from evaluation import ollama_provider
from evaluation.exceptions import EvaluationProviderError
from evaluation.follow_up_response import FOLLOW_UP_SCHEMA


MESSAGES = [
    {
        "role": "system",
        "content": "Generate one contextual follow-up question.",
    },
    {
        "role": "user",
        "content": '{"question": "How did you fix the issue?"}',
    },
]


def test_follow_up_request_uses_correct_schema(monkeypatch):
    response = ProviderResponse(
        content='{"follow_up_question": "What changed after the refactor?"}',
        model="qwen2.5:3b",
    )

    shared_request = Mock(return_value=response)

    monkeypatch.setattr(
        ollama_provider,
        "request_structured_output",
        shared_request,
    )

    result = ollama_provider.request_follow_up_question(MESSAGES)

    assert result == response
    assert result.model == "qwen2.5:3b"

    shared_request.assert_called_once_with(
        MESSAGES,
        FOLLOW_UP_SCHEMA,
    )


def test_follow_up_request_translates_provider_error(monkeypatch):
    error = LocalLLMProviderError("Ollama unavailable")

    shared_request = Mock(side_effect=error)

    monkeypatch.setattr(
        ollama_provider,
        "request_structured_output",
        shared_request,
    )

    with pytest.raises(
        EvaluationProviderError,
        match="Ollama unavailable",
    ) as captured:
        ollama_provider.request_follow_up_question(MESSAGES)

    assert captured.value.__cause__ is error
    shared_request.assert_called_once_with(
        MESSAGES,
        FOLLOW_UP_SCHEMA,
    )


def test_follow_up_schema_matches_contract():
    assert FOLLOW_UP_SCHEMA == {
        "type": "object",
        "properties": {
            "follow_up_question": {"type": "string"},
        },
        "required": ["follow_up_question"],
        "additionalProperties": False,
    }


def test_follow_up_provider_exports():
    assert "FOLLOW_UP_SCHEMA" in ollama_provider.__all__
    assert "request_follow_up_question" in ollama_provider.__all__
