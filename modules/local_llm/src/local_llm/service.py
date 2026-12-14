"""Shared structured-output client for the locally hosted Ollama model."""

import json
import math
import os
from dataclasses import dataclass
from http.client import HTTPException
from typing import Any, Final
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DEFAULT_MODEL: Final = "qwen2.5:3b"
DEFAULT_BASE_URL: Final = "http://localhost:11434"
DEFAULT_TIMEOUT_SECONDS: Final = 120
DEFAULT_TEMPERATURE: Final = 0.0
DEFAULT_NUM_CTX: Final = 4096
DEFAULT_NUM_PREDICT: Final = 512


class LocalLLMProviderError(RuntimeError):
    """Raised when local LLM configuration, transport, or output is invalid."""


@dataclass(frozen=True)
class ProviderResponse:
    content: str
    model: str


def _base_url() -> str:
    base_url = os.getenv("EVALUATION_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    error_message = (
        "EVALUATION_BASE_URL must be an absolute HTTP(S) URL with a host "
        "and a valid port, without credentials, query, fragment, or whitespace."
    )

    try:
        if any(
            char.isspace() or ord(char) < 32 or ord(char) == 127
            for char in base_url
        ):
            raise ValueError("Whitespace or control characters in base URL.")

        parsed = urlsplit(base_url)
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
        raise LocalLLMProviderError(error_message) from exc

    return base_url


def _positive_int_env(name: str, default: int) -> int:
    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise LocalLLMProviderError(f"{name} must be a positive integer.") from exc

    if value <= 0:
        raise LocalLLMProviderError(f"{name} must be a positive integer.")
    return value


def _inference_options(num_predict: int | None) -> dict[str, int | float]:
    raw_temperature = os.getenv("EVALUATION_TEMPERATURE", str(DEFAULT_TEMPERATURE))
    error_message = "EVALUATION_TEMPERATURE must be a finite, non-negative number."
    try:
        temperature = float(raw_temperature)
    except ValueError as exc:
        raise LocalLLMProviderError(error_message) from exc

    if not math.isfinite(temperature) or temperature < 0:
        raise LocalLLMProviderError(error_message)

    if num_predict is None:
        num_predict = _positive_int_env(
            "EVALUATION_NUM_PREDICT", DEFAULT_NUM_PREDICT
        )
    elif type(num_predict) is not int or num_predict <= 0:
        raise LocalLLMProviderError("num_predict must be a positive integer.")

    return {
        "temperature": temperature,
        "num_ctx": _positive_int_env("EVALUATION_NUM_CTX", DEFAULT_NUM_CTX),
        "num_predict": num_predict,
    }


def request_structured_output(
    messages: list[dict[str, str]],
    response_schema: dict[str, Any],
    *,
    num_predict: int | None = None,
) -> ProviderResponse:
    """Request schema-constrained JSON from the configured local Ollama model."""
    model = os.getenv("EVALUATION_MODEL", DEFAULT_MODEL).strip()
    if not model:
        raise LocalLLMProviderError("EVALUATION_MODEL must be a non-empty string.")

    payload = {
        "model": model,
        "messages": messages,
        "format": response_schema,
        "stream": False,
        "options": _inference_options(num_predict),
    }

    try:
        request = Request(
            f"{_base_url()}/api/chat",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=DEFAULT_TIMEOUT_SECONDS) as response:
            result = json.load(response)
        content = result["message"]["content"]
        response_model = result["model"]
    except (URLError, OSError, ValueError, HTTPException) as exc:
        raise LocalLLMProviderError(
            "Unable to obtain a response from Ollama."
        ) from exc
    except (KeyError, TypeError) as exc:
        raise LocalLLMProviderError("Ollama returned an invalid response.") from exc

    if not isinstance(content, str) or not content.strip():
        raise LocalLLMProviderError(
            "Ollama returned an invalid response. Missing or invalid message content."
        )
    if not isinstance(response_model, str) or not response_model.strip():
        raise LocalLLMProviderError(
            "Ollama returned an invalid response. Missing or invalid model identifier."
        )

    return ProviderResponse(content=content, model=response_model.strip())
