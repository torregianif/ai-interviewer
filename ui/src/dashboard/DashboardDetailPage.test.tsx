import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";
import { customInstance } from "../api/mutator/custom-instance";
import { DashboardDetailPage } from "./DashboardDetailPage";

vi.mock("../api/mutator/custom-instance", () => ({
  customInstance: vi.fn(),
}));

const request = vi.mocked(customInstance);

function renderPage(interviewId = "interview-1") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <DashboardDetailPage interviewId={interviewId} />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  request.mockReset();
});

describe("DashboardDetailPage", () => {
  it("renders candidate details, scores, and transcripts", async () => {
    request.mockResolvedValue({
      id: "interview-1",
      candidateName: "Ada Lovelace",
      email: "ada@example.com",
      roleName: "Data Scientist",
      interviewDate: "2026-12-02T22:00:00Z",
      status: "completed",
      evaluation: {
        score: 72,
        summary: "Strong interview.",
        model: "judge",
        promptVersion: "v1",
      },
      questions: [
        {
          id: "question-1",
          position: 1,
          text: "What is a hash map?",
          audioUrl: "/audio",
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
            {
              id: "turn-3",
              sequence: 3,
              speaker: "candidate",
              kind: "follow_up_answer",
              transcript: "",
              audioUrl: null,
            },
          ],
        },
      ],
    });

    renderPage();

    expect(await screen.findByRole("heading", { name: "Ada Lovelace" })).toBeTruthy();
    expect(screen.getByText("Strong interview.")).toBeTruthy();
    expect(screen.getByText("What is a hash map?")).toBeTruthy();
    expect(screen.getByText("A hash map stores values by key.")).toBeTruthy();
    expect(screen.getByText("No transcript stored.")).toBeTruthy();
    expect(screen.queryByText("Can you give an example?")).toBeNull();
    const apiBase = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
    const player = screen.getByLabelText("Play answer");
    expect(player.tagName).toBe("AUDIO");
    expect(player.getAttribute("src")).toBe(
      `${apiBase}/interviews/interview-1/turns/turn-1/audio`,
    );
    expect(screen.getAllByLabelText("Play answer")).toHaveLength(1);
    expect(screen.getByRole("link", { name: "Back to interviews" }).getAttribute("href")).toBe(
      "/dashboard",
    );
    expect(screen.getByRole("link", { name: "View metrics" }).getAttribute("href")).toBe(
      "/metrics/interview-1",
    );

    const printSpy = vi.spyOn(window, "print").mockImplementation(() => undefined);
    fireEvent.click(screen.getByRole("button", { name: "Print / PDF" }));
    expect(printSpy).toHaveBeenCalledTimes(1);
    printSpy.mockRestore();

    expect(screen.getByRole("button", { name: "Export Markdown" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Export JSON" })).toBeTruthy();
  });

  it("shows an error when the interview is missing", async () => {
    request.mockRejectedValue(
      new AxiosError("missing", "ERR", undefined, undefined, {
        data: { errorCode: "INTERVIEW_NOT_FOUND" },
        status: 404,
        statusText: "Not Found",
        headers: {},
        config: { headers: new AxiosHeaders() },
      }),
    );
    renderPage("missing");
    expect(await screen.findByRole("alert")).toHaveProperty(
      "textContent",
      "Could not load this interview.",
    );
  });
});
