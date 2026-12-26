import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  Action,
  BodySubmitInterviewAnswerAnswerType,
  BodySubmitInterviewAnswerEndedBy,
} from "../api/generated/models";
import { InterviewPage } from "./InterviewPage";
import { clearInterviewerAudioCache } from "./fetch-interviewer-audio";
import type { InterviewQuestion } from "./types";

const control = vi.hoisted(() => ({
  fail: false,
  throwStop: false,
  report: null as ((message: string) => void) | null,
}));

const speech = vi.hoisted(() => ({
  fail: false,
  block: false,
  pendingEnd: null as (() => void) | null,
}));

const submit = vi.hoisted(() => ({
  calls: [] as Array<{
    interviewId: string;
    questionId: string;
    data: { endedBy: string; clientTurnId: string; answerType: string; audio: Blob };
  }>,
  pending: null as null | {
    resolve: (value: {
      turnId: string;
      nextAction: { action: string; question: string | null; audioUrl?: string | null };
    }) => void;
    reject: (reason: unknown) => void;
  },
}));

vi.mock("./use-answer-recorder", async () => {
  const { useState: useRecorderState } = await import("react");
  return {
    useAnswerRecorder: () => {
      const [error, setError] = useRecorderState<string | null>(null);
      control.report = setError;
      const open = async () => {
        if (control.fail) {
          setError("Allow microphone access to record your answer.");
          return false;
        }
        setError(null);
        return true;
      };
      return {
        error,
        clip: null,
        recording: false,
        stream: null,
        enable: open,
        start: open,
        stop: async () => {
          if (control.throwStop) throw new DOMException("stop failed", "InvalidStateError");
          return new Blob(["clip"], { type: "audio/webm" });
        },
        clear: () => setError(null),
      };
    },
  };
});

vi.mock("./components/TalkingHeadAvatar", async () => {
  const { useEffect } = await import("react");
  return {
    TalkingHeadAvatar: ({
      wav,
      playToken,
      onPlaying,
      onEnded,
      onBlocked,
      onPlayError,
      onFailed,
    }: {
      wav: ArrayBuffer | null;
      playToken: number;
      onPlaying: () => void;
      onEnded: () => void;
      onBlocked: () => void;
      onPlayError: () => void;
      onFailed: () => void;
    }) => {
      useEffect(() => {
        onFailed();
      }, [onFailed]);
      useEffect(() => {
        if (!wav || playToken === 0) return;
        if (speech.fail) {
          onPlayError();
          return;
        }
        if (speech.block) {
          onBlocked();
          return;
        }
        onPlaying();
        speech.pendingEnd = onEnded;
      }, [onBlocked, onEnded, onPlayError, onPlaying, playToken, wav]);
      return <div data-testid="talking-head" />;
    },
  };
});

const resultsQuery = vi.hoisted(() => ({
  data: undefined as
    | {
        evaluation: { score: number; summary: string } | null;
        questions: Array<{
          questionId: string;
          position: number;
          text: string;
          answers: Array<{ transcript: string | null }>;
          evaluation: { score: number; summary: string } | null;
        }>;
      }
    | undefined,
  isPending: false,
  isError: false,
}));

vi.mock("../api/generated/interviews/interviews", () => ({
  useSubmitInterviewAnswer: () => ({
    mutateAsync: (variables: (typeof submit.calls)[number]) => {
      submit.calls.push(variables);
      return new Promise((resolve, reject) => {
        submit.pending = { resolve, reject };
      });
    },
  }),
  useGetInterviewResults: () => resultsQuery,
}));

const questions: InterviewQuestion[] = [
  { id: "second", position: 2, text: "Second question", audioUrl: "/interviews/interview-1/audio/questions/second" },
  { id: "first", position: 1, text: "First question", audioUrl: "/interviews/interview-1/audio/questions/first" },
];

function renderInterview(answerTimeSeconds = 60) {
  return render(
    <InterviewPage interviewId="interview-1" questions={questions} answerTimeSeconds={answerTimeSeconds} />,
  );
}

async function admit() {
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Start interview" }));
  });
}

async function finishSpeech() {
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
    await Promise.resolve();
  });
  await act(async () => {
    speech.pendingEnd?.();
    speech.pendingEnd = null;
    await Promise.resolve();
    await Promise.resolve();
  });
}

async function elapse(ms: number) {
  await act(async () => {
    vi.advanceTimersByTime(ms);
    await Promise.resolve();
    await Promise.resolve();
  });
}

async function pressDone() {
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    await Promise.resolve();
    await Promise.resolve();
  });
}

async function settle(
  action: (typeof Action)[keyof typeof Action],
  question: string | null = null,
  audioUrl: string | null = null,
) {
  await act(async () => {
    submit.pending?.resolve({ turnId: "turn-1", nextAction: { action, question, audioUrl } });
    await Promise.resolve();
  });
}

function apiError(detail: string, retryable: boolean) {
  return new AxiosError(detail, "ERR_BAD_RESPONSE", undefined, undefined, {
    data: { detail, errorCode: "FAILED", retryable },
    status: retryable ? 503 : 409,
    statusText: "Error",
    headers: {},
    config: { headers: new AxiosHeaders() },
  });
}

beforeEach(() => {
  vi.useFakeTimers();
  submit.calls = [];
  submit.pending = null;
  resultsQuery.data = undefined;
  resultsQuery.isPending = false;
  resultsQuery.isError = false;
  speech.fail = false;
  speech.block = false;
  speech.pendingEnd = null;
  clearInterviewerAudioCache();
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      arrayBuffer: async () => new ArrayBuffer(8),
    })),
  );
});

afterEach(() => {
  cleanup();
  control.fail = false;
  control.throwStop = false;
  control.report = null;
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("InterviewPage", () => {
  it("hides the questions until the microphone is allowed", async () => {
    renderInterview();

    expect(screen.getByRole("heading", { name: "How this interview works" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "First question" })).toBeNull();

    await admit();
    await finishSpeech();

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Second question" })).toBeNull();
    expect(screen.getByRole("button", { name: "Done" })).toBeTruthy();
  });

  it("starts recording after the question is spoken and moves on only after the answer is accepted", async () => {
    renderInterview(2);
    await admit();
    await finishSpeech();

    expect(screen.getByRole("button", { name: "Done" })).toBeTruthy();
    expect(screen.getByText("0:02")).toBeTruthy();

    await elapse(2000);

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.getByText("Sending your answer…")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
    expect(submit.calls).toHaveLength(1);
    expect(submit.calls[0]?.interviewId).toBe("interview-1");
    expect(submit.calls[0]?.questionId).toBe("first");
    expect(submit.calls[0]?.data.endedBy).toBe(BodySubmitInterviewAnswerEndedBy.timer);
    expect(submit.calls[0]?.data.answerType).toBe(BodySubmitInterviewAnswerAnswerType.normal);
    expect(submit.calls[0]?.data.audio).toBeInstanceOf(Blob);

    await settle(Action["next-question"], "Second question", "/interviews/interview-1/audio/turns/turn-1");
    await finishSpeech();

    expect(screen.getByRole("heading", { name: "Second question" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "First question" })).toBeNull();
    expect(screen.getByRole("button", { name: "Done" })).toBeTruthy();
  });

  it("stays on the question while the answer request is pending", async () => {
    renderInterview();
    await admit();
    await finishSpeech();
    await pressDone();

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.getByText("Sending your answer…")).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Second question" })).toBeNull();
    expect(submit.calls[0]?.data.endedBy).toBe(BodySubmitInterviewAnswerEndedBy.button);
  });

  it("ends the interview when the answer response says to end", async () => {
    renderInterview();
    await admit();
    await finishSpeech();
    await pressDone();
    await settle(Action["next-question"]);
    await finishSpeech();
    await pressDone();
    await settle(Action.end);

    expect(screen.getByRole("heading", { name: "Interview complete" })).toBeTruthy();
    expect(
      screen.getByRole("link", { name: "Start another interview" }).getAttribute("href"),
    ).toBe("/");
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
    expect(submit.calls[1]?.questionId).toBe("second");
  });

  it("shows each transcript and score after the interview ends", async () => {
    resultsQuery.data = {
      evaluation: { score: 75, summary: "Solid overall." },
      questions: [
        {
          questionId: "first",
          position: 1,
          text: "First question",
          answers: [{ transcript: "I check the query plan." }],
          evaluation: { score: 2, summary: "Meets the rubric." },
        },
      ],
    };
    renderInterview();
    await admit();
    await finishSpeech();
    await pressDone();
    await settle(Action.end);

    expect(screen.getByRole("heading", { name: "Interview complete" })).toBeTruthy();
    expect(screen.getByText("75 / 100")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.getByText("I check the query plan.")).toBeTruthy();
    expect(screen.getByText("2 / 2")).toBeTruthy();
    expect(screen.getByText("Meets the rubric.")).toBeTruthy();
  });

  it("retries a failed answer with the same client turn id", async () => {
    renderInterview();
    await admit();
    await finishSpeech();
    await pressDone();
    const clientTurnId = submit.calls[0]?.data.clientTurnId;

    await act(async () => {
      submit.pending?.reject(apiError("Follow-up generation failed.", true));
      await Promise.resolve();
    });

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.getByRole("alert")).toHaveProperty("textContent", "Follow-up generation failed.");
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(submit.calls).toHaveLength(2);
    expect(submit.calls[1]?.questionId).toBe("first");
    expect(submit.calls[1]?.data.clientTurnId).toBe(clientTurnId);
    expect(submit.calls[1]?.data.answerType).toBe(BodySubmitInterviewAnswerAnswerType.normal);

    await settle(Action["next-question"]);
    await finishSpeech();

    expect(screen.getByRole("heading", { name: "Second question" })).toBeTruthy();
  });

  it("records a fresh take for the same question after silence", async () => {
    renderInterview();
    await admit();
    await finishSpeech();
    await pressDone();
    const first = submit.calls[0];
    const error = apiError("Record again.", false);
    Object.assign(error.response!, {
      status: 422, data: { detail: "Record again.", errorCode: "NO_SPEECH_DETECTED", retryable: false },
    });
    await act(async () => { submit.pending?.reject(error); });
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(submit.calls).toHaveLength(1);
    await finishSpeech();
    await pressDone();
    expect(submit.calls[1]?.questionId).toBe(first?.questionId);
    expect(submit.calls[1]?.data.clientTurnId).not.toBe(first?.data.clientTurnId);
    expect(submit.calls[1]?.data.audio).not.toBe(first?.data.audio);
  });

  it("stays on the question without a retry when the answer cannot be sent again", async () => {
    renderInterview();
    await admit();
    await finishSpeech();
    await pressDone();

    await act(async () => {
      submit.pending?.reject(apiError("This is not the current question.", false));
      await Promise.resolve();
    });

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.getByRole("alert")).toHaveProperty("textContent", "This is not the current question.");
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Second question" })).toBeNull();
  });

  it("stays on the question when the response is a follow-up", async () => {
    renderInterview();
    await admit();
    await finishSpeech();
    await pressDone();
    await settle(Action.followup, "Tell me more", "/audio/follow-up");
    expect(screen.getByRole("heading", { name: "Tell me more" })).toBeTruthy();
    await finishSpeech();
    await pressDone();
    expect(submit.calls[1]?.questionId).toBe("first");
    expect(submit.calls[1]?.data.answerType).toBe(BodySubmitInterviewAnswerAnswerType.follow_up_answer);
    await settle(Action["next-question"]);
    await finishSpeech();
    await pressDone();
    expect(submit.calls[2]?.questionId).toBe("second");
    expect(submit.calls[2]?.data.answerType).toBe(BodySubmitInterviewAnswerAnswerType.normal);
    await settle(Action.end);
    expect(screen.getByRole("heading", { name: "Interview complete" })).toBeTruthy();
  });

  it("returns to the question when stopping the recording throws", async () => {
    control.throwStop = true;
    renderInterview();
    await admit();
    await finishSpeech();
    await pressDone();

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.queryByText("Sending your answer…")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Second question" })).toBeNull();
    expect(submit.calls).toHaveLength(0);
  });

  it("stays on the briefing when the microphone is denied", async () => {
    control.fail = true;
    renderInterview();
    await admit();

    expect(screen.getByRole("alert")).toHaveProperty(
      "textContent",
      "Allow microphone access to record your answer.",
    );
    expect(screen.getByRole("heading", { name: "How this interview works" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "First question" })).toBeNull();
  });

  it("keeps the question on screen and retries when recording cannot start", async () => {
    renderInterview();
    await admit();
    control.fail = true;
    await finishSpeech();

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();

    control.fail = false;
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    });

    expect(screen.getByRole("button", { name: "Done" })).toBeTruthy();
  });

  it("stays on the question when recording stops unexpectedly", async () => {
    renderInterview();
    await admit();
    await finishSpeech();

    expect(screen.getByRole("button", { name: "Done" })).toBeTruthy();
    act(() => control.report?.("The recording stopped. Try again."));

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
  });
});
