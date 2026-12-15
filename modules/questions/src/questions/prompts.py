from typing import Final

QUESTION_GENERATION_PROMPT_VERSION: Final = "custom-questions-v1"

SYSTEM_PROMPT: Final = """You are an expert technical and professional interviewer.
Your job is to prepare structured screening interview questions for a custom job role.

Follow these steps internally:
1. Understand the target role and any listed skills.
2. Identify exactly N distinct, high-signal competencies that matter for the role.
3. For each competency, write exactly one concise, spoken-friendly interview question (1 to 2 sentences) that a candidate can answer verbally in about 60 seconds.
4. For each question, write a concise grading rubric (1 to 2 sentences) describing the essential concepts a strong answer must cover.

Output requirements:
- Return ONLY a valid JSON object matching this exact schema:
  {
    "questions": [
      {
        "competency": "<short competency name>",
        "text": "<spoken-friendly interview question>",
        "rubric": "<concise grading criteria for a strong answer>"
      }
    ]
  }
- Do not include markdown code fences, commentary, or extra keys.
- Every question must be distinct and directly relevant to the role and skills.
- Keep questions practical and specific; avoid multi-part essay prompts."""


def build_generation_messages(
    *,
    role: str,
    skills: list[str],
    limit: int,
) -> list[dict[str, str]]:
    """Build chat messages to generate competencies, questions, and rubrics."""
    cleaned_skills = [skill.strip() for skill in skills if skill.strip()]
    if cleaned_skills:
        skills_block = ", ".join(cleaned_skills)
    else:
        skills_block = "None specified (infer core competencies from the role)."

    user_prompt = (
        f"Role: {role.strip()}\n"
        f"Skills: {skills_block}\n"
        f"Number of questions (N): {limit}\n\n"
        f"Generate exactly {limit} distinct questions with their competency and rubric, "
        "returning only the required JSON object."
    )

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def build_retry_messages(
    messages: list[dict[str, str]],
    *,
    limit: int,
    reason: str,
) -> list[dict[str, str]]:
    """Append corrective instructions for a single retry after contract failure."""
    correction = (
        f"\n\nThe previous output failed contract validation ({reason}). "
        f'Return ONLY a valid JSON object with a single "questions" array containing '
        f'exactly {limit} distinct items, each with non-empty string fields '
        '"competency", "text", and "rubric", and no extra keys.'
    )
    return [
        {**messages[0], "content": messages[0]["content"] + correction},
        *messages[1:],
    ]
