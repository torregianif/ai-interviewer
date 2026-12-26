import { memo } from "react";
import type { InterviewQuestionDetailItem, InterviewTurnItem } from "../api/generated/models";
import { formatQuestionScore } from "./format";

const API_BASE = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

interface QuestionReviewProps {
  question: InterviewQuestionDetailItem;
}

interface AnswerTurnProps {
  turn: InterviewTurnItem;
}

function recordingSrc(path: string): string {
  return `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
}

const AnswerTurn = memo(function AnswerTurn({ turn }: AnswerTurnProps) {
  const transcript = turn.transcript?.trim() ?? "";
  return (
    <div className="mt-3">
      <p className="whitespace-pre-wrap text-base leading-relaxed">
        {transcript.length > 0 ? transcript : "No transcript stored."}
      </p>
      {turn.audioUrl ? (
        <audio
          className="mt-3 w-full"
          controls
          src={recordingSrc(turn.audioUrl)}
          aria-label="Play answer"
        />
      ) : null}
    </div>
  );
});

export const QuestionReview = memo(function QuestionReview({
  question,
}: QuestionReviewProps) {
  const answers = question.turns.filter((turn) => turn.speaker === "candidate");

  return (
    <li className="rounded-2xl border border-line bg-card px-5 py-4 print:break-inside-avoid">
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
      {answers.length === 0 ? (
        <p className="mt-3 whitespace-pre-wrap text-base leading-relaxed">No transcript stored.</p>
      ) : (
        answers.map((turn) => <AnswerTurn key={turn.id} turn={turn} />)
      )}
    </li>
  );
});
