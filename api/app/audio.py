import hashlib
import os
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartException
from starlette.types import Message

from app.errors import APIError


def audio_directory() -> Path:
    configured = os.environ.get("AUDIO_DIR")
    return Path(configured) if configured else Path(__file__).resolve().parents[1] / "audio"


AUDIO_FORMATS = {
    "audio/webm": ".webm", "video/webm": ".webm", "audio/ogg": ".ogg",
    "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/mp4": ".m4a",
    "audio/mpeg": ".mp3",
}
MAX_AUDIO_BYTES = 32 * 1024 * 1024
MAX_MULTIPART_BYTES = MAX_AUDIO_BYTES + 64 * 1024


def audio_too_large() -> APIError:
    return APIError(status_code=413, detail="The audio upload is too large.",
                    error_code="AUDIO_TOO_LARGE", retryable=False)


class AudioUploadRoute(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            received = 0

            async def receive() -> Message:
                nonlocal received
                message = await request.receive()
                received += len(message.get("body", b""))
                if received > MAX_MULTIPART_BYTES:
                    # Starlette closes partially spooled files on multipart errors.
                    raise MultiPartException("Audio upload limit exceeded.")
                return message

            try:
                return await handler(Request(request.scope, receive))
            except HTTPException:
                if received > MAX_MULTIPART_BYTES:
                    raise audio_too_large() from None
                raise

        return handle


def inspect_audio(audio: UploadFile) -> tuple[str, str]:
    mime = (audio.content_type or "").partition(";")[0].strip().lower()
    extension = AUDIO_FORMATS.get(mime)
    if not extension:
        raise APIError(status_code=415, detail="Unsupported audio format.",
                       error_code="UNSUPPORTED_AUDIO", retryable=False)
    digest = hashlib.sha256()
    size = 0
    while chunk := audio.file.read(1024 * 1024):
        size += len(chunk)
        if size > MAX_AUDIO_BYTES:
            raise audio_too_large()
        digest.update(chunk)
    if not size:
        raise RequestValidationError([
            {"loc": ("body", "audio"), "type": "value_error", "msg": "Audio file is empty."}
        ])
    audio.file.seek(0)
    return extension, digest.hexdigest()
