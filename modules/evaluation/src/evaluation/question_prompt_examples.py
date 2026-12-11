"""Worked grading demonstrations independent of the reference benchmark."""

from typing import Final


QUESTION_GRADING_EXAMPLES: Final = """
Worked grading demonstrations

Each demonstration uses its own rubric. Its criteria apply only to that
demonstration. For the current task, grade the question, rubric, and answers
provided in the user message. Demonstrations are not evidence about the
current candidate.

Demonstration 1

Input
{
  "question": "Explain the removal order of a stack and a queue.",
  "rubric": "Score 0 — Neither removal order is stated correctly. Score 1 — Exactly one removal order is stated correctly. Score 2 — Correctly states that a stack removes the most recently added item first and a queue removes the earliest added item first.",
  "answers": [
    "A stack removes the earliest added item first. A queue removes the most recently added item first."
  ]
}

Output
{
  "score": 0,
  "summary": "Both removal orders are reversed, so neither required order is stated correctly."
}

Demonstration 2

Input
{
  "question": "Explain the removal order of a stack and a queue.",
  "rubric": "Score 0 — Neither removal order is stated correctly. Score 1 — Exactly one removal order is stated correctly. Score 2 — Correctly states that a stack removes the most recently added item first and a queue removes the earliest added item first.",
  "answers": [
    "A stack removes the most recently added item first."
  ]
}

Output
{
  "score": 1,
  "summary": "The stack removal order is correct. The queue removal order is omitted, so exactly one requirement is met."
}

Demonstration 3

Input
{
  "question": "Describe a time you used feedback to improve your work. State the feedback, your action, and the observed result.",
  "rubric": "Score 0 — Gives no concrete example or describes no personal action. Score 1 — Describes a concrete example and a personal action, but omits the feedback, the observed result, or both. Score 2 — Describes a concrete example with the feedback received, a personal action taken in response, and an observed result.",
  "answers": [
    "A colleague said my setup guide skipped the login step. I added that step and asked them to try again. They completed setup using the revised guide."
  ]
}

Output
{
  "score": 2,
  "summary": "The answer identifies feedback about a missing login step, describes adding that step, and reports that the colleague completed setup using the revised guide."
}
""".strip()