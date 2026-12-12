from dataclasses import dataclass
from http.client import HTTPException
import json
import math
import os
from typing import Any, Final
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from questions.exceptions import QuestionProviderError

DEFAULT_MODEL: Final = "deepseek-flash"
DEFAULT_BASE_URL: Final = "https://api.deepseek.com/v1"
DEFAULT_TEMPERATURE: Final = 0.2
DEFAULT_MAX_TOKENS: Final = 2048
DEFAULT_TIMEOUT_SECONDS: Final = 60


@dataclass(frozen=True)
class ProviderResponse:
    content: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


def _api_key() -> str:
    """Read the API key from QUESTIONS_API_KEY or DEEPSEEK_API_KEY."""
    key = os.getenv("QUESTIONS_API_KEY") or os.getenv("DEEPSEEK_API_KEY")
    if not key or not key.strip():
        raise QuestionProviderError(
            "QUESTIONS_API_KEY (or DEEPSEEK_API_KEY) environment variable is required."
        )
    return key.strip()


def _base_url() -> str:
    """Validate the OpenAI-compatible base URL before constructing a request."""
    base_url = os.getenv("QUESTIONS_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    error_message = (
        "QUESTIONS_BASE_URL must be an absolute HTTP(S) URL with a host "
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
            raise ValueError("Invalid base URL.")
    except ValueError as exc:
        raise QuestionProviderError(error_message) from exc

    return base_url


def _positive_int_env(name: str, default: int) -> int:
    """Read a positive integer from the environment."""
    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise QuestionProviderError(f"{name} must be a positive integer.") from exc

    if value <= 0:
        raise QuestionProviderError(f"{name} must be a positive integer.")
    return value


def _temperature() -> float:
    """Read and validate the sampling temperature."""
    raw_value = os.getenv("QUESTIONS_TEMPERATURE", str(DEFAULT_TEMPERATURE))
    error_message = "QUESTIONS_TEMPERATURE must be a finite, non-negative number."
    try:
        value = float(raw_value)
    except ValueError as exc:
        raise QuestionProviderError(error_message) from exc

    if not math.isfinite(value) or value < 0:
        raise QuestionProviderError(error_message)
    return value


def _optional_token_count(usage: Any, key: str) -> int | None:
    if not isinstance(usage, dict):
        return None
    value = usage.get(key)
    if type(value) is int and value >= 0:
        return value
    return None


def request_generated_questions(
    messages: list[dict[str, str]],
) -> ProviderResponse:
    """Request structured interview questions from an OpenAI-compatible chat API."""
    api_key = _api_key()
    base_url = _base_url()
    model = os.getenv("QUESTIONS_MODEL", DEFAULT_MODEL).strip()
    if not model:
        raise QuestionProviderError("QUESTIONS_MODEL must be a non-empty string.")

    temperature = _temperature()
    max_tokens = _positive_int_env("QUESTIONS_MAX_TOKENS", DEFAULT_MAX_TOKENS)
    timeout_seconds = _positive_int_env(
        "QUESTIONS_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS
    )

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
        "response_format": {"type": "json_object"},
    }

    try:
        request = Request(
            f"{base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=timeout_seconds) as response:
            result = json.load(response)
    except HTTPError as error:
        detail = ""
        try:
            body = error.read().decode("utf-8", errors="replace").strip()
            if body:
                detail = f": {body[:300]}"
        except OSError:
            pass
        raise QuestionProviderError(
            f"LLM provider returned HTTP {error.code}{detail}"
        ) from error
    except (URLError, OSError, ValueError, HTTPException) as error:
        raise QuestionProviderError(
            "Unable to obtain a response from the LLM provider."
        ) from error

    try:
        choices = result["choices"]
        if not isinstance(choices, list) or not choices:
            raise TypeError("Missing choices")
        content = choices[0]["message"]["content"]
        response_model = result.get("model", model)
    except (KeyError, IndexError, TypeError) as error:
        raise QuestionProviderError(
            "LLM provider returned an invalid response."
        ) from error

    if not isinstance(content, str) or not content.strip():
        raise QuestionProviderError(
            "LLM provider returned an invalid response. Missing message content."
        )
    if not isinstance(response_model, str) or not response_model.strip():
        raise QuestionProviderError(
            "LLM provider returned an invalid response. Missing model identifier."
        )

    usage = result.get("usage")
    return ProviderResponse(
        content=content,
        model=response_model.strip(),
        input_tokens=_optional_token_count(usage, "prompt_tokens"),
        output_tokens=_optional_token_count(usage, "completion_tokens"),
    )
