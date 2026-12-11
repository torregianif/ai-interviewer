"""Local Whisper transcription via faster-whisper."""

import io
import os
import threading
from collections.abc import Iterable
from typing import Final

from faster_whisper import WhisperModel

from speech.exceptions import SpeechProviderError

DEFAULT_MODEL: Final = "base"
_DEVICE: Final = "cpu"
_COMPUTE_TYPE: Final = "int8"

_model_lock = threading.Lock()
_cached_model: WhisperModel | None = None
_cached_key: tuple[str, str | None] | None = None


def _optional_text_env(name: str) -> str | None:
    """Read an optional non-empty setting. An unset variable stays unset."""
    if name not in os.environ:
        return None

    value = os.environ[name].strip()
    if not value:
        raise SpeechProviderError(f"{name} must be a non-empty value when set.")
    return value


def _model_name() -> str:
    raw_value = os.getenv("SPEECH_WHISPER_MODEL", DEFAULT_MODEL)
    name = raw_value.strip()
    if not name:
        raise SpeechProviderError("SPEECH_WHISPER_MODEL must be a non-empty model name.")
    return name


def _language() -> str | None:
    return _optional_text_env("SPEECH_LANGUAGE")


def _model_dir() -> str | None:
    return _optional_text_env("SPEECH_MODEL_DIR")


def _load_model(model_name: str, model_dir: str | None) -> WhisperModel:
    """Load one model and reuse it while the name and cache directory stay the same."""
    global _cached_model, _cached_key

    key = (model_name, model_dir)
    if _cached_model is not None and _cached_key == key:
        return _cached_model

    options: dict[str, str] = {"device": _DEVICE, "compute_type": _COMPUTE_TYPE}
    if model_dir is not None:
        options["download_root"] = model_dir

    try:
        loaded = WhisperModel(model_name, **options)
    except Exception as exc:
        raise SpeechProviderError("Unable to load the Whisper model.") from exc

    _cached_model = loaded
    _cached_key = key
    return loaded


def _transcript(segments: Iterable[object]) -> str:
    """Join each Whisper segment's text into one string.

    Transcription already happened in ``model.transcribe``. Each segment is one
    chunk of that result. This checks that every chunk's text is a string, then
    concatenates them in order.
    """
    parts: list[str] = []
    for segment in segments:
        text = getattr(segment, "text", None)
        if not isinstance(text, str):
            raise SpeechProviderError("Whisper returned an invalid transcript segment.")
        parts.append(text)
    return "".join(parts).strip()


def transcribe_audio(audio: bytes) -> str:
    """Transcribe audio bytes. The caller stores the returned text."""
    if not isinstance(audio, bytes) or not audio:
        raise SpeechProviderError("Audio must be non-empty bytes.")

    model_name = _model_name()
    model_dir = _model_dir()
    language = _language()

    with _model_lock:
        model = _load_model(model_name, model_dir)
        try:
            segments, _info = model.transcribe(
                io.BytesIO(audio),
                language=language,
                vad_filter=True,
            )
            return _transcript(segments)
        except SpeechProviderError:
            raise
        except Exception as exc:
            raise SpeechProviderError("Unable to transcribe the audio.") from exc
