from dataclasses import dataclass, replace
import json
from typing import Final

from questions.exceptions import (
    InvalidQuestionInput,
    InvalidQuestionResponse,
    QuestionBusinessRuleError,
    QuestionSemanticError,
    QuestionStructureError,
)
from questions.llm_provider import request_generated_questions
from questions.prompts import (
    QUESTION_GENERATION_PROMPT_VERSION,
    build_generation_messages,
    build_retry_messages,
)

STUB_ACKNOWLEDGEMENT: Final = "Thank you. Let's continue."
MAX_QUESTIONS: Final = 10
EXPECTED_ITEM_KEYS: Final = frozenset({"competency", "text", "rubric"})


@dataclass(frozen=True)
class GeneratedQuestion:
    """Represent one validated generated interview question and its grading rubric."""

    competency: str
    text: str
    rubric: str
    model: str | None = None
    prompt_version: str | None = None

    def __post_init__(self) -> None:
        for field_name in ("competency", "text", "rubric"):
            value = getattr(self, field_name)
            if not isinstance(value, str):
                raise QuestionStructureError(
                    f"Question field '{field_name}' must be a string."
                )
            if not value.strip():
                raise QuestionSemanticError(
                    f"Question field '{field_name}' must be a non-empty string."
                )


def _validate_generation_input(
    role: str,
    skills: list[str],
    limit: int,
) -> None:
    """Validate inputs before sending a request to the LLM provider."""
    if not isinstance(role, str) or not role.strip():
        raise InvalidQuestionInput("Role must be a non-empty string.")

    if not isinstance(skills, list):
        raise InvalidQuestionInput("Skills must be a list of non-empty strings.")

    if any(not isinstance(skill, str) or not skill.strip() for skill in skills):
        raise InvalidQuestionInput("Each skill must be a non-empty string.")

    # Reject booleans, which Python otherwise treats as integers.
    if type(limit) is not int or limit < 1 or limit > MAX_QUESTIONS:
        raise InvalidQuestionInput(
            f"Limit must be an integer between 1 and {MAX_QUESTIONS}."
        )


def parse_generated_questions(
    raw_response: str,
    expected_count: int,
) -> list[GeneratedQuestion]:
    """Parse and deterministically validate generated questions from LLM JSON."""
    if not isinstance(raw_response, str):
        raise QuestionStructureError("LLM response must be a string.")

    try:
        payload = json.loads(raw_response)
    except json.JSONDecodeError as exc:
        raise QuestionStructureError("LLM response contains invalid JSON.") from exc

    if not isinstance(payload, dict) or set(payload) != {"questions"}:
        raise QuestionStructureError(
            'LLM response must be a JSON object with a single "questions" key.'
        )

    raw_items = payload["questions"]
    if not isinstance(raw_items, list):
        raise QuestionStructureError('"questions" must be a JSON array.')

    questions: list[GeneratedQuestion] = []
    seen_texts: set[str] = set()

    for item in raw_items:
        if not isinstance(item, dict) or set(item) != EXPECTED_ITEM_KEYS:
            raise QuestionStructureError(
                'Each question item must contain exactly "competency", "text", and "rubric".'
            )

        competency = item["competency"]
        text = item["text"]
        rubric = item["rubric"]
        if not (
            isinstance(competency, str)
            and isinstance(text, str)
            and isinstance(rubric, str)
        ):
            raise QuestionStructureError(
                'Fields "competency", "text", and "rubric" must be strings.'
            )

        question = GeneratedQuestion(
            competency=competency.strip(),
            text=text.strip(),
            rubric=rubric.strip(),
        )

        normalized_text = " ".join(question.text.lower().split())
        if normalized_text in seen_texts:
            raise QuestionSemanticError(
                "LLM response contains duplicate interview questions."
            )
        seen_texts.add(normalized_text)
        questions.append(question)

    if len(questions) != expected_count:
        raise QuestionBusinessRuleError(
            f"Expected {expected_count} questions, got {len(questions)}."
        )

    return questions


def generate_questions(
    role: str,
    skills: list[str],
    limit: int,
) -> list[GeneratedQuestion]:
    """Generate distinct interview questions and rubrics for a custom role."""
    _validate_generation_input(role, skills, limit)

    messages = build_generation_messages(role=role, skills=skills, limit=limit)
    response = request_generated_questions(messages, limit)

    try:
        questions = parse_generated_questions(response.content, expected_count=limit)
    except InvalidQuestionResponse as exc:
        # Allow one corrective retry for contract violations.
        # Provider and input failures propagate without retrying.
        retry_messages = build_retry_messages(
            messages, limit=limit, reason=str(exc)
        )
        response = request_generated_questions(retry_messages, limit)
        questions = parse_generated_questions(response.content, expected_count=limit)

    return [
        replace(
            question,
            model=response.model,
            prompt_version=QUESTION_GENERATION_PROMPT_VERSION,
        )
        for question in questions
    ]


def acknowledge(question: str, answer: str) -> str:
    del question, answer
    return STUB_ACKNOWLEDGEMENT
