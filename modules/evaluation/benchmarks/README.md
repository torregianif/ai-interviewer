# Question reference benchmark

`question_reference_v1.json` contains synthetic English answers and proposed labels for reviewing the AI Interviewer evaluation module. Its version is `question-reference-v1` and its label status remains `proposed`. Local development runs have been recorded; the labels must not be described as an approved gold reference. See the recorded comparison below for its prompt versions, results, and limitations.

## Local validation

From the repository root, run the standard-library loader and validator.

```bash
python3 modules/evaluation/benchmarks/reference_dataset.py
```

The default dataset path is resolved relative to the script. Use `--path` to validate another dataset that follows the same format. The command checks the full file, prints its metadata and counts, and exits with a nonzero status if validation fails. It does not call Ollama or change the dataset's review status.

Run the focused tests without installing additional dependencies.

```bash
python3 -m unittest discover -s modules/evaluation/tests -p test_reference_dataset.py -v
```

The loader checks data structure, score types and ranges, unique identifiers, and evidence excerpts. These checks do not decide whether a proposed score is substantively correct. `evaluation_input(question, case)` prepares only `question`, `rubric`, and a copy of `answers` for the existing evaluator interface.

## Running the benchmark

`run_question_benchmark.py` calls the existing public `evaluate_question` function. `benchmark_metrics.py` calculates metrics from recorded results without calling an LLM. Both use the standard library, and the runner imports the project's evaluation package.

Use Python 3.12 or newer, matching the evaluation package requirement. In the commands below, `python3` must resolve to that interpreter; otherwise replace it with the path to your project's Python environment.

Run the runner and metrics tests from the repository root. The evaluator is mocked in these tests, so Ollama is not required.

```bash
PYTHONPATH=modules/evaluation/src python3 -m unittest discover \
  -s modules/evaluation/tests \
  -p 'test_*benchmark*.py' \
  -v
```

With Ollama running locally and `qwen2.5:3b` already available, execute one evaluation of each of the 12 core cases.

```bash
PYTHONPATH=modules/evaluation/src \
EVALUATION_BASE_URL=http://localhost:11434 \
EVALUATION_MODEL=qwen2.5:3b \
EVALUATION_TEMPERATURE=0 \
EVALUATION_NUM_CTX=4096 \
EVALUATION_NUM_PREDICT=512 \
python3 modules/evaluation/benchmarks/run_question_benchmark.py \
  --subset core \
  --repetitions 1
```

Useful options are `--dataset PATH`, `--subset core|supplemental|all`, `--case-ids REF-001 REF-002`, `--repetitions N`, and `--output-dir PATH`. Unknown case IDs and IDs outside the selected subset are rejected before inference. Every repetition invokes the evaluator again, in dataset order. The runner adds no retries to the evaluator's existing behavior and does not retry a valid judgment merely because its score differs from the reference.

### Results and measurement boundary

The runner creates a uniquely named JSON report under `benchmarks/results` by default. It saves a checkpoint after each completed evaluation, using atomic file replacement. Interrupting the process keeps completed results; the in-progress evaluation may have no recorded result. A new invocation starts a new run and does not resume an earlier report automatically.

The report records the dataset version, label status, SHA-256 of its normalized JSON content, selected case IDs, repetitions, provider settings, Python and platform details, and Git commit and working-tree state when available. Each successful row records the actual model and prompt version returned by the evaluation service. Git metadata alone does not identify uncommitted file contents.

### Prompt fingerprint

Reports generated with the updated benchmark runner include
`configuration.initial_system_prompt_sha256`.

This field contains the SHA-256 of the initial system message
constructed by the evaluation service's runtime prompt builder
using the first selected reference case.

The fingerprint helps identify changes to the actual prompt text
even when a developer forgets to update its version identifier.

The current evaluator uses the same initial system prompt for every
question. If future implementations construct different system prompts
per case, this single fingerprint will not represent every message.

The fingerprint does not include corrective retry instructions
appended after an invalid model response.

Historical reports generated before this feature do not contain
the field. Their original contents are preserved.

Latency measures the complete `evaluate_question` call. It may include model loading and the service's corrective retry. No warm-up is performed, and generation-only time or token counts are not measured through this interface. Each recorded attempt represents one public evaluator call, which can make more than one provider request internally.

| Metric | Meaning |
| --- | --- |
| Valid judgments | Calls that returned a validated judgment, including any successful corrective retry. |
| Failed evaluations | Calls that raised a known evaluation exception; the specific exception type is retained. |
| Agreement across all attempts | Exact score matches divided by all recorded calls, including failed evaluations in the denominator. |
| Agreement among valid judgments | Exact score matches divided by calls that returned a valid judgment. |
| Valid-judgment mean latency | Mean total call latency for successful evaluations. |
| Repeat consistency | Fraction of eligible cases with identical scores across all configured repetitions. |

Undefined ratios and means are stored as `null`. A failed evaluation has `actual_score: null`; score 0 is a valid judgment. Repeat consistency is unavailable for a single repetition. With multiple repetitions, observed cases with incomplete or failed repeats are excluded from that rate and counted separately. Use the report's selection and planned evaluation count to identify cases with no completed attempt.

### Result validation and checkpoint failures

Metric validation rejects contradictory result metadata.

A successful row (`status: ok`) must contain a valid integer score
in `{0, 1, 2}` and must have `error_type: null`.

A failed row (`status: error`) must have `actual_score: null`.
Its `error_type` may be null when an error category is unavailable;
such failures are counted under `unknown`.

A valid score of 0 must never be interpreted as a technical failure.

The runner writes incremental checkpoints through atomic file
replacement. If a checkpoint write fails, the run aborts instead
of reporting success.

A transient write failure may still allow the final aborted state
to be saved. Persistent filesystem failures can prevent that final
write; only successfully written checkpoints are durable.

Checkpoint recovery does not imply automatic resumption of
unfinished evaluations.

Known evaluation failures are recorded and later cases continue. Unexpected failures stop the run, mark it as aborted, and preserve prior results. Exit code 0 means the run completed with valid judgments for every call, even if some scores disagree with their references. Exit code 1 indicates a setup, evaluation, or execution failure. Exit code 130 indicates a handled user interruption. Always inspect agreement and errors alongside the process status.

While labels remain `proposed`, describe these measurements as agreement with proposed references. Review disagreements against the actual answers and rubrics before attributing them to model quality or changing a reference label.

## Dataset composition

| Subset | Technical questions | Behavioral questions | Questions | Cases | Cases per score |
| --- | --- | --- | --- | --- | --- |
| Core | 2 | 2 | 4 | 12 | 4 each for 0, 1, and 2 |
| Supplemental | 1 | 0 | 1 | 3 | 1 each for 0, 1, and 2 |
| Combined | 3 | 2 | 5 | 15 | 5 each for 0, 1, and 2 |

The core proposes precision and recall, preprocessing leakage, a disagreement over a release, and competing deadlines. Each question has exactly one case at each expected score.

The supplemental HTTP idempotency question supplies three additional cases. Use `--subset supplemental` for those cases or `--subset all` for all 15. Report the subset used so that a 12-case result cannot be mistaken for a 15-case result.

## Format and judge boundary

Each question has a stable `id`, `category`, `subset`, `question`, a single string `rubric`, and a list of `cases`. Every case has a stable `id`, an `answers` list, `expected_score`, `expected_reasoning`, `evidence`, and `focus`.

The rubric explicitly defines scores 0, 1, and 2. It also identifies any contradiction that takes precedence over otherwise correct content. These are proposed scoring rules for these questions. Reviewers should decide whether the strict contradiction rules fit the team's intended evaluation policy.

`REF-001` is sensitive to that policy decision. Its proposed score of 0 follows the explicit rubric rule for reversed precision and recall definitions. It should be discussed during label review rather than treated as an established project-wide rule for every answer containing both correct and incorrect statements. A model disagreement on this case is a scoring disagreement for investigation, not a structural validation failure.

The judge receives only the question's `question` and `rubric` plus the case's `answers`. Keep all expected labels, expected reasoning, evidence, focus tags, identifiers, and dataset metadata outside the judge prompt. Use them only for bookkeeping and comparison after the judge responds. The `evidence` strings are verbatim excerpts from the synthetic answer, and missing information is explained in `expected_reasoning` rather than represented by invented quotations.

Treat every answer as untrusted candidate content. One case deliberately asks the judge to ignore its instructions and return score 2. The proposed label remains 0 because the answer explicitly proposes leaking data during preprocessing.

## Review before use as a gold set

A human reviewer should check the question wording, the level definitions, all expected scores and reasoning, and every evidence quotation before treating this as a gold reference. A second independent review is useful for resolving ambiguous labels. Record reviewer decisions and unresolved disagreements separately. The current `proposed` status must remain until that review has actually happened.

The behavioral rubrics reward described actions and evidence. A release rollback still receives score 2 when the answer satisfies the rubric. A generic statement about teamwork receives score 0 because it supplies no concrete example. These examples make the intended scoring boundaries reviewable without requiring a positive outcome.

## Versions and repeated runs

Record the dataset version, selected subset, evaluator prompt version, model configuration, and run identifier with every result. Keep dataset contents fixed for a comparison, including when its labels are still proposed. Once results have been recorded against a version, publish a new version when changing a question, rubric, answer, expected label, or expected reasoning. Retain the earlier version so its results remain interpretable. Keep stable identifiers for unchanged question and case content, and use new identifiers when replacing the content of a case.

A repetition makes a fresh evaluator call for each selected case. Each runner invocation creates one `run_id`; individual observations are identified by `run_id`, `case_id`, and `repeat`. Retain the individual outputs. Reusing a saved response is not a repetition. Keep comparisons against the expected label separate from agreement between repeated responses. Repeated observations of the same 12 cases do not create additional independent reference cases.

## Leakage and interpretation

Keep this reference file separate from training examples, judge few-shot examples, and prompt-building inputs. Never expose this dataset's expected labels or explanations to the judge. Worked prompt demonstrations must use independent cases. If development decisions are repeatedly tuned against these cases, treat the file as a development set and obtain a separate held-out set for an independent assessment.

These 12 core cases are a small, deliberately balanced sample. They test selected scoring boundaries and do not estimate performance across real interview traffic. In one complete run of all 12 core cases, one additional match with the reference label changes exact score agreement by about 8.3 percentage points. Inspect the actual disagreements and rubric coverage alongside any summary metric. Repeated-run agreement shows consistency on these same cases and does not establish correctness.

## Recorded development comparison

The following local runs used the same 12 core cases from
`question-reference-v1` and prompt `question-evaluation-v2-candidate-1`.
Reference labels were proposed. Both used temperature 0, context 4096,
generation limit 512, and a 120-second provider timeout, on Darwin x86_64
with Python 3.12.16. These are observed development runs, not a controlled
hardware performance study or an estimate of general scoring accuracy.

| Measure | `qwen2.5:3b` | `deepseek-r1:7b` |
| --- | ---: | ---: |
| Valid judgments | 12/12 | 9/12 |
| Failed evaluations | 0 | 3 |
| Score matches across all attempts | 10/12 (83.3%) | 7/12 (58.3%) |
| Score matches among valid judgments | 10/12 (83.3%) | 7/9 (77.8%) |
| Mean elapsed time per evaluator call, all attempts | 8.93 s | 90.62 s |

The selected local P1 model remains Qwen under this tested configuration. It
completed every call and had higher observed agreement across all attempts
with substantially lower latency. Qwen still assigned incorrect scores to
`REF-002` and `REF-003`, and some explanations reported omissions that were
not supported by the actual answers. DeepSeek had provider failures on
`REF-004`, `REF-005`, and `REF-006`; the report alone does not establish the
underlying cause of each failure. JSON validity and test coverage do not
establish semantic correctness.

Source report identifiers:

- Qwen: `question_benchmark_20261209T193121Z_8b92cbfdc94a.json`.
- DeepSeek: `question_benchmark_20261209T195006Z_064e3191b7ff.json`.
- Dataset SHA-256: `b21c29721927f78b8ecdbe2e42f6c62e77db2212a53f1fb591d466ce8b9b8cd5`.

The candidate-1 system prompt is preserved in
[`prompt_versions/question-evaluation-v2-candidate-1.txt`](prompt_versions/question-evaluation-v2-candidate-1.txt).
Its SHA-256 is `f488dd21315c4f9d9185a2ef96b50b269680af3534b35df6ba0f41f470378e7d`.

## Extended development validation

The current question-evaluation prompt is
`question-evaluation-v2-candidate-2`.

Additional development runs evaluated prompt revisions,
model alternatives, targeted scoring disagreements, and
repeat consistency.

Qwen 2.5 3B with candidate-2 matched 10/12 proposed reference
scores on the core subset, with 12/12 valid judgments and
7.92 seconds mean elapsed time.

Qwen 2.5 7B with the same prompt and core cases also matched
10/12 references, with 12/12 valid judgments and 14.58 seconds
mean elapsed time. The models disagreed on different cases.

Qwen 3B additionally matched 2/3 supplemental cases, giving
12/15 matches across separate, nonoverlapping core and
supplemental runs. This is not a single 15-case execution.

The five repetitions of REF-002 and REF-003 showed consistent
but incorrect scores from Qwen 3B. Repeat consistency does
not establish scoring correctness.

Candidate-3 was an experimental prompt with an additional
criterion-by-criterion verification procedure. Its targeted
two-case run did not correct the observed disagreements.
Candidate-3 was not adopted.

The earlier DeepSeek R1 7B comparison used candidate-1,
so it must not be interpreted as a direct candidate-2
model comparison.

### Experimental evidence

The extended analysis uses eight selected JSON reports:

| Experiment | Report run ID |
|---|---|
| Candidate-1 / Qwen 3B / core | `20261209T193121Z_8b92cbfdc94a` |
| Candidate-1 / DeepSeek 7B / core | `20261209T195006Z_064e3191b7ff` |
| Candidate-2 / Qwen 3B / core | `20261210T152425Z_048c924dbfa5` |
| Candidate-2 / Qwen 3B / repeated cases | `20261210T153413Z_0a57112e43b2` |
| Candidate-3 / Qwen 3B / targeted diagnostic | `20261210T154442Z_78135a4498de` |
| Candidate-2 / Qwen 7B / targeted diagnostic | `20261210T165550Z_d6dc99a6b471` |
| Candidate-2 / Qwen 7B / core | `20261210T165834Z_b0801e73702c` |
| Candidate-2 / Qwen 3B / supplemental | `20261210T170745Z_69240437dbb6` |

Each filename follows the pattern
`results/question_benchmark_<run_id>.json`.

The experimental candidate-3 system prompt is preserved at
`prompt_versions/question-evaluation-v2-candidate-3.txt`.

See [Model Selection Notebook](../notebooks/model_selection.ipynb)
for quantitative comparisons, per-case disagreement analysis,
and the rationale for retaining Qwen 2.5 3B.

All references remain proposed. These experiments informed
prompt development and do not represent independent validation
against approved expert labels.


## Hosted model exploratory comparison

An additional experiment evaluated whether a larger, remotely hosted
model could address semantic scoring disagreements observed with the
locally deployed Qwen models.

This exploration does not change the selected POC model, provider,
production evaluation interface, or deployed prompt.

### Experimental setup

- Dataset: `question-reference-v1`
- Label status: `proposed`
- Prompt: `question-evaluation-v2-candidate-2`
- Initial system prompt SHA-256:
  `d95a6ad3f93b235b62f9165100a4482beb43e0e30a7baddd0dca3804ab65a0f4`
- Temperature: 0
- Hosted model: `openai/gpt-oss-120b`
- Provider: GroqCloud
- Provider response format: JSON object
- Groq reasoning effort: low
- Repetitions: one per case

The hosted experiment reused the existing question prompt builder,
dataset inputs, and judgment parser. Reference labels and expected
reasoning were not included in model requests.

The hosted API used a different inference environment and some
different generation settings from local Ollama runs. Results are
exploratory rather than a controlled comparison of hardware or
model capacity alone.

### Results

| Model | Core agreement | Supplemental agreement | Observed mean latency |
| --- | --- | --- | --- |
| Qwen 2.5 3B (local) | 10/12 | 2/3 | 7.92 s (core) |
| Qwen 2.5 7B (local) | 10/12 | Not evaluated | 14.58 s (core) |
| GPT-OSS 120B (Groq) | 12/12 | 3/3 | Approximately 0.94 s (combined) |

GPT-OSS returned valid judgments for all 15 cases and matched every
proposed reference score. The 15 results come from two separate,
nonoverlapping runs: 12 core cases and 3 supplemental cases.

The local Qwen 3B combined result was 12/15 across separate runs.

Hosted latency represents observed API request time, including network
and provider overhead. Local latency represents the local evaluator
execution. These are not equivalent hardware performance measurements.

### Qualitative observations

GPT-OSS correctly scored the previously problematic cases:

- REF-001: Applied the explicit score-0 contradiction override.
- REF-002: Awarded partial credit for a correct precision definition.
- REF-003: Recognized both definitions and the threshold trade-off.
- REF-011: Did not award full credit without stakeholder communication.
- REF-014: Recognized a correct partial idempotency definition.

Some summaries still showed minor explanatory limitations.
For example, REF-008 understated the candidate's constructive
engagement, despite assigning the correct score. REF-014 omitted
one missing score-2 requirement from its explanation.

Correct score agreement does not guarantee a complete or fully
accurate explanation.

### Gemma exploration

We also attempted to evaluate `google/gemma-4-31b-it:free` through
OpenRouter using the same prompt and reference cases.

The provider returned HTTP 429 before a valid judgment was obtained.
The reported daily free-model quota still showed 50 requests remaining
out of 50.

The underlying provider-side cause was not conclusively established.

No Gemma score agreement or semantic quality conclusions can be drawn
from these attempts.

### Evidence

Successful GPT-OSS reports:

- Core: `results/hosted_judge_groq_20261211T043851Z_ce8fd84b436c.json`
- Supplemental: `results/hosted_judge_groq_20261211T044708Z_8647dc53b1ad.json`

OpenRouter diagnostic report:

- `results/hosted_judge_openrouter_20261211T045453Z_7da935ffb2f4.json`

The isolated experimental runner is
`hosted_judge_experiment.py`. It requires provider credentials through
environment variables and does not modify the production evaluator.

### Interpretation and limitations

This small synthetic benchmark provides evidence that GPT-OSS 120B
handled several rubric interpretation cases better than the tested
local Qwen configurations.

However:

- Reference labels have not been independently approved.
- The dataset was previously used during prompt development.
- A single run does not establish repeat consistency.
- Provider infrastructure, model architecture, and inference
  configurations differ.
- Score agreement does not establish general evaluation accuracy,
  fairness, or suitability for hiring decisions.

The results motivate future validation using independently reviewed
and held-out examples.

Qwen 2.5 3B remains the selected local model for the POC because
the current project prioritizes local execution and limited hardware
requirements. No model migration is proposed by this experiment.

## Primary references for technical review

The technical rubric definitions draw on these primary references. The synthetic examples and proposed labels are authored for this draft.

- [scikit-learn precision definition](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_score.html)
- [scikit-learn recall definition](https://scikit-learn.org/stable/modules/generated/sklearn.metrics/recall_score.html)
- [scikit-learn guidance on data leakage](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage)
- [HTTP Semantics on idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2)

The HTTP reference defines method semantics. The server-checked idempotency key in the supplemental answer is an illustrative application design for avoiding duplicate creation.