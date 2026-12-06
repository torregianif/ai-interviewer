import logging

from fastapi import FastAPI, Request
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

    @application.exception_handler(Exception)
    async def handle_unexpected_error(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled server error", exc_info=exc)
        return internal_error_response()
