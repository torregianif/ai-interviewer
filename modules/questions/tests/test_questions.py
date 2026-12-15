import json

import pytest
from local_llm import LocalLLMProviderError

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
from questions.llm_provider import (
    ProviderResponse,
    question_generation_schema,
    request_generated_questions,
)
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

    def fail_if_called(
        _messages: list[dict[str, str]], _expected_count: int
    ) -> ProviderResponse:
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

    def fake_request(
        messages: list[dict[str, str]], _expected_count: int
    ) -> ProviderResponse:
        captured_messages.append(messages)
        return ProviderResponse(
            content=_valid_payload(count=2),
            model="qwen2.5:3b",
        )

    monkeypatch.setattr(service, "request_generated_questions", fake_request)

    items = generate_questions("Plumber", [], 2)

    assert len(captured_messages) == 1
    assert len(items) == 2
    assert items[0] == GeneratedQuestion(
        competency="Competency 1",
        text="How do you handle scenario 1?",
        rubric="Covers core concept 1 clearly.",
        model="qwen2.5:3b",
        prompt_version=QUESTION_GENERATION_PROMPT_VERSION,
    )


def test_generate_questions_retries_once_on_contract_violation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = iter(
        [
            ProviderResponse(content="{not valid json", model="qwen2.5:3b"),
            ProviderResponse(
                content=_valid_payload(count=2), model="qwen2.5:3b"
            ),
        ]
    )
    seen_messages: list[list[dict[str, str]]] = []

    def fake_request(
        messages: list[dict[str, str]], _expected_count: int
    ) -> ProviderResponse:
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
            ProviderResponse(content="{invalid", model="qwen2.5:3b"),
            ProviderResponse(
                content=_valid_payload(count=1), model="qwen2.5:3b"
            ),
        ]
    )
    monkeypatch.setattr(
        service,
        "request_generated_questions",
        lambda _msgs, _expected_count: next(responses),
    )

    with pytest.raises(QuestionBusinessRuleError):
        generate_questions("Plumber", ["leak detection"], 2)


def test_generate_questions_does_not_retry_provider_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempts = 0

    def failing_request(
        _messages: list[dict[str, str]], _expected_count: int
    ) -> ProviderResponse:
        nonlocal attempts
        attempts += 1
        raise QuestionProviderError("HTTP 503")

    monkeypatch.setattr(service, "request_generated_questions", failing_request)

    with pytest.raises(QuestionProviderError):
        generate_questions("Plumber", ["leak detection"], 2)

    assert attempts == 1


# --- Shared local LLM adapter ---


def test_provider_delegates_to_shared_local_llm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_request(messages, response_schema, *, num_predict):
        captured["messages"] = messages
        captured["schema"] = response_schema
        captured["num_predict"] = num_predict
        return ProviderResponse(content=_valid_payload(2), model="qwen2.5:3b")

    monkeypatch.delenv("QUESTIONS_NUM_PREDICT", raising=False)
    monkeypatch.setattr(llm_provider, "request_structured_output", fake_request)

    messages = [{"role": "user", "content": "hello"}]
    result = request_generated_questions(messages, 2)

    assert captured == {
        "messages": messages,
        "schema": question_generation_schema(2),
        "num_predict": 2048,
    }
    assert result.model == "qwen2.5:3b"


def test_provider_rejects_invalid_question_token_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("QUESTIONS_NUM_PREDICT", "0")

    with pytest.raises(QuestionProviderError, match="QUESTIONS_NUM_PREDICT"):
        request_generated_questions([{"role": "user", "content": "hello"}], 1)


def test_provider_translates_shared_provider_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_args, **_kwargs):
        raise LocalLLMProviderError("Ollama unavailable")

    monkeypatch.setattr(llm_provider, "request_structured_output", fail)

    with pytest.raises(QuestionProviderError, match="Ollama unavailable") as captured:
        request_generated_questions([{"role": "user", "content": "hello"}], 1)

    assert isinstance(captured.value.__cause__, LocalLLMProviderError)


# --- Existing Acknowledge Stub ---


def test_acknowledge_returns_neutral_text() -> None:
    assert (
        acknowledge("What is overfitting?", "It memorizes the training set.")
        == STUB_ACKNOWLEDGEMENT
    )
