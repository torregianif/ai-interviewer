import { memo, useCallback, useState } from "react";
import { BodySubmitInterviewAnswerEndedBy } from "../api/generated/models";
import { AnswerControls } from "./components/AnswerControls";
import { CandidateTile } from "./components/CandidateTile";
import { InterviewBriefing } from "./components/InterviewBriefing";
import { InterviewResults } from "./components/InterviewResults";
import { InterviewerStage } from "./components/InterviewerStage";
import type { InterviewQuestion } from "./types";
import { useInterviewSession } from "./use-interview-session";

interface InterviewPageProps {
  interviewId: string;
  questions: readonly InterviewQuestion[];
  answerTimeSeconds: number;
}

export const InterviewPage = memo(function InterviewPage({
  interviewId,
  questions,
  answerTimeSeconds,
}: InterviewPageProps) {
  const [admitted, setAdmitted] = useState(false);
  const [arming, setArming] = useState(false);
  const session = useInterviewSession(interviewId, questions, answerTimeSeconds, admitted);
  const { phase, current, turnNumber, total, recorder, upload, speech, playToken, remaining } = session;
  const { error, stream, enable } = recorder;

  const onStart = useCallback(async () => {
    if (arming) return;
    setArming(true);
    try {
      const opened = await enable();
      if (opened) setAdmitted(true);
    } finally {
      setArming(false);
    }
  }, [arming, enable]);

  if (!admitted) {
    return (
      <InterviewBriefing
        answerTimeSeconds={answerTimeSeconds}
        pending={arming}
        error={error}
        onStart={() => {
          void onStart();
        }}
      />
    );
  }

  if (phase === "complete" || !current) {
    return <InterviewResults interviewId={interviewId} />;
  }

  const waitingOnAnswer = phase === "submit-error";
  const speechError = speech.status === "error" ? speech.error : null;

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-5xl flex-col px-4 py-4 text-ink sm:px-6">
      <div className="relative flex flex-1 flex-col">
        <InterviewerStage
          question={current}
          turnNumber={turnNumber}
          total={total}
          speechStatus={speech.status}
          recording={phase === "recording"}
          wav={speech.wav}
          playId={speech.playId}
          playToken={playToken}
          onAvatarReady={() => undefined}
          onAvatarFailed={() => undefined}
          onPlaying={speech.markPlaying}
          onEnded={session.onSpeechEnded}
          onBlocked={speech.markBlocked}
          onPlayError={speech.markError}
        />
        <div className="absolute top-4 right-4 z-10">
          <CandidateTile recording={phase === "recording"} />
        </div>
      </div>
      <AnswerControls
        phase={phase}
        remainingSeconds={remaining}
        error={waitingOnAnswer ? upload.error : (speechError ?? error)}
        stream={stream}
        retryable={upload.retryable || speech.status === "error"}
        speechStatus={speech.status}
        onDone={() => {
          void upload.finish(BodySubmitInterviewAnswerEndedBy.button);
        }}
        onPlayQuestion={() => {
          speech.retry();
        }}
        onRetry={() => {
          if (waitingOnAnswer) {
            void upload.retry();
            return;
          }
          if (speech.status === "error") {
            speech.retry();
            return;
          }
          void session.beginRecording();
        }}
      />
    </main>
  );
});
