import io
import wave
from pathlib import Path

import pytest

import speech.tts_provider as tts_provider
import speech.whisper_provider as whisper_provider
from speech import SpeechProviderError, synthesize, transcribe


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


class _FakeVoice:
    def __init__(self, error: Exception | None = None, frames: bytes = b"\x00\x01" * 8) -> None:
        self._error = error
        self._frames = frames
        self.text: str | None = None
        self.sentence_silence: float | None = None
        self.length_scale: float | None = None

    def synthesize_wav(
        self,
        text: str,
        wav_file: wave.Wave_write,
        *,
        syn_config: object | None = None,
    ) -> None:
        if self._error is not None:
            raise self._error
        self.text = text
        self.sentence_silence = getattr(syn_config, "sentence_silence", None)
        self.length_scale = getattr(syn_config, "length_scale", None)
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(22050)
        wav_file.writeframes(self._frames)


@pytest.fixture(autouse=True)
def _reset_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "SPEECH_WHISPER_MODEL",
        "SPEECH_LANGUAGE",
        "SPEECH_MODEL_DIR",
        "SPEECH_TTS_VOICE",
        "SPEECH_TTS_LENGTH_SCALE",
    ):
        monkeypatch.delenv(name, raising=False)
    whisper_provider._cached_model = None
    whisper_provider._cached_key = None
    tts_provider._cached_voice = None
    tts_provider._cached_key = None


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


def _patch_voice(
    monkeypatch: pytest.MonkeyPatch,
    voice: _FakeVoice | None = None,
    *,
    download_error: Exception | None = None,
    load_error: Exception | None = None,
) -> tuple[list[tuple[str, Path]], list[tuple[Path, bool]]]:
    downloaded: list[tuple[str, Path]] = []
    loaded: list[tuple[Path, bool]] = []
    instance = voice or _FakeVoice()

    def fake_download(voice_name: str, download_dir: Path, force_redownload: bool = False) -> str:
        del force_redownload
        if download_error is not None:
            raise download_error
        downloaded.append((voice_name, download_dir))
        return voice_name

    def fake_load(model_path: str | Path, *, use_cuda: bool = False) -> _FakeVoice:
        if load_error is not None:
            raise load_error
        loaded.append((Path(model_path), use_cuda))
        return instance

    monkeypatch.setattr(tts_provider, "download_voice", fake_download)
    monkeypatch.setattr(tts_provider.PiperVoice, "load", staticmethod(fake_load))
    return downloaded, loaded


def test_synthesize_returns_wav_bytes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(tts_provider.Path, "home", lambda: tmp_path)
    voice = _FakeVoice()
    downloaded, loaded = _patch_voice(monkeypatch, voice)
    cache_dir = tmp_path / ".cache" / "ai-interviewer" / "piper"

    audio = synthesize("  What is overfitting?  ")

    assert audio.startswith(b"RIFF")
    assert voice.text == "What is overfitting?"
    assert voice.sentence_silence == 0.2
    assert voice.length_scale == tts_provider.DEFAULT_LENGTH_SCALE
    assert downloaded == [(tts_provider.DEFAULT_VOICE, cache_dir)]
    assert loaded == [(cache_dir / f"{tts_provider.DEFAULT_VOICE}.onnx", False)]


def test_synthesize_passes_voice_and_cache_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SPEECH_TTS_VOICE", "en_GB-alba-medium")
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    downloaded, loaded = _patch_voice(monkeypatch)

    assert synthesize("Hello").startswith(b"RIFF")
    assert downloaded == [("en_GB-alba-medium", tmp_path)]
    assert loaded == [(tmp_path / "en_GB-alba-medium.onnx", False)]


def test_synthesize_passes_length_scale(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    monkeypatch.setenv("SPEECH_TTS_LENGTH_SCALE", "1.25")
    voice = _FakeVoice()
    _patch_voice(monkeypatch, voice)

    synthesize("Hello")

    assert voice.length_scale == 1.25


@pytest.mark.parametrize("value", ["", "  ", "0", "-1", "fast"])
def test_synthesize_rejects_invalid_length_scale(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, value: str
) -> None:
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    monkeypatch.setenv("SPEECH_TTS_LENGTH_SCALE", value)
    downloaded, loaded = _patch_voice(monkeypatch)

    with pytest.raises(SpeechProviderError, match="SPEECH_TTS_LENGTH_SCALE"):
        synthesize("Hello")

    assert downloaded == []
    assert loaded == []


def test_synthesize_reuses_one_voice(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    downloaded, loaded = _patch_voice(monkeypatch)

    synthesize("Hello")
    synthesize("Hello again")

    assert len(downloaded) == 1
    assert len(loaded) == 1


def test_synthesize_reloads_when_the_voice_changes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    downloaded, _loaded = _patch_voice(monkeypatch)

    synthesize("Hello")
    monkeypatch.setenv("SPEECH_TTS_VOICE", "en_GB-alba-medium")
    synthesize("Hello")

    assert [name for name, _directory in downloaded] == [
        tts_provider.DEFAULT_VOICE,
        "en_GB-alba-medium",
    ]


@pytest.mark.parametrize("text", ["", "   "])
def test_synthesize_rejects_blank_text(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, text: str
) -> None:
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    downloaded, loaded = _patch_voice(monkeypatch)

    with pytest.raises(SpeechProviderError, match="non-empty string"):
        synthesize(text)

    assert downloaded == []
    assert loaded == []


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SPEECH_TTS_VOICE", "  "),
        ("SPEECH_MODEL_DIR", ""),
    ],
)
def test_synthesize_rejects_blank_settings(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)

    with pytest.raises(SpeechProviderError, match=name):
        synthesize("Hello")


def test_synthesize_reports_download_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    _patch_voice(monkeypatch, download_error=RuntimeError("network down"))

    with pytest.raises(SpeechProviderError, match="Unable to load the Piper voice."):
        synthesize("Hello")


def test_synthesize_reports_load_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    _patch_voice(monkeypatch, load_error=RuntimeError("onnx failed"))

    with pytest.raises(SpeechProviderError, match="Unable to load the Piper voice."):
        synthesize("Hello")


def test_synthesize_reports_synthesis_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    _patch_voice(monkeypatch, _FakeVoice(error=RuntimeError("synth failed")))

    with pytest.raises(SpeechProviderError, match="Unable to synthesize the text."):
        synthesize("Hello")


def test_synthesize_reports_empty_audio(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SPEECH_MODEL_DIR", str(tmp_path))
    _patch_voice(monkeypatch, _FakeVoice(frames=b""))

    with pytest.raises(SpeechProviderError, match="empty audio"):
        synthesize("Hello")
