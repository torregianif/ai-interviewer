import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)


class ErrorResponse(BaseModel):
    detail: str
    errorCode: str
    retryable: bool


class APIError(Exception):
    def __init__(
        self,
        *,
        status_code: int,
        detail: str,
        error_code: str,
        retryable: bool,
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.error_code = error_code
        self.retryable = retryable


VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
# Where the error happened in the request; the field name alone is enough.
REQUEST_LOCATIONS = {"body", "query", "path", "header", "cookie"}
INVALID_JSON_MESSAGE = "The request body is not valid JSON."


def describe_validation_errors(errors: Sequence[Any]) -> str:
    """Turn pydantic's error list into one readable sentence for clients."""
    messages = []
    for error in errors:
        if error.get("type") == "json_invalid":
            # Its location holds a character offset, not a field name.
            messages.append(INVALID_JSON_MESSAGE)
            continue
        message = str(error.get("msg", "Invalid value")).removeprefix("Value error, ")
        location = list(error.get("loc", ()))
        # Only the first part says where in the request the error is; a deeper
        # part with the same name is a real field and must stay in the message.
        if location and location[0] in REQUEST_LOCATIONS:
            location = location[1:]
        field = ".".join(str(part) for part in location)
        messages.append(f"{field}: {message}" if field else message)
    return "; ".join(messages) or "The request is invalid."


def internal_error_response() -> JSONResponse:
    payload = ErrorResponse(
        detail="An unexpected internal error occurred.",
        errorCode="INTERNAL_ERROR",
        retryable=True,
    )
    return JSONResponse(status_code=500, content=payload.model_dump())


class UnhandledErrorMiddleware:
    """Catch unhandled HTTP exceptions inside CORSMiddleware so 500s keep CORS headers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:
            logger.exception("Unhandled server error", exc_info=exc)
            if response_started:
                raise
            response = internal_error_response()
            await response(scope, receive, send)


def register_exception_handlers(application: FastAPI) -> None:
    @application.exception_handler(APIError)
    async def handle_api_error(_request: Request, exc: APIError) -> JSONResponse:
        payload = ErrorResponse(
            detail=exc.detail,
            errorCode=exc.error_code,
            retryable=exc.retryable,
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Same envelope as every other error, so clients read errors one way.
        payload = ErrorResponse(
            detail=describe_validation_errors(exc.errors()),
            errorCode=VALIDATION_ERROR_CODE,
            retryable=False,
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    @application.exception_handler(Exception)
    async def handle_unexpected_error(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled server error", exc_info=exc)
        return internal_error_response()
