import io
import json
from unittest.mock import Mock
from urllib.error import URLError

import pytest

from local_llm import LocalLLMProviderError, ProviderResponse
from local_llm import service

MESSAGES = [{"role": "user", "content": "Return JSON."}]
SCHEMA = {
    "type": "object",
    "properties": {"value": {"type": "string"}},
    "required": ["value"],
    "additionalProperties": False,
}


def _response(payload: object) -> io.BytesIO:
    return io.BytesIO(json.dumps(payload).encode("utf-8"))


def _clear_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "EVALUATION_MODEL",
        "EVALUATION_BASE_URL",
        "EVALUATION_TEMPERATURE",
        "EVALUATION_NUM_CTX",
        "EVALUATION_NUM_PREDICT",
    ):
        monkeypatch.delenv(name, raising=False)


def test_request_uses_shared_default_ollama_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_configuration(monkeypatch)
    mocked_urlopen = Mock(
        return_value=_response(
            {"model": "qwen2.5:3b", "message": {"content": '{"value":"ok"}'}}
        )
    )
    monkeypatch.setattr(service, "urlopen", mocked_urlopen)

    result = service.request_structured_output(MESSAGES, SCHEMA)

    request = mocked_urlopen.call_args.args[0]
    payload = json.loads(request.data)
    assert result == ProviderResponse(content='{"value":"ok"}', model="qwen2.5:3b")
    assert request.full_url == "http://localhost:11434/api/chat"
    assert request.get_header("Authorization") is None
    assert payload == {
        "model": "qwen2.5:3b",
        "messages": MESSAGES,
        "format": SCHEMA,
        "stream": False,
        "options": {
            "temperature": 0.0,
            "num_ctx": 4096,
            "num_predict": 512,
        },
    }
    assert mocked_urlopen.call_args.kwargs["timeout"] == 120


def test_request_uses_same_model_endpoint_and_custom_output_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EVALUATION_MODEL", "qwen2.5:7b")
    monkeypatch.setenv("EVALUATION_BASE_URL", "http://ollama:11434/")
    monkeypatch.setenv("EVALUATION_TEMPERATURE", "0.25")
    monkeypatch.setenv("EVALUATION_NUM_CTX", "8192")
    mocked_urlopen = Mock(
        return_value=_response(
            {"model": "qwen2.5:7b", "message": {"content": '{"value":"ok"}'}}
        )
    )
    monkeypatch.setattr(service, "urlopen", mocked_urlopen)

    service.request_structured_output(MESSAGES, SCHEMA, num_predict=2048)

    request = mocked_urlopen.call_args.args[0]
    payload = json.loads(request.data)
    assert request.full_url == "http://ollama:11434/api/chat"
    assert payload["model"] == "qwen2.5:7b"
    assert payload["options"] == {
        "temperature": 0.25,
        "num_ctx": 8192,
        "num_predict": 2048,
    }


def test_request_captures_ollama_usage_without_coercing_invalid_fields(monkeypatch):
    monkeypatch.setattr(service, "urlopen", Mock(return_value=_response({
        "model": "test-model", "message": {"content": "{}"},
        "prompt_eval_count": 200, "eval_count": 30, "eval_duration": 900,
        "load_duration": True, "prompt_eval_duration": -1,
    })))
    telemetry = service.request_structured_output(MESSAGES, SCHEMA).telemetry
    assert telemetry["prompt_eval_count"] == 200
    assert telemetry["eval_count"] == 30
    assert telemetry["eval_duration"] == 900
    assert "load_duration" not in telemetry
    assert "prompt_eval_duration" not in telemetry


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("EVALUATION_MODEL", "   "),
        ("EVALUATION_BASE_URL", "ftp://localhost:11434"),
        ("EVALUATION_TEMPERATURE", "nan"),
        ("EVALUATION_NUM_CTX", "0"),
        ("EVALUATION_NUM_PREDICT", "invalid"),
    ],
)
def test_invalid_configuration_skips_request(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    _clear_configuration(monkeypatch)
    monkeypatch.setenv(name, value)
    mocked_urlopen = Mock()
    monkeypatch.setattr(service, "urlopen", mocked_urlopen)

    with pytest.raises(LocalLLMProviderError, match=name):
        service.request_structured_output(MESSAGES, SCHEMA)

    mocked_urlopen.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"model": "qwen2.5:3b"},
        {"model": "qwen2.5:3b", "message": {"content": ""}},
        {"model": "", "message": {"content": "{}"}},
    ],
)
def test_invalid_ollama_response_is_rejected(
    monkeypatch: pytest.MonkeyPatch, payload: object
) -> None:
    monkeypatch.setattr(service, "urlopen", Mock(return_value=_response(payload)))

    with pytest.raises(LocalLLMProviderError, match="invalid response"):
        service.request_structured_output(MESSAGES, SCHEMA)


def test_transport_error_is_wrapped(monkeypatch: pytest.MonkeyPatch) -> None:
    error = URLError("connection refused")
    monkeypatch.setattr(service, "urlopen", Mock(side_effect=error))

    with pytest.raises(LocalLLMProviderError, match="obtain a response") as captured:
        service.request_structured_output(MESSAGES, SCHEMA)

    assert captured.value.__cause__ is error
