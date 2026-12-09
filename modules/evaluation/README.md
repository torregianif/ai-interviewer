# Evaluation Module

## Overview

The Evaluation module implements rubric-based question scoring
using a local LLM as a judge.

The LLM is responsible for semantic evaluation, score assignment,
and summary generation. Python performs deterministic input and
output validation.

The current implementation covers individual question evaluation
and supports the initial POC integration.

## Architecture

- `prompts.py` defines the generic evaluation prompt and its version.
- `ollama_provider.py` handles communication with the local LLM provider.
- `service.py` orchestrates evaluation, validates judgments, and manages
  the corrective retry.
- `exceptions.py` defines the evaluation exception hierarchy and
  distinguishes input, provider, and judgment validation failures.
- `__init__.py` exposes the public evaluation interface.
- `tests/` contains automated validation and regression tests.
- `notebooks/model_selection.ipynb` documents the experimental evidence
  supporting the initial model selection.

## Local LLM Setup

The initial model is Qwen 2.5 3B, executed locally through Ollama.

Install Ollama and download the model:

```bash
ollama pull qwen2.5:3b
```

Verify model availability:

```bash
ollama list
```

Verify that the Ollama service is running:

```bash
curl http://localhost:11434/api/version
```

## Configuration

The evaluation module supports environment-based configuration.
All variables are optional and have defaults suitable for the
initial local development setup.

| Variable | Default | Description |
|---|---|---|
| `EVALUATION_MODEL` | `qwen2.5:3b` | Ollama model identifier. |
| `EVALUATION_BASE_URL` | `http://localhost:11434` | Absolute HTTP(S) base URL with a host and an optional port from 1 to 65535. |
| `EVALUATION_TEMPERATURE` | `0.0` | Sampling temperature. Must be finite and non-negative. |
| `EVALUATION_NUM_CTX` | `4096` | Context window size in tokens. Must be a positive integer. |
| `EVALUATION_NUM_PREDICT` | `512` | Maximum generated tokens. Must be a positive integer. |

Invalid inference settings raise `EvaluationProviderError`
before an inference request is sent.

The base URL is validated before sending a request. Local hostnames, Docker
hostnames, IPv6 literals, HTTPS, and reverse-proxy path prefixes are supported.
Credentials, query strings, fragments, whitespace, and control characters are
not supported in the base URL. A trailing slash is optional.

Invalid URLs and request-construction failures raise `EvaluationProviderError`.
HTTP protocol errors, including an interrupted response read, also raise
`EvaluationProviderError` and preserve the original exception as their cause.
These provider failures do not trigger a corrective LLM retry.

The default temperature is set to zero to reduce sampling
variability during evaluation. This does not guarantee identical
results across executions or environments.

### Example environment configuration

```dotenv
EVALUATION_MODEL=qwen2.5:3b
EVALUATION_BASE_URL=http://localhost:11434
EVALUATION_TEMPERATURE=0.0
EVALUATION_NUM_CTX=4096
EVALUATION_NUM_PREDICT=512
```

### Docker integration

When the API runs inside Docker Desktop and Ollama runs on
the host machine, use the following endpoint.

```dotenv
EVALUATION_BASE_URL=http://host.docker.internal:11434
```

The module reads configuration from the process environment.
Environment variables must be explicitly passed to the API
container or supplied through its runtime configuration.

The shared Docker Compose configuration remains unchanged.

### Configuration and version control

Provider and inference settings can be adjusted independently
for different development environments.

The evaluation prompt and judgment schema remain under version
control to preserve traceability and consistency with the
Python validation contract.

For reproducible model comparisons, record the inference
settings alongside the model and prompt version.

## Public Interface

```python
from evaluation import evaluate_question

judgment = evaluate_question(
    question="What is overfitting?",
    rubric=(
        "Explains excessive fitting to training data "
        "and poor generalization to unseen data."
    ),
    answers=[
        "The model learns the training data too closely "
        "and performs poorly on new data."
    ],
)
```

### Input Contract

| Field | Type | Description |
|---|---|---|
| question | str | Non-empty interview question |
| rubric | str | Non-empty question-specific evaluation criteria |
| answers | list[str] | Non-empty list of non-empty candidate answers |

The input contract accepts multiple answer transcripts associated
with the same question, allowing future follow-up integration (P2)
without changing the public evaluation interface.

The Evaluation module receives text only.
Audio processing and transcription are handled externally.

### Output Contract

A successful evaluation returns a validated `QuestionJudgment`.

| Field | Type | Description |
|---|---|---|
| score | int | LLM-assigned score: 0, 1, or 2 |
| summary | str | Non-empty evaluation explanation |
| model | str | Model identifier used for inference |
| prompt_version | str | Evaluation prompt version |

Model and prompt metadata are attached by the application
rather than generated by the LLM.

### Scoring Scale

| Score | Interpretation |
|---|---|
| 0 | Incorrect or insufficient evidence |
| 1 | Partially correct |
| 2 | Correct or sufficient evidence |

Python validates the assigned score without recalculating it.

## Error Handling

The evaluation module exposes typed exceptions through its public interface.

| Exception | Description |
|---|---|
| `InvalidEvaluationInput` | Invalid or incomplete evaluation input. |
| `EvaluationProviderError` | Invalid provider configuration, communication failure, timeout, or invalid provider response. |
| `InvalidEvaluationResponse` | Base exception for judgment contract violations. |
| `EvaluationStructureError` | Invalid JSON, unexpected fields, missing fields, or incorrect field types. |
| `EvaluationSemanticError` | Invalid field content, such as an empty or whitespace-only summary. |
| `EvaluationBusinessRuleError` | Violation of the agreed scoring scale. |

The three specialized judgment exceptions inherit from
`InvalidEvaluationResponse`. This preserves compatibility with existing
error handlers and allows failures to be tracked separately by category.

Semantic validation is limited to deterministic content checks.
Assessing the correctness of an LLM judgment requires separate
evaluation against reference cases.

### Retry Policy

A judgment contract violation triggers one corrective retry.

If the second judgment is invalid, the specific exception from the
second attempt is propagated to the caller.

Invalid inputs and provider failures do not trigger a corrective retry.

The request timeout is 120 seconds per provider attempt.

### Scoring and Follow-Up Scope

Scores of 0, 1, and 2 are valid evaluation outcomes.

Technical failures must never be interpreted as a candidate score of zero.

Follow-up eligibility and orchestration remain outside the current
P1 scope and are reserved for P2.

## Prompt Versioning

The current prompt version is `question-evaluation-v1`.

A single generic evaluation prompt is reused across different
questions and competencies through question-specific rubrics.

Changes to scoring instructions, output requirements, or
corrective retry instructions require a prompt version update.

The model and prompt version are recorded separately.

## Automated Testing

From the repository root:

```bash
docker build \
  -t ai-interviewer-evaluation:integration \
  -f modules/evaluation/Dockerfile \
  modules/evaluation
```

Run the automated test suite without network access:

```bash
docker run --rm --network none \
  ai-interviewer-evaluation:integration \
  pytest -q
```

Current validated result:

```text
The test suite covers input validation, structured response parsing,
exception classification, scoring constraints, provider failures,
and corrective retry behavior.
```

The automated tests use mocked provider responses and do not
require an active Ollama service.

## Backend Integration

The Backend is responsible for:

- Retrieving the question and its associated rubric.
- Collecting candidate answer transcripts for each question.
- Calling the public evaluation interface.
- Handling evaluation failures.
- Persisting successful judgments.
- Mapping `prompt_version` to `promptVersion` when required by
  the database schema.

The Evaluation module has been successfully exercised from
the API Docker container using real local LLM inference.

Endpoint orchestration and database persistence remain part
of the cross-module integration.

## Model Selection Evidence

See [Model Selection Notebook](notebooks/model_selection.ipynb).

The notebook documents:

- Preliminary DeepSeek R1 7B and Qwen 2.5 3B comparison.
- Observed latency and generated token counts.
- Semantic and behavioral reference cases.
- Structured output validation.
- Model selection rationale.
- Experimental limitations.
- Optional live evaluation replay.

The recorded results support initial model selection rather
than establishing general model accuracy.

## Current Scope and Limitations

Implemented:

- Individual question evaluation.
- Semantic and rubric-based scoring.
- Structured judgment validation.
- Configurable local LLM provider.
- Bounded corrective retry.
- Model and prompt traceability.
- Automated regression tests.

Not yet implemented:

- Final interview score aggregation.
- Overall interview summary generation.
- Formal model accuracy evaluation.
- Full endpoint and database integration.

The existing `evaluate_interview()` and `accuracy_run()`
functions remain scaffolding implementations and must not
be interpreted as completed functionality.
