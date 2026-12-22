import { useGetInterviewEvaluationMetrics } from "../api/generated/metrics/metrics";
import type { EvaluationAttempt } from "../api/generated/models";
import { formatMs, formatOptionalText, formatTokens, formatUsd } from "./format";
import { evaluationStatusLabel } from "./labels";
import { PromptComposition } from "./PromptComposition";

interface AttemptPanelProps {
  interviewId: string;
  evaluationId: string;
}

function attemptTokens(attempt: EvaluationAttempt): number | null {
  const input = attempt.messages.reduce((sum, message) => sum + message.estimatedTokens, 0);
  const output = attempt.response?.estimatedTokens ?? 0;
  return input + output;
}

export function AttemptPanel({ interviewId, evaluationId }: AttemptPanelProps) {
  const detailQuery = useGetInterviewEvaluationMetrics(interviewId, evaluationId, {
    query: { retry: false },
  });
  const detail = detailQuery.data;
  const compositionAttempt = detail?.attempts.find((attempt) =>
    attempt.messages.some((message) => (message.components ?? []).length > 0),
  );

  return (
    <section className="rounded-2xl border border-line bg-card px-4 py-4">
      <h2 className="font-display text-2xl font-medium tracking-tight">Attempt detail</h2>
      {detailQuery.isPending ? (
        <p className="mt-3 text-sm text-muted">Loading evaluation…</p>
      ) : null}
      {detailQuery.isError ? (
        <p role="alert" className="mt-3 text-sm text-danger">
          Could not load this evaluation.
        </p>
      ) : null}
      {detail ? (
        <>
          <p className="mt-2 text-sm text-muted">
            {evaluationStatusLabel(detail.status)}
            {detail.inputValidationErrorCode ? ` · ${detail.inputValidationErrorCode}` : ""}
          </p>
          {detail.attempts.length === 0 ? (
            <p className="mt-4 text-sm text-muted">No attempts recorded.</p>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[40rem] text-left text-sm">
                <caption className="sr-only">Evaluation attempts</caption>
                <thead className="bg-wash text-muted">
                  <tr>
                    <th className="px-3 py-2 font-medium" scope="col">
                      #
                    </th>
                    <th className="px-3 py-2 font-medium" scope="col">
                      Retry
                    </th>
                    <th className="px-3 py-2 font-medium" scope="col">
                      Status
                    </th>
                    <th className="px-3 py-2 font-medium" scope="col">
                      Model
                    </th>
                    <th className="px-3 py-2 font-medium" scope="col">
                      Latency
                    </th>
                    <th className="px-3 py-2 font-medium" scope="col">
                      Tokens
                    </th>
                    <th className="px-3 py-2 font-medium" scope="col">
                      Cost
                    </th>
                    <th className="px-3 py-2 font-medium" scope="col">
                      Validation
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {detail.attempts.map((attempt) => (
                    <tr key={attempt.number} className="border-t border-line">
                      <td className="px-3 py-2">{attempt.number}</td>
                      <td className="px-3 py-2">{attempt.correctiveRetry ? "Yes" : "No"}</td>
                      <td className="px-3 py-2">{evaluationStatusLabel(attempt.status)}</td>
                      <td className="px-3 py-2">{formatOptionalText(attempt.model ?? null)}</td>
                      <td className="px-3 py-2">{formatMs(attempt.latencyMs)}</td>
                      <td className="px-3 py-2">{formatTokens(attemptTokens(attempt))}</td>
                      <td className="px-3 py-2">{formatUsd(attempt.cost?.totalUsd ?? null)}</td>
                      <td className="px-3 py-2">
                        {attempt.validationFailure
                          ? `${attempt.validationFailure.code}: ${attempt.validationFailure.reason}`
                          : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {compositionAttempt ? <PromptComposition attempt={compositionAttempt} /> : null}
          {detail.attempts.map((attempt) =>
            attempt.promptTokenEstimateDifference === undefined ||
            attempt.promptTokenEstimateDifference === null ? null : (
              <p key={`diff-${attempt.number}`} className="mt-3 text-sm text-muted">
                Attempt {attempt.number} prompt estimate difference:{" "}
                {attempt.promptTokenEstimateDifference.toLocaleString()} tokens. This mixes
                estimate error and template overhead.
              </p>
            ),
          )}
        </>
      ) : null}
    </section>
  );
}
