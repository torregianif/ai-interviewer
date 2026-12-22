import { memo } from "react";
import type { AnswerMetrics } from "../api/generated/models";
import { formatCount, formatMs, formatTokens, formatUsd, shortId } from "./format";

interface AnswerMetricsTableProps {
  answers: AnswerMetrics[];
}

const AnswerRow = memo(function AnswerRow({ answer }: { answer: AnswerMetrics }) {
  const totals = answer.totals;
  return (
    <tr className="border-t border-line">
      <td className="px-4 py-3 font-mono text-xs">{shortId(answer.questionId)}</td>
      <td className="px-4 py-3">{answer.turnId ? "Recorded" : "No turn"}</td>
      <td className="px-4 py-3">{formatCount(totals.evaluations)}</td>
      <td className="px-4 py-3">{formatMs(totals.evaluationLatencyMs)}</td>
      <td className="px-4 py-3">{formatCount(totals.attempts)}</td>
      <td className="px-4 py-3">{formatCount(totals.correctiveRetries)}</td>
      <td className="px-4 py-3">{formatTokens(totals.totalTokens ?? totals.observedTokens)}</td>
      <td className="px-4 py-3">
        {formatUsd(totals.estimatedCostUsd ?? totals.observedEstimatedCostUsd)}
      </td>
    </tr>
  );
});

export function AnswerMetricsTable({ answers }: AnswerMetricsTableProps) {
  if (answers.length === 0) {
    return <p className="text-sm text-muted">No answer evaluations yet.</p>;
  }

  return (
    <div className="overflow-x-auto rounded-2xl border border-line bg-card">
      <table className="w-full min-w-[48rem] text-left text-sm">
        <caption className="sr-only">Answer evaluation metrics</caption>
        <thead className="bg-wash text-muted">
          <tr>
            <th className="px-4 py-3 font-medium" scope="col">
              Question
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Turn
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Evaluations
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Latency
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Attempts
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Retries
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Tokens
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Cost
            </th>
          </tr>
        </thead>
        <tbody>
          {answers.map((answer) => (
            <AnswerRow key={`${answer.questionId}-${answer.clientTurnId}`} answer={answer} />
          ))}
        </tbody>
      </table>
    </div>
  );
}
