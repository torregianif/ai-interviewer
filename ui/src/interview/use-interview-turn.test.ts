import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { InterviewQuestion } from "./types";
import { useInterviewTurn } from "./use-interview-turn";

const questions: InterviewQuestion[] = [
  { id: "second", position: 2, text: "Second question" },
  { id: "first", position: 1, text: "First question" },
];

describe("useInterviewTurn", () => {
  it("starts on the earliest question, ready to be read", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    expect(result.current.phase).toBe("reading");
    expect(result.current.turnNumber).toBe(1);
    expect(result.current.total).toBe(2);
    expect(result.current.current?.text).toBe("First question");
  });

  it("ignores finish until recording has started", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    act(() => result.current.finish());

    expect(result.current.phase).toBe("reading");
    expect(result.current.current?.text).toBe("First question");
  });

  it("advances one question when the take finishes and ends after the last", () => {
    const { result } = renderHook(() => useInterviewTurn(questions));

    act(() => result.current.begin());
    act(() => result.current.finish());

    expect(result.current.phase).toBe("reading");
    expect(result.current.turnNumber).toBe(2);
    expect(result.current.current?.text).toBe("Second question");

    act(() => result.current.begin());
    act(() => result.current.finish());

    expect(result.current.phase).toBe("complete");
    expect(result.current.current).toBeUndefined();

    act(() => result.current.begin());
    expect(result.current.phase).toBe("complete");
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
