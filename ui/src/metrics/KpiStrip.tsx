import type { AccuracyResponse } from "../api/generated/models";
import type { AggregatedTotals } from "./aggregate";
import { formatCoverage, formatCount, formatMs, formatPercent, formatTokens, formatUsd } from "./format";
import { KpiCard } from "./KpiCard";
import { TokenSplitBar } from "./TokenSplitBar";

interface KpiStripProps {
  totals: AggregatedTotals;
  accuracy?: AccuracyResponse | null;
}

export function KpiStrip({ totals, accuracy }: KpiStripProps) {
  const costComplete = totals.estimatedCostUsd !== null;
  const costValue = costComplete ? totals.estimatedCostUsd : totals.observedEstimatedCostUsd;
  const tokenValue = totals.totalTokens ?? totals.observedTokens;

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {accuracy ? (
        <KpiCard
          label="Accuracy"
          value={formatPercent(accuracy.matched, accuracy.total)}
          caption={`${accuracy.matched} / ${accuracy.total} labeled answers matched`}
        />
      ) : null}
      <KpiCard
        label="Average evaluation latency"
        value={formatMs(totals.averageEvaluationLatencyMs)}
        caption="Judge wall time, including retries. Transcription is excluded."
      />
      <KpiCard
        label="Estimated cost"
        value={formatUsd(costValue)}
        caption={
          costComplete
            ? "Complete token pricing across attempts."
            : formatCoverage(totals.attemptsWithEstimatedCost, totals.attempts)
        }
      />
      <KpiCard
        label="Tokens"
        value={formatTokens(tokenValue)}
        caption={
          totals.totalTokens === null
            ? formatCoverage(totals.attemptsWithTokenTotals, totals.attempts)
            : "Input plus output tokens."
        }
      >
        <TokenSplitBar
          inputTokens={totals.inputTokens}
          outputTokens={totals.outputTokens}
          observedTokens={totals.observedTokens}
        />
      </KpiCard>
      <KpiCard
        label="Success rate"
        value={formatPercent(totals.succeededEvaluations, totals.evaluations)}
        caption={`${formatCount(totals.succeededEvaluations)} of ${formatCount(totals.evaluations)} evaluations`}
      />
      <KpiCard label="Corrective retries" value={formatCount(totals.correctiveRetries)} />
      <KpiCard
        label="Model validation failures"
        value={formatCount(totals.modelValidationFailures)}
      />
      <KpiCard label="Provider failures" value={formatCount(totals.providerFailures)} />
    </div>
  );
}
