
"""Tests for deterministic interview-level scoring."""

import pytest

from evaluation import InvalidEvaluationInput
from evaluation.interview_scoring import aggregate_interview_score


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        ([0], 0),
        ([1], 50),
        ([2], 100),
        ([0, 0, 0], 0),
        ([1, 1, 1], 50),
        ([2, 1, 0], 50),
        ([2, 2, 1], 83),
        ([2, 2, 2], 100),
        ([1, 0, 0, 0], 13),
        ([0, 0, 1], 17),
    ],
)
def test_aggregate_interview_score(scores, expected):
    assert aggregate_interview_score(scores) == expected


@pytest.mark.parametrize(
    "invalid_scores",
    [
        [],
        None,
        (),
        "1,2",
        [True],
        [1.5],
        [-1],
        [3],
        [0, None],
    ],
)
def test_aggregate_interview_score_rejects_invalid_input(
    invalid_scores,
):
    with pytest.raises(InvalidEvaluationInput):
        aggregate_interview_score(invalid_scores)
