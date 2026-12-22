import { InterviewMetricsTable } from "./InterviewMetricsTable";
import { KpiStrip } from "./KpiStrip";
import { LatencyBars } from "./LatencyBars";
import { ReviewerNav } from "./ReviewerNav";
import { StatusMixBar } from "./StatusMixBar";
import { useMetricsOverview } from "./use-metrics-overview";

export function MetricsOverviewPage() {
  const overview = useMetricsOverview();
  const hasEvaluations = overview.totals.evaluations > 0;

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-6 py-10 text-ink">
      <ReviewerNav current="metrics" />
      <h1 className="mt-3 font-display text-4xl leading-tight font-medium tracking-tight">
        Evaluation metrics
      </h1>
      <p className="mt-3 max-w-prose text-base leading-relaxed text-muted">
        Labeled-set accuracy, judge latency, token cost, and evaluation reliability across
        interviews.
      </p>
      {overview.isPending ? (
        <p className="mt-8 text-sm text-muted">Loading metrics…</p>
      ) : null}
      {overview.isError ? (
        <p role="alert" className="mt-8 text-sm text-danger">
          Could not load metrics.
        </p>
      ) : null}
      {overview.metricsError ? (
        <p role="alert" className="mt-8 text-sm text-danger">
          Could not load metrics for every interview.
        </p>
      ) : null}
      {!overview.isPending && !overview.isError ? (
        <>
          <div className="mt-8">
            <KpiStrip totals={overview.totals} accuracy={overview.accuracy} />
          </div>
          {overview.interviewCount === 0 ? (
            <p className="mt-8 text-sm text-muted">No interviews yet.</p>
          ) : null}
          {overview.interviewCount > 0 && !hasEvaluations ? (
            <p className="mt-8 text-sm text-muted">No evaluation metrics yet.</p>
          ) : null}
          {overview.rows.length > 0 ? (
            <div className="mt-8 grid gap-4 lg:grid-cols-2">
              <StatusMixBar counts={overview.totals.statusCounts} />
              <LatencyBars rows={overview.rows} />
            </div>
          ) : null}
          {overview.rows.length > 0 ? (
            <div className="mt-8">
              <InterviewMetricsTable rows={overview.rows} />
            </div>
          ) : null}
        </>
      ) : null}
    </main>
  );
}
