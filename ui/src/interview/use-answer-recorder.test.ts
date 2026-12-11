import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MICROPHONE_ERROR, RECORDING_STOPPED, useAnswerRecorder } from "./use-answer-recorder";

class FakeMediaRecorder {
  state: RecordingState = "inactive";
  mimeType = "audio/webm";
  private listeners: Record<string, Array<(event: Event) => void>> = {};

  constructor(readonly stream: MediaStream) {
    FakeMediaRecorder.latest = this;
  }

  static latest: FakeMediaRecorder | null = null;
  static throwOnStop = false;

  addEventListener(type: string, listener: (event: Event) => void) {
    this.listeners[type] ??= [];
    this.listeners[type].push(listener);
  }

  start() {
    this.state = "recording";
  }

  stop() {
    if (FakeMediaRecorder.throwOnStop) {
      throw new DOMException("The MediaRecorder's state is not recording.", "InvalidStateError");
    }
    this.state = "inactive";
    this.emit("dataavailable", new Blob(["clip"], { type: "audio/webm" }));
    this.emit("stop");
  }

  emit(type: string, data?: Blob) {
    if (type === "stop" || type === "error") this.state = "inactive";
    const event = new Event(type);
    if (data) Object.defineProperty(event, "data", { value: data });
    this.listeners[type]?.forEach((listener) => listener(event));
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
    FakeMediaRecorder.throwOnStop = false;
    FakeMediaRecorder.latest = null;
    vi.unstubAllGlobals();
  });

  it("keeps a clip in memory and releases the microphone on stop", async () => {
    const { result } = renderHook(() => useAnswerRecorder());

    await act(async () => {
      await expect(result.current.start()).resolves.toBe(true);
    });
    expect(result.current.recording).toBe(true);
    expect(result.current.error).toBeNull();

    const saved = await act(async () => result.current.stop());

    expect(saved).toBeInstanceOf(Blob);
    expect(saved?.size).toBeGreaterThan(0);
    expect(result.current.recording).toBe(false);
    expect(result.current.clip).toBe(saved);
    expect(stopTrack).toHaveBeenCalledOnce();
  });

  it("returns no clip when MediaRecorder.stop throws", async () => {
    FakeMediaRecorder.throwOnStop = true;
    const { result } = renderHook(() => useAnswerRecorder());

    await act(async () => {
      await result.current.start();
    });
    const saved = await act(async () => result.current.stop());

    expect(saved).toBeNull();
    expect(result.current.clip).toBeNull();
    expect(result.current.recording).toBe(false);
    expect(result.current.error).toBe(RECORDING_STOPPED);
    expect(stopTrack).toHaveBeenCalled();
  });

  it("reports an unexpected stop and keeps no clip", async () => {
    const { result } = renderHook(() => useAnswerRecorder());

    await act(async () => {
      await result.current.start();
    });

    act(() => {
      FakeMediaRecorder.latest?.emit("error");
      FakeMediaRecorder.latest?.emit("stop");
    });

    expect(result.current.recording).toBe(false);
    expect(result.current.clip).toBeNull();
    expect(result.current.error).toBe(RECORDING_STOPPED);
    expect(stopTrack).toHaveBeenCalled();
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
