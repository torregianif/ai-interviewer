import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAnswerTimer } from "./use-answer-timer";

afterEach(() => {
  vi.useRealTimers();
});

describe("useAnswerTimer", () => {
  it("counts down and fires once at zero", () => {
    vi.useFakeTimers();
    const onElapsed = vi.fn();
    const { result } = renderHook(() => useAnswerTimer(3, true, onElapsed));

    expect(result.current).toBe(3);
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(result.current).toBe(2);
    expect(onElapsed).not.toHaveBeenCalled();

    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(result.current).toBe(0);
    expect(onElapsed).toHaveBeenCalledOnce();
  });

  it("does not run while inactive and resets when it stops", () => {
    vi.useFakeTimers();
    const onElapsed = vi.fn();
    const { result, rerender } = renderHook(
      ({ active }: { active: boolean }) => useAnswerTimer(4, active, onElapsed),
      { initialProps: { active: false } },
    );

    act(() => {
      vi.advanceTimersByTime(4000);
    });
    expect(onElapsed).not.toHaveBeenCalled();
    expect(result.current).toBe(4);

    rerender({ active: true });
    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(result.current).toBe(3);

    rerender({ active: false });
    expect(result.current).toBe(4);
  });

  it("resets the moment the duration changes", () => {
    vi.useFakeTimers();
    const onElapsed = vi.fn();
    const { result, rerender } = renderHook(
      ({ seconds }: { seconds: number }) => useAnswerTimer(seconds, true, onElapsed),
      { initialProps: { seconds: 60 } },
    );

    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(result.current).toBe(55);

    rerender({ seconds: 3 });
    expect(result.current).toBe(3);
    expect(onElapsed).not.toHaveBeenCalled();
  });
});
