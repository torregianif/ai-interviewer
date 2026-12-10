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
- `question_prompt_examples.py` provides worked grading demonstrations for
  scores 0, 1, and 2, independently of the benchmark reference cases.
- `ollama_provider.py` handles communication with the local LLM provider.
- `service.py` orchestrates evaluation, validates judgments, and manages
  the corrective retry.
- `exceptions.py` defines the evaluation exception hierarchy and
  distinguishes input, provider, and judgment validation failures.
- `__init__.py` exposes the public evaluation interface.
- `tests/` contains automated validation and regression tests.
- `notebooks/model_selection.ipynb` documents the initial model comparison.
- `benchmarks/` contains the reference dataset, runner, metrics, and instructions
  for reproducible development comparisons.

### Evaluation flow

1. Validate the question, rubric, and answer transcripts before inference.
2. Build the system instructions and the user message containing interview data.
3. Request a structured judgment from the configured local provider.
4. Validate the response and allow one corrective retry for a judgment contract
   violation, as defined in the retry policy below.
5. Return the validated judgment with the actual model and prompt version, or
   propagate the applicable error.

## Dependencies

The package requires Python 3.12 or newer and uses the Python standard library
at runtime. Local inference additionally requires Ollama and an installed model.
Build dependencies and test-only dependencies (`pytest` and `pytest-cov`) are
specified in [pyproject.toml](pyproject.toml). The Dockerfile installs the test
extra; inference is mocked in unit tests.

## Local LLM Setup

The selected local model for the question-evaluation P1 is `qwen2.5:3b`,
executed through Ollama. The recorded development comparison favored this
configuration for completion rate, reference agreement, and observed latency.
See [benchmark evidence and limitations](benchmarks/README.md#recorded-development-comparison).
The model remains configurable.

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

Use the score levels defined by the question's supplied rubric, including any
explicit override or score cap. The following scale is the fallback when that
rubric does not define score levels:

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

The current prompt version is `question-evaluation-v2-candidate-2`, declared
by `QUESTION_PROMPT_VERSION` in `src/evaluation/prompts.py`.

A single generic evaluation prompt is reused across different
questions and competencies through question-specific rubrics. Its system
message includes three worked examples from `question_prompt_examples.py`.
Each example contains its own question, rubric, answer, and expected JSON
judgment. These demonstrations are separate from the benchmark dataset.

Recorded candidate-1 benchmark results describe that earlier prompt only.
They must not be reported as measurements of candidate 2.

Changes to scoring instructions, output requirements, or
corrective retry instructions require a prompt version update.

The model and prompt version are recorded separately.

## Automated Testing

From the repository root, build an image containing the current source and
the declared test dependencies:

```bash
docker build --progress=plain \
  -t ai-interviewer-evaluation:coverage \
  -f modules/evaluation/Dockerfile \
  modules/evaluation
```

Run the full module suite without network access and measure the production
`evaluation` package, including statement and branch coverage:

```bash
docker run --rm --network none \
  ai-interviewer-evaluation:coverage \
  python -m pytest -q \
    --cov=evaluation \
    --cov-branch \
    --cov-report=term-missing \
    --cov-fail-under=100
```

The tests cover input validation, structured response parsing, exception
classification, scoring constraints, provider failures, and corrective retries.
Benchmark helpers also have tests in the module suite, but the coverage command's
declared source scope is the production `evaluation` package.

Provider responses are mocked, so the suite needs no active Ollama service.
Coverage does not measure model-score agreement or summary factuality.
Record the run-specific counts and coverage output in the PR or CI evidence.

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

See the [Model Selection Notebook](notebooks/model_selection.ipynb) for the
initial experiment and the [benchmark README](benchmarks/README.md) for dataset
contracts, execution commands, and the subsequent development comparison.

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
- Worked prompt examples separate from reference cases.
- Automated regression tests and a reproducible coverage command.
- A development benchmark runner using proposed reference labels.

Outside this question-evaluation delivery:

- Final interview score aggregation.
- Overall interview summary generation.
- Broad, independently reviewed model-quality validation.
- Full endpoint and database integration.

The existing `evaluate_interview()` and `accuracy_run()`
functions remain scaffolding implementations and must not
be interpreted as completed functionality.