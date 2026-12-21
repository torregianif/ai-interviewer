import { useCallback, useEffect, useRef, useState } from "react";
import axios from "axios";
import {
  Action,
  BodySubmitInterviewAnswerAnswerType,
  type BodySubmitInterviewAnswerEndedBy,
} from "../api/generated/models";
import type { ErrorResponse } from "../api/generated/models/errorResponse";
import { useSubmitInterviewAnswer } from "../api/generated/interviews/interviews";
import type { InterviewPhase } from "./types";

const SEND_ERROR = "Could not send your answer. Try again.";
const UNEXPECTED_ACTION = "Could not continue this interview.";

interface AnswerTurn {
  phase: InterviewPhase;
  current: { id: string } | undefined;
  submit: () => void;
  abandon: () => void;
  reject: () => void;
  advance: () => void;
  end: () => void;
}

interface PendingAnswer {
  audio: Blob;
  endedBy: BodySubmitInterviewAnswerEndedBy;
  clientTurnId: string;
}

export interface AnswerFailure {
  message: string;
  retryable: boolean;
  recordAgain?: boolean;
}

export function answerFailure(error: unknown): AnswerFailure {
  if (!axios.isAxiosError<ErrorResponse>(error) || !error.response) {
    return { message: SEND_ERROR, retryable: true };
  }
  const data = error.response.data;
  if (error.response.status === 422 && data?.errorCode === "NO_SPEECH_DETECTED") {
    return { message: data.detail, retryable: false, recordAgain: true };
  }
  const detail = data && typeof data === "object" && "detail" in data ? data.detail : undefined;
  const retryable = Boolean(data && typeof data === "object" && "retryable" in data && data.retryable);
  if (typeof detail === "string" && detail.trim()) return { message: detail, retryable };
  return { message: SEND_ERROR, retryable };
}

function recordedAudio(audio: Blob): Blob {
  if (audio.type.split(";", 1)[0]) return audio;
  return new File([audio], "answer.webm", { type: "audio/webm" });
}

export function useAnswerUpload(
  interviewId: string,
  turn: AnswerTurn,
  stop: () => Promise<Blob | null>,
) {
  const mutation = useSubmitInterviewAnswer();
  const [failure, setFailure] = useState<AnswerFailure | null>(null);
  const [nextAudioUrl, setNextAudioUrl] = useState<string | null>(null);
  const [followUp, setFollowUp] = useState<{ turnId: string; text: string } | null>(null);
  const phaseRef = useRef(turn.phase);
  const turnRef = useRef(turn);
  const pending = useRef<PendingAnswer | null>(null);
  const mounted = useRef(true);
  const mutate = useRef(mutation.mutateAsync);
  phaseRef.current = turn.phase;
  turnRef.current = turn;
  mutate.current = mutation.mutateAsync;

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const deliver = useCallback(
    async (take: PendingAnswer) => {
      const questionId = turnRef.current.current?.id;
      if (!questionId) {
        turnRef.current.abandon();
        return;
      }
      try {
        const response = await mutate.current({
          interviewId,
          questionId,
          data: {
            audio: recordedAudio(take.audio),
            endedBy: take.endedBy,
            clientTurnId: take.clientTurnId,
            answerType: followUp ? BodySubmitInterviewAnswerAnswerType.follow_up_answer : BodySubmitInterviewAnswerAnswerType.normal,
          },
        });
        if (!mounted.current || phaseRef.current !== "submitting") return;
        const action = response.nextAction.action;
        if (action === Action.followup && response.nextAction.question?.trim()) {
          pending.current = null;
          setFailure(null);
          setNextAudioUrl(response.nextAction.audioUrl ?? null);
          setFollowUp({ turnId: response.turnId, text: response.nextAction.question });
          turnRef.current.abandon();
          return;
        }
        if (action === Action["next-question"]) {
          pending.current = null;
          setFailure(null);
          setNextAudioUrl(response.nextAction.audioUrl ?? null);
          setFollowUp(null);
          turnRef.current.advance();
          return;
        }
        if (action === Action.end) {
          pending.current = null;
          setFailure(null);
          setNextAudioUrl(null);
          turnRef.current.end();
          return;
        }
        setFailure({ message: UNEXPECTED_ACTION, retryable: false });
        turnRef.current.reject();
      } catch (error) {
        if (!mounted.current || phaseRef.current !== "submitting") return;
        setFailure(answerFailure(error));
        turnRef.current.reject();
      }
    },
    [interviewId, followUp],
  );

  const finish = useCallback(
    async (endedBy: BodySubmitInterviewAnswerEndedBy) => {
      if (phaseRef.current !== "recording") return;
      phaseRef.current = "submitting";
      turnRef.current.submit();
      let audio: Blob | null;
      try {
        audio = await stop();
      } catch {
        audio = null;
      }
      if (!mounted.current || phaseRef.current !== "submitting") return;
      if (!audio || audio.size === 0) {
        phaseRef.current = "reading";
        turnRef.current.abandon();
        return;
      }
      const take = { audio, endedBy, clientTurnId: crypto.randomUUID() };
      pending.current = take;
      setFailure(null);
      await deliver(take);
    },
    [deliver, stop],
  );

  const retry = useCallback(async () => {
    const take = pending.current;
    if (!take || phaseRef.current !== "submit-error") return;
    if (failure?.recordAgain) {
      pending.current = null;
      setFailure(null);
      turnRef.current.abandon();
      return;
    }
    phaseRef.current = "submitting";
    turnRef.current.submit();
    setFailure(null);
    await deliver(take);
  }, [deliver, failure]);

  return {
    error: failure?.message ?? null,
    retryable: Boolean(failure?.retryable || failure?.recordAgain),
    followUp,
    nextAudioUrl,
    finish,
    retry,
  };
}
