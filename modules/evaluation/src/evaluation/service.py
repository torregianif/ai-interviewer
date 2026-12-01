from dataclasses import dataclass

STUB_QUESTION_SCORE = 1
STUB_QUESTION_SUMMARY = "Stub question summary."
STUB_INTERVIEW_SCORE = 1
STUB_INTERVIEW_SUMMARY = "Stub interview summary."
STUB_ACCURACY_MATCHED = 12
STUB_ACCURACY_TOTAL = 15


@dataclass(frozen=True)
class QuestionJudgment:
    score: int
    summary: str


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
