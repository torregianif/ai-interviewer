"""Run the public question evaluator against a local reference dataset."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter
from typing import Any, Callable, Sequence
from uuid import uuid4

from evaluation import (
    EvaluationProviderError,
    InvalidEvaluationInput,
    InvalidEvaluationResponse,
    evaluate_question,
)
from evaluation.ollama_provider import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    DEFAULT_NUM_CTX,
    DEFAULT_NUM_PREDICT,
    DEFAULT_TEMPERATURE,
    DEFAULT_TIMEOUT_SECONDS,
)
from evaluation.prompts import QUESTION_PROMPT_VERSION

from benchmark_metrics import summarize_results
from reference_dataset import (
    DEFAULT_DATASET_PATH,
    evaluation_input,
    load_reference_dataset,
)
from evaluation import service as evaluation_service


KNOWN_EVALUATION_ERRORS = (
    InvalidEvaluationInput,
    EvaluationProviderError,
    InvalidEvaluationResponse,
)


def select_cases(
    dataset: dict[str, Any],
    subset: str = "core",
    case_ids: Sequence[str] | None = None,
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Select validated cases in dataset order, rejecting unknown selections."""
    if subset not in {"core", "supplemental", "all"}:
        raise ValueError("subset must be core, supplemental, or all")
    selected = [
        (question, case)
        for question in dataset["questions"]
        if subset == "all" or question["subset"] == subset
        for case in question["cases"]
    ]
    if case_ids is not None:
        if isinstance(case_ids, (str, bytes)) or not case_ids:
            raise ValueError("case_ids must be a nonempty sequence of identifiers")
        if any(not isinstance(value, str) or not value.strip() for value in case_ids):
            raise ValueError("case_ids must contain nonempty strings")
        requested = set(case_ids)
        if len(requested) != len(case_ids):
            raise ValueError("case_ids must not contain duplicates")
        unknown = requested - {case["id"] for _, case in selected}
        if unknown:
            raise ValueError("Unknown case IDs for this subset: " + ", ".join(sorted(unknown)))
        selected = [(question, case) for question, case in selected if case["id"] in requested]
    if not selected:
        raise ValueError("No cases match the requested selection")
    return selected


def run_cases(
    dataset: dict[str, Any],
    *,
    evaluator: Callable[..., Any],
    subset: str = "core",
    case_ids: Sequence[str] | None = None,
    repetitions: int = 1,
    clock: Callable[[], float] = perf_counter,
    on_result: Callable[[dict[str, Any]], None] | None = None,
) -> list[dict[str, Any]]:
    """Evaluate validated cases sequentially without adding provider retries."""
    if type(repetitions) is not int or repetitions < 1:
        raise ValueError("repetitions must be a positive integer")
    selected = select_cases(dataset, subset, case_ids)
    results: list[dict[str, Any]] = []
    for repeat in range(1, repetitions + 1):
        for question, case in selected:
            row = {
                "case_id": case["id"],
                "question_id": question["id"],
                "category": question["category"],
                "subset": question["subset"],
                "repeat": repeat,
                "expected_score": case["expected_score"],
                "actual_score": None,
                "summary": None,
                "model": None,
                "prompt_version": None,
                "score_match": None,
                "error_type": None,
                "error_message": None,
            }
            started = clock()
            try:
                judgment = evaluator(**evaluation_input(question, case))
            except KNOWN_EVALUATION_ERRORS as error:
                row.update(
                    status="error",
                    error_type=type(error).__name__,
                    error_message=str(error),
                )
            else:
                row.update(
                    status="ok",
                    actual_score=judgment.score,
                    summary=judgment.summary,
                    model=judgment.model,
                    prompt_version=judgment.prompt_version,
                    score_match=judgment.score == case["expected_score"],
                )
            elapsed = clock() - started
            if not math.isfinite(elapsed) or elapsed < 0:
                raise ValueError("clock must produce finite, nondecreasing times")
            row["latency_seconds"] = elapsed
            results.append(row)
            if on_result is not None:
                on_result(row)
    return results


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _configuration() -> dict[str, Any]:
    """Record the provider's allowlisted configuration, including its defaults."""
    defaults = {
        "EVALUATION_MODEL": DEFAULT_MODEL,
        "EVALUATION_BASE_URL": DEFAULT_BASE_URL,
        "EVALUATION_TEMPERATURE": DEFAULT_TEMPERATURE,
        "EVALUATION_NUM_CTX": DEFAULT_NUM_CTX,
        "EVALUATION_NUM_PREDICT": DEFAULT_NUM_PREDICT,
    }
    return {
        "environment_settings": {
            name: os.getenv(name, str(default)) for name, default in defaults.items()
        },
        "provider_timeout_seconds": DEFAULT_TIMEOUT_SECONDS,
        "configured_prompt_version": QUESTION_PROMPT_VERSION,
        "python_version": platform.python_version(),
        "operating_system": platform.system(),
        "architecture": platform.machine(),
    }


def _initial_system_prompt_sha256(
    question: dict[str, Any],
    case: dict[str, Any],
) -> str:
    """Hash the initial system prompt built by the evaluation service."""
    messages = evaluation_service.build_question_messages(
        **evaluation_input(question, case)
    )

    system_prompts = [
        message.get("content")
        for message in messages
        if message.get("role") == "system"
    ]

    if len(system_prompts) != 1 or not isinstance(system_prompts[0], str):
        raise ValueError("Expected exactly one textual system prompt")

    return hashlib.sha256(
        system_prompts[0].encode("utf-8")
    ).hexdigest()


def _git_state() -> dict[str, Any]:
    root = Path(__file__).resolve().parents[3]
    try:
        commit = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain", "--", "modules/evaluation"],
            check=True, capture_output=True, text=True, timeout=5,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "evaluation_worktree_dirty": None}
    return {"commit": commit, "evaluation_worktree_dirty": bool(dirty)}


def _write_report(path: Path, report: dict[str, Any]) -> None:
    """Replace a checkpoint atomically, keeping the previous JSON on interruption."""
    temporary = path.with_suffix(".json.tmp")
    try:
        temporary.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _positive_integer(value: str) -> int:
    try:
        number = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive integer") from error
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def _percentage(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--subset", choices=("core", "supplemental", "all"), default="core")
    parser.add_argument("--case-ids", nargs="+")
    parser.add_argument("--repetitions", type=_positive_integer, default=1)
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).with_name("results"))
    args = parser.parse_args(argv)
    try:
        dataset = load_reference_dataset(args.dataset)
        selected = select_cases(dataset, args.subset, args.case_ids)
    except ValueError as error:
        print(f"Benchmark setup failed: {error}", file=sys.stderr)
        return 1

    configuration = _configuration()
    configuration["initial_system_prompt_sha256"] = (
        _initial_system_prompt_sha256(*selected[0])
    )

    canonical_data = json.dumps(dataset, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid4().hex[:12]
    report_path = args.output_dir / f"question_benchmark_{run_id}.json"
    report: dict[str, Any] = {
        "run_id": run_id,
        "started_at": _utc_now(),
        "finished_at": None,
        "status": "running",
        "dataset": {
            "file": args.dataset.name,
            "version": dataset["version"],
            "label_status": dataset["label_status"],
            "sha256": hashlib.sha256(canonical_data.encode("utf-8")).hexdigest(),
        },
        "selection": {
            "subset": args.subset,
            "case_ids": [case["id"] for _, case in selected],
            "repetitions": args.repetitions,
        },
        "planned_evaluations": len(selected) * args.repetitions,
        "configuration": configuration,
        "git": _git_state(),
        "results": [],
        "metrics": summarize_results([], expected_repetitions=args.repetitions),
        "run_error": None,
    }
    try:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        _write_report(report_path, report)
    except OSError as error:
        print(f"Cannot create benchmark report: {error}", file=sys.stderr)
        return 1

    print(f"Dataset: {dataset['version']} | labels: {dataset['label_status']}", flush=True)
    print(f"Planned evaluations: {report['planned_evaluations']} | report: {report_path}", flush=True)

    def record_result(row: dict[str, Any]) -> None:
        report["results"].append(row)
        report["metrics"] = summarize_results(report["results"], expected_repetitions=args.repetitions)
        _write_report(report_path, report)
        label = f"{row['case_id']} | repeat={row['repeat']}"
        if row["status"] == "ok":
            print(
                f"{label} | expected={row['expected_score']} actual={row['actual_score']} "
                f"match={row['score_match']} | {row['latency_seconds']:.2f}s",
                flush=True,
            )
        else:
            print(f"{label} | ERROR {row['error_type']}: {row['error_message']}", flush=True)

    exit_code = 0
    try:
        run_cases(
            dataset, evaluator=evaluate_question, subset=args.subset,
            case_ids=args.case_ids, repetitions=args.repetitions,
            on_result=record_result,
        )
        report["status"] = "completed"
        if report["metrics"]["failed_evaluations"]:
            exit_code = 1
    except KeyboardInterrupt:
        report["status"] = "interrupted"
        report["run_error"] = {"type": "KeyboardInterrupt", "message": "Interrupted by user"}
        exit_code = 130
    except Exception as error:
        # Unexpected failures stop the run and preserve all completed case records.
        report["status"] = "aborted"
        report["run_error"] = {"type": type(error).__name__, "message": str(error)}
        print(f"Benchmark aborted: {type(error).__name__}: {error}", file=sys.stderr)
        exit_code = 1
    finally:
        report["finished_at"] = _utc_now()
        try:
            _write_report(report_path, report)
        except OSError as error:
            print(f"Cannot update report; check the previous checkpoint: {error}", file=sys.stderr)
            exit_code = 1

    metrics = report["metrics"]
    print(f"Run status: {report['status']}")
    print(f"Recorded evaluations: {metrics['attempts']}/{report['planned_evaluations']}")
    print(f"Valid judgments: {metrics['valid_judgments']}/{metrics['attempts']}")
    print(f"Failed evaluations: {metrics['failed_evaluations']}")
    print(f"Exact score agreement (all attempts): {_percentage(metrics['agreement_all_attempts'])}")
    print(f"Exact score agreement (valid judgments): {_percentage(metrics['agreement_valid_only'])}")
    mean_latency = metrics["mean_latency_seconds_valid"]
    if mean_latency is not None:
        print(f"Mean latency (valid judgments): {mean_latency:.2f}s")
    print(f"Report: {report_path}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
