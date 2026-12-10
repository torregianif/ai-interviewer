import { memo } from "react";
import type { InterviewQuestion } from "../types";

interface InterviewerStageProps {
  question: InterviewQuestion;
  turnNumber: number;
  total: number;
}

export const InterviewerStage = memo(function InterviewerStage({
  question,
  turnNumber,
  total,
}: InterviewerStageProps) {
  return (
    <section
      aria-label={`Question ${turnNumber} of ${total}`}
      className="flex min-h-[28rem] flex-1 flex-col overflow-hidden rounded-3xl border border-line bg-card shadow-[0_12px_40px_rgba(28,25,23,0.05)]"
    >
      <div className="relative flex flex-1 items-center justify-center bg-wash">
        <InterviewerPortrait />
        <p className="absolute bottom-4 left-4 rounded-md bg-ink px-2.5 py-1 text-sm font-medium text-accent-ink">
          Interviewer
        </p>
      </div>
      <div className="px-5 py-4 sm:px-6">
        <p className="text-sm font-medium text-muted">
          Question {turnNumber} of {total}
        </p>
        <h1
          aria-live="polite"
          className="mt-1 font-display text-2xl leading-snug font-medium tracking-tight sm:text-3xl"
        >
          {question.text}
        </h1>
      </div>
    </section>
  );
});

function InterviewerPortrait() {
  return (
    <svg viewBox="0 0 280 320" className="h-72 max-h-[46vh] w-auto sm:h-80" aria-hidden="true">
      <ellipse cx="140" cy="292" rx="78" ry="14" fill="#e6dfd4" />
      <path d="M48 320c8-78 34-118 92-118s84 40 92 118" fill="#0c4f42" />
      <path d="M118 214h44l-6 22h-32z" fill="#f6f3ee" />
      <path d="M116 188h48l-8 28h-32z" fill="#efd0b4" />
      <circle cx="78" cy="150" r="10" fill="#efd0b4" />
      <circle cx="202" cy="150" r="10" fill="#efd0b4" />
      <circle cx="140" cy="132" r="58" fill="#efd0b4" />
      <path
        d="M84 128c6-58 40-84 70-78 32 6 50 42 46 78-16-28-36-40-58-38-22 2-42 16-58 38z"
        fill="#292524"
      />
      <path
        d="M108 124c6-4 14-4 20 0M152 124c6-4 14-4 20 0"
        fill="none"
        stroke="#1c1917"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <circle cx="118" cy="136" r="4.5" fill="#1c1917" />
      <circle cx="162" cy="136" r="4.5" fill="#1c1917" />
      <path
        d="M126 162c8 10 20 10 28 0"
        fill="none"
        stroke="#1c1917"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
    </svg>
  );
}
