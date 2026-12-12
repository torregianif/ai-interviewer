import json
import math
import os
from dataclasses import dataclass
from http.client import HTTPException
from typing import Any, Final
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from evaluation.exceptions import EvaluationProviderError
from evaluation.interview_summary import INTERVIEW_SUMMARY_SCHEMA

DEFAULT_MODEL: Final = "qwen2.5:3b"
DEFAULT_BASE_URL: Final = "http://localhost:11434"
DEFAULT_TIMEOUT_SECONDS: Final = 120
DEFAULT_TEMPERATURE: Final = 0.0
DEFAULT_NUM_CTX: Final = 4096
DEFAULT_NUM_PREDICT: Final = 512

QUESTION_JUDGMENT_SCHEMA: Final = {
    "type": "object",
    "properties": {
        "score": {
            "type": "integer",
            "enum": [0, 1, 2],
        },
        "summary": {
            "type": "string",
        },
    },
    "required": ["score", "summary"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class ProviderResponse:
    content: str
    model: str


def _base_url() -> str:
    """Validate the Ollama base URL before constructing a request."""
    base_url = os.getenv("EVALUATION_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    error_message = (
        "EVALUATION_BASE_URL must be an absolute HTTP(S) URL with a host "
        "and a valid port, without credentials, query, fragment, or whitespace."
    )

    try:
        # urlsplit strips some control characters; reject them before parsing.
        if any(
            char.isspace() or ord(char) < 32 or ord(char) == 127
            for char in base_url
        ):
            raise ValueError("Whitespace or control characters in base URL.")

        parsed = urlsplit(base_url)

        # Accessing .port also validates numeric ports and their range.
        port = parsed.port

        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or "?" in base_url
            or "#" in base_url
            or parsed.netloc.endswith(":")
            or port == 0
        ):
            raise ValueError("Invalid Ollama base URL.")

    except ValueError as exc:
        raise EvaluationProviderError(error_message) from exc

    return base_url


def _positive_int_env(name: str, default: int) -> int:
    """Read a positive integer from the environment."""
    raw_value = os.getenv(name, str(default))

    try:
        value = int(raw_value)
    except ValueError as exc:
        raise EvaluationProviderError(
            f"{name} must be a positive integer."
        ) from exc

    if value <= 0:
        raise EvaluationProviderError(f"{name} must be a positive integer.")

    return value


def _inference_options() -> dict[str, int | float]:
    """Read and validate Ollama inference settings before sending a request."""
    raw_temperature = os.getenv("EVALUATION_TEMPERATURE", str(DEFAULT_TEMPERATURE))
    error_message = "EVALUATION_TEMPERATURE must be a finite, non-negative number."

    try:
        temperature = float(raw_temperature)
    except ValueError as exc:
        raise EvaluationProviderError(error_message) from exc

    if not math.isfinite(temperature) or temperature < 0:
        raise EvaluationProviderError(error_message)

    return {
        "temperature": temperature,
        "num_ctx": _positive_int_env("EVALUATION_NUM_CTX", DEFAULT_NUM_CTX),
        "num_predict": _positive_int_env("EVALUATION_NUM_PREDICT", DEFAULT_NUM_PREDICT),
    }


def _request_structured_judgment(
    messages: list[dict[str, str]],
    schema: dict[str, Any],
) -> ProviderResponse:
    """Request a structured response from Ollama."""

    # Environment-based configuration allows the model and host
    # to change without modifying the evaluation business logic.
    model = os.getenv("EVALUATION_MODEL", DEFAULT_MODEL)
    base_url = _base_url()

    payload = {
        "model": model,
        "messages": messages,
        "format": schema,
        "stream": False,
        "options": _inference_options(),
    }

    try:
        request = Request(
            f"{base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with urlopen(
            request,
            timeout=DEFAULT_TIMEOUT_SECONDS,
        ) as response:
            result = json.load(response)

        content = result["message"]["content"]
        response_model = result["model"]

    except (URLError, OSError, ValueError, HTTPException) as error:
        raise EvaluationProviderError(
            "Unable to obtain a response from Ollama."
        ) from error

    except (KeyError, TypeError) as error:
        raise EvaluationProviderError(
            "Ollama returned an invalid response."
        ) from error

    if not isinstance(content, str) or not content.strip():
        raise EvaluationProviderError(
            "Ollama returned an invalid response. Missing or invalid message content."
        )

    if not isinstance(response_model, str) or not response_model.strip():
        raise EvaluationProviderError(
            "Ollama returned an invalid response. Missing or invalid model identifier."
        )

    return ProviderResponse(
        content=content,
        model=response_model,
    )


def request_question_judgment(
    messages: list[dict[str, str]],
) -> ProviderResponse:
    """Request a question-level judgment from Ollama."""
    return _request_structured_judgment(
        messages,
        QUESTION_JUDGMENT_SCHEMA,
    )


def request_interview_summary(
    messages: list[dict[str, str]],
) -> ProviderResponse:
    """Request an interview-level summary from Ollama."""
    return _request_structured_judgment(
        messages,
        INTERVIEW_SUMMARY_SCHEMA,
    )
