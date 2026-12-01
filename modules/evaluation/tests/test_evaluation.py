from evaluation import accuracy_run, evaluate_interview, evaluate_question
from evaluation.service import (
    STUB_ACCURACY_MATCHED,
    STUB_ACCURACY_TOTAL,
    STUB_INTERVIEW_SCORE,
    STUB_INTERVIEW_SUMMARY,
    STUB_QUESTION_SCORE,
    STUB_QUESTION_SUMMARY,
)


def test_evaluate_question_returns_fixed_judgment() -> None:
    judgment = evaluate_question("What is overfitting?", "mentions generalization", ["It memorizes."])

    assert judgment.score == STUB_QUESTION_SCORE
    assert judgment.summary == STUB_QUESTION_SUMMARY


def test_evaluate_interview_returns_fixed_judgment() -> None:
    question_judgment = evaluate_question("What is overfitting?", "", ["It memorizes."])
    interview_judgment = evaluate_interview([question_judgment])

    assert interview_judgment.score == STUB_INTERVIEW_SCORE
    assert interview_judgment.summary == STUB_INTERVIEW_SUMMARY


def test_accuracy_run_returns_reference_agreement() -> None:
    run = accuracy_run()

    assert run.matched == STUB_ACCURACY_MATCHED
    assert run.total == STUB_ACCURACY_TOTAL
