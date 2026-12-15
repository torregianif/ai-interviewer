"""Exceptions raised by the speech module."""


class SpeechProviderError(RuntimeError):
    """The speech provider could not transcribe or synthesize audio."""
