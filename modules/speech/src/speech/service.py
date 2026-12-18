from speech.tts_provider import synthesize_speech
from speech.whisper_provider import transcribe_audio


def transcribe(audio: bytes) -> str:
    return transcribe_audio(audio)


def synthesize(text: str) -> bytes:
    return synthesize_speech(text)
