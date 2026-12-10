"""Summarize recorded benchmark attempts without running an evaluator."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
import math
from statistics import mean
from typing import Any


_REQUIRED_FIELDS = {
    "case_id", "repeat", "status", "expected_score", "actual_score",
    "latency_seconds", "error_type",
}


def _score(value: Any, field: str) -> None:
    if type(value) is not int or value not in (0, 1, 2):
        raise ValueError(f"{field} must be an integer in {{0, 1, 2}}")


def _validate_row(row: Any, index: int, expected_repetitions: int) -> None:
    path = f"results[{index}]"
    if not isinstance(row, dict):
        raise ValueError(f"{path} must be a dictionary")
    missing = _REQUIRED_FIELDS - row.keys()
    if missing:
        raise ValueError(f"{path} is missing fields {', '.join(sorted(missing))}")

    if not isinstance(row["case_id"], str) or not row["case_id"].strip():
        raise ValueError(f"{path}.case_id must be a nonempty string")
    repeat = row["repeat"]
    if type(repeat) is not int or not 1 <= repeat <= expected_repetitions:
        raise ValueError(
            f"{path}.repeat must be an integer from 1 to {expected_repetitions}"
        )
    if row["status"] not in ("ok", "error"):
        raise ValueError(f"{path}.status must be 'ok' or 'error'")
    _score(row["expected_score"], f"{path}.expected_score")
    if row["status"] == "ok":
        _score(row["actual_score"], f"{path}.actual_score")
    elif row["actual_score"] is not None:
        raise ValueError(f"{path}.actual_score must be None for an error")

    error_type = row["error_type"]
    if error_type is not None and not isinstance(error_type, str):
        raise ValueError(f"{path}.error_type must be a string or None")

    if row["status"] == "ok" and error_type is not None:
        raise ValueError(
            f"{path}.error_type must be None when status is 'ok'"
    )
    latency = row["latency_seconds"]
    if type(latency) not in (int, float):
        raise ValueError(f"{path}.latency_seconds must be a finite number")
    try:
        finite = math.isfinite(latency)
    except OverflowError:
        finite = False
    if not finite or latency < 0:
        raise ValueError(f"{path}.latency_seconds must be finite and nonnegative")


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def summarize_results(
    results: Iterable[dict[str, Any]], *, expected_repetitions: int = 1,
) -> dict[str, Any]:
    """Return agreement, latency, errors, and consistency for observed attempts.

    Status determines whether an attempt is valid. Score 0 is a valid judgment.
    Failed attempts remain in the all-attempt agreement denominator. Undefined
    ratios and means are None, so the result can be encoded as ordinary JSON.

    With multiple repetitions, consistency includes only observed cases with
    every configured repeat ID and no failed evaluations. Excluded cases are
    observed groups that are incomplete or contain a failure. An entirely
    absent case cannot be counted without a separate expected-case manifest.
    For a single repetition, consistency counts are zero and its rate is None.

    Unknown row fields are ignored. Malformed rows, duplicate case/repeat pairs,
    and invalid repetition counts raise ValueError. Input rows are not modified.
    """
    if type(expected_repetitions) is not int or expected_repetitions < 1:
        raise ValueError("expected_repetitions must be a positive integer")
    try:
        rows = iter(results)
    except TypeError as exc:
        raise ValueError("results must be an iterable of row dictionaries") from exc

    groups: dict[str, dict[int, int | None]] = {}
    all_latencies: list[float] = []
    valid_latencies: list[float] = []
    errors: Counter[str] = Counter()
    matches = 0
    for index, row in enumerate(rows):
        _validate_row(row, index, expected_repetitions)
        case_id, repeat = row["case_id"], row["repeat"]
        group = groups.setdefault(case_id, {})
        if repeat in group:
            raise ValueError(f"duplicate case/repeat pair ({case_id!r}, {repeat})")
        latency = float(row["latency_seconds"])
        all_latencies.append(latency)
        group[repeat] = row["actual_score"]
        if row["status"] == "ok":
            valid_latencies.append(latency)
            matches += int(row["actual_score"] == row["expected_score"])
        else:
            error_type = row["error_type"]
            errors[error_type if error_type is not None else "unknown"] += 1

    consistency = {
        "eligible_cases": 0,
        "consistent_cases": 0,
        "excluded_cases": 0,
        "rate": None,
    }
    if expected_repetitions >= 2:
        for group in groups.values():
            complete = len(group) == expected_repetitions
            valid = all(score is not None for score in group.values())
            if not complete or not valid:
                consistency["excluded_cases"] += 1
                continue
            consistency["eligible_cases"] += 1
            if len(set(group.values())) == 1:
                consistency["consistent_cases"] += 1
        consistency["rate"] = _ratio(
            consistency["consistent_cases"], consistency["eligible_cases"]
        )

    attempts = len(all_latencies)
    valid_judgments = len(valid_latencies)
    return {
        "attempts": attempts,
        "unique_cases": len(groups),
        "valid_judgments": valid_judgments,
        "failed_evaluations": attempts - valid_judgments,
        "matches": matches,
        "agreement_all_attempts": _ratio(matches, attempts),
        "agreement_valid_only": _ratio(matches, valid_judgments),
        "mean_latency_seconds_all": mean(all_latencies) if all_latencies else None,
        "mean_latency_seconds_valid": mean(valid_latencies) if valid_latencies else None,
        "errors_by_type": dict(sorted(errors.items())),
        "repeat_consistency": consistency,
    }
