"""Evaluation-specific adapter for the shared local LLM service."""

from typing import Final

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

from evaluation.exceptions import EvaluationProviderError

QUESTION_JUDGMENT_SCHEMA: Final = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "enum": [0, 1, 2]},
        "summary": {"type": "string"},
    },
    "required": ["score", "summary"],
    "additionalProperties": False,
}


def request_question_judgment(
    messages: list[dict[str, str]],
) -> ProviderResponse:
    """Request a structured question judgment from the shared local LLM."""
    try:
        return request_structured_output(messages, QUESTION_JUDGMENT_SCHEMA)
    except LocalLLMProviderError as exc:
        raise EvaluationProviderError(str(exc)) from exc


__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_MODEL",
    "DEFAULT_NUM_CTX",
    "DEFAULT_NUM_PREDICT",
    "DEFAULT_TEMPERATURE",
    "DEFAULT_TIMEOUT_SECONDS",
    "EvaluationProviderError",
    "ProviderResponse",
    "QUESTION_JUDGMENT_SCHEMA",
    "request_question_judgment",
]
