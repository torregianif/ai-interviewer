import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { InterviewBriefing } from "./InterviewBriefing";

const noop = () => undefined;

const steps = [
  "One question at a time.",
  "The interviewer asks each question out loud. Recording starts after the question.",
  "Press Done, or the time limit ends the answer.",
  "You get one take, up to 60 seconds.",
];

describe("InterviewBriefing", () => {
  it("lists the four steps, each with an icon", () => {
    render(<InterviewBriefing answerTimeSeconds={60} pending={false} error={null} onStart={noop} />);

    const items = screen.getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual(steps);
    for (const item of items) {
      expect(item.querySelectorAll("svg")).toHaveLength(1);
    }
  });

  it("uses the singular when the answer lasts one second", () => {
    render(<InterviewBriefing answerTimeSeconds={1} pending={false} error={null} onStart={noop} />);

    expect(screen.getByText("You get one take, up to 1 second.")).toBeTruthy();
  });
});
