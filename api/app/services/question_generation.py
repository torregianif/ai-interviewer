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
        generated = generate_questions(role, skills, limit)
        return [
            GeneratedQuestion(text=item.text, rubric=item.rubric)
            for item in generated
        ]


def get_question_generator() -> QuestionGenerator:
    return ModuleQuestionGenerator()
