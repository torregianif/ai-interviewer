# Evaluation Module


## Overview

The Evaluation module supports rubric-based question evaluation
and interview-level scoring using a local LLM through Ollama.

At the question level, the LLM assigns a score from 0 to 2 and
generates an evidence-grounded explanation.

At the interview level, Python calculates a deterministic final
score from 0 to 100 using equal question weights. The LLM
generates an overall summary from previously validated question
judgments.

Python validates inputs and structured outputs in both flows.

Backend integration, interview completeness verification, and
database persistence remain separate responsibilities.


## Architecture

- `prompts.py` defines the generic question-evaluation prompt and its version.
- `question_prompt_examples.py` provides worked grading demonstrations for
  scores 0, 1, and 2, independently of the benchmark reference cases.
- `interview_scoring.py` calculates the deterministic 0-100 interview score
  using equal weights and round-half-up rounding.
- `interview_prompts.py` builds the interview-level summary instructions
  and structured input.
- `interview_summary.py` defines and validates the summary-only JSON
  response contract.
- `ollama_provider.py` supplies the question-judgment, interview-summary,
  and follow-up schemas to the shared `local_llm` Ollama service and
  translates provider errors into the evaluation contract.
- `service.py` orchestrates question-level and interview-level evaluation,
  input validation, and corrective retries.
- `exceptions.py` defines the evaluation exception hierarchy and
  distinguishes input, provider, and judgment validation failures.
- `__init__.py` exposes the public evaluation interface.
- `tests/` contains automated validation and regression tests.
- `notebooks/model_selection.ipynb` documents the initial and extended
  model selection experiments, prompt comparisons, scoring disagreements,
  and the final POC model selection rationale.
- `benchmarks/` contains the reference dataset, runner, metrics, and
  instructions for reproducible development comparisons.
- `follow_up.py` defines the P2 eligibility policy, preserves the initial
  question judgment, and orchestrates contextual follow-up generation.
- `follow_up_prompts.py` defines the versioned follow-up instructions
  and builds structured messages from the interview context.
- `follow_up_response.py` defines the follow-up JSON schema and
  validates generated questions, including the no-follow-up response.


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
executed through Ollama.

In the extended development comparison, Qwen 2.5 3B and Qwen 2.5 7B
each matched 10 of 12 proposed reference scores using the candidate-2
prompt. Qwen 3B had lower observed mean evaluator latency (7.92 s
versus 14.58 s) on the tested local hardware.

Qwen 3B also matched 2 of 3 supplemental references, giving 12/15
matches across two nonoverlapping candidate-2 runs. The reference
labels remain proposed, and these results do not establish general
scoring accuracy.

The selected model remains configurable. See the
[Model Selection Notebook](notebooks/model_selection.ipynb) for detailed
experimental evidence and the [benchmark documentation](benchmarks/README.md)
for the dataset and reproducibility constraints.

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

The shared Docker Compose configuration starts Ollama, installs the configured
model, passes the evaluation settings to the API, and defaults to
`http://ollama:11434` on the Compose network.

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

The question evaluator accepts multiple answer transcripts associated
with the same question. P2 reuses this interface to produce the final
judgment after a candidate answers a follow-up.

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


### Contextual Follow-Up Evaluation

Evaluation P2 provides a public interface for deciding whether a
candidate needs a follow-up question and, when eligible, generating
one contextual question using the configured local LLM.

The implementation reuses the existing P1 question evaluator.
Backend owns transcription, follow-up limits, interaction flow,
and persistence.

#### Public Interface

```python
from evaluation import evaluate_for_follow_up

decision = evaluate_for_follow_up(
    question="How did you resolve a flaky test?",
    rubric=(
        "Explain the root cause, corrective action, "
        "validation, and observed outcome."
    ),
    answer=(
        "I identified a race condition and separated "
        "the installer engine from the UI."
    ),
    remaining_follow_ups=1,
)

initial_judgment = decision.initial_judgment
follow_up_question = decision.follow_up_question
```

#### Input Contract

| Field | Type | Description |
|---|---|---|
| `question` | `str` | Non-empty original interview question. |
| `rubric` | `str` | Non-empty question-specific scoring criteria. |
| `answer` | `str` | Non-empty initial candidate transcript. |
| `remaining_follow_ups` | `int` | Non-negative number of follow-up opportunities remaining. |

Boolean values are not accepted as integers for
`remaining_follow_ups`.

#### Output Contract

The function returns a `FollowUpDecision`.

| Field | Type | Description |
|---|---|---|
| `initial_judgment` | `QuestionJudgment` | Validated P1 judgment for the initial answer. |
| `follow_up_question` | `str \| None` | Generated question, or `None` if no follow-up is produced. |
| `model` | `str \| None` | Model that generated the accepted follow-up. |
| `prompt_version` | `str \| None` | Follow-up prompt version. |

The initial judgment includes its own model and prompt metadata.

When no follow-up is produced, `follow_up_question`, `model`,
and `prompt_version` are `None`.

A successful follow-up generation uses prompt version
`follow-up-v1`.

#### Eligibility Policy

The initial POC uses the following deterministic policy:

- Score `0`: no follow-up.
- Score `1`: eligible when `remaining_follow_ups > 0`.
- Score `2`: no follow-up.
- No remaining follow-ups: no generation, regardless of score.

Eligibility does not guarantee generation. The LLM may return
an empty question when it cannot produce a useful, non-leading
follow-up.

Only one follow-up question is generated per invocation.
Backend enforces the interview's configured follow-up limit.

#### Generation and Validation

The generator receives:

- Original interview question.
- Question-specific rubric.
- Initial candidate answer.
- Initial judgment summary.

It must return a JSON object containing exactly one string field:

```json
{
  "follow_up_question": "How did you validate the refactor?"
}
```

An empty string means no follow-up.

Non-empty questions must satisfy the deterministic output
contract: one question, a maximum of 240 characters, no line
breaks, and exactly one question mark at the end.

The generator must not reveal rubric answers, scores, or
evaluation results.

If the generated response violates the output contract,
Evaluation performs one corrective retry.

Invalid inputs raise `InvalidEvaluationInput`.
Provider failures raise `EvaluationProviderError` without
an automatic provider retry.
Invalid output after the corrective retry propagates the
applicable `InvalidEvaluationResponse` subclass.

Deterministic validation does not guarantee that a question
is semantically relevant or technically correct.

#### Backend Integration and Final Judgment

The initial judgment is provisional if a follow-up is generated.

After transcribing the initial answer, Backend calls
`evaluate_for_follow_up()` with the remaining follow-up capacity.

If `follow_up_question` is `None`, Backend can use
`initial_judgment` as the final question judgment.

If a follow-up is generated, Backend presents the question,
collects the candidate's response, and transcribes it.

Once both transcripts are available, Backend reevaluates
the original question using the existing P1 interface:

```python
from evaluation import evaluate_question

final_judgment = evaluate_question(
    question=original_question,
    rubric=rubric,
    answers=[initial_transcript, follow_up_transcript],
)
```

The final score is assigned from the combined evidence.
A follow-up does not automatically increase the score.

Backend must persist exactly one final `QuestionJudgment`
per interview question. A provisional judgment must not
be included in interview-level scoring.

Backend remains responsible for:

- Tracking and enforcing remaining follow-up capacity.
- Returning the follow-up question through the API.
- Collecting and transcribing follow-up audio.
- Handling evaluation and generation failures.
- Persisting the final judgment and its metadata.
- Calculating interview-level results only from final judgments.

Evaluation P2 does not modify database records, API routes,
or the existing interview-level scoring policy.


### Interview-Level Scoring & Summary

The public interview evaluator accepts previously validated
question judgments:

```python
from evaluation import QuestionJudgment, evaluate_interview

judgments = [
    QuestionJudgment(score=2, summary="Correct technical explanation."),
    QuestionJudgment(score=1, summary="Partially correct answer."),
    QuestionJudgment(score=0, summary="Incorrect answer."),
]

result = evaluate_interview(judgments)

assert result.score == 50
# result.summary is generated by the configured local LLM.
```

This example requires a running Ollama service for summary generation.

#### Final Scoring Policy

Individual question scores use the 0-2 scale.

All questions have equal weight, and the final score is
normalized to an integer from 0 to 100.

```text
normalized_score = (sum(question_scores) / (2 * N)) * 100
```

`N` is the number of supplied validated question judgments.

The implementation uses exact integer arithmetic with
round-half-up behavior:

```python
final_score = (100 * sum(question_scores) + N) // (2 * N)
```

The score is calculated entirely in Python.

The LLM does not calculate, round, or modify the final score.
No configurable weights are included in the POC.

#### Overall Interview Summary

The summary is generated using Qwen 2.5 3B through Ollama.

The current interview prompt is `interview-summary-v2`.

The model receives the individual question scores and summaries,
not the original candidate transcripts.

It must return a JSON object containing exactly one field:

```json
{
  "summary": "Overall interview assessment."
}
```

The summary must be a non-empty string.

The implementation allows one corrective retry if the returned
summary violates the structured response contract.

Provider failures are propagated without an automatic transport
retry. A failed summary request does not produce a partial
`InterviewJudgment`.

The public `InterviewJudgment` result contains:

- `score`: deterministic integer from 0 to 100.
- `summary`: validated, non-empty overall interview summary.
- `model`: identifier of the model that produced the accepted summary.
- `prompt_version`: interview summary prompt version.

The metadata fields are optional in the dataclass constructor
for compatibility with the existing interface. Successful
`evaluate_interview()` calls populate them using trusted
provider and application metadata.

If a corrective retry succeeds, the returned `model`
corresponds to the accepted response, not the failed attempt.

The LLM does not generate the score or metadata fields

A valid result requires a non-empty list of `QuestionJudgment`
objects. Invalid inputs raise `InvalidEvaluationInput`.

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

Technical failures must never be interpreted as a candidate
score of zero.

Evaluation P2 implements deterministic follow-up eligibility and
contextual question generation. Backend remains responsible for
interview orchestration, follow-up limits, transcription, and
persistence of the final judgment.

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


The interview-level summary uses a separate prompt,
`interview-summary-v2`, declared by
`INTERVIEW_SUMMARY_PROMPT_VERSION` in
`src/evaluation/interview_prompts.py`.

The interview summary prompt does not assign scores.
The accepted provider response supplies the model identifier,
and Evaluation attaches the prompt version to the returned
`InterviewJudgment`.

Question-level and interview-level prompt versions are
maintained independently.

## Automated Testing

From the repository root, build an image containing the current source and
the declared test dependencies:

```bash
docker build --progress=plain \
  -t ai-interviewer-evaluation:coverage \
  -f modules/evaluation/Dockerfile \
  .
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

The API now integrates both evaluators for predefined-role interviews. It transcribes recordings, persists question judgments, checks interview readiness, and saves the final score and summary before completing the interview. See [the backend walkthrough](../../api/README.md) for requests and completion rules.


### Interview-Level Integration Responsibilities

#### Interview Completeness

Backend owns a separate interview-readiness service.

The backend readiness service verifies the stored interview question set before invoking `evaluate_interview()`. Each earlier question needs a completed candidate answer and exactly one valid judgment. The current judgment is supplied by the final answer transaction; missing or duplicate judgments block completion.

Backend owns the definition and enforcement of the completion
criteria, including the treatment of required questions,
missing answers, failed or pending evaluations, duplicates,
and follow-up turns.

These criteria are not defined by the Evaluation module.

The Evaluation interface only validates the supplied
question judgments. It cannot independently verify that
the expected interview question set is complete.

#### Interview Persistence

The Prisma `JudgmentInterview` model requires `score`,
`summary`, `model`, and `promptVersion`.

Evaluation returns the corresponding fields as `score`,
`summary`, `model`, and `prompt_version`.

Backend is responsible for:

- Mapping `prompt_version` to Prisma's `promptVersion`.
- Persisting the actual model and prompt version returned
  by Evaluation.
- Handling evaluation failures without persisting an
  incomplete final judgment.

Interview completeness enforcement, database writes,
and endpoint orchestration remain Backend responsibilities.

See [Interview Evaluation Contract](docs/interview_evaluation_contract.md)
for the detailed integration agreement.

## Model Selection Evidence

The [Model Selection Notebook](notebooks/model_selection.ipynb) is the
primary experimental record. It documents:

- Initial local inference experiments and model selection.
- Candidate-1, candidate-2, and experimental candidate-3 prompt behavior.
- Controlled comparisons of Qwen 2.5 3B, Qwen 2.5 7B, and DeepSeek R1 7B.
- Case-level agreement and observed latency.
- Qualitative analysis of scoring disagreements.
- Model selection rationale, experimental constraints, and known limitations.

The [benchmark documentation](benchmarks/README.md) describes the
reference dataset, metrics, runner, report metadata, and reproduction
commands. Original run observations are stored in versioned JSON reports.

The candidate-3 prompt was experimental and was not adopted.
The current production prompt remains `question-evaluation-v2-candidate-2`.

A new benchmark report records the SHA-256 of the initial system prompt
constructed by the evaluation service. This identifies the initial
instructions, not additional instructions introduced during a corrective
retry. Historical reports generated before this change do not contain
that field.

Reference labels are proposed and the dataset was used during prompt
development. Reported score agreement must not be interpreted as
independent model accuracy, hiring validity, or freedom from bias.

The production package has separate automated testing and coverage
evidence. Test coverage does not establish semantic judgment accuracy.


## Current Scope and Limitations

### Implemented

Question-Level Evaluation:

- Rubric-based semantic evaluation.
- Question scores from 0 to 2.
- Evidence-grounded question summaries.
- Structured JSON validation.
- One corrective retry for invalid judgments.
- Model and prompt version traceability.

Interview-Level Evaluation:

- Validation of question judgments.
- Equal-weight, deterministic scoring from 0 to 100.
- Round-half-up integer conversion.
- Overall summary generation using a local LLM.
- Separate summary-only JSON contract.
- One corrective retry for invalid summaries.
- Explicit error propagation without partial results.
- Model and prompt version metadata attached to successful judgments.

Follow-Up Evaluation:

- Deterministic eligibility based on the initial question score
  and remaining follow-up capacity.
- Contextual generation of at most one follow-up question per call.
- Versioned follow-up prompt (`follow-up-v1`).
- Structured JSON response validation.
- Support for declining follow-up generation.
- One corrective retry for invalid generated output.
- Provider error propagation without automatic transport retries.
- Public `FollowUpDecision` and `evaluate_for_follow_up()` interface.
- Reuse of the existing question evaluator for final scoring.

The question evaluator, interview summarizer, and follow-up
generator use the shared `local_llm` Ollama provider.


### Validation

The Evaluation P2 implementation was validated with mocked
provider responses and real local Qwen 2.5 3B inference.

Latest automated validation:

- 228 tests passed.
- 84 subtests passed.
- 226/226 production statements covered.
- 58/58 production branches covered.
- 100% statement and branch coverage of the production
  `evaluation` package.

Tests cover follow-up eligibility, prompt construction,
structured response validation, provider integration,
corrective retries, failure propagation, and public API exports.

Real local inference was exercised with a technical interview
scenario involving Playwright and intermittent test failures.

Observed results:

- Initial question judgment: 1/2.
- A contextual follow-up was successfully generated.
- Final judgment after a simulated follow-up answer: 2/2.
- Model: `qwen2.5:3b`.
- Follow-up prompt version: `follow-up-v1`.
- Final question evaluation prompt version:
  `question-evaluation-v2-candidate-2`.

The follow-up focused on validating the corrective action
described in the initial answer.

The additional candidate answer was simulated for testing.

These observations demonstrate successful execution of the
P2 module flow for this scenario. They do not establish
general follow-up quality, scoring accuracy, or reliability
across different interview questions and candidate answers.

End-to-end Backend integration and persistence remain untested.


### Outside This Delivery

- Backend orchestration of the follow-up conversation,
  including API responses, transcription, and persistence.
- End-to-end integration with Backend and Frontend.
- Integration of provisional evaluations and follow-up
  generation into the evaluation metrics pipeline.
- Broad independent semantic validation of generated follow-ups
  and evaluation judgments.
- Replacement of the existing `accuracy_run()` scaffold.

Automated test coverage does not establish scoring accuracy,
follow-up relevance, fairness, or hiring suitability.
