from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from evaluation import accuracy_run

from app.db import get_db
from app.errors import APIError, ErrorResponse
from app.models import EvaluationMetric, Interview
from app.services.evaluation_metrics import (
    AnswerMetrics, EvaluationDetail, InterviewMetrics, evaluation_summary,
    load_evaluation_metrics, summarize,
)

router = APIRouter(tags=["metrics"])


class AccuracyResponse(BaseModel):
    matched: int
    total: int


class MetricsResponse(BaseModel):
    latency_ms: int
    cost_usd: float
    accuracy: AccuracyResponse


@router.get("/metrics", response_model=MetricsResponse, operation_id="getMetrics")
def get_metrics() -> MetricsResponse:
    run = accuracy_run()
    return MetricsResponse(
        latency_ms=0,
        cost_usd=0,
        accuracy=AccuracyResponse(matched=run.matched, total=run.total),
    )


@router.get(
    "/interviews/{interviewId}/metrics",
    operation_id="getInterviewMetrics",
    responses={code: {"model": ErrorResponse} for code in (404, 422, 500)},
)
def get_interview_metrics(interviewId: UUID, db: Session = Depends(get_db)) -> InterviewMetrics:
    if db.get_bind().dialect.name == "postgresql":
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    if db.get(Interview, interviewId) is None:
        raise APIError(status_code=404, detail="Interview not found.",
                       error_code="INTERVIEW_NOT_FOUND", retryable=False)
    rows = load_evaluation_metrics(db, interviewId)
    grouped: dict[tuple[UUID, UUID, str], list[tuple[EvaluationMetric, UUID | None]]] = {}
    final = []
    for run, turn_id in rows:
        if run.operation == "interview_summary":
            final.append(evaluation_summary(run, turn_id))
        else:
            key = (run.question_id, run.client_turn_id, run.audio_sha256)
            grouped.setdefault(key, []).append((run, turn_id))

    return InterviewMetrics(
        interviewId=interviewId,
        totals=summarize([run for run, _ in rows]),
        answers=[
            AnswerMetrics(
                questionId=question_id, clientTurnId=client_turn_id, turnId=group[0][1],
                totals=summarize([run for run, _ in group]),
                evaluations=[evaluation_summary(run, turn_id) for run, turn_id in group],
            )
            for (question_id, client_turn_id, _), group in grouped.items()
        ],
        interviewSummaryEvaluations=final,
    )


@router.get(
    "/interviews/{interviewId}/metrics/evaluations/{evaluationId}",
    operation_id="getInterviewEvaluationMetrics",
    responses={code: {"model": ErrorResponse} for code in (404, 422, 500)},
)
def get_interview_evaluation_metrics(
    interviewId: UUID, evaluationId: UUID, db: Session = Depends(get_db),
) -> EvaluationDetail:
    if db.get_bind().dialect.name == "postgresql":
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    rows = load_evaluation_metrics(db, interviewId, evaluationId)
    if not rows:
        raise APIError(status_code=404, detail="Evaluation metrics not found for this interview.",
                       error_code="EVALUATION_METRICS_NOT_FOUND", retryable=False)
    run, turn_id = rows[0]
    contributing_turns = [UUID(value) for value in run.prior_turn_ids]
    if turn_id is not None and run.operation == "question":
        contributing_turns.append(turn_id)
    return EvaluationDetail(
        **evaluation_summary(run, turn_id).model_dump(),
        contributingTurnIds=contributing_turns,
        inputValidationErrorCode=run.input_error_code,
        attempts=[attempt.detail for attempt in run.attempts],
    )
