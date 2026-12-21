import { memo } from "react";
import type { InterviewQuestion, SpeechStatus } from "../types";
import { TalkingHeadAvatar } from "./TalkingHeadAvatar";

interface InterviewerStageProps {
  question: InterviewQuestion;
  turnNumber: number;
  total: number;
  speechStatus: SpeechStatus;
  recording: boolean;
  wav: ArrayBuffer | null;
  playId: number;
  playToken: number;
  onAvatarReady: () => void;
  onAvatarFailed: () => void;
  onPlaying: () => void;
  onEnded: () => void;
  onBlocked: () => void;
  onPlayError: () => void;
}

function stageStatus(speechStatus: SpeechStatus, recording: boolean): string {
  if (speechStatus === "loading") return "Preparing the question";
  if (speechStatus === "playing") return "Asking the question";
  if (speechStatus === "blocked") return "Waiting to speak";
  if (recording) return "Listening";
  return "Interviewer";
}

export const InterviewerStage = memo(function InterviewerStage({
  question,
  turnNumber,
  total,
  speechStatus,
  recording,
  wav,
  playId,
  playToken,
  onAvatarReady,
  onAvatarFailed,
  onPlaying,
  onEnded,
  onBlocked,
  onPlayError,
}: InterviewerStageProps) {
  return (
    <section
      aria-label={`Question ${turnNumber} of ${total}`}
      className="flex min-h-[28rem] flex-1 flex-col overflow-hidden rounded-3xl border border-line bg-card shadow-[0_12px_40px_rgba(28,25,23,0.05)]"
    >
      <div className="relative flex flex-1 items-center justify-center bg-wash">
        <TalkingHeadAvatar
          wav={wav}
          playId={playId}
          playToken={playToken}
          onReady={onAvatarReady}
          onFailed={onAvatarFailed}
          onPlaying={onPlaying}
          onEnded={onEnded}
          onBlocked={onBlocked}
          onPlayError={onPlayError}
        />
        <p className="absolute bottom-4 left-4 rounded-md bg-ink px-2.5 py-1 text-sm font-medium text-accent-ink">
          {stageStatus(speechStatus, recording)}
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
        <p className="mt-2 text-xs text-muted">Avatar by AvatarSDK, used for this demo.</p>
      </div>
    </section>
  );
});
