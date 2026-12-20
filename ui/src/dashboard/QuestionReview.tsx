import { memo } from "react";
import type { InterviewQuestionDetailItem, InterviewTurnItem } from "../api/generated/models";
import { formatQuestionScore } from "./format";

interface QuestionReviewProps {
  question: InterviewQuestionDetailItem;
}

function candidateTranscripts(turns: InterviewTurnItem[]): string {
  const lines = turns
    .filter((turn) => turn.speaker === "candidate")
    .map((turn) => turn.transcript?.trim() ?? "")
    .filter((transcript) => transcript.length > 0);
  return lines.length > 0 ? lines.join("\n\n") : "No transcript stored.";
}

export const QuestionReview = memo(function QuestionReview({
  question,
}: QuestionReviewProps) {
  return (
    <li className="rounded-2xl border border-line bg-card px-5 py-4">
      <p className="text-sm font-medium text-muted">Question {question.position}</p>
      <h2 className="mt-1 font-display text-xl leading-snug font-medium">{question.text}</h2>
      <p className="mt-3 text-sm font-medium text-muted">
        Score{" "}
        <span className="text-ink">
          {formatQuestionScore(question.evaluation?.score ?? null)}
        </span>
      </p>
      {question.evaluation ? (
        <p className="mt-1 text-sm leading-relaxed">{question.evaluation.summary}</p>
      ) : null}
      <p className="mt-3 whitespace-pre-wrap text-base leading-relaxed">
        {candidateTranscripts(question.turns)}
      </p>
    </li>
  );
});
