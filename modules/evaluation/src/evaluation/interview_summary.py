"""Structured output contract for interview-level summaries."""

import json
from typing import Final

from evaluation.exceptions import (
    EvaluationSemanticError,
    EvaluationStructureError,
)


INTERVIEW_SUMMARY_SCHEMA: Final = {
    "type": "object",
    "properties": {
        "summary": {
            "type": "string",
        },
    },
    "required": ["summary"],
    "additionalProperties": False,
}


def parse_interview_summary(raw_response: str) -> str:
    """Parse and validate an LLM-generated interview summary."""

    if not isinstance(raw_response, str):
        raise EvaluationStructureError(
            "LLM response must be a string."
        )

    try:
        payload = json.loads(raw_response)
    except json.JSONDecodeError as exc:
        raise EvaluationStructureError(
            "LLM response contains invalid JSON."
        ) from exc

    if (
        not isinstance(payload, dict)
        or set(payload) != {"summary"}
    ):
        raise EvaluationStructureError(
            "Interview response must contain exactly summary."
        )

    summary = payload["summary"]

    if not isinstance(summary, str):
        raise EvaluationStructureError(
            "Summary must be a string."
        )

    if not summary.strip():
        raise EvaluationSemanticError(
            "Summary must be a non-empty string."
        )

    return summary
