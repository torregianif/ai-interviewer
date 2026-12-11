from dataclasses import dataclass
from typing import BinaryIO, Protocol


@dataclass(frozen=True)
class PreviousTurn:
    speaker: str
    kind: str
    transcript: str | None
    audio_url: str | None


class FollowUpGenerator(Protocol):
    def generate(
        self,
        question: str,
        rubric: str | None,
        previous_turns: list[PreviousTurn],
        audio: BinaryIO,
    ) -> str | None:
        """Return a follow-up, or None when the answer needs no further questions."""
        ...


class PendingFollowUpGenerator:
    def generate(
        self,
        question: str,
        rubric: str | None,
        previous_turns: list[PreviousTurn],
        audio: BinaryIO,
    ) -> str | None:
        # TODO(speech/questions modules): transcribe the current recording and
        # previous recordings without transcripts, then evaluate whether another
        # question is useful. Return its text or None for an explicit decline.
        # Follow-ups remain disabled until those modules are integrated.
        return None


def get_follow_up_generator() -> FollowUpGenerator:
    return PendingFollowUpGenerator()
