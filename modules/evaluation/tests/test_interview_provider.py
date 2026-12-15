"""Tests for interview-level summary requests to Ollama."""

import io
import json
from unittest.mock import Mock
from urllib.error import URLError

import pytest

from local_llm import service as local_llm_service

from evaluation import EvaluationProviderError
from evaluation.interview_summary import INTERVIEW_SUMMARY_SCHEMA
from evaluation.ollama_provider import request_interview_summary


MESSAGES = [
    {"role": "system", "content": "Summarize the interview."},
    {"role": "user", "content": '{"judgments": []}'},
]


def test_interview_request_uses_summary_only_schema(monkeypatch):
    content = '{"summary": "Overall interview summary."}'
    response_data = {
        "model": "qwen2.5:3b",
        "message": {"content": content},
    }

    mocked_urlopen = Mock(
        return_value=io.BytesIO(
            json.dumps(response_data).encode("utf-8")
        )
    )
    monkeypatch.setattr(
        local_llm_service,
        "urlopen",
        mocked_urlopen,
    )

    result = request_interview_summary(MESSAGES)

    request = mocked_urlopen.call_args.args[0]
    payload = json.loads(request.data)

    assert request.get_method() == "POST"
    assert payload["messages"] == MESSAGES
    assert payload["format"] == INTERVIEW_SUMMARY_SCHEMA
    assert "score" not in payload["format"]["properties"]
    assert payload["stream"] is False

    assert result.content == content
    assert result.model == "qwen2.5:3b"
    mocked_urlopen.assert_called_once()


def test_interview_request_propagates_provider_error(monkeypatch):
    mocked_urlopen = Mock(
        side_effect=URLError("Connection refused")
    )
    monkeypatch.setattr(
        local_llm_service,
        "urlopen",
        mocked_urlopen,
    )

    with pytest.raises(EvaluationProviderError):
        request_interview_summary(MESSAGES)

    mocked_urlopen.assert_called_once()


@pytest.mark.parametrize(
    "response_data",
    [
        {
            "model": "qwen2.5:3b",
            "message": {"content": ""},
        },
        {
            "model": "",
            "message": {"content": '{"summary": "Valid."}'},
        },
    ],
)
def test_interview_request_rejects_invalid_provider_response(
    monkeypatch,
    response_data,
):
    mocked_urlopen = Mock(
        return_value=io.BytesIO(
            json.dumps(response_data).encode("utf-8")
        )
    )
    monkeypatch.setattr(
        local_llm_service,
        "urlopen",
        mocked_urlopen,
    )

    with pytest.raises(EvaluationProviderError):
        request_interview_summary(MESSAGES)

    mocked_urlopen.assert_called_once()
