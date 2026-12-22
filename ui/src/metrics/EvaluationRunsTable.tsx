import { memo } from "react";
import type { EvaluationSummary } from "../api/generated/models";
import { formatInterviewDate } from "../dashboard/format";
import { FOCUS_RING } from "../components/focus-ring";
import { formatCount, formatMs, formatOptionalText } from "./format";
import { evaluationOperationLabel, evaluationStatusLabel } from "./labels";

interface EvaluationRunsTableProps {
  evaluations: EvaluationSummary[];
  selectedEvaluationId: string | null;
  onSelect: (evaluationId: string) => void;
}

const EvaluationRunRow = memo(function EvaluationRunRow({
  evaluation,
  selected,
  onSelect,
}: {
  evaluation: EvaluationSummary;
  selected: boolean;
  onSelect: (evaluationId: string) => void;
}) {
  return (
    <tr className={`border-t border-line ${selected ? "bg-wash" : ""}`}>
      <td className="px-4 py-3">
        <button
          type="button"
          className={`font-medium text-accent underline-offset-2 hover:underline ${FOCUS_RING}`}
          onClick={() => onSelect(evaluation.evaluationId)}
        >
          {formatInterviewDate(evaluation.createdAt)}
        </button>
      </td>
      <td className="px-4 py-3">{evaluationOperationLabel(evaluation.operation)}</td>
      <td className="px-4 py-3">{evaluationStatusLabel(evaluation.status)}</td>
      <td className="px-4 py-3">{formatOptionalText(evaluation.promptVersion)}</td>
      <td className="px-4 py-3">{formatMs(evaluation.totals.evaluationLatencyMs)}</td>
      <td className="px-4 py-3">{formatCount(evaluation.totals.attempts)}</td>
    </tr>
  );
});

export function EvaluationRunsTable({
  evaluations,
  selectedEvaluationId,
  onSelect,
}: EvaluationRunsTableProps) {
  if (evaluations.length === 0) {
    return <p className="text-sm text-muted">No evaluation metrics yet.</p>;
  }

  return (
    <div className="overflow-x-auto rounded-2xl border border-line bg-card">
      <table className="w-full min-w-[40rem] text-left text-sm">
        <caption className="sr-only">Evaluation runs</caption>
        <thead className="bg-wash text-muted">
          <tr>
            <th className="px-4 py-3 font-medium" scope="col">
              Time
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Operation
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Status
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Prompt version
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Latency
            </th>
            <th className="px-4 py-3 font-medium" scope="col">
              Attempts
            </th>
          </tr>
        </thead>
        <tbody>
          {evaluations.map((evaluation) => (
            <EvaluationRunRow
              key={evaluation.evaluationId}
              evaluation={evaluation}
              selected={evaluation.evaluationId === selectedEvaluationId}
              onSelect={onSelect}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}
