import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { AxiosError, AxiosHeaders, type AxiosRequestConfig } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { CreateInterviewResponse } from "../api/generated/models";
import { customInstance } from "../api/mutator/custom-instance";
import { StartInterviewPage } from "./StartInterviewPage";

vi.mock("../api/mutator/custom-instance", () => ({
  customInstance: vi.fn(),
}));

const request = vi.mocked(customInstance);

type Deferred<T> = {
  promise: Promise<T>;
  resolve: (value: T) => void;
  reject: (reason: unknown) => void;
};

function deferred<T>(): Deferred<T> {
  let resolve: (value: T) => void = () => undefined;
  let reject: (reason: unknown) => void = () => undefined;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <StartInterviewPage />
    </QueryClientProvider>,
  );
}

function holdCreate() {
  const created = deferred<CreateInterviewResponse>();
  request.mockImplementation((config: AxiosRequestConfig) => {
    if (config.url === "/roles") return Promise.resolve({ items: [] });
    return created.promise;
  });
  return created;
}

function fillCustomRole() {
  fireEvent.click(screen.getByRole("radio", { name: /Custom role/ }));
  fireEvent.change(screen.getByLabelText("First name"), { target: { value: "Ada" } });
  fireEvent.change(screen.getByLabelText("Last name"), { target: { value: "Lovelace" } });
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "ada@example.com" } });
  fireEvent.change(screen.getByLabelText("Job title"), { target: { value: "Plumber" } });
  fireEvent.change(screen.getByLabelText("Skills"), { target: { value: "leak detection" } });
  fireEvent.click(screen.getByRole("button", { name: "Start interview" }));
}

function apiError(detail: string): AxiosError {
  const error = new AxiosError("Request failed");
  error.response = {
    data: { detail, errorCode: "QUESTION_GENERATION_FAILED", retryable: true },
    status: 503,
    statusText: "",
    headers: {},
    config: { headers: new AxiosHeaders() },
  };
  return error;
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("StartInterviewPage", () => {
  it("renders reviewer links to dashboard and metrics", () => {
    holdCreate();
    renderPage();

    expect(screen.getByRole("link", { name: "Reviewer dashboard" }).getAttribute("href")).toBe(
      "/dashboard",
    );
    expect(screen.getByRole("link", { name: "Metrics" }).getAttribute("href")).toBe("/metrics");
  });

  it("posts the form and disables the button while it waits", async () => {
    holdCreate();
    renderPage();
    fillCustomRole();

    const pendingButton = await screen.findByRole("button", { name: "Starting…" });
    expect((pendingButton as HTMLButtonElement).disabled).toBe(true);
    expect(request).toHaveBeenCalledWith(
      expect.objectContaining({
        url: "/interviews",
        method: "POST",
        data: {
          firstName: "Ada",
          lastName: "Lovelace",
          email: "ada@example.com",
          customRole: "Plumber",
          skills: ["leak detection"],
        },
      }),
      undefined,
    );
  });

  it("keeps the entered values when creation fails", async () => {
    const created = holdCreate();
    renderPage();
    fillCustomRole();
    await screen.findByRole("button", { name: "Starting…" });

    const detail = "Questions for this role could not be generated. Try again.";
    created.reject(apiError(detail));

    expect(await screen.findByRole("alert")).toHaveProperty("textContent", detail);
    expect(screen.getByLabelText("First name")).toHaveProperty("value", "Ada");
    expect(screen.getByLabelText("Job title")).toHaveProperty("value", "Plumber");
    expect(screen.getByRole("button", { name: "Remove leak detection" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Start your interview" })).toBeTruthy();
  });

  it("opens the interview room when creation succeeds", async () => {
    const created = holdCreate();
    renderPage();
    fillCustomRole();
    await screen.findByRole("button", { name: "Starting…" });

    created.resolve({
      id: "interview-1",
      candidateId: "candidate-1",
      answerTimeSeconds: 60,
      maxFollowUps: 1,
      questions: [
        { id: "q2", audioUrl: "/interviews/interview-1/audio/questions/q2", position: 2, text: "How do you test a repair?" },
        { id: "q1", audioUrl: "/interviews/interview-1/audio/questions/q1", position: 1, text: "Tell me about a leak you fixed." },
      ],
    });

    expect(await screen.findByRole("heading", { name: "How this interview works" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Start interview" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Tell me about a leak you fixed." })).toBeNull();
    expect(screen.queryByRole("heading", { name: "How do you test a repair?" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Start your interview" })).toBeNull();
  });
});
