"""Single point of contact between the API and the questions module.

Interviews for a custom role get their questions from here. Replace the module
call below once the real questions module is merged; the rest of the API only
depends on QuestionGenerator.
"""

from dataclasses import dataclass
from typing import Protocol

from questions import generate_questions


@dataclass(frozen=True)
class GeneratedQuestion:
    text: str
    rubric: str | None


class QuestionGenerator(Protocol):
    def generate(
        self, role: str, skills: list[str], limit: int
    ) -> list[GeneratedQuestion]:
        ...


class ModuleQuestionGenerator:
    def generate(
        self, role: str, skills: list[str], limit: int
    ) -> list[GeneratedQuestion]:
        # TODO(questions module): replace with the real LLM flow when it is merged:
        #   1. understand the custom role and its skills,
        #   2. elicit at most `limit` competencies (never more than 10),
        #   3. generate one question per competency, shaped like a bank question
        #      (text + rubric), so it can be evaluated like a predefined role.
        # Today `generate_questions` is a stub that returns placeholder texts and
        # no rubric, so `rubric` stays None until the module provides it.
        texts = generate_questions(role, skills, limit)
        return [GeneratedQuestion(text=text, rubric=None) for text in texts]


def get_question_generator() -> QuestionGenerator:
    return ModuleQuestionGenerator()
