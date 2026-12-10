import json
from dataclasses import dataclass, replace
from typing import Final

from evaluation.exceptions import (
    EvaluationBusinessRuleError,
    EvaluationSemanticError,
    EvaluationStructureError,
    InvalidEvaluationInput,
    InvalidEvaluationResponse,
)
from evaluation.ollama_provider import request_question_judgment
from evaluation.prompts import (
    QUESTION_PROMPT_VERSION,
    build_question_messages,
)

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
    model: str | None = None
    prompt_version: str | None = None

    def __post_init__(self) -> None:
        # Reject booleans, which Python otherwise treats as integers.
        if type(self.score) is not int:
            raise EvaluationStructureError("Score must be an integer.")

        if not isinstance(self.summary, str):
            raise EvaluationStructureError("Summary must be a non-empty string.")

        if self.score not in VALID_QUESTION_SCORES:
            raise EvaluationBusinessRuleError(
                "Score must be an integer between 0 and 2."
            )

        if not self.summary.strip():
            raise EvaluationSemanticError("Summary must be a non-empty string.")


def parse_question_judgment(raw_response: str) -> QuestionJudgment:
    """Parse the response and validate the question judgment."""

    if not isinstance(raw_response, str):
        raise EvaluationStructureError("LLM response must be a string.")

    try:
        payload = json.loads(raw_response)
    except json.JSONDecodeError as exc:
        raise EvaluationStructureError(
            "LLM response contains invalid JSON."
        ) from exc

    if not isinstance(payload, dict) or set(payload) != {"score", "summary"}:
        raise EvaluationStructureError(
            "LLM response must contain exactly score and summary."
        )

    return QuestionJudgment(
        score=payload["score"],
        summary=payload["summary"],
    )


@dataclass(frozen=True)
class InterviewJudgment:
    score: int
    summary: str


@dataclass(frozen=True)
class AccuracyRun:
    matched: int
    total: int


def _validate_question_input(
    question: str,
    rubric: str,
    answers: list[str],
) -> None:
    """Validate interview data before requesting an LLM evaluation."""

    if not isinstance(question, str) or not question.strip():
        raise InvalidEvaluationInput(
            "Question must be a non-empty string."
        )

    if not isinstance(rubric, str) or not rubric.strip():
        raise InvalidEvaluationInput(
            "Rubric must be a non-empty string."
        )

    if not isinstance(answers, list) or not answers:
        raise InvalidEvaluationInput(
            "Answers must be a non-empty list."
        )

    # Reject invalid transcripts instead of treating missing data
    # as evidence of an incorrect candidate answer.
    if any(
        not isinstance(answer, str) or not answer.strip()
        for answer in answers
    ):
        raise InvalidEvaluationInput(
            "Each answer must be a non-empty string."
        )


def evaluate_question(
    question: str,
    rubric: str,
    answers: list[str],
) -> QuestionJudgment:
    """Evaluate candidate answers using an LLM as a judge."""

    _validate_question_input(question, rubric, answers)

    messages = build_question_messages(
        question=question,
        rubric=rubric,
        answers=answers,
    )

    response = request_question_judgment(messages)

    try:
        judgment = parse_question_judgment(response.content)

    except InvalidEvaluationResponse:
        # Allow one corrective retry for contract violations.
        # Provider failures are propagated without retrying.
        retry_messages = [
            {
                **messages[0],
                "content": (
                    messages[0]["content"]
                    + "\n\nThe previous output failed contract validation. "
                    "Return only a valid JSON object containing an integer "
                    "score of 0, 1, or 2 and a non-empty summary."
                ),
            },
            *messages[1:],
        ]

        response = request_question_judgment(retry_messages)
        judgment = parse_question_judgment(response.content)

    # Attach execution metadata from trusted application components
    # rather than relying on the LLM to generate it.
    return replace(
        judgment,
        model=response.model,
        prompt_version=QUESTION_PROMPT_VERSION,
    )


def evaluate_interview(question_judgments: list[QuestionJudgment]) -> InterviewJudgment:
    """Return a temporary placeholder for interview-level evaluation.

    The separate interview-level P1 will aggregate validated question
    scores deterministically in Python and use the LLM to generate the
    final interview summary.

    The current return value is intended for interface compatibility
    and must not be treated as an actual interview evaluation.
    """
    del question_judgments
    return InterviewJudgment(
        score=STUB_INTERVIEW_SCORE,
        summary=STUB_INTERVIEW_SUMMARY,
    )


def accuracy_run() -> AccuracyRun:
    """Return placeholder agreement counts for the evaluation interface.

    Future accuracy validation will compare model judgments against
    a reference dataset. The current values are fixed placeholders
    and do not represent measured model performance.
    """
    return AccuracyRun(
        matched=STUB_ACCURACY_MATCHED,
        total=STUB_ACCURACY_TOTAL,
    )
