"""Deterministic scoring for completed interviews."""

from evaluation.exceptions import InvalidEvaluationInput


def aggregate_interview_score(scores: list[int]) -> int:
    """Calculate an equal-weight interview score on a 0-100 scale."""

    if not isinstance(scores, list) or not scores:
        raise InvalidEvaluationInput(
            "Scores must be a non-empty list."
        )

    if any(
        type(score) is not int or score not in (0, 1, 2)
        for score in scores
    ):
        raise InvalidEvaluationInput(
            "Each score must be an integer between 0 and 2."
        )

    count = len(scores)
    total = sum(scores)

    # Exact integer arithmetic with round-half-up behavior.
    return (100 * total + count) // (2 * count)
