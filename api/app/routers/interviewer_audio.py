import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal
from uuid import UUID

import speech
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audio import audio_directory
from app.db import get_db
from app.errors import APIError, ErrorResponse
from app.models import (
    InterviewQuestion,
    InterviewTurn,
    JudgmentInterview,
    JudgmentQuestion,
)

router = APIRouter(tags=["interviews"])
AudioKind = Literal["questions", "turns", "question-summaries", "interview-summaries"]


def audio_url(interview_id: UUID, kind: AudioKind, item_id: UUID) -> str:
    return f"/interviews/{interview_id}/audio/{kind}/{item_id}"


RECORDING_MEDIA_TYPES = {
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".mp3": "audio/mpeg",
}


def turn_recording_url(interview_id: UUID, turn_id: UUID) -> str:
    return f"/interviews/{interview_id}/turns/{turn_id}/audio"


def missing_recording() -> APIError:
    return APIError(
        status_code=404,
        detail="Recording not found.",
        error_code="AUDIO_NOT_FOUND",
        retryable=False,
    )


def recording_file(filename: str) -> tuple[Path, str]:
    """Resolve a stored basename inside the audio directory."""
    name = Path(filename).name
    media_type = RECORDING_MEDIA_TYPES.get(Path(name).suffix.lower())
    if name != filename or media_type is None:
        raise missing_recording()
    directory = audio_directory().resolve()
    path = (directory / name).resolve()
    if not path.is_relative_to(directory) or not path.is_file():
        raise missing_recording()
    return path, media_type


@router.get(
    "/interviews/{interview_id}/audio/{kind}/{item_id}",
    response_class=FileResponse,
    responses={
        200: {"content": {"audio/wav": {}}},
        **{code: {"model": ErrorResponse} for code in (404, 422, 503)},
    },
    operation_id="playInterviewerAudio",
)
def play_audio(
    interview_id: UUID, kind: AudioKind, item_id: UUID, db: Session = Depends(get_db)
):
    if kind == "interview-summaries":
        query = select(JudgmentInterview.summary).where(
            JudgmentInterview.id == item_id,
            JudgmentInterview.interview_id == interview_id,
        )
    else:
        if kind == "questions":
            query = select(InterviewQuestion.text).where(
                InterviewQuestion.id == item_id
            )
        elif kind == "turns":
            query = (
                select(InterviewTurn.next_question)
                .join(InterviewQuestion)
                .where(InterviewTurn.id == item_id)
            )
        else:
            query = (
                select(JudgmentQuestion.summary)
                .join(InterviewQuestion)
                .where(JudgmentQuestion.id == item_id)
            )
        query = query.where(InterviewQuestion.interview_id == interview_id)
    text = db.scalar(query)
    db.rollback()
    if not text:
        raise APIError(
            status_code=404,
            detail="Spoken text not found.",
            error_code="AUDIO_NOT_FOUND",
            retryable=False,
        )
    settings = [
        text,
        os.getenv("SPEECH_TTS_VOICE"),
        os.getenv("SPEECH_TTS_LENGTH_SCALE"),
    ]
    digest = hashlib.sha256(json.dumps(settings).encode()).hexdigest()
    directory = Path(
        os.getenv("INTERVIEWER_AUDIO_DIR")
        or audio_directory().with_name("interviewer-audio")
    ) / str(interview_id)
    path = directory / f"{digest}.wav"
    if not path.exists():
        try:
            wav = speech.synthesize(text)
        except speech.SpeechProviderError as exc:
            raise APIError(
                status_code=503,
                detail="Voice synthesis unavailable.",
                error_code="TTS_FAILED",
                retryable=True,
            ) from exc
        directory.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=directory, delete=False) as temp:
            temporary = Path(temp.name)
            try:
                temp.write(wav)
                temp.close()
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
    return FileResponse(path, media_type="audio/wav")


@router.get(
    "/interviews/{interviewId}/turns/{turnId}/audio",
    response_class=FileResponse,
    responses={
        200: {
            "content": {media_type: {} for media_type in RECORDING_MEDIA_TYPES.values()}
        },
        **{code: {"model": ErrorResponse} for code in (404, 422)},
    },
    operation_id="playTurnRecording",
)
def play_turn_recording(
    interviewId: UUID, turnId: UUID, db: Session = Depends(get_db)
) -> FileResponse:
    filename = db.scalar(
        select(InterviewTurn.audio_url)
        .join(InterviewQuestion)
        .where(
            InterviewTurn.id == turnId,
            InterviewQuestion.interview_id == interviewId,
        )
    )
    db.rollback()
    if not filename:
        raise missing_recording()
    path, media_type = recording_file(filename)
    return FileResponse(path, media_type=media_type)
