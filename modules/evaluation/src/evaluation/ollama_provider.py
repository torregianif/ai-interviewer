"""Evaluation-specific adapter for the shared local LLM service."""

from typing import Any, Final

from local_llm import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    DEFAULT_NUM_CTX,
    DEFAULT_NUM_PREDICT,
    DEFAULT_TEMPERATURE,
    DEFAULT_TIMEOUT_SECONDS,
    LocalLLMProviderError,
    ProviderResponse,
    request_structured_output,
)

from evaluation.follow_up_response import FOLLOW_UP_SCHEMA
from evaluation.exceptions import EvaluationProviderError
from evaluation.interview_summary import INTERVIEW_SUMMARY_SCHEMA

QUESTION_JUDGMENT_SCHEMA: Final = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "enum": [0, 1, 2]},
        "summary": {"type": "string"},
    },
    "required": ["score", "summary"],
    "additionalProperties": False,
}


def _request_structured_judgment(
    messages: list[dict[str, str]],
    schema: dict[str, Any],
) -> ProviderResponse:
    """Request a structured judgment from the shared local LLM."""
    try:
        return request_structured_output(messages, schema)
    except LocalLLMProviderError as exc:
        raise EvaluationProviderError(str(exc)) from exc


def request_question_judgment(
    messages: list[dict[str, str]],
) -> ProviderResponse:
    """Request a question-level judgment from the shared local LLM."""
    return _request_structured_judgment(messages, QUESTION_JUDGMENT_SCHEMA)


def request_interview_summary(
    messages: list[dict[str, str]],
) -> ProviderResponse:
    """Request an interview-level summary from the shared local LLM."""
    return _request_structured_judgment(messages, INTERVIEW_SUMMARY_SCHEMA)


def request_follow_up_question(
    messages: list[dict[str, str]],
) -> ProviderResponse:
    """Request one contextual follow-up using the shared Ollama provider."""
    return _request_structured_judgment(messages, FOLLOW_UP_SCHEMA)


__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_MODEL",
    "DEFAULT_NUM_CTX",
    "DEFAULT_NUM_PREDICT",
    "DEFAULT_TEMPERATURE",
    "DEFAULT_TIMEOUT_SECONDS",
    "EvaluationProviderError",
    "INTERVIEW_SUMMARY_SCHEMA",
    "ProviderResponse",
    "QUESTION_JUDGMENT_SCHEMA",
    "request_interview_summary",
    "request_question_judgment",
    "FOLLOW_UP_SCHEMA",
    "request_follow_up_question",
]
