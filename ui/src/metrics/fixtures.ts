import type {
  EvaluationAttempt,
  EvaluationDetail,
  EvaluationSummary,
  EvaluationTotals,
  InterviewMetrics,
} from "../api/generated/models";

export function totalsFixture(overrides: Partial<EvaluationTotals> = {}): EvaluationTotals {
  return {
    evaluations: 1,
    attempts: 1,
    correctiveRetries: 0,
    modelValidationFailures: 0,
    inputValidationFailures: 0,
    terminalValidationFailures: 0,
    providerFailures: 0,
    providerEnvelopeFailures: 0,
    evaluationLatencyMs: 1200,
    averageEvaluationLatencyMs: 1200,
    providerLatencyMs: 900,
    inputTokens: 100,
    outputTokens: 40,
    totalTokens: 140,
    attemptsWithTokenTotals: 1,
    observedTokens: 140,
    estimatedCostUsd: "0.000120",
    observedEstimatedCostUsd: "0.000120",
    attemptsWithEstimatedCost: 1,
    ...overrides,
  };
}

export function evaluationFixture(
  overrides: Partial<EvaluationSummary> = {},
): EvaluationSummary {
  return {
    evaluationId: "eval-1",
    questionId: "question-1",
    clientTurnId: "turn-key-1",
    turnId: "turn-1",
    operation: "question",
    status: "succeeded",
    promptVersion: "v1",
    createdAt: "2026-12-02T22:00:00Z",
    totals: totalsFixture(),
    ...overrides,
  };
}

export function interviewMetricsFixture(
  overrides: Partial<InterviewMetrics> = {},
): InterviewMetrics {
  const evaluation = evaluationFixture();
  return {
    interviewId: "interview-1",
    totals: totalsFixture(),
    answers: [
      {
        questionId: "question-1",
        clientTurnId: "turn-key-1",
        turnId: "turn-1",
        totals: totalsFixture(),
        evaluations: [evaluation],
      },
    ],
    interviewSummaryEvaluations: [],
    ...overrides,
  };
}

export function evaluationDetailFixture(
  overrides: Partial<EvaluationDetail> = {},
): EvaluationDetail {
  const attempt: EvaluationAttempt = {
    number: 1,
    correctiveRetry: false,
    status: "succeeded",
    latencyMs: 900,
    model: "qwen2.5:3b",
    messages: [
      {
        role: "user",
        utf8Bytes: 80,
        estimatedTokens: 20,
        components: [
          { field: "question", index: null, utf8Bytes: 24, estimatedTokens: 6 },
          { field: "rubric", index: null, utf8Bytes: 32, estimatedTokens: 8 },
          { field: "answers", index: 0, utf8Bytes: 24, estimatedTokens: 6 },
        ],
      },
    ],
    componentEstimateMethod: "utf8_bytes_divided_by_4",
    promptTokenEstimateDifference: 4,
    response: { utf8Bytes: 40, estimatedTokens: 10 },
    cost: {
      pricingVersion: "internal-v1",
      inputUsdPerMillion: "0.10",
      outputUsdPerMillion: "0.30",
      inputUsd: "0.000010",
      outputUsd: "0.000012",
      totalUsd: "0.000022",
    },
  };

  return {
    ...evaluationFixture(),
    contributingTurnIds: ["turn-1"],
    inputValidationErrorCode: null,
    attempts: [attempt],
    ...overrides,
  };
}
