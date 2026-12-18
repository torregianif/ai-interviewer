"""Local text-to-speech via Piper."""

import io
import os
import threading
import wave
from pathlib import Path
from typing import Final

from piper_tts import PiperVoice, SynthesisConfig
from piper_tts.download_voices import download_voice

from speech.exceptions import SpeechProviderError

DEFAULT_VOICE: Final = "en_US-ryan-medium"
DEFAULT_LENGTH_SCALE: Final = 1.3
_SENTENCE_SILENCE_SECONDS: Final = 0.2

_voice_lock = threading.Lock()
_cached_voice: PiperVoice | None = None
_cached_key: tuple[str, str] | None = None


def _optional_text_env(name: str) -> str | None:
    """Read an optional non-empty setting. An unset variable stays unset."""
    if name not in os.environ:
        return None

    value = os.environ[name].strip()
    if not value:
        raise SpeechProviderError(f"{name} must be a non-empty value when set.")
    return value


def _spoken_text(text: str) -> str:
    if not isinstance(text, str):
        raise SpeechProviderError("Text must be a non-empty string.")

    spoken = text.strip()
    if not spoken:
        raise SpeechProviderError("Text must be a non-empty string.")
    return spoken


def _voice_name() -> str:
    raw_value = os.getenv("SPEECH_TTS_VOICE", DEFAULT_VOICE)
    name = raw_value.strip()
    if not name:
        raise SpeechProviderError("SPEECH_TTS_VOICE must be a non-empty voice name.")
    return name


def _model_dir() -> Path:
    configured = _optional_text_env("SPEECH_MODEL_DIR")
    if configured is not None:
        return Path(configured)
    return Path.home() / ".cache" / "ai-interviewer" / "piper"


def _length_scale() -> float:
    """Speaking rate. Above 1 is slower."""
    raw_value = _optional_text_env("SPEECH_TTS_LENGTH_SCALE")
    if raw_value is None:
        return DEFAULT_LENGTH_SCALE

    try:
        scale = float(raw_value)
    except ValueError as exc:
        raise SpeechProviderError("SPEECH_TTS_LENGTH_SCALE must be a positive number.") from exc
    if scale <= 0:
        raise SpeechProviderError("SPEECH_TTS_LENGTH_SCALE must be a positive number.")
    return scale


def _load_voice(voice_name: str, model_dir: Path) -> PiperVoice:
    """Load one voice and reuse it while the name and directory stay the same."""
    global _cached_voice, _cached_key

    key = (voice_name, str(model_dir))
    if _cached_voice is not None and _cached_key == key:
        return _cached_voice

    try:
        model_dir.mkdir(parents=True, exist_ok=True)
        resolved_name = download_voice(voice_name, model_dir)
        loaded = PiperVoice.load(model_dir / f"{resolved_name}.onnx", use_cuda=False)
    except SpeechProviderError:
        raise
    except Exception as exc:
        raise SpeechProviderError("Unable to load the Piper voice.") from exc

    _cached_voice = loaded
    _cached_key = key
    return loaded


def _frame_count(buffer: io.BytesIO) -> int:
    buffer.seek(0)
    with wave.open(buffer, "rb") as wav_file:
        return wav_file.getnframes()


def _wav_bytes(voice: PiperVoice, text: str, length_scale: float) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        voice.synthesize_wav(
            text,
            wav_file,
            syn_config=SynthesisConfig(
                length_scale=length_scale,
                sentence_silence=_SENTENCE_SILENCE_SECONDS,
            ),
        )
    if _frame_count(buffer) == 0:
        raise SpeechProviderError("Piper returned empty audio.")
    return buffer.getvalue()


def synthesize_speech(text: str) -> bytes:
    """Synthesize speech. The caller stores the returned WAV bytes."""
    spoken = _spoken_text(text)
    voice_name = _voice_name()
    model_dir = _model_dir()
    length_scale = _length_scale()

    with _voice_lock:
        voice = _load_voice(voice_name, model_dir)
        try:
            return _wav_bytes(voice, spoken, length_scale)
        except SpeechProviderError:
            raise
        except Exception as exc:
            raise SpeechProviderError("Unable to synthesize the text.") from exc
