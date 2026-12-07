import json
import pytest

from evaluation import QuestionJudgment
from evaluation.service import (
    InvalidEvaluationResponse,
    parse_question_judgment,
)


@pytest.mark.parametrize("score", [0, 1, 2])
def test_parse_valid_question_judgment(score: int) -> None:
    raw_response = json.dumps(
        {
            "score": score,
            "summary": "Evaluation summary.",
        }
    )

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
        '{"score": 3, "summary": "Valid summary."}',
        '{"score": 2, "summary": ""}',
        '{"score": 2, "summary": null}',
    ],
)
def test_parse_invalid_question_judgment(raw_response: str) -> None:
    with pytest.raises(InvalidEvaluationResponse):
        parse_question_judgment(raw_response)


def test_parse_rejects_non_string_response() -> None:
    with pytest.raises(InvalidEvaluationResponse):
        parse_question_judgment(None)
