import io

import pytest

import speech.whisper_provider as whisper_provider
from speech import SpeechProviderError, synthesize, transcribe
from speech.service import STUB_AUDIO


class _Segment:
    def __init__(self, text: str) -> None:
        self.text = text


class _FakeModel:
    def __init__(self, segments: list[object] | None = None, error: Exception | None = None) -> None:
        self._segments = [_Segment("  hello"), _Segment(" world")] if segments is None else segments
        self._error = error

    def transcribe(
        self,
        audio: io.BytesIO,
        *,
        language: str | None,
        vad_filter: bool,
    ) -> tuple[object, None]:
        if self._error is not None:
            raise self._error
        assert audio.read() == b"audio-bytes"
        assert vad_filter is True
        self.language = language
        return iter(self._segments), None


@pytest.fixture(autouse=True)
def _reset_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("SPEECH_WHISPER_MODEL", "SPEECH_LANGUAGE", "SPEECH_MODEL_DIR"):
        monkeypatch.delenv(name, raising=False)
    whisper_provider._cached_model = None
    whisper_provider._cached_key = None


def _patch_model(monkeypatch: pytest.MonkeyPatch, model: _FakeModel | None = None) -> list[tuple[str, dict[str, str]]]:
    created: list[tuple[str, dict[str, str]]] = []
    instance = model or _FakeModel()

    def factory(model_name: str, **options: str) -> _FakeModel:
        created.append((model_name, options))
        return instance

    monkeypatch.setattr(whisper_provider, "WhisperModel", factory)
    return created


def test_transcribe_returns_stripped_text(monkeypatch: pytest.MonkeyPatch) -> None:
    model = _FakeModel()
    created = _patch_model(monkeypatch, model)

    assert transcribe(b"audio-bytes") == "hello world"
    assert created == [("base", {"device": "cpu", "compute_type": "int8"})]
    assert model.language is None


def test_transcribe_returns_empty_string_for_silence(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_model(monkeypatch, _FakeModel(segments=[]))

    assert transcribe(b"audio-bytes") == ""


def test_transcribe_passes_model_language_and_cache_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPEECH_WHISPER_MODEL", "small")
    monkeypatch.setenv("SPEECH_LANGUAGE", "en")
    monkeypatch.setenv("SPEECH_MODEL_DIR", "/models")
    model = _FakeModel()
    created = _patch_model(monkeypatch, model)

    assert transcribe(b"audio-bytes") == "hello world"
    assert model.language == "en"
    assert created == [("small", {"device": "cpu", "compute_type": "int8", "download_root": "/models"})]


def test_transcribe_reuses_one_model(monkeypatch: pytest.MonkeyPatch) -> None:
    created = _patch_model(monkeypatch)

    transcribe(b"audio-bytes")
    transcribe(b"audio-bytes")

    assert len(created) == 1


def test_transcribe_reloads_when_the_model_name_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    created = _patch_model(monkeypatch)

    transcribe(b"audio-bytes")
    monkeypatch.setenv("SPEECH_WHISPER_MODEL", "tiny")
    transcribe(b"audio-bytes")

    assert [name for name, _options in created] == ["base", "tiny"]


def test_transcribe_rejects_empty_audio(monkeypatch: pytest.MonkeyPatch) -> None:
    created = _patch_model(monkeypatch)

    with pytest.raises(SpeechProviderError, match="non-empty bytes"):
        transcribe(b"")

    assert created == []


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SPEECH_WHISPER_MODEL", "  "),
        ("SPEECH_LANGUAGE", ""),
        ("SPEECH_MODEL_DIR", "   "),
    ],
)
def test_transcribe_rejects_blank_settings(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)

    with pytest.raises(SpeechProviderError, match=name):
        transcribe(b"audio-bytes")


def test_transcribe_reports_model_load_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(model_name: str, **options: str) -> _FakeModel:
        del model_name, options
        raise RuntimeError("download failed")

    monkeypatch.setattr(whisper_provider, "WhisperModel", fail)

    with pytest.raises(SpeechProviderError, match="Unable to load the Whisper model."):
        transcribe(b"audio-bytes")


def test_transcribe_reports_inference_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_model(monkeypatch, _FakeModel(error=RuntimeError("decode failed")))

    with pytest.raises(SpeechProviderError, match="Unable to transcribe the audio."):
        transcribe(b"audio-bytes")


def test_transcribe_reports_invalid_segment(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_model(monkeypatch, _FakeModel(segments=[object()]))

    with pytest.raises(SpeechProviderError, match="invalid transcript segment"):
        transcribe(b"audio-bytes")


def test_synthesize_returns_audio_bytes() -> None:
    assert synthesize("What is overfitting?") == STUB_AUDIO
