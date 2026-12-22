import { describe, expect, it } from "vitest";
import { aggregateInterviewMetrics, slowestInterviewRows } from "./aggregate";
import { evaluationFixture, interviewMetricsFixture, totalsFixture } from "./fixtures";

describe("aggregateInterviewMetrics", () => {
  it("sums latency and keeps complete token totals", () => {
    const first = interviewMetricsFixture();
    const second = interviewMetricsFixture({
      interviewId: "interview-2",
      totals: totalsFixture({
        evaluationLatencyMs: 800,
        averageEvaluationLatencyMs: 800,
        inputTokens: 50,
        outputTokens: 10,
        totalTokens: 60,
        observedTokens: 60,
      }),
      answers: [
        {
          questionId: "question-2",
          clientTurnId: "turn-key-2",
          turnId: "turn-2",
          totals: totalsFixture(),
          evaluations: [evaluationFixture({ evaluationId: "eval-2", status: "provider_failed" })],
        },
      ],
    });

    const totals = aggregateInterviewMetrics([first, second]);
    expect(totals.evaluations).toBe(2);
    expect(totals.evaluationLatencyMs).toBe(2000);
    expect(totals.averageEvaluationLatencyMs).toBe(1000);
    expect(totals.totalTokens).toBe(200);
    expect(totals.statusCounts.succeeded).toBe(1);
    expect(totals.statusCounts.provider_failed).toBe(1);
    expect(totals.succeededEvaluations).toBe(1);
  });

  it("marks token totals incomplete when any interview is missing them", () => {
    const complete = interviewMetricsFixture();
    const incomplete = interviewMetricsFixture({
      interviewId: "interview-2",
      totals: totalsFixture({
        inputTokens: null,
        outputTokens: null,
        totalTokens: null,
        observedTokens: 20,
        attemptsWithTokenTotals: 0,
      }),
    });

    const totals = aggregateInterviewMetrics([complete, incomplete]);
    expect(totals.totalTokens).toBeNull();
    expect(totals.observedTokens).toBe(160);
  });
});

describe("slowestInterviewRows", () => {
  it("returns the five slowest interviews by average latency", () => {
    const rows = [800, 4000, 1200, 9000, 500, 3000, 0].map((latency, index) => ({
      interview: {
        id: `interview-${index}`,
        candidateName: `Candidate ${index}`,
        roleName: "Data Scientist",
        interviewDate: "2026-12-02T22:00:00Z",
        status: "completed",
        evaluation: 70,
      },
      metrics: interviewMetricsFixture({
        interviewId: `interview-${index}`,
        totals: totalsFixture({
          evaluations: latency === 0 ? 0 : 1,
          averageEvaluationLatencyMs: latency === 0 ? null : latency,
          evaluationLatencyMs: latency,
        }),
      }),
      succeededEvaluations: latency === 0 ? 0 : 1,
      failureCount: 0,
    }));

    expect(slowestInterviewRows(rows).map((row) => row.interview.id)).toEqual([
      "interview-3",
      "interview-1",
      "interview-5",
      "interview-2",
      "interview-0",
    ]);
  });
});
