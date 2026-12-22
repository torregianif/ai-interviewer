import { useQueries } from "@tanstack/react-query";
import { useListInterviews } from "../api/generated/interviews/interviews";
import { getGetInterviewMetricsQueryOptions, useGetMetrics } from "../api/generated/metrics/metrics";
import type { AccuracyResponse, InterviewMetrics } from "../api/generated/models";
import {
  aggregateInterviewMetrics,
  buildInterviewRows,
  type AggregatedTotals,
  type InterviewMetricsRow,
} from "./aggregate";

export interface MetricsOverview {
  accuracy: AccuracyResponse | null;
  totals: AggregatedTotals;
  rows: InterviewMetricsRow[];
  interviewCount: number;
  isPending: boolean;
  isError: boolean;
  metricsError: boolean;
}

export function useMetricsOverview(): MetricsOverview {
  const accuracyQuery = useGetMetrics({ query: { retry: false } });
  const listQuery = useListInterviews({ query: { retry: false } });
  const interviews = listQuery.data?.items ?? [];
  const metricsQueries = useQueries({
    queries: interviews.map((interview) =>
      getGetInterviewMetricsQueryOptions(interview.id, { query: { retry: false } }),
    ),
  });

  const metricsById = new Map<string, InterviewMetrics>();
  interviews.forEach((interview, index) => {
    const data = metricsQueries[index]?.data;
    if (data) {
      metricsById.set(interview.id, data);
    }
  });

  const loadedMetrics = [...metricsById.values()];
  const metricsPending = interviews.length > 0 && metricsQueries.some((query) => query.isPending);
  const metricsError = metricsQueries.some((query) => query.isError);

  return {
    accuracy: accuracyQuery.data?.accuracy ?? null,
    totals: aggregateInterviewMetrics(loadedMetrics),
    rows: buildInterviewRows(interviews, metricsById),
    interviewCount: interviews.length,
    isPending: accuracyQuery.isPending || listQuery.isPending || metricsPending,
    isError: accuracyQuery.isError || listQuery.isError,
    metricsError,
  };
}
