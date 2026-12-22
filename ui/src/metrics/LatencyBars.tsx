import { useMemo } from "react";
import { formatInterviewDate } from "../dashboard/format";
import { slowestInterviewRows, type InterviewMetricsRow } from "./aggregate";
import { formatMs } from "./format";
import { metricsInterviewPath } from "./route";

interface LatencyBarsProps {
  rows: InterviewMetricsRow[];
}

export function LatencyBars({ rows }: LatencyBarsProps) {
  const slowest = useMemo(() => slowestInterviewRows(rows), [rows]);
  const maxLatency = Math.max(
    0,
    ...slowest.map((row) => row.metrics.totals.averageEvaluationLatencyMs ?? 0),
  );

  return (
    <section className="rounded-2xl border border-line bg-card px-4 py-4">
      <h2 className="text-sm font-medium text-muted">Slowest interviews by average latency</h2>
      <p className="mt-1 text-sm text-muted">Top 5, ranked by average evaluation latency.</p>
      {slowest.length === 0 ? (
        <p className="mt-3 text-sm text-muted">No evaluation metrics yet.</p>
      ) : (
        <ul className="mt-4 flex flex-col gap-3">
          {slowest.map((row) => {
            const latency = row.metrics.totals.averageEvaluationLatencyMs;
            const width = maxLatency > 0 && latency !== null ? `${(latency / maxLatency) * 100}%` : "0%";
            return (
              <li key={row.interview.id}>
                <div className="flex items-baseline justify-between gap-3 text-sm">
                  <a
                    className="font-medium text-accent underline-offset-2 hover:underline"
                    href={metricsInterviewPath(row.interview.id)}
                  >
                    {row.interview.candidateName}
                  </a>
                  <span className="text-muted">{formatMs(latency)}</span>
                </div>
                <p className="text-xs text-muted">{formatInterviewDate(row.interview.interviewDate)}</p>
                <div className="mt-1 h-2 overflow-hidden rounded-full bg-wash">
                  <span className="block h-full bg-accent" style={{ width }} />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
