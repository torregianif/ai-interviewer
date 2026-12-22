import { memo } from "react";
import { formatInterviewDate } from "../dashboard/format";
import type { InterviewMetricsRow } from "./aggregate";
import { formatCount, formatMs, formatTokens, formatUsd } from "./format";
import { metricsInterviewPath } from "./route";

interface InterviewMetricsTableProps {
  rows: InterviewMetricsRow[];
}

const InterviewMetricsRowView = memo(function InterviewMetricsRowView({
  row,
}: {
  row: InterviewMetricsRow;
}) {
  const totals = row.metrics.totals;
  const hasRuns = totals.evaluations > 0;
  const tokens = totals.totalTokens ?? totals.observedTokens;
  const cost = totals.estimatedCostUsd ?? totals.observedEstimatedCostUsd;

  return (
    <tr className="border-t border-line">
      <td className="px-4 py-3">
        <a
          className="font-medium text-accent underline-offset-2 hover:underline"
          href={metricsInterviewPath(row.interview.id)}
        >
          {row.interview.candidateName}
        </a>
      </td>
      <td className="px-4 py-3">{row.interview.roleName}</td>
      <td className="px-4 py-3 text-muted">{formatInterviewDate(row.interview.interviewDate)}</td>
      <td className="px-4 py-3">{formatCount(totals.evaluations)}</td>
      <td className="px-4 py-3">{hasRuns ? formatMs(totals.averageEvaluationLatencyMs) : "—"}</td>
      <td className="px-4 py-3">{hasRuns ? formatTokens(tokens) : "—"}</td>
      <td className="px-4 py-3">{hasRuns ? formatUsd(cost) : "—"}</td>
      <td className="px-4 py-3">{formatCount(row.failureCount)}</td>
    </tr>
  );
});

export function InterviewMetricsTable({ rows }: InterviewMetricsTableProps) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-line bg-card">
      <table className="w-full min-w-[48rem] text-left text-sm">
        <caption className="sr-only">Interview evaluation metrics</caption>
        <thead className="bg-wash text-muted">
          <tr>
            <th className="px-4 py-3 font-medium" scope="col">
              Candidate
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Role
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Date
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Evaluations
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Avg latency
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Tokens
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Cost
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Failures
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <InterviewMetricsRowView key={row.interview.id} row={row} />
          ))}
        </tbody>
      </table>
    </div>
  );
}
