from speech import synthesize, transcribe
from speech.service import STUB_AUDIO, STUB_TRANSCRIPT


def test_transcribe_returns_text() -> None:
    assert transcribe(b"audio-bytes") == STUB_TRANSCRIPT


def test_synthesize_returns_audio_bytes() -> None:
    assert synthesize("What is overfitting?") == STUB_AUDIO
