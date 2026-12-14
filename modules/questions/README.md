# Questions Module

## Overview

The Questions module generates structured screening interview questions and grading rubrics for custom job roles using the same locally hosted Ollama model as answer evaluation.

For a custom role and optional skills list, `generate_questions` elicits distinct competencies and produces one spoken-friendly interview question plus a concise rubric per competency so `modules/evaluation` can score custom-role interviews identically to predefined bank questions.

## Architecture

- `prompts.py` defines the custom-role generation prompt, corrective retry builder, and prompt version (`custom-questions-v1`).
- `llm_provider.py` supplies the question schema to the shared `local_llm` Ollama service and translates provider errors into the questions module contract.
- `service.py` validates inputs, parses/validates structured JSON outputs, manages the single corrective retry, and attaches model/prompt traceability.
- `exceptions.py` defines typed input, provider, and output-contract exceptions.
- `__init__.py` exposes the public module interface.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `EVALUATION_BASE_URL` | `http://localhost:11434` | Shared Ollama base URL. |
| `EVALUATION_MODEL` | `qwen2.5:3b` | Shared local model used for evaluation and generation. |
| `EVALUATION_TEMPERATURE` | `0.0` | Shared sampling temperature. |
| `EVALUATION_NUM_CTX` | `4096` | Shared context window size. |
| `QUESTIONS_NUM_PREDICT` | `2048` | Question-generation output token limit. |

No API key is required. Invalid configuration raises `QuestionProviderError` before any HTTP request is sent.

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
- `QuestionProviderError`: invalid local-model settings, HTTP/network/timeout failure, or malformed Ollama response. Does not retry.
- `InvalidQuestionResponse` (`QuestionStructureError`, `QuestionSemanticError`, `QuestionBusinessRuleError`): triggers **one corrective retry**; if the second attempt fails, the second exception propagates.

## Automated Testing

Run the offline test suite in Docker (uses mocked Ollama responses; no network required):

```bash
docker build -f modules/questions/Dockerfile .
```
