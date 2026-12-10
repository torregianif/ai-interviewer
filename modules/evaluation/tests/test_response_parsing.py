import json

import pytest

from evaluation import (
    EvaluationBusinessRuleError,
    EvaluationSemanticError,
    EvaluationStructureError,
    QuestionJudgment,
)
from evaluation.service import parse_question_judgment


@pytest.mark.parametrize("score", [0, 1, 2])
def test_parse_valid_question_judgment(score: int) -> None:
    raw_response = json.dumps({"score": score, "summary": "Evaluation summary."})

    judgment = parse_question_judgment(raw_response)

    assert isinstance(judgment, QuestionJudgment)
    assert judgment.score == score
    assert judgment.summary == "Evaluation summary."


@pytest.mark.parametrize(
    "raw_response",
    [
        "",
        "Invalid JSON",
        "null",
        "[]",
        "{}",
        '{"score": 2}',
        '{"summary": "Valid summary."}',
        '{"score": 2, "summary": "Valid summary.", "extra": true}',
        '{"score": "2", "summary": "Valid summary."}',
        '{"score": true, "summary": "Valid summary."}',
        '{"score": 1.5, "summary": "Valid summary."}',
        '{"score": 2, "summary": null}',
    ],
)
def test_parse_rejects_invalid_structure(raw_response: str) -> None:
    with pytest.raises(EvaluationStructureError):
        parse_question_judgment(raw_response)


def test_parse_rejects_non_string_response() -> None:
    with pytest.raises(EvaluationStructureError):
        parse_question_judgment(None)


@pytest.mark.parametrize("summary", ["", "   "])
def test_parse_rejects_blank_summary(summary: str) -> None:
    raw_response = json.dumps({"score": 2, "summary": summary})

    with pytest.raises(EvaluationSemanticError):
        parse_question_judgment(raw_response)


@pytest.mark.parametrize("score", [-1, 3])
def test_parse_rejects_out_of_range_score(score: int) -> None:
    raw_response = json.dumps({"score": score, "summary": "Valid summary."})

    with pytest.raises(EvaluationBusinessRuleError):
        parse_question_judgment(raw_response)