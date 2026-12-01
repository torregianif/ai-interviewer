STUB_TRANSCRIPT = "stub transcript"
STUB_AUDIO = b"stub-audio"


def transcribe(audio: bytes) -> str:
    del audio
    return STUB_TRANSCRIPT


def synthesize(text: str) -> bytes:
    del text
    return STUB_AUDIO
