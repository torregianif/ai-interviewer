import { renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { clearInterviewerAudioCache } from "./fetch-interviewer-audio";
import { useInterviewerAudio } from "./use-interviewer-audio";

afterEach(() => {
  clearInterviewerAudioCache();
  vi.unstubAllGlobals();
});

describe("useInterviewerAudio", () => {
  it("loads the resolved interviewer WAV", async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      arrayBuffer: async () => new ArrayBuffer(8),
    }));
    vi.stubGlobal("fetch", fetchMock);

    const { result } = renderHook(() =>
      useInterviewerAudio({
        audioUrl: "/interviews/abc/audio/questions/q1",
        enabled: true,
      }),
    );

    await waitFor(() => expect(result.current.wav).toBeInstanceOf(ArrayBuffer));
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/interviews/abc/audio/questions/q1");
    expect(result.current.status).toBe("loading");
  });

  it("surfaces a retryable error when the WAV cannot be loaded", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        arrayBuffer: async () => new ArrayBuffer(0),
      })),
    );

    const { result } = renderHook(() =>
      useInterviewerAudio({
        audioUrl: "/interviews/abc/audio/questions/q1",
        enabled: true,
      }),
    );

    await waitFor(() => expect(result.current.status).toBe("error"));
    expect(result.current.error).toBe("Could not load the interviewer's voice. Try again.");
  });
});
