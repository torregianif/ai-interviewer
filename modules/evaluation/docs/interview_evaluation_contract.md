# Interview evaluation contract

Status — P1 design draft for team review

The public interview evaluator is currently a stub. This contract records the confirmed boundary and proposes the behavior needed to implement it.
Scoring policy, completeness ownership, and persistence metadata still need team decisions.

## Decision status

| Topic | Status | Contract |
| --- | --- | --- |
| Final score | Confirmed | Compute deterministically in Python from validated question judgments. |
| Final summary | Confirmed | Generate through a local LLM using validated question judgments. |
| Public entry point | Current interface | Preserve `evaluate_interview(question_judgments)` returning `InterviewJudgment`. |
| Question scores | Current validation | Exact Python integers in `{0, 1, 2}` with nonempty summaries. |
| Formula and output scale | Open | Choose the aggregation formula and final score range. |
| Rounding and weighting | Open | Define integer conversion and any weights explicitly. |
| Omitted questions | Open | Define required questions and treatment of unanswered, failed, and omitted items. |
| Internal responsibilities | Proposed | Separate aggregation, summary prompt and parsing, and orchestration. |
| Completeness check | Proposed | Backend verifies completeness before calling the unchanged entry point. |
| Persistence | Confirmed ownership | Backend integrates the endpoint and database writes. |
| Interview provenance | Open | Agree how Backend obtains required `model` and `promptVersion`. |
| Follow-up orchestration | Confirmed scope | Remains a separate P2 capability. Scores 0 and 1 are valid question judgments. |

## Public boundary

```python
def evaluate_interview(question_judgments: list[QuestionJudgment]) -> InterviewJudgment:
    ...
```

Each input judgment has a validated `score` and nonempty `summary`.
Its `model` and `prompt_version` fields each accept `str | None`.
Reject booleans, strings, floats, and values outside `{0, 1, 2}` as question scores.
Preserve those validation rules at the boundary when implementation begins.

| Result field | Current type | Proposed successful-call guarantee |
| --- | --- | --- |
| `score` | `int` | Exact result of the agreed Python aggregation policy. |
| `summary` | `str` | Nonempty, validated interview summary grounded in the supplied judgments. |

The final integer scale is unresolved. The question score range does not establish the final interview score range.
An error must remain an error and must never become a zero score.

## Completeness and omissions

The current list carries no expected question identifiers, expected count, or completeness signal.
The evaluator cannot infer interview completeness from this input alone.
Under the proposed unchanged interface, Backend verifies the expected question set and one successful judgment per required question before the call.
Backend also applies the agreed omission policy and confirms that every required evaluation is resolved.
Until that policy exists, failed or missing judgments must keep the interview incomplete.
The evaluator must never silently discard invalid entries or score a known partial interview as complete.
An empty list must raise an explicit input error under this proposal.
If the module must verify completeness itself, the team must first agree the additional input contract.
Any added identifier, count, completeness flag, or public parameter remains a proposal.

## Proposed implementation responsibilities

| Component | Responsibility when implemented |
| --- | --- |
| Pure aggregation helper | Validate score inputs and apply the agreed formula, weights, scale, and rounding without an LLM call. |
| Interview prompt builder | Present validated judgments as data and request a grounded interview summary. |
| Interview response parser | Validate a summary-only response with a nonempty string. |
| Evaluation service | Validate inputs, compute the score once, request the summary, and return a complete result atomically. |
| Provider transport | Reuse compatible local-model request handling, timeouts, and transport errors. |
| Backend integration | Verify completeness, supply persistence provenance, map failures, and save completed judgments. |

The existing question prompt and provider response schema expect `score` and `summary`.
An interview summary request needs an explicit summary schema path before that transport can be reused.
Keep the question schema and its validation behavior intact during that change.
Reuse existing applicable exception classes and document their mapping during implementation.
The LLM has no authority to replace, revise, or round the Python score.

## Proposed orchestration and failures

The proposed entry point is a synchronous, atomic call that returns a complete judgment or raises an explicit error.

1. Validate the input list.
2. Compute `S = aggregate(validated_scores, agreed_policy)` in Python.
3. Generate and validate the summary, with at most one corrective retry for an invalid structured summary using the same inputs and `S`.
4. Return `InterviewJudgment` only after both fields satisfy the successful-call contract.

| Condition | Required proposed behavior |
| --- | --- |
| Invalid or empty input | Raise `InvalidEvaluationInput` and produce no final judgment. |
| Completeness unresolved | Backend defers final evaluation and surfaces the incomplete state. |
| Provider timeout or failure | Propagate the applicable provider error without an automatic transport retry under this proposal. |
| Missing, blank, or malformed summary | Raise the applicable response error if the single corrective retry also fails. |

Confirm the scoring policy before implementing aggregation. This draft does not require a runtime-selectable scoring policy.
A new invocation may recompute `S` deterministically from the same validated inputs and aggregation policy.
The existing public result shape is sufficient, with no persistent partial result or additional return channel required.
Every failure remains explicit, with no invented score or placeholder summary.
Backend must avoid recording a completed interview judgment after a failed call.

## Contract examples

`A` denotes the aggregation policy pending confirmation of formula, scale, rounding, and weights.
Input lists below show only scores from validated judgments with nonempty summaries.
Successful examples assume Backend confirmed completeness and summary generation succeeded.

| Example | Input scores | Proposed output |
| --- | --- | --- |
| Two highest question scores | `[2, 2]` | `InterviewJudgment(score=A([2, 2]), summary=validated_summary)` |
| Mixed question scores | `[2, 1, 0]` | `InterviewJudgment(score=A([2, 1, 0]), summary=validated_summary)` |
| Empty interview | `[]` | Raise `InvalidEvaluationInput` before an LLM request. |

## Backend persistence boundary

`JudgmentInterview` requires an integer `score`, a string `summary`, and required `model` and `promptVersion` values.
The current public result exposes only `score` and `summary`.
Proposed interview provenance identifies the model and prompt version actually used for the final summary.
Question-level optional provenance does not establish those interview-level values.
Backend and Evaluation must agree a provenance source or transfer mechanism before persistence integration.
Any result extension remains an open design decision.

## Three decisions for the team

1. Which aggregation formula, output scale, rounding rule, and weighting should determine the final integer score?
2. Which questions are required, how should unanswered or failed questions affect completion, and will Backend guarantee completeness before the current call?
3. How should Backend obtain the model and prompt version actually used to generate the final summary for the required persistence fields?

## Current source references

- [Evaluation interface and current stubs](https://github.com/torregianif/ai-interviewer/blob/e74681357107e9dce90deae626dc54f239eeb638/modules/evaluation/src/evaluation/service.py)
- [Database judgment models](https://github.com/torregianif/ai-interviewer/blob/e74681357107e9dce90deae626dc54f239eeb638/db/prisma/schema.prisma)
- [Question evaluation scope and integration responsibilities](https://github.com/torregianif/ai-interviewer/pull/2)
