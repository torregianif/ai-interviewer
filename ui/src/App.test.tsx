import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

vi.mock("./start-interview/StartInterviewPage", () => ({
  StartInterviewPage: () => <h1>Start your interview</h1>,
}));

vi.mock("./dashboard/DashboardListPage", () => ({
  DashboardListPage: () => <h1>Interviews</h1>,
}));

vi.mock("./dashboard/DashboardDetailPage", () => ({
  DashboardDetailPage: ({ interviewId }: { interviewId: string }) => (
    <h1>Interview {interviewId}</h1>
  ),
}));

vi.mock("./metrics/MetricsOverviewPage", () => ({
  MetricsOverviewPage: () => <h1>Evaluation metrics</h1>,
}));

vi.mock("./metrics/InterviewMetricsPage", () => ({
  InterviewMetricsPage: ({ interviewId }: { interviewId: string }) => (
    <h1>Interview metrics {interviewId}</h1>
  ),
}));

function renderApp(pathname: string) {
  window.history.pushState({}, "", pathname);
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  window.history.pushState({}, "", "/");
});

describe("App", () => {
  it("keeps the candidate start page on /", () => {
    renderApp("/");
    expect(screen.getByRole("heading", { name: "Start your interview" })).toBeTruthy();
  });

  it("shows the dashboard list on /dashboard", () => {
    renderApp("/dashboard");
    expect(screen.getByRole("heading", { name: "Interviews" })).toBeTruthy();
  });

  it("shows one interview on /dashboard/:interviewId", () => {
    renderApp("/dashboard/interview-1");
    expect(screen.getByRole("heading", { name: "Interview interview-1" })).toBeTruthy();
  });

  it("shows the metrics overview on /metrics", () => {
    renderApp("/metrics");
    expect(screen.getByRole("heading", { name: "Evaluation metrics" })).toBeTruthy();
  });

  it("shows interview metrics on /metrics/:interviewId", () => {
    renderApp("/metrics/interview-1");
    expect(screen.getByRole("heading", { name: "Interview metrics interview-1" })).toBeTruthy();
  });
});
