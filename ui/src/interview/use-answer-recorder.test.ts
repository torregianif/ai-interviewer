import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MICROPHONE_ERROR, useAnswerRecorder } from "./use-answer-recorder";

class FakeMediaRecorder {
  state: RecordingState = "inactive";
  mimeType = "audio/webm";
  private listeners: Record<string, Array<(event: Event) => void>> = {};

  constructor(readonly stream: MediaStream) {}

  addEventListener(type: string, listener: (event: Event) => void) {
    this.listeners[type] ??= [];
    this.listeners[type].push(listener);
  }

  start() {
    this.state = "recording";
  }

  stop() {
    this.state = "inactive";
    const dataEvent = new Event("dataavailable");
    Object.defineProperty(dataEvent, "data", {
      value: new Blob(["clip"], { type: "audio/webm" }),
    });
    this.listeners.dataavailable?.forEach((listener) => listener(dataEvent));
    this.listeners.stop?.forEach((listener) => listener(new Event("stop")));
  }
}

describe("useAnswerRecorder", () => {
  const getUserMedia = vi.fn();
  const stopTrack = vi.fn();

  beforeEach(() => {
    stopTrack.mockReset();
    getUserMedia.mockReset();
    getUserMedia.mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] });
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: { getUserMedia },
    });
    vi.stubGlobal("MediaRecorder", FakeMediaRecorder);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("keeps a clip in memory and releases the microphone on stop", async () => {
    const { result } = renderHook(() => useAnswerRecorder());

    await act(async () => {
      await expect(result.current.start()).resolves.toBe(true);
    });
    expect(result.current.recording).toBe(true);
    expect(result.current.error).toBeNull();

    act(() => result.current.stop());

    expect(result.current.recording).toBe(false);
    expect(result.current.clip).toBeInstanceOf(Blob);
    expect(result.current.clip?.size).toBeGreaterThan(0);
    expect(stopTrack).toHaveBeenCalledOnce();
  });

  it("stays idle and reports an error when the microphone is denied", async () => {
    getUserMedia.mockRejectedValue(new Error("denied"));
    const { result } = renderHook(() => useAnswerRecorder());

    await act(async () => {
      await expect(result.current.start()).resolves.toBe(false);
    });

    expect(result.current.recording).toBe(false);
    expect(result.current.clip).toBeNull();
    expect(result.current.error).toBe(MICROPHONE_ERROR);
  });
});
