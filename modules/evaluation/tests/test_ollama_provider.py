import io
import json
from unittest.mock import Mock
from urllib.error import URLError

import pytest

from evaluation import ollama_provider
from evaluation.ollama_provider import (
    EvaluationProviderError,
    ProviderResponse,
    request_question_judgment,
)


MESSAGES = [
    {"role": "system", "content": "Evaluate the answer."},
    {"role": "user", "content": "Candidate answer."},
]

VALID_CONTENT = json.dumps({
    "score": 2,
    "summary": "Correct answer.",
})


def mock_provider_response(monkeypatch, payload):
    """Simulate an Ollama HTTP response without network access."""
    response = io.BytesIO(
        json.dumps(payload).encode("utf-8")
    )

    mocked_urlopen = Mock(return_value=response)

    monkeypatch.setattr(
        ollama_provider,
        "urlopen",
        mocked_urlopen,
    )

    return mocked_urlopen


def test_request_returns_provider_response(monkeypatch):
    """Return the raw judgment and model identifier."""
    mock_provider_response(
        monkeypatch,
        {
            "model": "qwen2.5:3b",
            "message": {"content": VALID_CONTENT},
        },
    )

    response = request_question_judgment(MESSAGES)

    assert isinstance(response, ProviderResponse)
    assert response.content == VALID_CONTENT
    assert response.model == "qwen2.5:3b"


def test_request_uses_default_configuration(monkeypatch):
    """Use the default local model and endpoint when not configured."""
    monkeypatch.delenv("EVALUATION_MODEL", raising=False)
    monkeypatch.delenv("EVALUATION_BASE_URL", raising=False)

    mocked_urlopen = mock_provider_response(
        monkeypatch,
        {
            "model": "qwen2.5:3b",
            "message": {"content": VALID_CONTENT},
        },
    )

    request_question_judgment(MESSAGES)

    request = mocked_urlopen.call_args.args[0]
    payload = json.loads(request.data)

    assert request.full_url == "http://localhost:11434/api/chat"
    assert request.get_method() == "POST"
    assert payload["model"] == "qwen2.5:3b"
    assert payload["messages"] == MESSAGES
    assert payload["stream"] is False
    assert payload["options"]["temperature"] == 0
    assert payload["format"] == ollama_provider.QUESTION_JUDGMENT_SCHEMA
    assert mocked_urlopen.call_args.kwargs["timeout"] == 120


def test_request_uses_environment_configuration(monkeypatch):
    """Allow the model and endpoint to be changed externally."""
    monkeypatch.setenv(
        "EVALUATION_MODEL",
        "deepseek-r1:7b",
    )
    monkeypatch.setenv(
        "EVALUATION_BASE_URL",
        "http://ollama:11434/",
    )

    mocked_urlopen = mock_provider_response(
        monkeypatch,
        {
            "model": "deepseek-r1:7b",
            "message": {"content": VALID_CONTENT},
        },
    )

    response = request_question_judgment(MESSAGES)

    request = mocked_urlopen.call_args.args[0]
    payload = json.loads(request.data)

    assert request.full_url == "http://ollama:11434/api/chat"
    assert payload["model"] == "deepseek-r1:7b"
    assert response.model == "deepseek-r1:7b"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        None,
        [],
        {"model": "qwen2.5:3b"},
        {"message": {"content": VALID_CONTENT}},
        {
            "model": "qwen2.5:3b",
            "message": {"content": ""},
        },
        {
            "model": "qwen2.5:3b",
            "message": {"content": "   "},
        },
        {
            "model": "qwen2.5:3b",
            "message": {"content": 123},
        },
        {
            "model": "",
            "message": {"content": VALID_CONTENT},
        },
        {
            "model": None,
            "message": {"content": VALID_CONTENT},
        },
    ],
)
def test_request_rejects_invalid_provider_response(
    monkeypatch,
    payload,
):
    """Reject malformed provider responses."""
    mock_provider_response(monkeypatch, payload)

    with pytest.raises(
        EvaluationProviderError,
        match="Ollama returned an invalid response",
    ):
        request_question_judgment(MESSAGES)


def test_request_rejects_invalid_json(monkeypatch):
    """Handle responses that cannot be decoded as JSON."""
    monkeypatch.setattr(
        ollama_provider,
        "urlopen",
        Mock(return_value=io.BytesIO(b"Invalid JSON")),
    )

    with pytest.raises(
        EvaluationProviderError,
        match="Unable to obtain a response",
    ):
        request_question_judgment(MESSAGES)


@pytest.mark.parametrize(
    "error",
    [
        URLError("Connection refused"),
        TimeoutError("Request timed out"),
        OSError("Network failure"),
    ],
)
def test_request_handles_connection_errors(monkeypatch, error):
    """Expose provider failures without generating a false score."""
    monkeypatch.setattr(
        ollama_provider,
        "urlopen",
        Mock(side_effect=error),
    )

    with pytest.raises(
        EvaluationProviderError,
        match="Unable to obtain a response",
    ):
        request_question_judgment(MESSAGES)