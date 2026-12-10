from pathlib import Path
from shutil import copyfileobj
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audio import AudioUploadRoute, audio_directory, inspect_audio
from app.db import get_db
from app.errors import APIError, ErrorResponse
from app.models import Interview, InterviewQuestion, InterviewTurn

router = APIRouter(prefix="/interviews", tags=["interviews"], route_class=AudioUploadRoute)


class NextAction(BaseModel):
    action: Literal["followup", "next question"]
    question: str | None


class AnswerResponse(BaseModel):
    turnId: UUID
    nextAction: NextAction


def conflict(detail: str) -> APIError:
    return APIError(status_code=409, detail=detail, error_code="TURN_CONFLICT", retryable=False)


def replay(turn: InterviewTurn, question_id: UUID, kind: str, ended_by: str, digest: str) -> AnswerResponse:
    if (turn.interview_question_id, turn.kind, turn.ended_by, turn.audio_sha256) != (
        question_id, kind, ended_by, digest
    ):
        raise conflict("clientTurnId was already used for another submission.")
    return AnswerResponse(turnId=turn.id, nextAction=NextAction(action=turn.next_action, question=turn.next_question))


@router.post(
    "/{interviewId}/questions/{questionId}/answer",
    status_code=201,
    operation_id="submitInterviewAnswer",
    responses={code: {"model": ErrorResponse} for code in (404, 409, 413, 415, 500)},
)
def submit_answer(
    interviewId: UUID, questionId: UUID,
    audio: Annotated[UploadFile, File()],
    endedBy: Annotated[Literal["button", "timer"], Form()],
    clientTurnId: Annotated[UUID, Form()],
    answerType: Annotated[Literal["normal", "follow_up_answer"], Form()],
    db: Session = Depends(get_db),
    directory: Path = Depends(audio_directory),
) -> AnswerResponse:
    extension, digest = inspect_audio(audio)
    kind = "answer" if answerType == "normal" else "follow_up_answer"
    # Serialize submissions for all questions of this interview.
    interview = db.scalar(select(Interview).where(Interview.id == interviewId).with_for_update())
    question = db.get(InterviewQuestion, questionId)
    if interview is None or question is None or question.interview_id != interviewId:
        raise APIError(status_code=404, detail="Interview question not found.",
                       error_code="QUESTION_NOT_FOUND", retryable=False)

    by_key = select(InterviewTurn).where(InterviewTurn.client_turn_id == clientTurnId)
    existing = db.scalar(by_key)
    if existing:
        return replay(existing, questionId, kind, endedBy, digest)
    if interview.ended_at is not None:
        raise conflict("The interview has ended.")

    questions = select(InterviewQuestion).where(InterviewQuestion.interview_id == interviewId)
    last_kind = (select(InterviewTurn.kind)
                 .where(InterviewTurn.interview_question_id == InterviewQuestion.id)
                 .order_by(InterviewTurn.sequence.desc()).limit(1).scalar_subquery())
    pending = db.scalars(
        questions.where(func.coalesce(last_kind, "question").in_(("question", "follow_up_question")))
        .order_by(InterviewQuestion.position, InterviewQuestion.id)
        .limit(2)
    ).all()
    if not pending or pending[0].id != questionId:
        raise conflict("This is not the current question.")
    last = db.scalar(select(InterviewTurn).where(InterviewTurn.interview_question_id == questionId)
                     .order_by(InterviewTurn.sequence.desc()).limit(1))
    if (kind == "follow_up_answer") != (last is not None and last.kind == "follow_up_question"):
        raise conflict("Answer type does not match the pending question.")

    # TODO: Once speech provides real transcripts, evaluate the answer and integrate
    # the follow-up generator here, respecting the interview's max_follow_ups.
    action = NextAction(action="next question", question=pending[1].text if len(pending) > 1 else None)
    turn_id = uuid4()
    filename = f"{turn_id}{extension}"
    turn = InterviewTurn(id=turn_id, interview_question_id=questionId,
                         sequence=last.sequence + 1 if last else 1, speaker="candidate",
                         kind=kind, client_turn_id=clientTurnId, ended_by=endedBy,
                         audio_sha256=digest, audio_url=filename, next_action=action.action,
                         next_question=action.question)
    db.add(turn)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(by_key)
        if existing:
            return replay(existing, questionId, kind, endedBy, digest)
        raise
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    output = path.open("xb")
    try:
        with output:
            copyfileobj(audio.file, output)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    try:
        db.commit()
    except Exception:
        # COMMIT can succeed even if the connection loses its acknowledgement.
        # Reacquire the interview lock so the original transaction has finished
        # before deciding whether the recording is safe to remove.
        db.rollback()
        db.execute(select(Interview.id).where(Interview.id == interviewId).with_for_update())
        if db.get(InterviewTurn, turn_id) is None:
            path.unlink(missing_ok=True)
        raise
    return AnswerResponse(turnId=turn_id, nextAction=action)
