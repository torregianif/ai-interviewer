import json
import math
import os
from dataclasses import dataclass
from typing import Final
from urllib.error import URLError
from urllib.request import Request, urlopen

from evaluation.exceptions import EvaluationProviderError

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


def request_question_judgment(
    messages: list[dict[str, str]],
) -> ProviderResponse:
    """Request a structured question judgment from Ollama."""

    # Environment-based configuration allows the model and host
    # to change without modifying the evaluation business logic.
    model = os.getenv("EVALUATION_MODEL", DEFAULT_MODEL)
    base_url = os.getenv(
        "EVALUATION_BASE_URL",
        DEFAULT_BASE_URL,
    ).rstrip("/")

    payload = {
        "model": model,
        "messages": messages,
        "format": QUESTION_JUDGMENT_SCHEMA,
        "stream": False,
        "options": _inference_options(),
    }

    request = Request(
        f"{base_url}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(
            request,
            timeout=DEFAULT_TIMEOUT_SECONDS,
        ) as response:
            result = json.load(response)

        content = result["message"]["content"]
        response_model = result["model"]

    except (URLError, OSError, ValueError) as error:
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