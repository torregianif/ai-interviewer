"""Prime the configured Ollama server from the API container without creating an interview."""

import argparse
import json
import os
import sys
from http.client import HTTPException
from time import perf_counter, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

from evaluation import (
    EvaluationProviderError,
    InvalidEvaluationResponse,
    evaluate_question,
)
from evaluation.telemetry import collect_trace
from local_llm import DEFAULT_BASE_URL, DEFAULT_MODEL

WARMUP = (
    "A bug appears only after two quick submits. How do you test it?",
    "Sends two overlapping requests and expects a single stored result.",
    "I would send two overlapping requests and check that only one record is stored.",
)
PROBE = (
    "How would you check a backup before relying on it?",
    "Restores the backup in isolation and checks the restored data.",
    "I would restore it in a separate environment and compare the records.",
)


def _tag(model: str) -> str:
    return model if ":" in model.split("/")[-1] else f"{model}:latest"


def _loaded(base_url: str, model: str) -> bool:
    with urlopen(f"{base_url}/api/ps", timeout=5) as response:
        data = json.load(response)
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        raise ValueError("Invalid Ollama status response")
    for item in data["models"]:
        if isinstance(item, dict):
            name = item.get("model") or item.get("name")
            if isinstance(name, str) and _tag(name) == _tag(model):
                return True
    return False


def _cause(error: Exception) -> Exception:
    if isinstance(error, URLError) and isinstance(error.reason, Exception):
        return error.reason
    return error


def _check_loaded(url: str, model: str, phase: str) -> bool:
    # Only the status GET is safe to repeat here. Never rerun the P1 evaluation.
    try:
        return _loaded(url, model)
    except OSError as error:
        cause = _cause(error)
        if not isinstance(cause, (TimeoutError, ConnectionResetError, ConnectionAbortedError)):
            raise
        print(f"{phase} | {type(cause).__name__} | retrying once", file=sys.stderr)
        sleep(0.25)
        return _loaded(url, model)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true", help="Time a different synthetic question.")
    args = parser.parse_args(argv)
    url = os.getenv("EVALUATION_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    model = os.getenv("EVALUATION_MODEL", DEFAULT_MODEL).strip()
    question, rubric, answer = PROBE if args.probe else WARMUP
    label = "Probe" if args.probe else "Warm-up"
    phase = "Ollama configuration"
    try:
        endpoint = urlsplit(url)
        if (
            endpoint.scheme not in {"http", "https"}
            or not endpoint.hostname
            or endpoint.username is not None
            or endpoint.query
            or endpoint.fragment
            or not model
        ):
            raise ValueError("Invalid Ollama configuration")
        phase = "GET /api/ps before P1"
        loaded = _check_loaded(url, model, phase)
        print(f"{label} | Ollama {url} | {model} | loaded before: {loaded}", flush=True)
        phase = "P1 evaluation"
        start = perf_counter()
        with collect_trace() as trace:
            judgment = evaluate_question(question, rubric, [answer])
        elapsed = perf_counter() - start
        phase = f"GET /api/ps after P1 ({elapsed:.2f}s)"
        if (
            not judgment.model
            or _tag(judgment.model) != _tag(model)
            or not _check_loaded(url, model, phase)
        ):
            print(
                f"{label} failed. Expected {model} in memory. Check 'ollama ps' "
                "and OLLAMA_KEEP_ALIVE on the host.",
                file=sys.stderr,
            )
            return 1
    except InvalidEvaluationResponse:
        print(f"{label} failed. Ollama returned an invalid judgment after retry.", file=sys.stderr)
        return 1
    except EvaluationProviderError:
        print(
            f"{label} failed during evaluation. Check Ollama logs and run "
            f"'ollama list' on the host. If missing, run 'ollama pull {model}'.",
            file=sys.stderr,
        )
        return 1
    except (OSError, HTTPException, ValueError) as error:
        # Do not log raw exception messages, URLs with credentials or response bodies.
        detail = (
            f"HTTP {error.code}" if isinstance(error, HTTPError)
            else type(_cause(error)).__name__
        )
        print(f"{label} failed | {phase} | {detail}", file=sys.stderr)
        return 1

    provider = trace.attempts[-1]["provider"]
    load = provider.get("load_duration")
    load_time = f"{load / 1e9:.3f}s" if load is not None else "n/a"
    print(
        f"{label} complete | {judgment.prompt_version} | P1 {elapsed:.2f}s | "
        f"attempts {len(trace.attempts)} | last load {load_time} | "
        f"cached {provider.get('prompt_eval_cached_count', 'n/a')} | "
        f"prompt {provider.get('prompt_eval_count', 'n/a')} | output {provider.get('eval_count', 'n/a')} tokens"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
