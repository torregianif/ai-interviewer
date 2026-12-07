import { describe, expect, it } from "vitest";
import type { StartInterviewValues } from "./types";
import { SKILL_MAX_COUNT, commitSkillDraft, validate } from "./utils";

function values(overrides: Partial<StartInterviewValues> = {}): StartInterviewValues {
  return {
    firstName: "Ada",
    lastName: "Lovelace",
    email: "ada@example.com",
    roleMode: "predefined",
    roleId: "data-scientist",
    customRole: "",
    skills: [],
    skillDraft: "",
    ...overrides,
  };
}

describe("validate", () => {
  it("returns a predefined role payload", () => {
    const result = validate(values({ firstName: " Ada " }));

    expect(result).toEqual({
      ok: true,
      payload: {
        firstName: "Ada",
        lastName: "Lovelace",
        email: "ada@example.com",
        roleId: "data-scientist",
      },
    });
  });

  it("returns a custom role payload with skills", () => {
    const result = validate(
      values({
        roleMode: "custom",
        roleId: "",
        customRole: " Plumber ",
        skills: ["leak detection", "pipe repair"],
      }),
    );

    expect(result).toEqual({
      ok: true,
      payload: {
        firstName: "Ada",
        lastName: "Lovelace",
        email: "ada@example.com",
        customRole: "Plumber",
        skills: ["leak detection", "pipe repair"],
      },
    });
  });

  it("allows a custom role with no skills", () => {
    const result = validate(values({ roleMode: "custom", roleId: "", customRole: "Plumber" }));

    expect(result).toEqual({
      ok: true,
      payload: {
        firstName: "Ada",
        lastName: "Lovelace",
        email: "ada@example.com",
        customRole: "Plumber",
        skills: [],
      },
    });
  });

  it("reports empty names, a bad email, and a missing role", () => {
    const result = validate(
      values({
        firstName: " ",
        lastName: "",
        email: "ada-at-example",
        roleId: "",
      }),
    );

    expect(result).toEqual({
      ok: false,
      errors: {
        firstName: "Enter your first name.",
        lastName: "Enter your last name.",
        email: "Enter a valid email.",
        roleId: "Choose a role.",
      },
    });
  });

  it("rejects a skill past the limit", () => {
    const skills = Array.from({ length: SKILL_MAX_COUNT }, (_, index) => `skill ${index + 1}`);
    const result = validate(
      values({
        roleMode: "custom",
        roleId: "",
        customRole: "Plumber",
        skills,
        skillDraft: "one more",
      }),
    );

    expect(result).toEqual({
      ok: false,
      errors: { skillDraft: `Add up to ${SKILL_MAX_COUNT} skills.` },
    });
  });
});

describe("commitSkillDraft", () => {
  it("drops a duplicate skill and clears the draft", () => {
    const result = commitSkillDraft(
      values({ skills: ["Pipe repair"], skillDraft: "pipe repair" }),
    );

    expect(result.skills).toEqual(["Pipe repair"]);
    expect(result.skillDraft).toBe("");
  });

  it("rejects the skill past the limit", () => {
    const skills = Array.from({ length: SKILL_MAX_COUNT }, (_, index) => `skill ${index + 1}`);
    const current = values({ skills, skillDraft: "one more" });

    expect(commitSkillDraft(current)).toEqual({ ...current, skills });
  });

  it("adds a new skill from the draft", () => {
    const result = commitSkillDraft(values({ skills: ["leak detection"], skillDraft: " pipe repair " }));

    expect(result.skills).toEqual(["leak detection", "pipe repair"]);
    expect(result.skillDraft).toBe("");
  });
});
