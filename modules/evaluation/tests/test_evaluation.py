import pytest
from evaluation import (
    QuestionJudgment,
    accuracy_run,
    evaluate_interview,
    evaluate_question,
)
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

@pytest.mark.parametrize("score", [0, 1, 2])
def test_question_judgment_accepts_valid_scores(score: int) -> None:
    """Accept each score defined by the team's evaluation scale."""
    judgment = QuestionJudgment(score=score, summary="Valid evaluation.")

    assert judgment.score == score
    assert judgment.summary == "Valid evaluation."


@pytest.mark.parametrize("score", [-1, 3, True, 1.5, "2", None])
def test_question_judgment_rejects_invalid_scores(score: object) -> None:
    """Reject out-of-range values and incorrectly typed scores."""
    with pytest.raises(ValueError, match="Score must be an integer"):
        QuestionJudgment(score=score, summary="Valid evaluation.")


@pytest.mark.parametrize("summary", ["", "   ", None, 123])
def test_question_judgment_rejects_invalid_summaries(
    summary: object,
) -> None:
    """Reject missing, blank, or non-text evaluation summaries."""
    with pytest.raises(ValueError, match="Summary must be a non-empty"):
        QuestionJudgment(score=1, summary=summary)