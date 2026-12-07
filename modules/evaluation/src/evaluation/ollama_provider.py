import json
import os
from dataclasses import dataclass
from typing import Final
from urllib.error import URLError
from urllib.request import Request, urlopen


DEFAULT_MODEL: Final = "qwen2.5:3b"
DEFAULT_BASE_URL: Final = "http://localhost:11434"
DEFAULT_TIMEOUT_SECONDS: Final = 120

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


class EvaluationProviderError(RuntimeError):
    """Raised when the LLM provider cannot return a usable response."""


@dataclass(frozen=True)
class ProviderResponse:
    content: str
    model: str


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
        "options": {
            "temperature": 0,
            "num_ctx": 4096,
            "num_predict": 512,
        },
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

    except (URLError, OSError, ValueError) as error:
        raise EvaluationProviderError(
            "Unable to obtain a response from Ollama."
        ) from error

    # Validate the provider envelope independently from
    # the evaluation contract returned by the LLM.
    try:
        content = result["message"]["content"]
        response_model = result["model"]

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Missing response content.")

        if not isinstance(response_model, str) or not response_model.strip():
            raise ValueError("Missing response model.")

    except (KeyError, TypeError, ValueError) as error:
        raise EvaluationProviderError(
            "Ollama returned an invalid response."
        ) from error

    return ProviderResponse(
        content=content,
        model=response_model,
    )