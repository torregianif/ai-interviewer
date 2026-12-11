from speech.whisper_provider import transcribe_audio

STUB_AUDIO = b"stub-audio"


def transcribe(audio: bytes) -> str:
    return transcribe_audio(audio)


def synthesize(text: str) -> bytes:
    del text
    return STUB_AUDIO
