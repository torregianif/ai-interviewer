STUB_ACKNOWLEDGEMENT = "Thank you. Let's continue."


def generate_questions(role: str, skills: list[str], limit: int) -> list[str]:
    topic = skills[0] if skills else role
    return [f"Describe your experience with {topic}." for _ in range(limit)]


def acknowledge(question: str, answer: str) -> str:
    del question, answer
    return STUB_ACKNOWLEDGEMENT
