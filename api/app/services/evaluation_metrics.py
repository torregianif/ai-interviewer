"""Persist evaluation traces and aggregate them for interview reporting."""

import json
import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, DecimalException
from time import perf_counter_ns
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel
from sqlalchemy import and_, insert, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.errors import APIError
from app.models import EvaluationAttemptMetric, EvaluationMetric, InterviewTurn
from evaluation.telemetry import collect_trace

logger = logging.getLogger(__name__)
INPUT_ERROR_CODES = {"INVALID_EVALUATION_INPUT", "QUESTION_RUBRIC_MISSING", "INTERVIEW_NOT_READY"}


def _pricing() -> dict[str, Any]:
    try:
        data = json.loads(os.getenv("EVALUATION_TOKEN_PRICING_JSON", "{}"))
        if isinstance(data, dict):
            return data
    except ValueError:
        pass
    logger.warning("Invalid EVALUATION_TOKEN_PRICING_JSON")
    return {}


def _add_cost(attempt: dict[str, Any], pricing: dict[str, Any]) -> None:
    provider = attempt.get("provider", {})
    response_model = attempt.get("model")
    requested_model = provider.get("requestedModel")
    if response_model in pricing:
        pricing_model = response_model
    elif requested_model in pricing:
        pricing_model = requested_model
    else:
        if pricing:
            logger.warning(
                "No evaluation token pricing configured for response model %r "
                "or requested model %r",
                response_model,
                requested_model,
            )
        return
    rate = pricing[pricing_model]
    try:
        version = rate["version"]
        input_rate = Decimal(str(rate["inputUsdPerMillion"]))
        output_rate = Decimal(str(rate["outputUsdPerMillion"]))
        if not isinstance(version, str) or not version.strip() or any(
            not value.is_finite() or value < 0 for value in (input_rate, output_rate)
        ):
            raise ValueError("Invalid pricing")
        input_tokens = provider.get("prompt_eval_count")
        output_tokens = provider.get("eval_count")
        input_cost = None if input_tokens is None else input_rate * input_tokens / 1_000_000
        output_cost = None if output_tokens is None else output_rate * output_tokens / 1_000_000
        total = None if input_cost is None or output_cost is None else input_cost + output_cost
        attempt["cost"] = {
            "pricingVersion": version,
            "inputUsdPerMillion": str(input_rate),
            "outputUsdPerMillion": str(output_rate),
            "inputUsd": None if input_cost is None else str(input_cost),
            "outputUsd": None if output_cost is None else str(output_cost),
            "totalUsd": None if total is None else str(total),
        }
    except (TypeError, KeyError, ValueError, DecimalException):
        logger.warning("Invalid evaluation token pricing for model %r", pricing_model)


@contextmanager
def record_evaluation(
    db: Session,
    *,
    interview_id: UUID,
    question_id: UUID,
    client_turn_id: UUID,
    audio_sha256: str,
    prior_turn_ids: list[UUID],
    operation: str,
) -> Iterator[None]:
    """Commit metrics before the answer transaction is reopened."""
    created_at = datetime.now(timezone.utc)
    started = perf_counter_ns()
    status = "succeeded"
    input_error_code = None
    with collect_trace() as trace:
        try:
            yield
        except Exception as exc:
            code = exc.error_code if isinstance(exc, APIError) else None
            if code in INPUT_ERROR_CODES:
                status = "input_failed"
                input_error_code = code
            elif code in {"QUESTION_EVALUATION_FAILED", "INTERVIEW_EVALUATION_FAILED", "FOLLOW_UP_GENERATION_FAILED"}:
                last = trace.attempts[-1]["status"] if trace.attempts else None
                status = "validation_failed" if last == "validation_failed" else "provider_failed"
            else:
                status = "internal_error"
            raise
        finally:
            elapsed_us = (perf_counter_ns() - started) // 1_000
            pricing = _pricing()
            for attempt in trace.attempts:
                attempt.setdefault("status", "internal_error")
                _add_cost(attempt, pricing)
            run_id = uuid4()
            try:
                with db.get_bind().begin() as connection:
                    connection.execute(insert(EvaluationMetric), {
                        "id": run_id, "interview_id": interview_id, "question_id": question_id,
                        "client_turn_id": client_turn_id, "audio_sha256": audio_sha256,
                        "prior_turn_ids": [str(turn_id) for turn_id in prior_turn_ids],
                        "operation": operation, "status": status, "elapsed_us": elapsed_us,
                        "input_error_code": input_error_code, "prompt_version": trace.prompt_version,
                        "created_at": created_at,
                    })
                    if trace.attempts:
                        connection.execute(insert(EvaluationAttemptMetric), [
                            {"evaluation_id": run_id, "number": attempt["number"], "detail": attempt}
                            for attempt in trace.attempts
                        ])
            except (SQLAlchemyError, OSError):
                logger.exception("Could not persist evaluation metrics for interview %s", interview_id)


class EvaluationTotals(BaseModel):
    evaluations: int
    attempts: int
    correctiveRetries: int
    modelValidationFailures: int
    inputValidationFailures: int
    terminalValidationFailures: int
    providerFailures: int
    providerEnvelopeFailures: int
    evaluationLatencyMs: float
    averageEvaluationLatencyMs: float | None
    providerLatencyMs: float
    inputTokens: int | None
    outputTokens: int | None
    totalTokens: int | None
    attemptsWithTokenTotals: int
    observedTokens: int | None
    estimatedCostUsd: Decimal | None
    observedEstimatedCostUsd: Decimal | None
    attemptsWithEstimatedCost: int


class EvaluationSummary(BaseModel):
    evaluationId: UUID
    questionId: UUID
    clientTurnId: UUID
    turnId: UUID | None
    operation: str
    status: str
    promptVersion: str | None
    createdAt: datetime
    totals: EvaluationTotals


class TextUsage(BaseModel):
    utf8Bytes: int
    estimatedTokens: int


class MessageComponent(TextUsage):
    field: str
    index: int | None


class MessageUsage(TextUsage):
    role: str
    components: list[MessageComponent] | None = None


class ValidationFailure(BaseModel):
    code: str
    reason: str
    willRetry: bool
    terminal: bool


class AttemptCost(BaseModel):
    pricingVersion: str
    inputUsdPerMillion: Decimal
    outputUsdPerMillion: Decimal
    inputUsd: Decimal | None
    outputUsd: Decimal | None
    totalUsd: Decimal | None


class EvaluationAttempt(BaseModel):
    number: int
    correctiveRetry: bool
    status: str
    latencyMs: float
    model: str | None = None
    messages: list[MessageUsage]
    componentEstimateMethod: str
    promptTokenEstimateDifference: int | None = None
    response: TextUsage | None = None
    provider: dict[str, Any] | None = None
    cost: AttemptCost | None = None
    validationFailure: ValidationFailure | None = None


class EvaluationDetail(EvaluationSummary):
    contributingTurnIds: list[UUID]
    inputValidationErrorCode: str | None
    attempts: list[EvaluationAttempt]


class AnswerMetrics(BaseModel):
    questionId: UUID
    clientTurnId: UUID
    turnId: UUID | None
    totals: EvaluationTotals
    evaluations: list[EvaluationSummary]


class InterviewMetrics(BaseModel):
    interviewId: UUID
    totals: EvaluationTotals
    answers: list[AnswerMetrics]
    interviewSummaryEvaluations: list[EvaluationSummary]


def summarize(runs: list[EvaluationMetric]) -> EvaluationTotals:
    attempts = [attempt.detail for run in runs for attempt in run.attempts]
    inputs = [attempt.get("provider", {}).get("prompt_eval_count") for attempt in attempts]
    outputs = [attempt.get("provider", {}).get("eval_count") for attempt in attempts]
    costs = [attempt.get("cost", {}).get("totalUsd") for attempt in attempts]
    observed_tokens = [value for value in inputs + outputs if value is not None]
    observed_costs = [Decimal(cost) for cost in costs if cost is not None]
    input_total = sum(inputs) if attempts and None not in inputs else None
    output_total = sum(outputs) if attempts and None not in outputs else None
    latency = sum(run.elapsed_us for run in runs) / 1_000
    return EvaluationTotals(
        evaluations=len(runs),
        attempts=len(attempts),
        correctiveRetries=sum(attempt["correctiveRetry"] for attempt in attempts),
        modelValidationFailures=sum("validationFailure" in attempt for attempt in attempts),
        inputValidationFailures=sum(run.input_error_code is not None for run in runs),
        terminalValidationFailures=sum(run.status == "validation_failed" for run in runs),
        providerFailures=sum(run.status == "provider_failed" for run in runs),
        providerEnvelopeFailures=sum(
            "envelopeValidationFailure" in attempt.get("provider", {}) for attempt in attempts
        ),
        evaluationLatencyMs=latency,
        averageEvaluationLatencyMs=latency / len(runs) if runs else None,
        providerLatencyMs=sum(attempt["latencyMs"] for attempt in attempts),
        inputTokens=input_total,
        outputTokens=output_total,
        totalTokens=None if input_total is None or output_total is None else input_total + output_total,
        attemptsWithTokenTotals=sum(
            a is not None and b is not None for a, b in zip(inputs, outputs)
        ),
        observedTokens=sum(observed_tokens) if observed_tokens else None,
        estimatedCostUsd=(
            sum((Decimal(cost) for cost in costs), Decimal(0))
            if attempts and None not in costs else None
        ),
        observedEstimatedCostUsd=sum(observed_costs, Decimal(0)) if observed_costs else None,
        attemptsWithEstimatedCost=sum(cost is not None for cost in costs),
    )


def evaluation_summary(run: EvaluationMetric, turn_id: UUID | None) -> EvaluationSummary:
    return EvaluationSummary(
        evaluationId=run.id, questionId=run.question_id, clientTurnId=run.client_turn_id,
        turnId=turn_id, operation=run.operation, status=run.status,
        promptVersion=run.prompt_version, createdAt=run.created_at, totals=summarize([run]),
    )


def load_evaluation_metrics(
    db: Session, interview_id: UUID, evaluation_id: UUID | None = None,
) -> list[tuple[EvaluationMetric, UUID | None]]:
    query = (
        select(EvaluationMetric, InterviewTurn.id)
        .outerjoin(InterviewTurn, and_(
            InterviewTurn.client_turn_id == EvaluationMetric.client_turn_id,
            InterviewTurn.interview_question_id == EvaluationMetric.question_id,
            InterviewTurn.audio_sha256 == EvaluationMetric.audio_sha256,
        ))
        .options(selectinload(EvaluationMetric.attempts))
        .where(EvaluationMetric.interview_id == interview_id)
        .order_by(EvaluationMetric.created_at, EvaluationMetric.id)
    )
    if evaluation_id is not None:
        query = query.where(EvaluationMetric.id == evaluation_id)
    return [(run, turn_id) for run, turn_id in db.execute(query)]
