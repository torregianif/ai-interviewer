import json

import pytest

from evaluation.exceptions import (
    EvaluationSemanticError,
    EvaluationStructureError,
)
from evaluation.follow_up_response import (
    FOLLOW_UP_SCHEMA,
    MAX_FOLLOW_UP_LENGTH,
    parse_follow_up_response,
)


def response(question):
    return json.dumps({"follow_up_question": question})


def test_follow_up_schema():
    assert FOLLOW_UP_SCHEMA["type"] == "object"
    assert FOLLOW_UP_SCHEMA["required"] == ["follow_up_question"]
    assert FOLLOW_UP_SCHEMA["additionalProperties"] is False
    assert FOLLOW_UP_SCHEMA["properties"]["follow_up_question"]["type"] == "string"


@pytest.mark.parametrize(
    "question",
    [
        "What led you to separate the installer engine from the UI?",
        "How did you verify that the race condition was resolved?",
    ],
)
def test_accepts_valid_follow_up(question):
    assert parse_follow_up_response(response(question)) == question


def test_trims_valid_question():
    result = parse_follow_up_response(
        response("  What trade-offs did you consider?  ")
    )
    assert result == "What trade-offs did you consider?"


@pytest.mark.parametrize("question", ["", " ", "   "])
def test_empty_question_means_no_follow_up(question):
    assert parse_follow_up_response(response(question)) is None


@pytest.mark.parametrize("raw", [None, 123, [], {}])
def test_rejects_non_string_response(raw):
    with pytest.raises(EvaluationStructureError):
        parse_follow_up_response(raw)


@pytest.mark.parametrize("raw", ["", "{", "not JSON"])
def test_rejects_invalid_json(raw):
    with pytest.raises(EvaluationStructureError):
        parse_follow_up_response(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "null",
        "[]",
        '"What happened?"',
        '{"question": "What happened?"}',
        '{"follow_up_question": "What happened?", "score": 1}',
    ],
)
def test_rejects_invalid_structure(raw):
    with pytest.raises(EvaluationStructureError):
        parse_follow_up_response(raw)


@pytest.mark.parametrize("value", [None, 1, True, [], {}])
def test_rejects_non_string_question(value):
    with pytest.raises(EvaluationStructureError):
        parse_follow_up_response(response(value))


@pytest.mark.parametrize(
    "question",
    [
        "Explain your decision.",
        "Why did you refactor? What changed?",
        "Why did you refactor? Please explain.",
        "What changed\nin the architecture?",
        "What\rchanged in the architecture?",
        "A" * MAX_FOLLOW_UP_LENGTH + "?",
    ],
)
def test_rejects_invalid_question_semantics(question):
    with pytest.raises(EvaluationSemanticError):
        parse_follow_up_response(response(question))


def test_accepts_maximum_question_length():
    question = "A" * (MAX_FOLLOW_UP_LENGTH - 1) + "?"

    assert len(question) == MAX_FOLLOW_UP_LENGTH
    assert parse_follow_up_response(response(question)) == question
