import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { InterviewQuestion } from "./types";
import { useInterviewTurn } from "./use-interview-turn";

const questions: InterviewQuestion[] = [
  { id: "second", position: 2, text: "Second question", audioUrl: "/audio/second" },
  { id: "first", position: 1, text: "First question", audioUrl: "/audio/first" },
];

describe("useInterviewTurn", () => {
  it("starts on the earliest question, ready to be read", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    expect(result.current.phase).toBe("reading");
    expect(result.current.turnNumber).toBe(1);
    expect(result.current.total).toBe(2);
    expect(result.current.current?.text).toBe("First question");
  });

  it("ignores submit until recording has started", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    act(() => result.current.submit());
    act(() => result.current.advance());
    act(() => result.current.end());

    expect(result.current.phase).toBe("reading");
    expect(result.current.current?.text).toBe("First question");
  });

  it("advances only after the answer is submitted and ends after the last", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    act(() => result.current.begin());
    act(() => result.current.advance());

    expect(result.current.phase).toBe("recording");
    expect(result.current.current?.text).toBe("First question");

    act(() => result.current.submit());
    expect(result.current.phase).toBe("submitting");

    act(() => result.current.advance());

    expect(result.current.phase).toBe("reading");
    expect(result.current.turnNumber).toBe(2);
    expect(result.current.current?.text).toBe("Second question");

    act(() => result.current.begin());
    act(() => result.current.submit());
    act(() => result.current.advance());

    expect(result.current.phase).toBe("complete");
    expect(result.current.current).toBeUndefined();

    act(() => result.current.begin());
    expect(result.current.phase).toBe("complete");
  });

  it("ends the interview when the answer response says to end", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    act(() => result.current.begin());
    act(() => result.current.submit());
    act(() => result.current.end());

    expect(result.current.phase).toBe("complete");
    expect(result.current.current).toBeUndefined();
  });

  it("stays on the question when the answer is rejected and can submit again", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    act(() => result.current.begin());
    act(() => result.current.submit());
    act(() => result.current.reject());

    expect(result.current.phase).toBe("submit-error");
    expect(result.current.current?.text).toBe("First question");

    act(() => result.current.submit());

    expect(result.current.phase).toBe("submitting");
    expect(result.current.turnNumber).toBe(1);
  });

  it("returns to the same question when the recording cannot be sent", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    act(() => result.current.begin());
    act(() => result.current.submit());
    act(() => result.current.abandon());

    expect(result.current.phase).toBe("reading");
    expect(result.current.turnNumber).toBe(1);
    expect(result.current.current?.text).toBe("First question");
  });

  it("returns to the same question when recording stops unexpectedly", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    act(() => result.current.begin());
    act(() => result.current.halt());

    expect(result.current.phase).toBe("reading");
    expect(result.current.turnNumber).toBe(1);
    expect(result.current.current?.text).toBe("First question");
  });

  it("is already complete when there are no questions", () => {
    const { result } = renderHook(() => useInterviewTurn([]));

    expect(result.current.phase).toBe("complete");
    expect(result.current.total).toBe(0);
    expect(result.current.current).toBeUndefined();
  });
});
