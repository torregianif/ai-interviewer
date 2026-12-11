#!/usr/bin/env python3
"""Isolated hosted LLM-as-a-judge experiment for AI Interviewer.

Run from the root of a clone/branch containing:
  modules/evaluation/src/evaluation/prompts.py
  modules/evaluation/benchmarks/question_reference_v1.json

The script does not modify the production evaluator. It uses the same prompt
builder and reference inputs, but talks to remote providers via the standard
library. It never reads or writes API keys into reports.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter, sleep
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

PROVIDERS = {
    "groq": {
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "env": "GROQ_API_KEY",
        "default_model": "openai/gpt-oss-120b",
        "allowed_models": {"openai/gpt-oss-120b", "openai/gpt-oss-20b"},
        "pause_seconds": 25,
    },
    "openrouter": {
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "env": "OPENROUTER_API_KEY",
        "default_model": "google/gemma-4-31b-it:free",
        "allowed_models": {
            "google/gemma-4-31b-it:free",
            "google/gemma-4-26b-a4b-it:free",
        },
        "pause_seconds": 4,
    },
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_atomic(path: Path, document: dict[str, Any]) -> None:
    temporary = path.with_suffix(".json.tmp")
    try:
        temporary.write_text(
            json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _git_commit(root: Path) -> str | None:
    try:
        return subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True, timeout=5,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _request(provider: str, key: str, model: str, messages: list[dict[str, str]],
             max_tokens: int) -> tuple[str, str, dict[str, Any], str | None]:
    config = PROVIDERS[provider]
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0,
        "stream": False,
        "response_format": {"type": "json_object"},
    }
    if provider == "groq":
        payload["max_completion_tokens"] = max_tokens
        payload["reasoning_effort"] = "low"
    else:
        payload["max_tokens"] = max_tokens

    request = Request(
        config["url"],
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "ai-interviewer-academic-benchmark/0.1",
        },
        method="POST",
    )
    with urlopen(request, timeout=180) as response:
        data = json.load(response)

    choice = data["choices"][0]
    content = choice["message"]["content"]
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Provider returned empty or non-text output")
    actual_model = data.get("model", model)
    usage = data.get("usage") or {}
    return content, str(actual_model), usage, choice.get("finish_reason")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True, choices=tuple(PROVIDERS))
    parser.add_argument("--repo-root", type=Path, default=Path.cwd(),
                        help="Repository containing modules/evaluation (default: cwd)")
    parser.add_argument("--model", help="Override allowlisted model ID")
    parser.add_argument("--subset", choices=("core", "supplemental", "all"),
                        default="all")
    parser.add_argument("--case-ids", nargs="+", help="Specific case IDs")
    parser.add_argument("--max-cases", type=int, default=2,
                        help="Safety limit on calls; defaults to only 2")
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--pause-seconds", type=float,
                        help="Minimum pause between requests (default by provider)")
    parser.add_argument("--output-dir", type=Path,
                        help="Default: <repo>/modules/evaluation/benchmarks/results")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate dataset and preview requests without an API key or calls")
    args = parser.parse_args()
    if args.max_cases < 1 or args.max_tokens < 1:
        parser.error("--max-cases and --max-tokens must be positive")
    if args.pause_seconds is not None and args.pause_seconds < 0:
        parser.error("--pause-seconds must be nonnegative")
    return args


def main() -> int:
    args = _parse_args()
    root = args.repo_root.expanduser().resolve()
    evaluation_src = root / "modules/evaluation/src"
    benchmarks = root / "modules/evaluation/benchmarks"
    if not (evaluation_src / "evaluation/prompts.py").is_file() or not benchmarks.is_dir():
        print("Repository or Evaluation benchmark files not found. Use --repo-root.",
              file=sys.stderr)
        return 2

    sys.path.insert(0, str(evaluation_src))
    sys.path.insert(0, str(benchmarks))
    from evaluation.prompts import QUESTION_PROMPT_VERSION, build_question_messages
    from evaluation.service import parse_question_judgment
    from benchmark_metrics import summarize_results
    from reference_dataset import evaluation_input, load_reference_dataset
    from run_question_benchmark import select_cases

    dataset = load_reference_dataset(benchmarks / "question_reference_v1.json")
    selected = select_cases(dataset, args.subset, args.case_ids)
    if len(selected) > args.max_cases:
        print(f"Refusing {len(selected)} calls: --max-cases is {args.max_cases}. "
              "Increase explicitly to authorize more calls.", file=sys.stderr)
        return 2

    config = PROVIDERS[args.provider]
    model = args.model or config["default_model"]
    if model not in config["allowed_models"]:
        print("Model not on the explicit free-tier experiment allowlist. Refusing call.",
              file=sys.stderr)
        return 2

    fingerprint = sha256(build_question_messages(**evaluation_input(*selected[0]))[0][
        "content"].encode("utf-8")).hexdigest()
    print(f"Provider={args.provider} | model={model} | "
          f"prompt={QUESTION_PROMPT_VERSION} | calls={len(selected)}")
    print(f"Selected cases: {', '.join(case['id'] for _, case in selected)}")
    print(f"Initial prompt SHA-256: {fingerprint}")
    if args.dry_run:
        print("Dry run: no request sent, no key required, no report created.")
        return 0

    key = os.getenv(config["env"])
    if not key:
        print(f"Missing environment variable: {config['env']} (do not paste keys in chat)",
              file=sys.stderr)
        return 2

    normalized = json.dumps(dataset, sort_keys=True, ensure_ascii=False,
                            separators=(",", ":"))
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid4().hex[:12]
    output_dir = args.output_dir or benchmarks / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"hosted_judge_{args.provider}_{run_id}.json"
    pause_seconds = (config["pause_seconds"] if args.pause_seconds is None
                     else args.pause_seconds)
    report: dict[str, Any] = {
        "run_id": run_id,
        "experiment_type": "hosted_exploratory_no_production_change",
        "started_at": _now(), "finished_at": None,
        "status": "running", "provider": args.provider,
        "dataset": {
            "file": "question_reference_v1.json", "version": dataset["version"],
            "label_status": dataset["label_status"],
            "sha256": sha256(normalized.encode("utf-8")).hexdigest(),
        },
        "selection": {"subset": args.subset,
                      "case_ids": [c["id"] for _, c in selected], "repetitions": 1},
        "planned_evaluations": len(selected),
        "configuration": {
            "requested_model": model,
            "configured_prompt_version": QUESTION_PROMPT_VERSION,
            "initial_system_prompt_sha256": fingerprint,
            "temperature": 0, "max_tokens": args.max_tokens,
            "response_format": "json_object (not strict JSON schema)",
            "groq_reasoning_effort": "low" if args.provider == "groq" else None,
            "python_version": platform.python_version(),
            "operating_system": platform.system(),
            "architecture": platform.machine(),
            "git_commit": _git_commit(root),
        },
        "results": [], "metrics": summarize_results([]), "run_error": None,
    }
    _write_atomic(path, report)

    for index, (question, case) in enumerate(selected):
        if index:
            sleep(pause_seconds)
        row: dict[str, Any] = {
            "case_id": case["id"], "question_id": question["id"],
            "category": question["category"], "subset": question["subset"],
            "repeat": 1, "expected_score": case["expected_score"],
            "actual_score": None, "summary": None,
            "model": None, "prompt_version": QUESTION_PROMPT_VERSION,
            "score_match": None, "error_type": None,
            "error_message": None, "usage": None, "finish_reason": None,
        }
        started = perf_counter()
        rate_limited = False
        try:
            messages = build_question_messages(**evaluation_input(question, case))
            content, actual_model, usage, finish_reason = _request(
                args.provider, key, model, messages, args.max_tokens
            )
            judgment = parse_question_judgment(content)
            row.update(status="ok", actual_score=judgment.score,
                       summary=judgment.summary, model=actual_model,
                       usage=usage, finish_reason=finish_reason,
                       score_match=(judgment.score == case["expected_score"]))
        except HTTPError as exc:
            rate_limited = exc.code == 429
            row.update(status="error", error_type=f"HTTP_{exc.code}",
                       error_message=f"HTTP {exc.code} from {args.provider}")
        except (URLError, OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            row.update(status="error", error_type=type(exc).__name__,
                       error_message=str(exc)[:300])
        row["latency_seconds"] = perf_counter() - started
        report["results"].append(row)
        report["metrics"] = summarize_results(report["results"])
        _write_atomic(path, report)
        print(f"{row['case_id']} | expected={row['expected_score']} "
              f"actual={row['actual_score']} | {row['status']} | "
              f"{row['latency_seconds']:.2f}s", flush=True)
        if rate_limited:
            report["status"] = "aborted"
            report["run_error"] = {"type": "RateLimited", "message":
                                   "HTTP 429; stopped to protect free quota"}
            break

    if report["status"] != "aborted":
        report["status"] = "completed"
    report["finished_at"] = _now()
    _write_atomic(path, report)
    print("Results:", f"{report['metrics']['matches']}/{report['metrics']['attempts']}",
          "matches;", f"{report['metrics']['valid_judgments']}/{report['metrics']['attempts']}",
          "valid")
    print("Saved:", path)
    return 0 if report["status"] == "completed" and not report["metrics"]["failed_evaluations"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
