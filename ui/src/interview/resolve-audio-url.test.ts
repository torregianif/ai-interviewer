import { describe, expect, it } from "vitest";
import { resolveAudioUrl } from "./resolve-audio-url";

describe("resolveAudioUrl", () => {
  it("prefixes a path-only audio URL with the API origin", () => {
    expect(resolveAudioUrl("/interviews/abc/audio/questions/q1", "http://localhost:8000")).toBe(
      "http://localhost:8000/interviews/abc/audio/questions/q1",
    );
  });

  it("keeps an absolute audio URL", () => {
    expect(resolveAudioUrl("http://localhost:8000/interviews/abc/audio/turns/t1")).toBe(
      "http://localhost:8000/interviews/abc/audio/turns/t1",
    );
  });
});
