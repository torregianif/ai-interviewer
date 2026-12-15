"""Tests for interview-level summary response validation."""

import pytest

from evaluation import (
    EvaluationSemanticError,
    EvaluationStructureError,
)
from evaluation.interview_summary import (
    INTERVIEW_SUMMARY_SCHEMA,
    parse_interview_summary,
)
from evaluation.ollama_provider import QUESTION_JUDGMENT_SCHEMA


def test_interview_summary_schema_is_summary_only():
    assert INTERVIEW_SUMMARY_SCHEMA["required"] == ["summary"]
    assert set(INTERVIEW_SUMMARY_SCHEMA["properties"]) == {"summary"}
    assert INTERVIEW_SUMMARY_SCHEMA["additionalProperties"] is False

    # The question-level contract remains unchanged.
    assert set(QUESTION_JUDGMENT_SCHEMA["properties"]) == {
        "score",
        "summary",
    }


def test_parse_interview_summary_accepts_valid_response():
    raw = '{"summary": "The candidate demonstrated partial understanding."}'

    assert parse_interview_summary(raw) == (
        "The candidate demonstrated partial understanding."
    )


@pytest.mark.parametrize(
    "raw_response",
    [
        None,
        "not-json",
        "{}",
        "null",
        "[]",
        "42",
        '{"summary": null}',
        '{"summary": 123}',
        '{"summary": "Valid.", "score": 100}',
    ],
)
def test_parse_interview_summary_rejects_invalid_structure(
    raw_response,
):
    with pytest.raises(EvaluationStructureError):
        parse_interview_summary(raw_response)


@pytest.mark.parametrize(
    "raw_response",
    [
        '{"summary": ""}',
        '{"summary": "   "}',
    ],
)
def test_parse_interview_summary_rejects_blank_summary(
    raw_response,
):
    with pytest.raises(EvaluationSemanticError):
        parse_interview_summary(raw_response)
