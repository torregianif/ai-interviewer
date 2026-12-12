from io import BytesIO
import json
from urllib.error import HTTPError, URLError

import pytest

from questions import (
    GeneratedQuestion,
    InvalidQuestionInput,
    QuestionBusinessRuleError,
    QuestionProviderError,
    QuestionSemanticError,
    QuestionStructureError,
    acknowledge,
    generate_questions,
)
from questions import llm_provider, service
from questions.llm_provider import ProviderResponse, request_generated_questions
from questions.prompts import QUESTION_GENERATION_PROMPT_VERSION
from questions.service import STUB_ACKNOWLEDGEMENT, parse_generated_questions


def _valid_payload(count: int = 2) -> str:
    return json.dumps(
        {
            "questions": [
                {
                    "competency": f"Competency {i}",
                    "text": f"How do you handle scenario {i}?",
                    "rubric": f"Covers core concept {i} clearly.",
                }
                for i in range(1, count + 1)
            ]
        }
    )


class _FakeHTTPResponse:
    def __init__(self, body: dict) -> None:
        self._stream = BytesIO(json.dumps(body).encode("utf-8"))

    def read(self, *args, **kwargs) -> bytes:
        return self._stream.read(*args, **kwargs)

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stream.close()


# --- Input Validation ---


@pytest.mark.parametrize(
    ("role", "skills", "limit"),
    [
        ("", ["Python"], 2),
        ("   ", ["Python"], 2),
        (123, ["Python"], 2),
        ("Plumber", "leak detection", 2),
        ("Plumber", [""], 2),
        ("Plumber", ["   "], 2),
        ("Plumber", [42], 2),
        ("Plumber", ["leak detection"], 0),
        ("Plumber", ["leak detection"], -1),
        ("Plumber", ["leak detection"], 11),
        ("Plumber", ["leak detection"], True),
        ("Plumber", ["leak detection"], "2"),
    ],
)
def test_generate_questions_rejects_invalid_inputs(
    monkeypatch: pytest.MonkeyPatch, role: object, skills: object, limit: object
) -> None:
    called = False

    def fail_if_called(_messages: list[dict[str, str]]) -> ProviderResponse:
        nonlocal called
        called = True
        raise AssertionError("Provider should not be called on invalid input")

    monkeypatch.setattr(service, "request_generated_questions", fail_if_called)

    with pytest.raises(InvalidQuestionInput):
        generate_questions(role, skills, limit)  # type: ignore[arg-type]

    assert not called


# --- Response Parsing & Validation ---


def test_parse_generated_questions_strips_and_validates() -> None:
    raw = json.dumps(
        {
            "questions": [
                {
                    "competency": "  Diagnostics ",
                    "text": "  How do you isolate a hidden leak? ",
                    "rubric": " Checks meter and isolates valves. ",
                }
            ]
        }
    )

    items = parse_generated_questions(raw, expected_count=1)

    assert items == [
        GeneratedQuestion(
            competency="Diagnostics",
            text="How do you isolate a hidden leak?",
            rubric="Checks meter and isolates valves.",
        )
    ]


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        json.dumps([]),
        json.dumps({"items": []}),
        json.dumps({"questions": [], "extra": True}),
        json.dumps({"questions": "not a list"}),
        json.dumps({"questions": [{"competency": "A", "text": "Q?"}]}),
        json.dumps(
            {
                "questions": [
                    {"competency": "A", "text": "Q?", "rubric": "R", "extra": 1}
                ]
            }
        ),
        json.dumps({"questions": [{"competency": "A", "text": 123, "rubric": "R"}]}),
    ],
)
def test_parse_generated_questions_rejects_invalid_structure(raw: str) -> None:
    with pytest.raises(QuestionStructureError):
        parse_generated_questions(raw, expected_count=1)


def test_parse_generated_questions_rejects_blank_fields() -> None:
    raw = json.dumps(
        {"questions": [{"competency": "A", "text": "   ", "rubric": "R"}]}
    )
    with pytest.raises(QuestionSemanticError):
        parse_generated_questions(raw, expected_count=1)


def test_parse_generated_questions_rejects_duplicate_questions() -> None:
    raw = json.dumps(
        {
            "questions": [
                {"competency": "A", "text": "What is   overfitting?", "rubric": "R1"},
                {"competency": "B", "text": "what is overfitting?", "rubric": "R2"},
            ]
        }
    )
    with pytest.raises(QuestionSemanticError):
        parse_generated_questions(raw, expected_count=2)


def test_parse_generated_questions_enforces_exact_count() -> None:
    with pytest.raises(QuestionBusinessRuleError):
        parse_generated_questions(_valid_payload(count=1), expected_count=2)


# --- Orchestration & Retry Policy ---


def test_generate_questions_returns_validated_items_with_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_messages: list[list[dict[str, str]]] = []

    def fake_request(messages: list[dict[str, str]]) -> ProviderResponse:
        captured_messages.append(messages)
        return ProviderResponse(
            content=_valid_payload(count=2),
            model="deepseek-flash",
            input_tokens=120,
            output_tokens=180,
        )

    monkeypatch.setattr(service, "request_generated_questions", fake_request)

    items = generate_questions("Plumber", [], 2)

    assert len(captured_messages) == 1
    assert len(items) == 2
    assert items[0] == GeneratedQuestion(
        competency="Competency 1",
        text="How do you handle scenario 1?",
        rubric="Covers core concept 1 clearly.",
        model="deepseek-flash",
        prompt_version=QUESTION_GENERATION_PROMPT_VERSION,
    )


def test_generate_questions_retries_once_on_contract_violation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = iter(
        [
            ProviderResponse(content="{not valid json", model="deepseek-flash"),
            ProviderResponse(
                content=_valid_payload(count=2), model="deepseek-flash"
            ),
        ]
    )
    seen_messages: list[list[dict[str, str]]] = []

    def fake_request(messages: list[dict[str, str]]) -> ProviderResponse:
        seen_messages.append(messages)
        return next(responses)

    monkeypatch.setattr(service, "request_generated_questions", fake_request)

    items = generate_questions("Plumber", ["leak detection"], 2)

    assert len(seen_messages) == 2
    assert "failed contract validation" in seen_messages[1][0]["content"]
    assert len(items) == 2


def test_generate_questions_propagates_second_contract_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = iter(
        [
            ProviderResponse(content="{invalid", model="deepseek-flash"),
            ProviderResponse(
                content=_valid_payload(count=1), model="deepseek-flash"
            ),
        ]
    )
    monkeypatch.setattr(
        service, "request_generated_questions", lambda _msgs: next(responses)
    )

    with pytest.raises(QuestionBusinessRuleError):
        generate_questions("Plumber", ["leak detection"], 2)


def test_generate_questions_does_not_retry_provider_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = 0

    def failing_request(_messages: list[dict[str, str]]) -> ProviderResponse:
        nonlocal attempts
        attempts += 1
        raise QuestionProviderError("HTTP 503")

    monkeypatch.setattr(service, "request_generated_questions", failing_request)

    with pytest.raises(QuestionProviderError):
        generate_questions("Plumber", ["leak detection"], 2)

    assert attempts == 1


# --- DeepSeek OpenAI-Compatible Provider ---


def test_provider_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("QUESTIONS_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    with pytest.raises(QuestionProviderError, match="API_KEY"):
        request_generated_questions([{"role": "user", "content": "hi"}])


def test_provider_uses_deepseek_api_key_fallback_and_parses_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("QUESTIONS_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-secret")
    monkeypatch.delenv("QUESTIONS_BASE_URL", raising=False)
    monkeypatch.delenv("QUESTIONS_MODEL", raising=False)

    captured: dict[str, object] = {}

    def fake_urlopen(req, timeout: int):
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["body"] = json.loads(req.data.decode("utf-8"))
        captured["timeout"] = timeout
        return _FakeHTTPResponse(
            {
                "model": "deepseek-flash",
                "choices": [{"message": {"content": _valid_payload(1)}}],
                "usage": {"prompt_tokens": 90, "completion_tokens": 110},
            }
        )

    monkeypatch.setattr(llm_provider, "urlopen", fake_urlopen)

    result = request_generated_questions([{"role": "user", "content": "hello"}])

    assert captured["url"] == "https://api.deepseek.com/v1/chat/completions"
    assert captured["auth"] == "Bearer sk-test-secret"
    assert captured["body"] == {
        "model": "deepseek-flash",
        "messages": [{"role": "user", "content": "hello"}],
        "temperature": 0.2,
        "max_tokens": 2048,
        "stream": False,
        "response_format": {"type": "json_object"},
    }
    assert captured["timeout"] == 60
    assert result.model == "deepseek-flash"
    assert result.input_tokens == 90
    assert result.output_tokens == 110


@pytest.mark.parametrize(
    ("env_var", "bad_value"),
    [
        ("QUESTIONS_BASE_URL", "ftp://api.deepseek.com/v1"),
        ("QUESTIONS_BASE_URL", "https://user:pass@api.deepseek.com/v1"),
        ("QUESTIONS_BASE_URL", "https://api.deepseek.com/v1?foo=bar"),
        ("QUESTIONS_TEMPERATURE", "-0.1"),
        ("QUESTIONS_TEMPERATURE", "nan"),
        ("QUESTIONS_MAX_TOKENS", "0"),
        ("QUESTIONS_TIMEOUT_SECONDS", "abc"),
        ("QUESTIONS_MODEL", "   "),
    ],
)
def test_provider_rejects_invalid_env_configuration(
    monkeypatch: pytest.MonkeyPatch, env_var: str, bad_value: str
) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-secret")
    monkeypatch.setenv(env_var, bad_value)

    with pytest.raises(QuestionProviderError):
        request_generated_questions([{"role": "user", "content": "hello"}])


def test_provider_wraps_http_and_network_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-secret")

    def raise_http_error(req, timeout: int):
        raise HTTPError(req.full_url, 429, "Too Many Requests", {}, None)

    monkeypatch.setattr(llm_provider, "urlopen", raise_http_error)
    with pytest.raises(QuestionProviderError, match="HTTP 429"):
        request_generated_questions([{"role": "user", "content": "hello"}])

    def raise_url_error(req, timeout: int):
        raise URLError("connection refused")

    monkeypatch.setattr(llm_provider, "urlopen", raise_url_error)
    with pytest.raises(QuestionProviderError):
        request_generated_questions([{"role": "user", "content": "hello"}])


def test_provider_rejects_empty_choices_or_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-secret")
    monkeypatch.setattr(
        llm_provider,
        "urlopen",
        lambda _req, timeout: _FakeHTTPResponse({"choices": []}),
    )

    with pytest.raises(QuestionProviderError):
        request_generated_questions([{"role": "user", "content": "hello"}])


# --- Existing Acknowledge Stub ---


def test_acknowledge_returns_neutral_text() -> None:
    assert (
        acknowledge("What is overfitting?", "It memorizes the training set.")
        == STUB_ACKNOWLEDGEMENT
    )
