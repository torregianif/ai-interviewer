import { useMemo, useState } from "react";
import { useGetInterview } from "../api/generated/interviews/interviews";
import { useGetInterviewMetrics } from "../api/generated/metrics/metrics";
import { formatInterviewDate } from "../dashboard/format";
import { dashboardDetailPath } from "../dashboard/route";
import { AnswerMetricsTable } from "./AnswerMetricsTable";
import { aggregateInterviewMetrics, listEvaluations } from "./aggregate";
import { AttemptPanel } from "./AttemptPanel";
import { EvaluationRunsTable } from "./EvaluationRunsTable";
import { KpiStrip } from "./KpiStrip";
import { ReviewerNav } from "./ReviewerNav";
import { METRICS_OVERVIEW_PATH } from "./route";
import { StatusMixBar } from "./StatusMixBar";

interface InterviewMetricsPageProps {
  interviewId: string;
}

export function InterviewMetricsPage({ interviewId }: InterviewMetricsPageProps) {
  const [selectedEvaluationId, setSelectedEvaluationId] = useState<string | null>(null);
  const interviewQuery = useGetInterview(interviewId, { query: { retry: false } });
  const metricsQuery = useGetInterviewMetrics(interviewId, { query: { retry: false } });
  const interview = interviewQuery.data;
  const metrics = metricsQuery.data;
  const totals = useMemo(
    () => (metrics ? aggregateInterviewMetrics([metrics]) : null),
    [metrics],
  );
  const evaluations = metrics ? listEvaluations(metrics) : [];
  const isPending = interviewQuery.isPending || metricsQuery.isPending;
  const isError = interviewQuery.isError || metricsQuery.isError;

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-6 py-10 text-ink">
      <ReviewerNav current="metrics" />
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm font-medium text-muted">
        <a className="text-accent underline-offset-2 hover:underline" href={METRICS_OVERVIEW_PATH}>
          Back to metrics
        </a>
        <a
          className="text-accent underline-offset-2 hover:underline"
          href={dashboardDetailPath(interviewId)}
        >
          View interview
        </a>
      </div>
      {isPending ? <p className="mt-8 text-sm text-muted">Loading interview metrics…</p> : null}
      {isError ? (
        <p role="alert" className="mt-8 text-sm text-danger">
          Could not load interview metrics.
        </p>
      ) : null}
      {interview && metrics && totals ? (
        <>
          <h1 className="mt-3 font-display text-4xl leading-tight font-medium tracking-tight">
            {interview.candidateName}
          </h1>
          <p className="mt-3 text-base leading-relaxed text-muted">
            {interview.roleName} · {formatInterviewDate(interview.interviewDate)} ·{" "}
            <span className="capitalize">{interview.status}</span>
          </p>
          <div className="mt-8">
            <KpiStrip totals={totals} />
          </div>
          {totals.evaluations === 0 ? (
            <p className="mt-8 text-sm text-muted">No evaluation metrics yet.</p>
          ) : (
            <>
              <div className="mt-8">
                <StatusMixBar counts={totals.statusCounts} />
              </div>
              <h2 className="mt-8 font-display text-2xl font-medium tracking-tight">Answers</h2>
              <div className="mt-4">
                <AnswerMetricsTable answers={metrics.answers} />
              </div>
              <h2 className="mt-8 font-display text-2xl font-medium tracking-tight">
                Evaluation runs
              </h2>
              <div className="mt-4">
                <EvaluationRunsTable
                  evaluations={evaluations}
                  selectedEvaluationId={selectedEvaluationId}
                  onSelect={setSelectedEvaluationId}
                />
              </div>
              {selectedEvaluationId ? (
                <div className="mt-8">
                  <AttemptPanel interviewId={interviewId} evaluationId={selectedEvaluationId} />
                </div>
              ) : null}
            </>
          )}
        </>
      ) : null}
    </main>
  );
}
