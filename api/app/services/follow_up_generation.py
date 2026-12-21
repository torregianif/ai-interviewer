from evaluation import QuestionJudgment
from evaluation.follow_up import decide_follow_up


class FollowUpGenerator:
    def generate(
        self,
        question: str,
        rubric: str | None,
        answers: list[str],
        judgment: QuestionJudgment | None,
        remaining: int,
    ) -> str | None:
        if judgment is None or rubric is None:
            return None
        return decide_follow_up(
            question, rubric, "\n\n".join(answers), judgment, remaining,
        ).follow_up_question


def get_follow_up_generator() -> FollowUpGenerator:
    return FollowUpGenerator()
