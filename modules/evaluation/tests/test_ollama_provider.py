from unittest.mock import Mock

import pytest
from local_llm import LocalLLMProviderError, ProviderResponse

from evaluation import ollama_provider
from evaluation.exceptions import EvaluationProviderError

MESSAGES = [
    {"role": "system", "content": "Evaluate the answer."},
    {"role": "user", "content": "Candidate answer."},
]


def test_request_uses_shared_local_llm_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = ProviderResponse(
        content='{"score":2,"summary":"Correct."}',
        model="qwen2.5:3b",
    )
    shared_request = Mock(return_value=response)
    monkeypatch.setattr(ollama_provider, "request_structured_output", shared_request)

    result = ollama_provider.request_question_judgment(MESSAGES)

    assert result == response
    shared_request.assert_called_once_with(
        MESSAGES, ollama_provider.QUESTION_JUDGMENT_SCHEMA
    )


def test_request_translates_shared_provider_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    error = LocalLLMProviderError("Ollama unavailable")
    monkeypatch.setattr(
        ollama_provider,
        "request_structured_output",
        Mock(side_effect=error),
    )

    with pytest.raises(EvaluationProviderError, match="Ollama unavailable") as captured:
        ollama_provider.request_question_judgment(MESSAGES)

    assert captured.value.__cause__ is error


def test_judgment_schema_matches_evaluation_contract() -> None:
    assert ollama_provider.QUESTION_JUDGMENT_SCHEMA == {
        "type": "object",
        "properties": {
            "score": {"type": "integer", "enum": [0, 1, 2]},
            "summary": {"type": "string"},
        },
        "required": ["score", "summary"],
        "additionalProperties": False,
    }
