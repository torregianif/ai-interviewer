import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";
import { customInstance } from "../api/mutator/custom-instance";
import { evaluationDetailFixture, interviewMetricsFixture } from "./fixtures";
import { InterviewMetricsPage } from "./InterviewMetricsPage";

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
      <InterviewMetricsPage interviewId={interviewId} />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  request.mockReset();
});

describe("InterviewMetricsPage", () => {
  it("renders interview totals and opens attempt detail", async () => {
    request.mockImplementation(async (config) => {
      if (config.url === "/interviews/interview-1") {
        return {
          id: "interview-1",
          candidateName: "Ada Lovelace",
          email: "ada@example.com",
          roleName: "Data Scientist",
          interviewDate: "2026-12-02T22:00:00Z",
          status: "completed",
          evaluation: null,
          questions: [],
        };
      }
      if (config.url === "/interviews/interview-1/metrics") {
        return interviewMetricsFixture();
      }
      if (config.url === "/interviews/interview-1/metrics/evaluations/eval-1") {
        return evaluationDetailFixture();
      }
      throw new Error(`Unexpected url ${config.url}`);
    });

    renderPage();

    expect(await screen.findByRole("heading", { name: "Ada Lovelace" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "View interview" }).getAttribute("href")).toBe(
      "/dashboard/interview-1",
    );
    expect(screen.getByText("Recorded")).toBeTruthy();
    fireEvent.click(screen.getByRole("button"));
    expect(await screen.findByRole("heading", { name: "Attempt detail" })).toBeTruthy();
    expect(await screen.findByText("qwen2.5:3b")).toBeTruthy();
    expect(screen.getByText("Prompt composition")).toBeTruthy();
    expect(screen.getByText(/prompt estimate difference/)).toBeTruthy();
  });

  it("shows an error state", async () => {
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
      "Could not load interview metrics.",
    );
  });
});
