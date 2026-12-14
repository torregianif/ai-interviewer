from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

import evaluation
import speech
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import APIError
from app.models import InterviewQuestion, InterviewTurn, JudgmentInterview, JudgmentQuestion


@contextmanager
def evaluation_errors(code: str) -> Iterator[None]:
    try:
        yield
    except evaluation.InvalidEvaluationInput as exc:
        raise APIError(
            status_code=409, detail="The interview data cannot be evaluated.",
            error_code="INVALID_EVALUATION_INPUT", retryable=False,
        ) from exc
    except (evaluation.EvaluationProviderError, evaluation.InvalidEvaluationResponse) as exc:
        raise APIError(
            status_code=503, detail="Evaluation failed. Retry the same answer.",
            error_code=code, retryable=True,
        ) from exc


class AnswerProcessor:
    def transcribe(self, audio: bytes) -> str:
        try:
            transcript = speech.transcribe(audio).strip()
        except speech.SpeechProviderError as exc:
            raise APIError(
                status_code=503, detail="Audio transcription failed. Retry the same answer.",
                error_code="TRANSCRIPTION_FAILED", retryable=True,
            ) from exc
        if not transcript:
            raise APIError(
                status_code=422, detail="No speech was detected. Record your answer again.",
                error_code="NO_SPEECH_DETECTED", retryable=False,
            )
        return transcript

    def evaluate_question(
        self, question: str, rubric: str, answers: list[str]
    ) -> evaluation.QuestionJudgment:
        with evaluation_errors("QUESTION_EVALUATION_FAILED"):
            return evaluation.evaluate_question(question, rubric, answers)

    def evaluate_interview(
        self, judgments: list[evaluation.QuestionJudgment]
    ) -> evaluation.InterviewJudgment:
        with evaluation_errors("INTERVIEW_EVALUATION_FAILED"):
            return evaluation.evaluate_interview(judgments)


def get_answer_processor() -> AnswerProcessor:
    return AnswerProcessor()


def incomplete_evaluation() -> APIError:
    return APIError(
        status_code=409,
        detail="Every interview question must have an answer and exactly one valid evaluation.",
        error_code="INTERVIEW_NOT_READY", retryable=False,
    )


def evaluate_completed_interview(
    db: Session, interview_id: UUID, current_question_id: UUID,
    current_judgment: evaluation.QuestionJudgment, processor: AnswerProcessor,
) -> evaluation.InterviewJudgment:
    """Use the interview's question snapshot, including the answer being submitted."""
    questions = db.scalars(select(InterviewQuestion).where(
        InterviewQuestion.interview_id == interview_id
    ).order_by(InterviewQuestion.position, InterviewQuestion.id)).all()
    stored = db.scalars(select(JudgmentQuestion).join(InterviewQuestion).where(
        InterviewQuestion.interview_id == interview_id
    )).all()
    turns = db.scalars(select(InterviewTurn).join(InterviewQuestion).where(
        InterviewQuestion.interview_id == interview_id
    ).order_by(InterviewTurn.sequence)).all()
    latest = {turn.interview_question_id: turn for turn in turns}
    grouped: dict[UUID, list[JudgmentQuestion]] = {}
    for judgment in stored:
        grouped.setdefault(judgment.interview_question_id, []).append(judgment)
    if (not questions or current_question_id not in {q.id for q in questions}
            or db.scalar(select(JudgmentInterview.id).where(
                JudgmentInterview.interview_id == interview_id
            )) is not None):
        raise incomplete_evaluation()

    judgments = []
    for question in questions:
        existing = grouped.get(question.id, [])
        if not question.rubric or not question.rubric.strip():
            raise incomplete_evaluation()
        if question.id == current_question_id:
            if existing:
                raise incomplete_evaluation()
            judgments.append(current_judgment)
            continue
        last = latest.get(question.id)
        if (len(existing) != 1 or last is None or last.speaker != "candidate"
                or last.kind not in ("answer", "follow_up_answer")
                or not last.transcript or not last.transcript.strip()):
            raise incomplete_evaluation()
        saved = existing[0]
        try:
            judgments.append(evaluation.QuestionJudgment(
                score=saved.score, summary=saved.summary,
                model=saved.model, prompt_version=saved.prompt_version,
            ))
        except evaluation.InvalidEvaluationResponse as exc:
            raise incomplete_evaluation() from exc
    return processor.evaluate_interview(judgments)
