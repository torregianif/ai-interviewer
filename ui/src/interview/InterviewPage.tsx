import { memo, useCallback, useEffect, useRef, useState } from "react";
import { BodySubmitInterviewAnswerEndedBy } from "../api/generated/models";
import { AnswerControls } from "./components/AnswerControls";
import { CandidateTile } from "./components/CandidateTile";
import { InterviewBriefing } from "./components/InterviewBriefing";
import { InterviewerStage } from "./components/InterviewerStage";
import type { InterviewQuestion } from "./types";
import { useAnswerRecorder } from "./use-answer-recorder";
import { READ_BEAT_SECONDS, useAnswerTimer } from "./use-answer-timer";
import { useAnswerUpload } from "./use-answer-upload";
import { useInterviewTurn } from "./use-interview-turn";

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
  const turn = useInterviewTurn(questions);
  const recorder = useAnswerRecorder();
  const upload = useAnswerUpload(interviewId, turn, recorder.stop);
  const { phase, current, turnNumber, total, begin, halt } = turn;
  const { error, stream, enable, start } = recorder;
  const phaseRef = useRef(phase);
  const errorRef = useRef(error);
  const beginLock = useRef(false);
  phaseRef.current = phase;
  errorRef.current = error;

  const beginRecording = useCallback(async () => {
    if (beginLock.current || phaseRef.current !== "reading") return;
    beginLock.current = true;
    try {
      const started = await start();
      if (started && phaseRef.current === "reading") begin();
    } finally {
      beginLock.current = false;
    }
  }, [begin, start]);

  useEffect(() => {
    if (phase === "recording" && error) halt();
  }, [error, halt, phase]);

  const onElapsed = useCallback(() => {
    if (phaseRef.current === "reading") {
      void beginRecording();
      return;
    }
    if (phaseRef.current === "recording" && !errorRef.current) {
      void upload.finish(BodySubmitInterviewAnswerEndedBy.timer);
    }
  }, [beginRecording, upload.finish]);

  const live = admitted && error === null && (phase === "reading" || phase === "recording");
  const remaining = useAnswerTimer(
    phase === "recording" ? answerTimeSeconds : READ_BEAT_SECONDS,
    live,
    onElapsed,
  );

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
    return (
      <main className="flex min-h-screen items-center justify-center px-6 text-ink">
        <section className="max-w-lg text-center">
          <h1 className="font-display text-4xl leading-tight font-medium tracking-tight">
            Interview complete
          </h1>
          <p className="mt-3 text-base leading-relaxed text-muted">You have answered every question.</p>
        </section>
      </main>
    );
  }

  const waitingOnAnswer = phase === "submit-error";

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-5xl flex-col px-4 py-4 text-ink sm:px-6">
      <div className="relative flex flex-1 flex-col">
        <InterviewerStage question={current} turnNumber={turnNumber} total={total} />
        <div className="absolute top-4 right-4 z-10">
          <CandidateTile recording={phase === "recording"} />
        </div>
      </div>
      <AnswerControls
        phase={phase}
        remainingSeconds={remaining}
        error={waitingOnAnswer ? upload.error : error}
        stream={stream}
        retryable={upload.retryable}
        onDone={() => {
          void upload.finish(BodySubmitInterviewAnswerEndedBy.button);
        }}
        onRetry={() => {
          if (waitingOnAnswer) {
            void upload.retry();
            return;
          }
          void beginRecording();
        }}
      />
    </main>
  );
});
