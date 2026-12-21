import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BodySubmitInterviewAnswerEndedBy } from "../api/generated/models";
import type { InterviewQuestion } from "./types";
import { useAnswerRecorder } from "./use-answer-recorder";
import { useAnswerTimer } from "./use-answer-timer";
import { useAnswerUpload } from "./use-answer-upload";
import { useInterviewTurn } from "./use-interview-turn";
import { useInterviewerAudio } from "./use-interviewer-audio";

function orderedQuestions(questions: readonly InterviewQuestion[]): InterviewQuestion[] {
  return [...questions].sort((left, right) => left.position - right.position);
}

export function useInterviewSession(
  interviewId: string,
  questions: readonly InterviewQuestion[],
  answerTimeSeconds: number,
  admitted: boolean,
) {
  const [heardId, setHeardId] = useState<string | null>(null);
  const [playToken, setPlayToken] = useState(0);
  const turn = useInterviewTurn(questions);
  const recorder = useAnswerRecorder();
  const upload = useAnswerUpload(interviewId, turn, recorder.stop);
  const { phase, current, turnNumber, total, begin, halt } = turn;
  const { error, start } = recorder;
  const phaseRef = useRef(phase);
  const errorRef = useRef(error);
  const beginLock = useRef(false);
  const heardRef = useRef(heardId);
  phaseRef.current = phase;
  errorRef.current = error;
  heardRef.current = heardId;

  const ordered = useMemo(() => orderedQuestions(questions), [questions]);
  const promptId = upload.followUp?.turnId ?? current?.id;
  const spokenUrl = upload.nextAudioUrl ?? (upload.followUp ? undefined : current?.audioUrl);
  const shouldSpeak = Boolean(admitted && spokenUrl && phase === "reading" && current && heardId !== promptId && !error);
  const speech = useInterviewerAudio({
    audioUrl: spokenUrl,
    enabled: shouldSpeak,
    prefetchUrl: phase === "recording" ? ordered[turnNumber]?.audioUrl : undefined,
  });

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

  useEffect(() => {
    if (!shouldSpeak || !speech.wav) return;
    setPlayToken((value) => value + 1);
  }, [shouldSpeak, speech.playId, speech.wav]);

  useEffect(() => {
    if (!admitted || phase !== "reading" || error || !current) return;
    if (!spokenUrl || heardRef.current === promptId) void beginRecording();
  }, [admitted, beginRecording, current, error, phase, heardId, promptId, spokenUrl]);

  const onSpeechEnded = useCallback(() => {
    if (!promptId) return;
    speech.markEnded();
    setHeardId(promptId);
  }, [promptId, speech]);

  const onElapsed = useCallback(() => {
    if (phaseRef.current === "recording" && !errorRef.current) {
      void upload.finish(BodySubmitInterviewAnswerEndedBy.timer);
    }
  }, [upload.finish]);

  const remaining = useAnswerTimer(
    answerTimeSeconds,
    admitted && error === null && phase === "recording",
    onElapsed,
  );

  return {
    phase,
    current: current && upload.followUp ? { ...current, text: upload.followUp.text } : current,
    turnNumber,
    total,
    recorder,
    upload,
    speech,
    playToken,
    remaining,
    beginRecording,
    onSpeechEnded,
  };
}
