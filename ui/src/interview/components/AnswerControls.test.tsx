import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { AnswerControls } from "./AnswerControls";

const noop = () => undefined;

afterEach(() => {
  cleanup();
});

describe("AnswerControls", () => {
  it("shows the spoken-question wait without a done button", () => {
    render(
      <AnswerControls
        phase="reading"
        remainingSeconds={3}
        error={null}
        stream={null}
        speechStatus="playing"
        onDone={noop}
        onRetry={noop}
      />,
    );

    expect(screen.getByText("The interviewer is asking the question")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
    expect(screen.queryByRole("img", { name: "Microphone level" })).toBeNull();
  });

  it("asks the candidate to play the question when autoplay is blocked", () => {
    render(
      <AnswerControls
        phase="reading"
        remainingSeconds={0}
        error={null}
        stream={null}
        speechStatus="blocked"
        onDone={noop}
        onRetry={noop}
        onPlayQuestion={noop}
      />,
    );

    expect(screen.getByText("Press play to hear the question.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Play question" })).toBeTruthy();
  });

  it("shows the answer clock, the bands, and Done while recording", () => {
    render(
      <AnswerControls
        phase="recording"
        remainingSeconds={45}
        error={null}
        stream={{} as MediaStream}
        onDone={noop}
        onRetry={noop}
      />,
    );

    expect(screen.getByText("0:45")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Done" })).toBeTruthy();
    expect(screen.getByRole("img", { name: "Microphone level" }).childElementCount).toBe(12);
  });

  it("offers a retry when recording could not start", () => {
    render(
      <AnswerControls
        phase="reading"
        remainingSeconds={0}
        error="Allow microphone access to record your answer."
        stream={null}
        onDone={noop}
        onRetry={noop}
      />,
    );

    expect(screen.getByRole("alert")).toHaveProperty(
      "textContent",
      "Allow microphone access to record your answer.",
    );
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.queryByText("Recording starts after the question")).toBeNull();
  });

  it("shows a sending state without Done while the answer is uploaded", () => {
    render(
      <AnswerControls
        phase="submitting"
        remainingSeconds={12}
        error={null}
        stream={null}
        onDone={noop}
        onRetry={noop}
      />,
    );

    expect(screen.getByText("Sending your answer…")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
    expect(screen.queryByText("0:12")).toBeNull();
  });

  it("offers a retry only when sending the answer can be tried again", () => {
    const { rerender } = render(
      <AnswerControls
        phase="submit-error"
        remainingSeconds={0}
        error="Could not send your answer. Try again."
        stream={null}
        retryable
        onDone={noop}
        onRetry={noop}
      />,
    );

    expect(screen.getByRole("alert")).toHaveProperty("textContent", "Could not send your answer. Try again.");
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();

    rerender(
      <AnswerControls
        phase="submit-error"
        remainingSeconds={0}
        error="This is not the current question."
        stream={null}
        onDone={noop}
        onRetry={noop}
      />,
    );

    expect(screen.getByRole("alert")).toHaveProperty("textContent", "This is not the current question.");
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });
});
