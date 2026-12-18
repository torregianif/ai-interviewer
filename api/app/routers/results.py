from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import APIError, ErrorResponse
from app.models import Interview, InterviewQuestion, InterviewTurn, JudgmentInterview, JudgmentQuestion

from app.routers.interviewer_audio import audio_url

router = APIRouter(prefix="/interviews", tags=["interviews"])


class QuestionEvaluationResult(BaseModel):
    score: int = Field(ge=0, le=2)
    summaryAudioUrl: str
    summary: str
    model: str
    promptVersion: str


class InterviewEvaluationResult(BaseModel):
    score: int = Field(ge=0, le=100)
    summaryAudioUrl: str
    summary: str
    model: str
    promptVersion: str


class AnswerTranscript(BaseModel):
    turnId: UUID
    answerType: str
    transcript: str | None


class QuestionResult(BaseModel):
    audioUrl: str
    questionId: UUID
    position: int
    text: str
    answers: list[AnswerTranscript]
    evaluation: QuestionEvaluationResult | None


class InterviewResultsResponse(BaseModel):
    interviewId: UUID
    status: str
    source: str
    endedAt: datetime | None
    questions: list[QuestionResult]
    evaluation: InterviewEvaluationResult | None


@router.get(
    "/{interviewId}/results",
    response_model=InterviewResultsResponse,
    operation_id="getInterviewResults",
    responses={code: {"model": ErrorResponse} for code in (404, 422, 500)},
)
def get_interview_results(
    interviewId: UUID, db: Session = Depends(get_db),
) -> InterviewResultsResponse:
    # Use one committed snapshot across all result queries, without blocking uploads.
    if db.get_bind().dialect.name == "postgresql":
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    interview = db.get(Interview, interviewId)
    if interview is None:
        raise APIError(status_code=404, detail="Interview not found.",
                       error_code="INTERVIEW_NOT_FOUND", retryable=False)
    questions = db.scalars(select(InterviewQuestion).where(
        InterviewQuestion.interview_id == interviewId
    ).order_by(InterviewQuestion.position, InterviewQuestion.id)).all()
    turns = db.scalars(select(InterviewTurn).join(InterviewQuestion).where(
        InterviewQuestion.interview_id == interviewId,
        InterviewTurn.speaker == "candidate",
        InterviewTurn.kind.in_(("answer", "follow_up_answer")),
    ).order_by(InterviewTurn.sequence, InterviewTurn.id)).all()
    judgments = db.scalars(select(JudgmentQuestion).join(InterviewQuestion).where(
        InterviewQuestion.interview_id == interviewId
    ).order_by(JudgmentQuestion.created_at.desc(), JudgmentQuestion.id.desc())).all()
    by_question: dict[UUID, JudgmentQuestion] = {}
    for judgment in judgments:
        by_question.setdefault(judgment.interview_question_id, judgment)
    answers: dict[UUID, list[AnswerTranscript]] = {}
    for turn in turns:
        answers.setdefault(turn.interview_question_id, []).append(AnswerTranscript(
            turnId=turn.id, answerType="normal" if turn.kind == "answer" else "follow_up_answer",
            transcript=turn.transcript,
        ))
    final = None
    if interview.status == "completed":
        final = db.scalar(select(JudgmentInterview).where(
            JudgmentInterview.interview_id == interviewId
        ).order_by(JudgmentInterview.created_at.desc(), JudgmentInterview.id.desc()).limit(1))
    items = []
    for question in questions:
        judgment = by_question.get(question.id)
        items.append(QuestionResult(
            audioUrl=audio_url(interviewId, "questions", question.id), questionId=question.id, position=question.position, text=question.text,
            answers=answers.get(question.id, []),
            evaluation=QuestionEvaluationResult(
                summaryAudioUrl=audio_url(interviewId, "question-summaries", judgment.id), score=judgment.score, summary=judgment.summary,
                model=judgment.model, promptVersion=judgment.prompt_version,
            ) if judgment else None,
        ))
    return InterviewResultsResponse(
        interviewId=interview.id, status=interview.status, source=interview.source,
        endedAt=interview.ended_at, questions=items,
        evaluation=InterviewEvaluationResult(
            summaryAudioUrl=audio_url(interviewId, "interview-summaries", final.id), score=final.score, summary=final.summary,
            model=final.model, promptVersion=final.prompt_version,
        ) if final else None,
    )
