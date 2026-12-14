from datetime import datetime, timezone
from enum import Enum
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
from app.models import Interview, InterviewQuestion, InterviewTurn, JudgmentInterview, JudgmentQuestion
from app.services.answer_processing import (
    AnswerProcessor,
    evaluate_completed_interview,
    get_answer_processor,
)
from app.services.follow_up_generation import (
    FollowUpGenerator,
    PreviousTurn,
    get_follow_up_generator,
)

router = APIRouter(prefix="/interviews", tags=["interviews"], route_class=AudioUploadRoute)


class Action(str, Enum):
    FOLLOWUP = "followup"
    NEXT_QUESTION = "next-question"
    END = "end"


class NextAction(BaseModel):
    action: Action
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
    action = turn.next_action
    # Previously stored responses used a space and signalled the end with null.
    if action == "next question":
        action = Action.NEXT_QUESTION if turn.next_question is not None else Action.END
    return AnswerResponse(turnId=turn.id, nextAction=NextAction(action=action, question=turn.next_question))


@router.post(
    "/{interviewId}/questions/{questionId}/answer",
    status_code=201,
    operation_id="submitInterviewAnswer",
    responses={code: {"model": ErrorResponse} for code in (404, 409, 413, 415, 422, 500, 503)},
)
def submit_answer(
    interviewId: UUID, questionId: UUID,
    audio: Annotated[UploadFile, File()],
    endedBy: Annotated[Literal["button", "timer"], Form()],
    clientTurnId: Annotated[UUID, Form()],
    answerType: Annotated[Literal["normal", "follow_up_answer"], Form()],
    db: Session = Depends(get_db),
    directory: Path = Depends(audio_directory),
    follow_ups: FollowUpGenerator = Depends(get_follow_up_generator),
    processor: AnswerProcessor = Depends(get_answer_processor),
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

    history = db.scalars(select(InterviewTurn)
                         .where(InterviewTurn.interview_question_id == questionId)
                         .order_by(InterviewTurn.sequence)).all()
    transcript = None
    evaluate_answers = interview.source == "bank" and interview.evaluation_enabled
    if evaluate_answers:
        if not question.rubric or not question.rubric.strip():
            raise APIError(status_code=409, detail="This question has no evaluation rubric.",
                           error_code="QUESTION_RUBRIC_MISSING", retryable=False)
        try:
            transcript = processor.transcribe(audio.file.read())
        finally:
            audio.file.seek(0)
    follow_up_count = sum(t.kind == "follow_up_question" for t in history)
    follow_up = None
    if follow_up_count < interview.max_follow_ups:
        try:
            follow_up = follow_ups.generate(
                question.text, question.rubric,
                [PreviousTurn(t.speaker, t.kind, t.transcript, t.audio_url) for t in history],
                audio.file,
            )
            if follow_up is not None:
                if not isinstance(follow_up, str) or not follow_up.strip():
                    raise ValueError("The follow-up must be non-empty text or None.")
                follow_up = follow_up.strip()
        except Exception as exc:
            raise APIError(status_code=503, detail="Follow-up generation failed.",
                           error_code="FOLLOW_UP_GENERATION_FAILED", retryable=True) from exc
        finally:
            audio.file.seek(0)

    if follow_up is not None:
        action = NextAction(action=Action.FOLLOWUP, question=follow_up)
    elif len(pending) > 1:
        action = NextAction(action=Action.NEXT_QUESTION, question=pending[1].text)
    else:
        action = NextAction(action=Action.END, question=None)

    if evaluate_answers and follow_up is None:
        previous_answers = [t.transcript for t in history if t.speaker == "candidate"
                            and t.kind in ("answer", "follow_up_answer")]
        if any(not text or not text.strip() for text in previous_answers):
            raise APIError(status_code=409, detail="An earlier answer is missing its transcript.",
                           error_code="INVALID_EVALUATION_INPUT", retryable=False)
        judgment = processor.evaluate_question(
            question.text, question.rubric, [*previous_answers, transcript],
        )
        # No flush before readiness: the current judgment is supplied explicitly.
        if action.action == Action.END:
            final = evaluate_completed_interview(db, interviewId, questionId, judgment, processor)
            db.add(JudgmentInterview(
                id=uuid4(), interview_id=interviewId, score=final.score, summary=final.summary,
                model=final.model, prompt_version=final.prompt_version,
                created_at=datetime.now(timezone.utc),
            ))
        db.add(JudgmentQuestion(
            id=uuid4(), interview_question_id=questionId,
            score=judgment.score, summary=judgment.summary,
            model=judgment.model, prompt_version=judgment.prompt_version,
            created_at=datetime.now(timezone.utc),
        ))

    if action.action == Action.END:
        interview.status = "completed"
        interview.ended_at = datetime.now(timezone.utc)
    turn_id = uuid4()
    filename = f"{turn_id}{extension}"
    turn = InterviewTurn(id=turn_id, interview_question_id=questionId,
                         sequence=last.sequence + 1 if last else 1, speaker="candidate",
                         kind=kind, client_turn_id=clientTurnId, ended_by=endedBy,
                         transcript=transcript,
                         audio_sha256=digest, audio_url=filename, next_action=action.action.value,
                         next_question=action.question)
    db.add(turn)
    if action.action == Action.FOLLOWUP:
        db.add(InterviewTurn(
            id=uuid4(), interview_question_id=questionId,
            sequence=turn.sequence + 1, speaker="interviewer",
            kind="follow_up_question", transcript=follow_up,
        ))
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
