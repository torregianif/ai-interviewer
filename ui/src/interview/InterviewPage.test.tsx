import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { InterviewPage } from "./InterviewPage";
import type { InterviewQuestion } from "./types";

const control = vi.hoisted(() => ({
  fail: false,
  report: null as ((message: string) => void) | null,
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
        stop: () => undefined,
        clear: () => setError(null),
      };
    },
  };
});

const questions: InterviewQuestion[] = [
  { id: "second", position: 2, text: "Second question" },
  { id: "first", position: 1, text: "First question" },
];

async function admit() {
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Start interview" }));
  });
}

async function elapse(ms: number) {
  await act(async () => {
    vi.advanceTimersByTime(ms);
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  cleanup();
  control.fail = false;
  control.report = null;
  vi.useRealTimers();
});

describe("InterviewPage", () => {
  it("hides the questions until the microphone is allowed", async () => {
    render(<InterviewPage questions={questions} answerTimeSeconds={2} />);

    expect(screen.getByRole("heading", { name: "How this interview works" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "First question" })).toBeNull();

    await admit();

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Second question" })).toBeNull();
    expect(screen.getByText("Recording starts in 3")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
  });

  it("starts recording after the beat and moves on when the answer time ends", async () => {
    render(<InterviewPage questions={questions} answerTimeSeconds={2} />);
    await admit();
    await elapse(3000);

    expect(screen.getByRole("button", { name: "Done" })).toBeTruthy();
    expect(screen.getByText("0:02")).toBeTruthy();

    await elapse(2000);

    expect(screen.getByRole("heading", { name: "Second question" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "First question" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
  });

  it("ends the interview when Done is pressed on the last answer", async () => {
    render(<InterviewPage questions={questions} answerTimeSeconds={60} />);
    await admit();
    await elapse(3000);
    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    await elapse(3000);
    fireEvent.click(screen.getByRole("button", { name: "Done" }));

    expect(screen.getByRole("heading", { name: "Interview complete" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
  });

  it("stays on the briefing when the microphone is denied", async () => {
    control.fail = true;
    render(<InterviewPage questions={questions} answerTimeSeconds={60} />);
    await admit();

    expect(screen.getByRole("alert")).toHaveProperty(
      "textContent",
      "Allow microphone access to record your answer.",
    );
    expect(screen.getByRole("heading", { name: "How this interview works" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "First question" })).toBeNull();
  });

  it("keeps the question on screen and retries when recording cannot start", async () => {
    render(<InterviewPage questions={questions} answerTimeSeconds={60} />);
    await admit();
    control.fail = true;
    await elapse(3000);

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
    render(<InterviewPage questions={questions} answerTimeSeconds={60} />);
    await admit();
    await elapse(3000);

    expect(screen.getByRole("button", { name: "Done" })).toBeTruthy();
    act(() => control.report?.("The recording stopped. Try again."));

    expect(screen.getByRole("heading", { name: "First question" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
  });
});
