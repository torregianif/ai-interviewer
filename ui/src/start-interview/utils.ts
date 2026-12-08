import type { FieldErrors, StartInterviewField, StartInterviewPayload, StartInterviewValues } from "./types";

export const NAME_MAX_LENGTH = 80;
export const EMAIL_MAX_LENGTH = 254;
export const SKILL_MAX_LENGTH = 40;
export const SKILL_MAX_COUNT = 12;

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const FIELD_ORDER: StartInterviewField[] = [
  "firstName",
  "lastName",
  "email",
  "roleId",
  "customRole",
  "skillDraft",
];

export const EMPTY_VALUES: StartInterviewValues = {
  firstName: "",
  lastName: "",
  email: "",
  roleMode: "predefined",
  roleId: "",
  customRole: "",
  skills: [],
  skillDraft: "",
};

function lengthError(value: string, emptyMessage: string): string | undefined {
  const trimmed = value.trim();
  if (!trimmed) return emptyMessage;
  if (trimmed.length > NAME_MAX_LENGTH) {
    return `Use ${NAME_MAX_LENGTH} characters or fewer.`;
  }
  return undefined;
}

function uniqueSkills(skills: string[]): string[] {
  const seen = new Set<string>();
  const unique: string[] = [];

  for (const skill of skills) {
    const trimmed = skill.trim();
    if (!trimmed) continue;
    const key = trimmed.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    unique.push(trimmed);
  }

  return unique;
}

export function commitSkillDraft(values: StartInterviewValues): StartInterviewValues {
  const draft = values.skillDraft.trim();
  if (!draft) return { ...values, skillDraft: "" };
  if (draft.length > SKILL_MAX_LENGTH) return values;

  const skills = uniqueSkills(values.skills);
  const duplicate = skills.some((skill) => skill.toLowerCase() === draft.toLowerCase());
  if (duplicate) return { ...values, skills, skillDraft: "" };
  if (skills.length >= SKILL_MAX_COUNT) return { ...values, skills };

  return { ...values, skills: [...skills, draft], skillDraft: "" };
}

export function validate(
  values: StartInterviewValues,
): { ok: true; payload: StartInterviewPayload } | { ok: false; errors: FieldErrors } {
  const errors: FieldErrors = {};
  const firstNameError = lengthError(values.firstName, "Enter your first name.");
  const lastNameError = lengthError(values.lastName, "Enter your last name.");
  const email = values.email.trim();

  if (firstNameError) errors.firstName = firstNameError;
  if (lastNameError) errors.lastName = lastNameError;
  if (!email) errors.email = "Enter your email.";
  else if (email.length > EMAIL_MAX_LENGTH || !EMAIL_PATTERN.test(email)) {
    errors.email = "Enter a valid email.";
  }

  const identity = {
    firstName: values.firstName.trim(),
    lastName: values.lastName.trim(),
    email,
  };

  if (values.roleMode === "predefined") {
    if (!values.roleId.trim()) errors.roleId = "Choose a role.";
    if (Object.keys(errors).length > 0) return { ok: false, errors };
    return { ok: true, payload: { ...identity, roleId: values.roleId } };
  }

  const customRoleError = lengthError(values.customRole, "Enter a job title.");
  if (customRoleError) errors.customRole = customRoleError;

  const skills = uniqueSkills(values.skills);
  const draft = values.skillDraft.trim();
  const draftIsNew =
    draft.length > 0 && !skills.some((skill) => skill.toLowerCase() === draft.toLowerCase());
  const skillTooLong =
    draft.length > SKILL_MAX_LENGTH || skills.some((skill) => skill.length > SKILL_MAX_LENGTH);
  const tooManySkills = skills.length > SKILL_MAX_COUNT || (draftIsNew && skills.length >= SKILL_MAX_COUNT);

  if (skillTooLong) errors.skillDraft = `Use ${SKILL_MAX_LENGTH} characters or fewer.`;
  else if (tooManySkills) errors.skillDraft = `Add up to ${SKILL_MAX_COUNT} skills.`;

  if (Object.keys(errors).length > 0) return { ok: false, errors };

  return {
    ok: true,
    payload: {
      ...identity,
      customRole: values.customRole.trim(),
      skills,
    },
  };
}
