"""Question-generation adapter for the shared local LLM service."""

import os
from typing import Any, Final

from local_llm import (
    LocalLLMProviderError,
    ProviderResponse,
    request_structured_output,
)

from questions.exceptions import QuestionProviderError

DEFAULT_NUM_PREDICT: Final = 2048


def _positive_int_env(name: str, default: int) -> int:
    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise QuestionProviderError(f"{name} must be a positive integer.") from exc
    if value <= 0:
        raise QuestionProviderError(f"{name} must be a positive integer.")
    return value


def question_generation_schema(expected_count: int) -> dict[str, Any]:
    """Build the Ollama JSON schema for the requested number of questions."""
    return {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "minItems": expected_count,
                "maxItems": expected_count,
                "items": {
                    "type": "object",
                    "properties": {
                        "competency": {"type": "string"},
                        "text": {"type": "string"},
                        "rubric": {"type": "string"},
                    },
                    "required": ["competency", "text", "rubric"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["questions"],
        "additionalProperties": False,
    }


def request_generated_questions(
    messages: list[dict[str, str]],
    expected_count: int,
) -> ProviderResponse:
    """Request structured interview questions from the shared local LLM."""
    num_predict = _positive_int_env(
        "QUESTIONS_NUM_PREDICT", DEFAULT_NUM_PREDICT
    )
    try:
        return request_structured_output(
            messages,
            question_generation_schema(expected_count),
            num_predict=num_predict,
        )
    except LocalLLMProviderError as exc:
        raise QuestionProviderError(str(exc)) from exc


__all__ = [
    "DEFAULT_NUM_PREDICT",
    "ProviderResponse",
    "question_generation_schema",
    "request_generated_questions",
]
