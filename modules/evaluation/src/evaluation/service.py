from dataclasses import dataclass
from typing import Final

STUB_QUESTION_SCORE = 1
STUB_QUESTION_SUMMARY = "Stub question summary."
STUB_INTERVIEW_SCORE = 1
STUB_INTERVIEW_SUMMARY = "Stub interview summary."
STUB_ACCURACY_MATCHED = 12
STUB_ACCURACY_TOTAL = 15
VALID_QUESTION_SCORES: Final = frozenset({0, 1, 2})


@dataclass(frozen=True)
class QuestionJudgment:
    """Represent a validated judgment for one interview question.

    Scores follow the team's agreed three-level scale:
    0 = incorrect, 1 = partially correct, 2 = correct.
    """

    score: int
    summary: str

    def __post_init__(self) -> None:
        # bool is a subclass of int in Python, so checking the exact
        # type prevents True and False from being accepted as scores.
        if type(self.score) is not int or self.score not in VALID_QUESTION_SCORES:
            raise ValueError("Score must be an integer between 0 and 2.")

        # Validate at construction time so malformed judgments cannot
        # propagate to interview aggregation or downstream services.
        if not isinstance(self.summary, str) or not self.summary.strip():
            raise ValueError("Summary must be a non-empty string.")


@dataclass(frozen=True)
class InterviewJudgment:
    score: int
    summary: str


@dataclass(frozen=True)
class AccuracyRun:
    matched: int
    total: int


def evaluate_question(question: str, rubric: str, answers: list[str]) -> QuestionJudgment:
    del question, rubric, answers
    return QuestionJudgment(score=STUB_QUESTION_SCORE, summary=STUB_QUESTION_SUMMARY)


def evaluate_interview(question_judgments: list[QuestionJudgment]) -> InterviewJudgment:
    del question_judgments
    return InterviewJudgment(score=STUB_INTERVIEW_SCORE, summary=STUB_INTERVIEW_SUMMARY)


def accuracy_run() -> AccuracyRun:
    return AccuracyRun(matched=STUB_ACCURACY_MATCHED, total=STUB_ACCURACY_TOTAL)
