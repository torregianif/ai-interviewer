import { describe, expect, it } from "vitest";
import { dashboardDetailPath, parseDashboardRoute } from "./route";

describe("parseDashboardRoute", () => {
  it("reads the list and detail paths", () => {
    expect(parseDashboardRoute("/dashboard")).toEqual({ kind: "list" });
    expect(parseDashboardRoute("/dashboard/")).toEqual({ kind: "list" });
    expect(parseDashboardRoute("/dashboard/abc")).toEqual({
      kind: "detail",
      interviewId: "abc",
    });
  });

  it("leaves other paths to the candidate flow", () => {
    expect(parseDashboardRoute("/")).toEqual({ kind: "other" });
    expect(parseDashboardRoute("/dashboard/abc/extra")).toEqual({ kind: "other" });
  });

  it("builds a detail href", () => {
    expect(dashboardDetailPath("abc")).toBe("/dashboard/abc");
  });
});
