from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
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
    load_evaluation_history,
    get_answer_processor,
)
from app.services.evaluation_metrics import record_evaluation
from app.services.follow_up_generation import (
    FollowUpGenerator,
    PreviousTurn,
    get_follow_up_generator,
)

from app.routers.interviewer_audio import audio_url

router = APIRouter(prefix="/interviews", tags=["interviews"], route_class=AudioUploadRoute)


class Action(str, Enum):
    FOLLOWUP = "followup"
    NEXT_QUESTION = "next-question"
    END = "end"


class NextAction(BaseModel):
    audioUrl: str | None = None
    action: Action
    question: str | None


class AnswerResponse(BaseModel):
    turnId: UUID
    nextAction: NextAction


def conflict(detail: str) -> APIError:
    return APIError(status_code=409, detail=detail, error_code="TURN_CONFLICT", retryable=False)


def replay(interview_id: UUID, turn: InterviewTurn, question_id: UUID, kind: str, ended_by: str, digest: str) -> AnswerResponse:
    if (turn.interview_question_id, turn.kind, turn.ended_by, turn.audio_sha256) != (
        question_id, kind, ended_by, digest
    ):
        raise conflict("clientTurnId was already used for another submission.")
    action = turn.next_action
    # Previously stored responses used a space and signalled the end with null.
    if action == "next question":
        action = Action.NEXT_QUESTION if turn.next_question is not None else Action.END
    return AnswerResponse(turnId=turn.id, nextAction=NextAction(action=action, question=turn.next_question, audioUrl=audio_url(interview_id, "turns", turn.id) if turn.next_question else None))


def interview_snapshot(db: Session, interview_id: UUID) -> tuple:
    """Capture the inputs that must still match after model inference."""
    queries = [
        select(Interview.__table__).where(Interview.id == interview_id),
        select(InterviewQuestion.__table__).where(InterviewQuestion.interview_id == interview_id),
        select(InterviewTurn.__table__).join(InterviewQuestion).where(InterviewQuestion.interview_id == interview_id),
        select(JudgmentQuestion.__table__).join(InterviewQuestion).where(InterviewQuestion.interview_id == interview_id),
        select(JudgmentInterview.__table__).where(JudgmentInterview.interview_id == interview_id),
    ]
    return tuple(tuple(sorted((tuple(row) for row in db.execute(query)), key=repr)) for query in queries)


def save_recording(path: Path, audio: UploadFile) -> None:
    if not path.exists():
        with NamedTemporaryFile(dir=path.parent, delete=False) as output:
            temporary_path = Path(output.name)
            try:
                copyfileobj(audio.file, output)
                output.close()
                temporary_path.replace(path)
            finally:
                temporary_path.unlink(missing_ok=True)
                audio.file.seek(0)


def _has_audio_only_custom_history(db: Session, interview_id: UUID) -> bool:
    """Return True for pre-deploy custom interviews that already stored audio-only answers."""
    has_untranscribed_answer = db.scalar(
        select(InterviewTurn.id)
        .join(InterviewQuestion)
        .where(
            InterviewQuestion.interview_id == interview_id,
            InterviewTurn.speaker == "candidate",
            InterviewTurn.kind.in_(("answer", "follow_up_answer")),
            InterviewTurn.transcript.is_(None),
        )
        .limit(1)
    ) is not None
    if not has_untranscribed_answer:
        return False
    has_any_judgment = db.scalar(
        select(JudgmentQuestion.id)
        .join(InterviewQuestion)
        .where(InterviewQuestion.interview_id == interview_id)
        .limit(1)
    ) is not None
    return not has_any_judgment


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
        return replay(interviewId, existing, questionId, kind, endedBy, digest)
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
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{interviewId}-{clientTurnId}-{digest}{extension}"
    path = directory / filename
    save_recording(path, audio)
    evaluate_answers = interview.evaluation_enabled and not (
        interview.source == "generated"
        and _has_audio_only_custom_history(db, interviewId)
    )
    previous_judgments = []
    summary_prior_turn_ids = []
    readiness_error = None
    if evaluate_answers and len(pending) == 1:
        # A follow-up may keep this question open. Apply readiness errors only at END.
        try:
            previous_judgments = load_evaluation_history(db, interviewId, questionId)
            summary_prior_turn_ids = db.scalars(
                select(InterviewTurn.id)
                .join(InterviewQuestion)
                .where(
                    InterviewQuestion.interview_id == interviewId,
                    InterviewTurn.speaker == "candidate",
                    InterviewTurn.kind.in_(("answer", "follow_up_answer")),
                )
                .order_by(
                    InterviewQuestion.position,
                    InterviewQuestion.id,
                    InterviewTurn.sequence,
                    InterviewTurn.id,
                )
            ).all()
        except APIError as exc:
            readiness_error = exc
    expected_state = interview_snapshot(db, interviewId)
    db.expunge_all()
    db.rollback()
    judgments_to_save = []
    transcript = None
    prior_answers = [
        turn for turn in history
        if turn.speaker == "candidate" and turn.kind in ("answer", "follow_up_answer")
    ]
    metric_scope = dict(
        interview_id=interviewId, question_id=questionId, client_turn_id=clientTurnId,
        audio_sha256=digest,
    )
    if evaluate_answers:
        if not question.rubric or not question.rubric.strip():
            with record_evaluation(
                db, **metric_scope, operation="question",
                prior_turn_ids=[turn.id for turn in prior_answers],
            ):
                raise APIError(status_code=409, detail="This question has no evaluation rubric.",
                               error_code="QUESTION_RUBRIC_MISSING", retryable=False)
        try:
            transcript = processor.transcribe(audio.file.read())
        except APIError as exc:
            if exc.error_code == "NO_SPEECH_DETECTED":
                db.scalar(select(Interview.id).where(Interview.id == interviewId).with_for_update())
                existing = db.scalar(by_key)
                if existing:
                    return replay(interviewId, existing, questionId, kind, endedBy, digest)
                path.unlink(missing_ok=True)
            raise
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
        if action.action == Action.END and readiness_error is not None:
            with record_evaluation(
                db, **metric_scope, operation="interview_summary",
                prior_turn_ids=summary_prior_turn_ids,
            ):
                raise readiness_error

        with record_evaluation(
            db, **metric_scope, operation="question",
            prior_turn_ids=[turn.id for turn in prior_answers],
        ):
            previous_answers = [turn.transcript for turn in prior_answers]
            if any(not text or not text.strip() for text in previous_answers):
                raise APIError(status_code=409, detail="An earlier answer is missing its transcript.",
                               error_code="INVALID_EVALUATION_INPUT", retryable=False)
            judgment = processor.evaluate_question(
                question.text, question.rubric, [*previous_answers, transcript],
            )
        # No flush before readiness: the current judgment is supplied explicitly.
        if action.action == Action.END:
            with record_evaluation(
                db, **metric_scope, operation="interview_summary",
                prior_turn_ids=summary_prior_turn_ids,
            ):
                final = processor.evaluate_interview([*previous_judgments, judgment])
            judgments_to_save.append(JudgmentInterview(
                id=uuid4(), interview_id=interviewId, score=final.score, summary=final.summary,
                model=final.model, prompt_version=final.prompt_version,
                created_at=datetime.now(timezone.utc),
            ))
        judgments_to_save.append(JudgmentQuestion(
            id=uuid4(), interview_question_id=questionId,
            score=judgment.score, summary=judgment.summary,
            model=judgment.model, prompt_version=judgment.prompt_version,
            created_at=datetime.now(timezone.utc),
        ))

    # Recheck both idempotency and all inference inputs under a short write lock.
    interview = db.scalar(select(Interview).where(Interview.id == interviewId).with_for_update())
    existing = db.scalar(by_key)
    if existing:
        return replay(interviewId, existing, questionId, kind, endedBy, digest)
    if interview is None or interview_snapshot(db, interviewId) != expected_state:
        raise conflict("The interview changed while processing this answer. Submit its current question.")
    # A concurrent silent transcription may have discarded the shared recording.
    save_recording(path, audio)
    db.add_all(judgments_to_save)
    if action.action == Action.END:
        interview.status = "completed"
        interview.ended_at = datetime.now(timezone.utc)
    turn_id = uuid4()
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
            return replay(interviewId, existing, questionId, kind, endedBy, digest)
        raise
    # Retain the durable recording even if processing or commit fails.
    db.commit()
    if action.question:
        action.audioUrl = audio_url(interviewId, "turns", turn_id)
    return AnswerResponse(turnId=turn_id, nextAction=action)
