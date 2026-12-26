import { describe, expect, it } from "vitest";
import type { InterviewDetailResponse } from "../api/generated/models";
import {
  buildInterviewJsonReport,
  buildInterviewMarkdownReport,
  buildInterviewReportFilename,
} from "./export-report";

function makeInterview(
  overrides: Partial<InterviewDetailResponse> = {},
): InterviewDetailResponse {
  return {
    id: "interview-1",
    candidateName: "Ada Lovelace",
    email: "ada@example.com",
    roleName: "Data Scientist",
    interviewDate: "2026-12-02T22:00:00Z",
    status: "completed",
    evaluation: {
      score: 72,
      summary: "Strong interview.",
      model: "qwen2.5:3b",
      promptVersion: "v1",
    },
    questions: [
      {
        id: "q-1",
        position: 1,
        text: "What is a hash map?",
        audioUrl: "/audio/q-1",
        evaluation: { score: 2, summary: "Clear answer." },
        turns: [
          {
            id: "turn-1",
            sequence: 1,
            speaker: "candidate",
            kind: "answer",
            transcript: "A hash map stores values by key.",
            audioUrl: "/interviews/interview-1/turns/turn-1/audio",
          },
          {
            id: "turn-2",
            sequence: 2,
            speaker: "interviewer",
            kind: "follow_up_question",
            transcript: "Can you give an example?",
            audioUrl: null,
          },
        ],
      },
    ],
    ...overrides,
  };
}

describe("export-report", () => {
  it("builds a slugified report filename", () => {
    expect(buildInterviewReportFilename(makeInterview(), "md")).toBe(
      "ada-lovelace-data-scientist-2026-12-02.md",
    );
    expect(
      buildInterviewReportFilename(
        makeInterview({ candidateName: "José García", roleName: "C++ / Backend" }),
        "json",
      ),
    ).toBe("jose-garcia-c-backend-2026-12-02.json");
  });

  it("renders a markdown report with candidate metadata, scores, and candidate transcripts only", () => {
    const markdown = buildInterviewMarkdownReport(makeInterview());
    expect(markdown).toContain("# Interview Report: Ada Lovelace");
    expect(markdown).toContain("- **Email:** ada@example.com");
    expect(markdown).toContain("- **Overall Score:** 72 / 100");
    expect(markdown).toContain("## Overall Summary\n\nStrong interview.");
    expect(markdown).toContain("### Question 1: What is a hash map?");
    expect(markdown).toContain("- **Score:** 2 / 2");
    expect(markdown).toContain("A hash map stores values by key.");
    expect(markdown).not.toContain("Can you give an example?");
  });

  it("serializes formatted JSON", () => {
    const interview = makeInterview();
    expect(JSON.parse(buildInterviewJsonReport(interview))).toEqual(interview);
  });
});
