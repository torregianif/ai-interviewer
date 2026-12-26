from dataclasses import dataclass
import json
import logging
import uuid

from fastapi import Depends

from app.errors import APIError
from app.repositories.interviews import (
    CreatedInterview,
    InterviewDetailRecord,
    InterviewListRecord,
    InterviewRepository,
    NewInterview,
    NewQuestion,
    get_interview_repository,
)
from app.repositories.settings import SettingsRepository, get_settings_repository
from app.services.question_generation import (
    QuestionGenerator,
    get_question_generator,
)

logger = logging.getLogger(__name__)

# Values stored in the database. `source` is limited to these two values by a
# CHECK constraint on interview and interview_question.
INTERVIEW_STATUS_CREATED = "created"
SOURCE_BANK = "bank"
SOURCE_GENERATED = "generated"

# A custom role always generates 3 questions, matching the seeded bank size.
CUSTOM_ROLE_QUESTION_COUNT = 3


@dataclass(frozen=True)
class CandidateInput:
    first_name: str
    last_name: str
    email: str


@dataclass(frozen=True)
class PredefinedRoleInput:
    role_id: uuid.UUID


@dataclass(frozen=True)
class CustomRoleInput:
    name: str
    skills: list[str]


RoleInput = PredefinedRoleInput | CustomRoleInput


@dataclass(frozen=True)
class PreparedQuestions:
    role_id: uuid.UUID | None
    role_name: str
    skills: str | None
    source: str
    questions: list[NewQuestion]


class InterviewService:
    def __init__(
        self,
        interviews: InterviewRepository,
        settings: SettingsRepository,
        question_generator: QuestionGenerator,
    ) -> None:
        self._interviews = interviews
        self._settings = settings
        self._question_generator = question_generator

    def create_interview(
        self, candidate: CandidateInput, role: RoleInput
    ) -> CreatedInterview:
        settings = self._settings.get_settings()
        if settings is None:
            # The seed in db/ always creates this row, so a missing row means the
            # database was not seeded. Retrying will not fix it.
            raise APIError(
                status_code=500,
                detail="Interview settings are not configured.",
                error_code="SETTINGS_NOT_CONFIGURED",
                retryable=False,
            )

        # Questions are resolved before anything is written, so a failure here
        # (unknown role, empty bank, generator down) leaves no partial rows.
        if isinstance(role, PredefinedRoleInput):
            prepared = self._prepare_predefined(role, settings.question_limit)
            question_limit = settings.question_limit
        else:
            prepared = self._prepare_custom(role)
            question_limit = CUSTOM_ROLE_QUESTION_COUNT

        # The interview keeps its own copy of the settings, so later changes to
        # /settings only affect new interviews.
        return self._interviews.create_interview(
            NewInterview(
                first_name=candidate.first_name,
                last_name=candidate.last_name,
                email=candidate.email,
                role_id=prepared.role_id,
                role_name=prepared.role_name,
                skills=prepared.skills,
                source=prepared.source,
                status=INTERVIEW_STATUS_CREATED,
                question_limit=question_limit,
                answer_time_seconds=settings.answer_time_seconds,
                max_follow_ups=settings.max_follow_ups,
                questions=prepared.questions,
            )
        )

    def list_interviews(self) -> list[InterviewListRecord]:
        return self._interviews.list_interviews()

    def get_interview(self, interview_id: uuid.UUID) -> InterviewDetailRecord:
        interview = self._interviews.get_interview(interview_id)
        if interview is None:
            raise APIError(
                status_code=404,
                detail="Interview not found.",
                error_code="INTERVIEW_NOT_FOUND",
                retryable=False,
            )
        return interview

    def _prepare_predefined(
        self, role: PredefinedRoleInput, question_limit: int
    ) -> PreparedQuestions:
        found = self._interviews.find_role(role.role_id)
        if found is None:
            raise APIError(
                status_code=404,
                detail="The selected role does not exist.",
                error_code="ROLE_NOT_FOUND",
                retryable=False,
            )
        bank = self._interviews.list_bank_questions(found.id, question_limit)
        if not bank:
            raise APIError(
                status_code=409,
                detail="The selected role has no questions yet.",
                error_code="ROLE_HAS_NO_QUESTIONS",
                retryable=False,
            )
        return PreparedQuestions(
            role_id=found.id,
            role_name=found.name,
            skills=None,
            source=SOURCE_BANK,
            questions=[
                NewQuestion(text=q.text, rubric=q.rubric, source=SOURCE_BANK)
                for q in bank
            ],
        )

    def _prepare_custom(self, role: CustomRoleInput) -> PreparedQuestions:
        limit = CUSTOM_ROLE_QUESTION_COUNT
        # Generation will call an LLM and can take seconds; do not hold a
        # database connection while waiting for it.
        self._interviews.end_read_transaction()
        try:
            generated = self._question_generator.generate(role.name, role.skills, limit)
        except Exception as exc:
            logger.exception("Question generation failed", exc_info=exc)
            raise question_generation_failed() from exc

        # Drop blank questions before applying the limit, so a blank one does not
        # take the place of a valid question further down the list.
        usable = [q for q in generated if q.text and q.text.strip()]
        questions = [
            NewQuestion(text=q.text.strip(), rubric=q.rubric, source=SOURCE_GENERATED)
            for q in usable[:limit]
        ]
        if not questions:
            logger.error("Question generation returned no usable questions")
            raise question_generation_failed()

        return PreparedQuestions(
            role_id=None,
            role_name=role.name,
            skills=json.dumps(role.skills),
            source=SOURCE_GENERATED,
            questions=questions,
        )


def question_generation_failed() -> APIError:
    return APIError(
        status_code=503,
        detail="Questions for this role could not be generated. Try again.",
        error_code="QUESTION_GENERATION_FAILED",
        retryable=True,
    )


def get_interview_service(
    interviews: InterviewRepository = Depends(get_interview_repository),
    settings: SettingsRepository = Depends(get_settings_repository),
    question_generator: QuestionGenerator = Depends(get_question_generator),
) -> InterviewService:
    return InterviewService(interviews, settings, question_generator)
