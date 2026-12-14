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
        # TODO(questions module): decide whether a follow-up is useful.
        # Bank answers are transcribed by the answer flow; automatic follow-ups
        # stay disabled until a real generator is available.
        return None


def get_follow_up_generator() -> FollowUpGenerator:
    return PendingFollowUpGenerator()
