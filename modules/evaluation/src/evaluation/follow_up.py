from dataclasses import dataclass

from evaluation.exceptions import (
    InvalidEvaluationInput,
    InvalidEvaluationResponse,
)
from evaluation.follow_up_prompts import (
    FOLLOW_UP_PROMPT_VERSION,
    build_follow_up_messages,
)
from evaluation.follow_up_response import parse_follow_up_response
from evaluation.ollama_provider import request_follow_up_question
from evaluation.telemetry import evaluate_attempt
from evaluation.service import QuestionJudgment, evaluate_question, validate_question_input


@dataclass(frozen=True)
class FollowUpDecision:
    initial_judgment: QuestionJudgment
    follow_up_question: str | None
    model: str | None = None
    prompt_version: str | None = None


def should_follow_up(
    judgment: QuestionJudgment,
    remaining_follow_ups: int,
) -> bool:
    """Determine whether a follow-up is eligible under the POC policy."""

    if not isinstance(judgment, QuestionJudgment):
        raise InvalidEvaluationInput(
            "Judgment must be a QuestionJudgment."
        )

    if type(remaining_follow_ups) is not int or remaining_follow_ups < 0:
        raise InvalidEvaluationInput(
            "Remaining follow-ups must be a non-negative integer."
        )

    return judgment.score == 1 and remaining_follow_ups > 0


def evaluate_for_follow_up(
    question: str,
    rubric: str,
    answer: str,
    remaining_follow_ups: int,
) -> FollowUpDecision:
    """Evaluate an answer and optionally generate one contextual follow-up."""

    # Reject invalid limits before invoking the LLM.
    if type(remaining_follow_ups) is not int or remaining_follow_ups < 0:
        raise InvalidEvaluationInput(
            "Remaining follow-ups must be a non-negative integer."
        )

    # P1 evaluates the initial answer using the existing rubric.
    initial_judgment = evaluate_question(
        question=question,
        rubric=rubric,
        answers=[answer],
    )

    return decide_follow_up(question, rubric, [answer], initial_judgment, remaining_follow_ups)


def decide_follow_up(
    question: str,
    rubric: str,
    answers: list[str],
    initial_judgment: QuestionJudgment,
    remaining_follow_ups: int,
) -> FollowUpDecision:
    """Decide on a follow-up using the judgment already computed for this turn."""
    validate_question_input(question, rubric, answers)
    # POC eligibility policy: score 1 with available follow-up capacity.
    if not should_follow_up(initial_judgment, remaining_follow_ups):
        return FollowUpDecision(
            initial_judgment=initial_judgment,
            follow_up_question=None,
        )

    messages = build_follow_up_messages(
        question=question,
        rubric=rubric,
        answer="\n\n".join(answers),
        initial_summary=initial_judgment.summary,
    )

    try:
        response, follow_up_question = evaluate_attempt(
            request_follow_up_question, parse_follow_up_response, messages, FOLLOW_UP_PROMPT_VERSION,
        )

    except InvalidEvaluationResponse:
        # Retry once when the model violates the output contract.
        retry_messages = [
            {
                **messages[0],
                "content": (
                    messages[0]["content"]
                    + "\n\nThe previous output failed validation. "
                    "Return valid JSON with exactly one string field: "
                    "'follow_up_question'. "
                    "Use an empty string if no useful follow-up is possible. "
                    "Otherwise return one concise, non-leading question "
                    "ending with a question mark."
                ),
            },
            *messages[1:],
        ]

        response, follow_up_question = evaluate_attempt(
            request_follow_up_question, parse_follow_up_response, retry_messages,
            FOLLOW_UP_PROMPT_VERSION, corrective=True,
        )

    if follow_up_question is None:
        return FollowUpDecision(
            initial_judgment=initial_judgment,
            follow_up_question=None,
        )

    return FollowUpDecision(
        initial_judgment=initial_judgment,
        follow_up_question=follow_up_question,
        model=response.model,
        prompt_version=FOLLOW_UP_PROMPT_VERSION,
    )
