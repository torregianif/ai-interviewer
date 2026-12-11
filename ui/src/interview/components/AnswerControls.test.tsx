import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AnswerControls } from "./AnswerControls";

const noop = () => undefined;

describe("AnswerControls", () => {
  it("shows the read beat without a done button", () => {
    render(
      <AnswerControls
        phase="reading"
        remainingSeconds={3}
        error={null}
        stream={null}
        onDone={noop}
        onRetry={noop}
      />,
    );

    expect(screen.getByText("Recording starts in 3")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Done" })).toBeNull();
    expect(screen.queryByRole("img", { name: "Microphone level" })).toBeNull();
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
    expect(screen.queryByText("Recording starts in 0")).toBeNull();
  });
});
