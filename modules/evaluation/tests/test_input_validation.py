import pytest

from evaluation import evaluate_question
from evaluation.service import InvalidEvaluationInput


@pytest.mark.parametrize("question", [None, 123, "", "   "])
def test_rejects_invalid_question(question: object) -> None:
    with pytest.raises(
        InvalidEvaluationInput,
        match="Question must be a non-empty string",
    ):
        evaluate_question(
            question=question,
            rubric="Valid evaluation rubric.",
            answers=["Valid candidate answer."],
        )


@pytest.mark.parametrize("rubric", [None, 123, "", "   "])
def test_rejects_invalid_rubric(rubric: object) -> None:
    with pytest.raises(
        InvalidEvaluationInput,
        match="Rubric must be a non-empty string",
    ):
        evaluate_question(
            question="What is overfitting?",
            rubric=rubric,
            answers=["Valid candidate answer."],
        )


@pytest.mark.parametrize(
    "answers",
    [
        None,
        "Not a list",
        [],
        ("Answer in a tuple",),
    ],
)
def test_rejects_invalid_answers_container(answers: object) -> None:
    with pytest.raises(
        InvalidEvaluationInput,
        match="Answers must be a non-empty list",
    ):
        evaluate_question(
            question="What is overfitting?",
            rubric="Valid evaluation rubric.",
            answers=answers,
        )


@pytest.mark.parametrize(
    "answers",
    [
        [""],
        ["   "],
        [None],
        ["Valid answer.", 123],
    ],
)
def test_rejects_invalid_answer_items(answers: list) -> None:
    with pytest.raises(
        InvalidEvaluationInput,
        match="Each answer must be a non-empty string",
    ):
        evaluate_question(
            question="What is overfitting?",
            rubric="Valid evaluation rubric.",
            answers=answers,
        )
