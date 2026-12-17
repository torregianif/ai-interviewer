import pytest

from evaluation import InvalidEvaluationInput, QuestionJudgment
from evaluation.follow_up import FollowUpDecision, should_follow_up


@pytest.mark.parametrize(
    ("score", "remaining", "expected"),
    [
        (0, 1, False),
        (1, 1, True),
        (2, 1, False),
        (0, 0, False),
        (1, 0, False),
        (2, 0, False),
        (1, 2, True),
    ],
)
def test_follow_up_eligibility(score, remaining, expected):
    judgment = QuestionJudgment(
        score=score,
        summary="Test evaluation.",
    )

    assert should_follow_up(judgment, remaining) is expected


@pytest.mark.parametrize(
    "invalid_judgment",
    [None, "invalid", {"score": 1}],
)
def test_rejects_invalid_judgment(invalid_judgment):
    with pytest.raises(InvalidEvaluationInput):
        should_follow_up(invalid_judgment, 1)


@pytest.mark.parametrize(
    "remaining",
    [-1, True, 1.5, "1", None],
)
def test_rejects_invalid_remaining_follow_ups(remaining):
    judgment = QuestionJudgment(score=1, summary="Partial answer.")

    with pytest.raises(InvalidEvaluationInput):
        should_follow_up(judgment, remaining)


def test_follow_up_decision_preserves_initial_judgment():
    judgment = QuestionJudgment(
        score=1,
        summary="The answer lacks technical details.",
    )

    decision = FollowUpDecision(
        initial_judgment=judgment,
        follow_up_question=None,
    )

    assert decision.initial_judgment is judgment
    assert decision.follow_up_question is None
    assert decision.model is None
    assert decision.prompt_version is None
