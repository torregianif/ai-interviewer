import { memo } from "react";
import { FOCUS_RING } from "../../components/focus-ring";
import type { InterviewPhase } from "../types";
import { RecordingBands } from "./RecordingBands";

type ActivePhase = Exclude<InterviewPhase, "complete">;

interface AnswerControlsProps {
  phase: ActivePhase;
  remainingSeconds: number;
  error: string | null;
  stream: MediaStream | null;
  retryable?: boolean;
  onDone: () => void;
  onRetry: () => void;
}

const DONE = `inline-flex min-h-11 min-w-32 items-center justify-center gap-2 rounded-full bg-danger px-6 text-sm font-semibold text-accent-ink transition-colors duration-150 motion-reduce:transition-none ${FOCUS_RING}`;
const RETRY = `inline-flex min-h-11 items-center justify-center rounded-full bg-accent px-6 text-sm font-semibold text-accent-ink transition-colors duration-150 hover:bg-accent-hover motion-reduce:transition-none ${FOCUS_RING}`;

function clock(seconds: number): string {
  const safe = Math.max(0, seconds);
  const minutes = Math.floor(safe / 60);
  const rest = safe % 60;
  return `${minutes}:${rest.toString().padStart(2, "0")}`;
}

export const AnswerControls = memo(function AnswerControls({
  phase,
  remainingSeconds,
  error,
  stream,
  retryable = false,
  onDone,
  onRetry,
}: AnswerControlsProps) {
  const sending = phase === "submitting";
  const submitFailed = phase === "submit-error";
  const recordFailed = phase === "reading" && error;
  const showRetry = Boolean(recordFailed || (submitFailed && retryable));

  return (
    <div className="flex flex-col items-center gap-3 py-4">
      {sending ? (
        <p className="text-sm text-muted" aria-live="polite">
          Sending your answer…
        </p>
      ) : null}
      {sending || recordFailed || submitFailed ? null : (
        <p className="text-sm text-muted tabular-nums">
          {phase === "reading" ? `Recording starts in ${remainingSeconds}` : clock(remainingSeconds)}
        </p>
      )}
      {phase === "recording" && stream ? <RecordingBands stream={stream} /> : null}
      {error ? (
        <p role="alert" className="text-center text-sm text-danger">
          {error}
        </p>
      ) : null}
      {showRetry ? (
        <button type="button" onClick={onRetry} className={RETRY}>
          Try again
        </button>
      ) : null}
      {phase === "recording" ? (
        <button type="button" onClick={onDone} className={DONE}>
          <DoneIcon />
          Done
        </button>
      ) : null}
    </div>
  );
});

function DoneIcon() {
  return (
    <svg viewBox="0 0 16 16" className="size-3 shrink-0" aria-hidden="true">
      <rect x="3.5" y="3.5" width="9" height="9" rx="1" fill="currentColor" />
    </svg>
  );
}
