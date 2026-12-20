import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";
import { customInstance } from "../api/mutator/custom-instance";
import { DashboardListPage } from "./DashboardListPage";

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
      <DashboardListPage />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  request.mockReset();
});

describe("DashboardListPage", () => {
  it("renders interview rows", async () => {
    request.mockResolvedValue({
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
    });

    renderPage();

    const link = await screen.findByRole("link", { name: "Ada Lovelace" });
    expect(link.getAttribute("href")).toBe("/dashboard/interview-1");
    expect(screen.getByText("Data Scientist")).toBeTruthy();
    expect(screen.getByText("72 / 100")).toBeTruthy();
  });

  it("shows an empty state", async () => {
    request.mockResolvedValue({ items: [] });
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
      "Could not load interviews.",
    );
  });
});
