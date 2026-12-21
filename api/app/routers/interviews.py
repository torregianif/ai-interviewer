from datetime import datetime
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

from app.routers.interviewer_audio import audio_url, turn_recording_url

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
    audioUrl: str
    id: UUID
    position: int
    text: str


class CreateInterviewResponse(BaseModel):
    id: UUID
    candidateId: UUID
    answerTimeSeconds: int
    maxFollowUps: int
    questions: list[InterviewQuestionItem]


class InterviewListItem(BaseModel):
    id: UUID
    candidateName: str
    roleName: str
    interviewDate: datetime | None
    status: str
    evaluation: int | None


class InterviewListResponse(BaseModel):
    items: list[InterviewListItem]


class InterviewTurnItem(BaseModel):
    id: UUID
    sequence: int
    speaker: str
    kind: str
    transcript: str | None
    audioUrl: str | None


class QuestionJudgmentItem(BaseModel):
    score: int
    summary: str


class InterviewJudgmentItem(BaseModel):
    score: int
    summary: str
    model: str
    promptVersion: str


class InterviewQuestionDetailItem(BaseModel):
    id: UUID
    position: int
    text: str
    audioUrl: str
    evaluation: QuestionJudgmentItem | None
    turns: list[InterviewTurnItem]


class InterviewDetailResponse(BaseModel):
    id: UUID
    candidateName: str
    email: str
    roleName: str
    interviewDate: datetime | None
    status: str
    evaluation: InterviewJudgmentItem | None
    questions: list[InterviewQuestionDetailItem]


@router.get(
    "",
    response_model=InterviewListResponse,
    operation_id="listInterviews",
    responses={500: {"model": ErrorResponse}},
)
def list_interviews(
    service: InterviewService = Depends(get_interview_service),
) -> InterviewListResponse:
    """List interviews for recruiter review, newest first."""
    return InterviewListResponse(
        items=[
            InterviewListItem(
                id=item.id,
                candidateName=item.candidate_name,
                roleName=item.role_name,
                interviewDate=item.interview_date,
                status=item.status,
                evaluation=item.evaluation,
            )
            for item in service.list_interviews()
        ]
    )


@router.post(
    "",
    response_model=CreateInterviewResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="createInterview",
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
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
        candidateId=created.candidate_id,
        answerTimeSeconds=created.answer_time_seconds,
        maxFollowUps=created.max_follow_ups,
        questions=[
            InterviewQuestionItem(id=q.id, position=q.position, text=q.text, audioUrl=audio_url(created.id, "questions", q.id))
            for q in created.questions
        ],
    )


@router.get(
    "/{interviewId}",
    response_model=InterviewDetailResponse,
    operation_id="getInterview",
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
def get_interview(
    interviewId: UUID,
    service: InterviewService = Depends(get_interview_service),
) -> InterviewDetailResponse:
    """Return one interview with candidate, questions, turns, and latest judgments."""
    interview = service.get_interview(interviewId)
    return InterviewDetailResponse(
        id=interview.id,
        candidateName=interview.candidate_name,
        email=interview.email,
        roleName=interview.role_name,
        interviewDate=interview.interview_date,
        status=interview.status,
        evaluation=(
            InterviewJudgmentItem(
                score=interview.evaluation.score,
                summary=interview.evaluation.summary,
                model=interview.evaluation.model,
                promptVersion=interview.evaluation.prompt_version,
            )
            if interview.evaluation
            else None
        ),
        questions=[
            InterviewQuestionDetailItem(
                id=question.id,
                position=question.position,
                text=question.text,
                audioUrl=audio_url(interview.id, "questions", question.id),
                evaluation=(
                    QuestionJudgmentItem(
                        score=question.evaluation.score,
                        summary=question.evaluation.summary,
                    )
                    if question.evaluation
                    else None
                ),
                turns=[
                    InterviewTurnItem(
                        id=turn.id,
                        sequence=turn.sequence,
                        speaker=turn.speaker,
                        kind=turn.kind,
                        transcript=turn.transcript,
                        audioUrl=(
                            turn_recording_url(interview.id, turn.id)
                            if turn.audio_url
                            else None
                        ),
                    )
                    for turn in question.turns
                ],
            )
            for question in interview.questions
        ],
    )
