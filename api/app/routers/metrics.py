from fastapi import APIRouter
from pydantic import BaseModel

from evaluation import accuracy_run

router = APIRouter(prefix="/metrics", tags=["metrics"])


class AccuracyResponse(BaseModel):
    matched: int
    total: int


class MetricsResponse(BaseModel):
    latency_ms: int
    cost_usd: float
    accuracy: AccuracyResponse


@router.get("", response_model=MetricsResponse, operation_id="getMetrics")
def get_metrics() -> MetricsResponse:
    run = accuracy_run()
    return MetricsResponse(
        latency_ms=0,
        cost_usd=0,
        accuracy=AccuracyResponse(matched=run.matched, total=run.total),
    )
