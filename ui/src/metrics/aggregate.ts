import type {
  EvaluationSummary,
  EvaluationTotals,
  InterviewListItem,
  InterviewMetrics,
} from "../api/generated/models";
import {
  EVALUATION_STATUS_ORDER,
  EvaluationStatus,
  isEvaluationStatus,
} from "./labels";

export interface StatusCounts {
  [EvaluationStatus.SUCCEEDED]: number;
  [EvaluationStatus.VALIDATION_FAILED]: number;
  [EvaluationStatus.PROVIDER_FAILED]: number;
  [EvaluationStatus.INPUT_FAILED]: number;
  [EvaluationStatus.INTERNAL_ERROR]: number;
}

export interface AggregatedTotals {
  evaluations: number;
  attempts: number;
  correctiveRetries: number;
  modelValidationFailures: number;
  inputValidationFailures: number;
  terminalValidationFailures: number;
  providerFailures: number;
  providerEnvelopeFailures: number;
  evaluationLatencyMs: number;
  averageEvaluationLatencyMs: number | null;
  providerLatencyMs: number;
  inputTokens: number | null;
  outputTokens: number | null;
  totalTokens: number | null;
  attemptsWithTokenTotals: number;
  observedTokens: number | null;
  estimatedCostUsd: number | null;
  observedEstimatedCostUsd: number | null;
  attemptsWithEstimatedCost: number;
  succeededEvaluations: number;
  statusCounts: StatusCounts;
}

export interface InterviewMetricsRow {
  interview: InterviewListItem;
  metrics: InterviewMetrics;
  succeededEvaluations: number;
  failureCount: number;
}

export function emptyStatusCounts(): StatusCounts {
  return {
    [EvaluationStatus.SUCCEEDED]: 0,
    [EvaluationStatus.VALIDATION_FAILED]: 0,
    [EvaluationStatus.PROVIDER_FAILED]: 0,
    [EvaluationStatus.INPUT_FAILED]: 0,
    [EvaluationStatus.INTERNAL_ERROR]: 0,
  };
}

export function emptyAggregatedTotals(): AggregatedTotals {
  return {
    evaluations: 0,
    attempts: 0,
    correctiveRetries: 0,
    modelValidationFailures: 0,
    inputValidationFailures: 0,
    terminalValidationFailures: 0,
    providerFailures: 0,
    providerEnvelopeFailures: 0,
    evaluationLatencyMs: 0,
    averageEvaluationLatencyMs: null,
    providerLatencyMs: 0,
    inputTokens: null,
    outputTokens: null,
    totalTokens: null,
    attemptsWithTokenTotals: 0,
    observedTokens: null,
    estimatedCostUsd: null,
    observedEstimatedCostUsd: null,
    attemptsWithEstimatedCost: 0,
    succeededEvaluations: 0,
    statusCounts: emptyStatusCounts(),
  };
}

export function listEvaluations(metrics: InterviewMetrics): EvaluationSummary[] {
  return [
    ...metrics.answers.flatMap((answer) => answer.evaluations),
    ...metrics.interviewSummaryEvaluations,
  ];
}

export function countStatuses(evaluations: EvaluationSummary[]): StatusCounts {
  const counts = emptyStatusCounts();
  for (const evaluation of evaluations) {
    if (isEvaluationStatus(evaluation.status)) {
      counts[evaluation.status] += 1;
    }
  }
  return counts;
}

function parseUsd(value: string | null): number | null {
  if (value === null) {
    return null;
  }
  const amount = Number(value);
  return Number.isFinite(amount) ? amount : null;
}

function mergeCompleteNumber(
  current: number | null,
  next: number | null,
  currentAttempts: number,
  nextAttempts: number,
): number | null {
  if (currentAttempts === 0) {
    return nextAttempts === 0 ? null : next;
  }
  if (nextAttempts === 0) {
    return current;
  }
  if (current === null || next === null) {
    return null;
  }
  return current + next;
}

function mergeObservedNumber(current: number | null, next: number | null): number | null {
  if (current === null) {
    return next;
  }
  if (next === null) {
    return current;
  }
  return current + next;
}

export function addTotals(base: AggregatedTotals, totals: EvaluationTotals): AggregatedTotals {
  const evaluations = base.evaluations + totals.evaluations;
  const evaluationLatencyMs = base.evaluationLatencyMs + totals.evaluationLatencyMs;
  const inputTokens = mergeCompleteNumber(
    base.inputTokens,
    totals.inputTokens,
    base.attempts,
    totals.attempts,
  );
  const outputTokens = mergeCompleteNumber(
    base.outputTokens,
    totals.outputTokens,
    base.attempts,
    totals.attempts,
  );
  return {
    ...base,
    evaluations,
    attempts: base.attempts + totals.attempts,
    correctiveRetries: base.correctiveRetries + totals.correctiveRetries,
    modelValidationFailures: base.modelValidationFailures + totals.modelValidationFailures,
    inputValidationFailures: base.inputValidationFailures + totals.inputValidationFailures,
    terminalValidationFailures:
      base.terminalValidationFailures + totals.terminalValidationFailures,
    providerFailures: base.providerFailures + totals.providerFailures,
    providerEnvelopeFailures: base.providerEnvelopeFailures + totals.providerEnvelopeFailures,
    evaluationLatencyMs,
    averageEvaluationLatencyMs: evaluations > 0 ? evaluationLatencyMs / evaluations : null,
    providerLatencyMs: base.providerLatencyMs + totals.providerLatencyMs,
    inputTokens,
    outputTokens,
    totalTokens: inputTokens === null || outputTokens === null ? null : inputTokens + outputTokens,
    attemptsWithTokenTotals: base.attemptsWithTokenTotals + totals.attemptsWithTokenTotals,
    observedTokens: mergeObservedNumber(base.observedTokens, totals.observedTokens),
    estimatedCostUsd: mergeCompleteNumber(
      base.estimatedCostUsd,
      parseUsd(totals.estimatedCostUsd),
      base.attempts,
      totals.attempts,
    ),
    observedEstimatedCostUsd: mergeObservedNumber(
      base.observedEstimatedCostUsd,
      parseUsd(totals.observedEstimatedCostUsd),
    ),
    attemptsWithEstimatedCost: base.attemptsWithEstimatedCost + totals.attemptsWithEstimatedCost,
  };
}

export function aggregateInterviewMetrics(items: InterviewMetrics[]): AggregatedTotals {
  let totals = emptyAggregatedTotals();
  const statusCounts = emptyStatusCounts();
  let succeededEvaluations = 0;

  for (const item of items) {
    totals = addTotals(totals, item.totals);
    const evaluations = listEvaluations(item);
    const counts = countStatuses(evaluations);
    for (const status of EVALUATION_STATUS_ORDER) {
      statusCounts[status] += counts[status];
    }
    succeededEvaluations += counts[EvaluationStatus.SUCCEEDED];
  }

  return { ...totals, succeededEvaluations, statusCounts };
}

export function interviewFailureCount(metrics: InterviewMetrics): number {
  return (
    metrics.totals.terminalValidationFailures +
    metrics.totals.providerFailures +
    metrics.totals.inputValidationFailures
  );
}

export const SLOWEST_INTERVIEW_LIMIT = 5;

export function slowestInterviewRows(
  rows: InterviewMetricsRow[],
  limit = SLOWEST_INTERVIEW_LIMIT,
): InterviewMetricsRow[] {
  return rows
    .filter(
      (row) =>
        row.metrics.totals.evaluations > 0 &&
        row.metrics.totals.averageEvaluationLatencyMs !== null,
    )
    .sort(
      (left, right) =>
        (right.metrics.totals.averageEvaluationLatencyMs ?? 0) -
        (left.metrics.totals.averageEvaluationLatencyMs ?? 0),
    )
    .slice(0, limit);
}

export function buildInterviewRows(
  interviews: InterviewListItem[],
  metricsById: Map<string, InterviewMetrics>,
): InterviewMetricsRow[] {
  const rows: InterviewMetricsRow[] = [];
  for (const interview of interviews) {
    const metrics = metricsById.get(interview.id);
    if (!metrics) {
      continue;
    }
    const counts = countStatuses(listEvaluations(metrics));
    rows.push({
      interview,
      metrics,
      succeededEvaluations: counts[EvaluationStatus.SUCCEEDED],
      failureCount: interviewFailureCount(metrics),
    });
  }
  return rows;
}
