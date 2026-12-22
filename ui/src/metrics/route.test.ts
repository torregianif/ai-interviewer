import { describe, expect, it } from "vitest";
import { metricsInterviewPath, parseMetricsRoute } from "./route";

describe("parseMetricsRoute", () => {
  it("reads the overview and interview paths", () => {
    expect(parseMetricsRoute("/metrics")).toEqual({ kind: "overview" });
    expect(parseMetricsRoute("/metrics/")).toEqual({ kind: "overview" });
    expect(parseMetricsRoute("/metrics/abc")).toEqual({
      kind: "interview",
      interviewId: "abc",
    });
  });

  it("leaves other paths unmatched", () => {
    expect(parseMetricsRoute("/")).toEqual({ kind: "other" });
    expect(parseMetricsRoute("/dashboard")).toEqual({ kind: "other" });
    expect(parseMetricsRoute("/metrics/abc/extra")).toEqual({ kind: "other" });
  });

  it("builds an interview href", () => {
    expect(metricsInterviewPath("abc")).toBe("/metrics/abc");
  });
});
