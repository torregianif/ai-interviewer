import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";
import { customInstance } from "../api/mutator/custom-instance";
import { interviewMetricsFixture } from "./fixtures";
import { MetricsOverviewPage } from "./MetricsOverviewPage";

vi.mock("../api/mutator/custom-instance", () => ({
  customInstance: vi.fn(),
}));

const request = vi.mocked(customInstance);

function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MetricsOverviewPage />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  request.mockReset();
});

describe("MetricsOverviewPage", () => {
  it("renders accuracy, interview metrics, and a drill-down link", async () => {
    request.mockImplementation(async (config) => {
      if (config.url === "/metrics") {
        return { latency_ms: 0, cost_usd: 0, accuracy: { matched: 12, total: 15 } };
      }
      if (config.url === "/interviews") {
        return {
          items: [
            {
              id: "interview-1",
              candidateName: "Ada Lovelace",
              roleName: "Data Scientist",
              interviewDate: "2026-12-02T22:00:00Z",
              status: "completed",
              evaluation: 72,
            },
          ],
        };
      }
      if (config.url === "/interviews/interview-1/metrics") {
        return interviewMetricsFixture();
      }
      throw new Error(`Unexpected url ${config.url}`);
    });

    renderPage();

    expect(await screen.findByText("80%")).toBeTruthy();
    expect(screen.getByText("12 / 15 labeled answers matched")).toBeTruthy();
    const links = screen.getAllByRole("link", { name: "Ada Lovelace" });
    expect(links[0]?.getAttribute("href")).toBe("/metrics/interview-1");
    expect(screen.getByRole("link", { name: "Metrics" }).getAttribute("aria-current")).toBe("page");
  });

  it("shows an empty state", async () => {
    request.mockImplementation(async (config) => {
      if (config.url === "/metrics") {
        return { latency_ms: 0, cost_usd: 0, accuracy: { matched: 12, total: 15 } };
      }
      if (config.url === "/interviews") {
        return { items: [] };
      }
      throw new Error(`Unexpected url ${config.url}`);
    });

    renderPage();
    expect(await screen.findByText("No interviews yet.")).toBeTruthy();
  });

  it("shows an error state", async () => {
    request.mockRejectedValue(
      new AxiosError("fail", "ERR", undefined, undefined, {
        data: {},
        status: 500,
        statusText: "Error",
        headers: {},
        config: { headers: new AxiosHeaders() },
      }),
    );
    renderPage();
    expect(await screen.findByRole("alert")).toHaveProperty(
      "textContent",
      "Could not load metrics.",
    );
  });
});
