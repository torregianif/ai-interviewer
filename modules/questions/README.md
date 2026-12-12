# Questions Module

## Overview

The Questions module generates structured screening interview questions and grading rubrics for custom job roles using **DeepSeek-V4.1-Flash** via an OpenAI-compatible Chat Completions API.

For a custom role and optional skills list, `generate_questions` elicits distinct competencies and produces one spoken-friendly interview question plus a concise rubric per competency so `modules/evaluation` can score custom-role interviews identically to predefined bank questions.

## Architecture

- `prompts.py` defines the custom-role generation prompt, corrective retry builder, and prompt version (`custom-questions-v1`).
- `llm_provider.py` handles zero-dependency HTTP communication (`urllib.request`) with the OpenAI-compatible Chat Completions endpoint.
- `service.py` validates inputs, parses/validates structured JSON outputs, manages the single corrective retry, and attaches model/prompt traceability.
- `exceptions.py` defines typed input, provider, and output-contract exceptions.
- `__init__.py` exposes the public module interface.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `QUESTIONS_API_KEY` | *(falls back to `DEEPSEEK_API_KEY`)* | Bearer API key for the LLM provider (required). |
| `QUESTIONS_BASE_URL` | `https://api.deepseek.com/v1` | Absolute HTTP(S) base URL for the OpenAI-compatible API. |
| `QUESTIONS_MODEL` | `deepseek-flash` | Model identifier sent to `/chat/completions` (DeepSeek-V4.1-Flash). |
| `QUESTIONS_TEMPERATURE` | `0.2` | Finite, non-negative sampling temperature. |
| `QUESTIONS_MAX_TOKENS` | `2048` | Positive integer maximum completion tokens. |
| `QUESTIONS_TIMEOUT_SECONDS` | `60` | Positive integer HTTP timeout in seconds. |

Invalid configuration or missing credentials raise `QuestionProviderError` before any HTTP request is sent.

## Public Interface

```python
from questions import generate_questions

items = generate_questions(
    role="Senior Industrial Electrician",
    skills=["PLC troubleshooting", "3-phase circuits"],
    limit=3,
)
# Each item is a GeneratedQuestion(competency, text, rubric, model, prompt_version)
```

### Error Handling & Retry Policy

- `InvalidQuestionInput`: invalid `role`, `skills`, or `limit` (must be `1..10`). Does not retry.
- `QuestionProviderError`: missing API key, invalid env settings, HTTP/network/timeout failure, or malformed provider response. Does not retry.
- `InvalidQuestionResponse` (`QuestionStructureError`, `QuestionSemanticError`, `QuestionBusinessRuleError`): triggers **one corrective retry**; if the second attempt fails, the second exception propagates.

## Automated Testing

Run the offline test suite in Docker (uses mocked HTTP/provider responses; no API key or network required):

```bash
docker build -f modules/questions/Dockerfile modules/questions
```
