import json
from typing import Final

from evaluation.exceptions import (
    EvaluationSemanticError,
    EvaluationStructureError,
)

MAX_FOLLOW_UP_LENGTH: Final = 240

FOLLOW_UP_SCHEMA: Final = {
    "type": "object",
    "properties": {
        "follow_up_question": {"type": "string"},
    },
    "required": ["follow_up_question"],
    "additionalProperties": False,
}


def parse_follow_up_response(raw_response: str) -> str | None:
    """Validate one contextual follow-up question or no follow-up."""

    if not isinstance(raw_response, str):
        raise EvaluationStructureError(
            "Follow-up response must be a string."
        )

    try:
        payload = json.loads(raw_response)
    except json.JSONDecodeError as exc:
        raise EvaluationStructureError(
            "Follow-up response contains invalid JSON."
        ) from exc

    if not isinstance(payload, dict) or set(payload) != {
        "follow_up_question"
    }:
        raise EvaluationStructureError(
            "Follow-up response must contain exactly follow_up_question."
        )

    question = payload["follow_up_question"]

    if not isinstance(question, str):
        raise EvaluationStructureError(
            "Follow-up question must be a string."
        )

    question = question.strip()

    if not question:
        return None

    if (
        len(question) > MAX_FOLLOW_UP_LENGTH
        or "\n" in question
        or "\r" in question
        or question.count("?") != 1
        or not question.endswith("?")
    ):
        raise EvaluationSemanticError(
            "Follow-up must be one concise question."
        )

    return question
