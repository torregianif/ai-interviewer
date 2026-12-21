"""Collect evaluation attempts without coupling inference to persistence."""

import json
import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import perf_counter_ns
from typing import Any, TypeVar

from local_llm import LocalLLMProviderError, ProviderResponse

from evaluation.exceptions import EvaluationProviderError, InvalidEvaluationResponse

T = TypeVar("T")

logger = logging.getLogger(__name__)


@dataclass
class EvaluationTrace:
    attempts: list[dict[str, Any]] = field(default_factory=list)
    prompt_version: str | None = None


_trace: ContextVar[EvaluationTrace | None] = ContextVar("evaluation_trace", default=None)


@contextmanager
def collect_trace() -> Iterator[EvaluationTrace]:
    trace = EvaluationTrace()
    token = _trace.set(trace)
    try:
        yield trace
    finally:
        _trace.reset(token)


def _text_usage(text: str) -> dict[str, int]:
    size = len(text.encode("utf-8"))
    return {"utf8Bytes": size, "estimatedTokens": (size + 3) // 4}


def _message_usage(message: dict[str, str]) -> dict[str, Any]:
    role, content = message["role"], message["content"]
    entry: dict[str, Any] = {"role": role, **_text_usage(content)}
    if role == "user":
        # These are the JSON fields produced by the evaluation prompt builders.
        payload = json.loads(content)
        entry["components"] = [
            {
                "field": name,
                "index": index if isinstance(value, list) else None,
                **_text_usage(json.dumps(item, ensure_ascii=False)),
            }
            for name, value in payload.items()
            for index, item in enumerate(value if isinstance(value, list) else [value])
        ]
    return entry


def evaluate_attempt(
    request: Callable[[list[dict[str, str]]], ProviderResponse],
    parse: Callable[[str], T],
    messages: list[dict[str, str]],
    prompt_version: str,
    *,
    corrective: bool = False,
) -> tuple[ProviderResponse, T]:
    trace = _trace.get()
    if trace is None:
        response = request(messages)
        return response, parse(response.content)

    trace.prompt_version = trace.prompt_version or prompt_version
    attempt: dict[str, Any] = {
        "promptVersion": prompt_version,
        "number": len(trace.attempts) + 1,
        "correctiveRetry": corrective,
        "messages": [],
        "componentEstimateMethod": "utf8_bytes_divided_by_4",
    }
    trace.attempts.append(attempt)

    prompt_token_estimate: int | None = None
    try:
        prompt_usage = [_message_usage(message) for message in messages]
        attempt["messages"] = prompt_usage
        prompt_token_estimate = sum(
            message["estimatedTokens"] for message in prompt_usage
        )
    except Exception:
        logger.exception(
            "Could not estimate prompt token usage for evaluation attempt %s",
            attempt["number"],
        )

    started = perf_counter_ns()
    try:
        response = request(messages)
    except EvaluationProviderError as exc:
        attempt["status"] = "provider_failed"
        if isinstance(exc.__cause__, LocalLLMProviderError):
            attempt["provider"] = exc.__cause__.telemetry or {}
        raise
    finally:
        attempt["latencyMs"] = (perf_counter_ns() - started) / 1_000_000

    attempt["model"] = response.model
    attempt["provider"] = response.telemetry
    attempt["response"] = None
    try:
        if isinstance(response.content, str):
            attempt["response"] = _text_usage(response.content)
    except Exception:
        logger.exception(
            "Could not estimate response token usage for evaluation attempt %s",
            attempt["number"],
        )

    reported = response.telemetry.get("prompt_eval_count")
    if reported is not None and prompt_token_estimate is not None:
        attempt["promptTokenEstimateDifference"] = reported - prompt_token_estimate
    try:
        parsed = parse(response.content)
    except InvalidEvaluationResponse as exc:
        attempt["status"] = "validation_failed"
        attempt["validationFailure"] = {
            "code": type(exc).__name__,
            "reason": str(exc),
            "willRetry": not corrective,
            "terminal": corrective,
        }
        raise
    attempt["status"] = "succeeded"
    return response, parsed
