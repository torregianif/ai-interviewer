from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.errors import ErrorResponse
from app.services.interviews import (
    CandidateInput,
    CustomRoleInput,
    InterviewService,
    PredefinedRoleInput,
    RoleInput,
    get_interview_service,
)

router = APIRouter(prefix="/interviews", tags=["interviews"])

# Same limits the start-interview form checks in ui/src/start-interview/utils.ts.
NAME_MAX_LENGTH = 80
EMAIL_MAX_LENGTH = 254
EMAIL_PATTERN = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
SKILL_MAX_LENGTH = 40
SKILL_MAX_COUNT = 12

Name = Annotated[str, Field(min_length=1, max_length=NAME_MAX_LENGTH)]
Skill = Annotated[str, Field(min_length=1, max_length=SKILL_MAX_LENGTH)]


class CreateInterviewRequest(BaseModel):
    """Send either `roleId` (predefined role) or `customRole` with `skills`."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    firstName: Name
    lastName: Name
    email: Annotated[str, Field(max_length=EMAIL_MAX_LENGTH, pattern=EMAIL_PATTERN)]
    roleId: UUID | None = None
    customRole: Name | None = None
    skills: Annotated[list[Skill], Field(max_length=SKILL_MAX_COUNT)] | None = None

    @model_validator(mode="after")
    def require_exactly_one_role(self) -> "CreateInterviewRequest":
        if (self.roleId is None) == (self.customRole is None):
            raise ValueError("Send exactly one of roleId or customRole.")
        if self.roleId is not None and "skills" in self.model_fields_set:
            raise ValueError("skills can only be sent with customRole.")
        return self

    def candidate(self) -> CandidateInput:
        return CandidateInput(
            first_name=self.firstName, last_name=self.lastName, email=self.email
        )

    def role(self) -> RoleInput:
        if self.roleId is not None:
            return PredefinedRoleInput(role_id=self.roleId)
        # require_exactly_one_role guarantees customRole is set here.
        return CustomRoleInput(
            name=self.customRole or "", skills=unique_skills(self.skills)
        )


def unique_skills(skills: list[str] | None) -> list[str]:
    """Drop repeated skills ignoring case, keeping the first spelling and order."""
    seen: set[str] = set()
    unique: list[str] = []
    for skill in skills or []:
        key = skill.lower()
        if key not in seen:
            seen.add(key)
            unique.append(skill)
    return unique


class InterviewQuestionItem(BaseModel):
    id: UUID
    position: int
    text: str


class CreateInterviewResponse(BaseModel):
    # snake_case on purpose: this is the contract agreed in the spec.
    id: UUID
    candidate_id: UUID
    answer_time_seconds: int
    max_follow_ups: int
    questions: list[InterviewQuestionItem]


@router.post(
    "",
    response_model=CreateInterviewResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="createInterview",
    # TODO(PATCH /settings PR): once feat/api-patch-settings is merged into main,
    # validation errors use the shared ErrorResponse envelope (VALIDATION_ERROR).
    # Then add `422: {"model": ErrorResponse}` here so the contract matches.
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def create_interview(
    request: CreateInterviewRequest,
    service: InterviewService = Depends(get_interview_service),
) -> CreateInterviewResponse:
    """Create the candidate and the interview, with its questions ready to ask."""
    created = service.create_interview(request.candidate(), request.role())
    return CreateInterviewResponse(
        id=created.id,
        candidate_id=created.candidate_id,
        answer_time_seconds=created.answer_time_seconds,
        max_follow_ups=created.max_follow_ups,
        questions=[
            InterviewQuestionItem(id=q.id, position=q.position, text=q.text)
            for q in created.questions
        ],
    )
