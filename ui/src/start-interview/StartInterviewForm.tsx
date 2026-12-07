import { useState, type FormEvent } from "react";
import { ChoiceCard } from "../components/ChoiceCard";
import { FOCUS_RING } from "../components/focus-ring";
import { TextField } from "../components/TextField";
import { RoleCombobox } from "./components/RoleCombobox";
import { SkillField } from "./components/SkillField";
import type { FieldErrors, RoleOption as Role, StartInterviewField, StartInterviewPayload, StartInterviewValues } from "./types";
import {
  EMAIL_MAX_LENGTH,
  EMPTY_VALUES,
  FIELD_ORDER,
  NAME_MAX_LENGTH,
  commitSkillDraft,
  validate,
} from "./utils";

type StartInterviewFormProps = {
  roles: readonly Role[];
  onStart: (payload: StartInterviewPayload) => void;
};

export function StartInterviewForm({ roles, onStart }: StartInterviewFormProps) {
  const [values, setValues] = useState<StartInterviewValues>(EMPTY_VALUES);
  const [touched, setTouched] = useState<Partial<Record<StartInterviewField, boolean>>>({});
  const [submitted, setSubmitted] = useState(false);
  const outcome = validate(values);

  function touch(field: StartInterviewField) {
    setTouched((current) => ({ ...current, [field]: true }));
  }

  function message(field: StartInterviewField): string | undefined {
    if (!submitted && !touched[field]) return undefined;
    return outcome.ok ? undefined : outcome.errors[field];
  }

  function update(patch: Partial<StartInterviewValues>) {
    setValues((current) => ({ ...current, ...patch }));
  }

  function addSkill() {
    touch("skillDraft");
    setValues((current) => commitSkillDraft(current));
  }

  function removeSkill(skill: string) {
    setValues((current) => ({
      ...current,
      skills: current.skills.filter((item) => item !== skill),
    }));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = values.roleMode === "custom" ? commitSkillDraft(values) : values;
    setValues(next);
    setSubmitted(true);
    const result = validate(next);
    if (!result.ok) {
      focusFirstInvalid(result.errors);
      return;
    }
    onStart(result.payload);
  }

  const skillError = message("skillDraft");
  const roleError = message("roleId");

  return (
    <form noValidate onSubmit={handleSubmit} className="flex flex-col gap-8">
      <fieldset className="m-0 flex flex-col gap-4 border-0 p-0">
        <legend className="text-sm font-semibold">About you</legend>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            id="firstName"
            label="First name"
            value={values.firstName}
            error={message("firstName")}
            autoComplete="given-name"
            placeholder="Ada"
            maxLength={NAME_MAX_LENGTH}
            onChange={(firstName) => update({ firstName })}
            onBlur={() => touch("firstName")}
          />
          <TextField
            id="lastName"
            label="Last name"
            value={values.lastName}
            error={message("lastName")}
            autoComplete="family-name"
            placeholder="Lovelace"
            maxLength={NAME_MAX_LENGTH}
            onChange={(lastName) => update({ lastName })}
            onBlur={() => touch("lastName")}
          />
        </div>
        <TextField
          id="email"
          label="Email"
          type="email"
          value={values.email}
          error={message("email")}
          autoComplete="email"
          placeholder="ada@example.com"
          maxLength={EMAIL_MAX_LENGTH}
          onChange={(email) => update({ email })}
          onBlur={() => touch("email")}
        />
      </fieldset>

      <fieldset className="m-0 flex flex-col gap-4 border-0 p-0">
        <legend className="text-sm font-semibold">Role</legend>
        <div className="grid gap-3 sm:grid-cols-2">
          <ChoiceCard
            name="roleMode"
            value="predefined"
            checked={values.roleMode === "predefined"}
            title="Predefined role"
            description="Use a prepared question set."
            onChange={() => update({ roleMode: "predefined" })}
          />
          <ChoiceCard
            name="roleMode"
            value="custom"
            checked={values.roleMode === "custom"}
            title="Custom role"
            description="Name the job and the skills to cover."
            onChange={() => update({ roleMode: "custom" })}
          />
        </div>

        {values.roleMode === "predefined" ? (
          roles.length === 0 ? (
            <p id="roleId" tabIndex={-1} className="text-sm text-muted">
              No roles are available yet. Use a custom role.
            </p>
          ) : (
            <div>
              <RoleCombobox
                roles={roles}
                roleId={values.roleId}
                invalid={Boolean(roleError)}
                describedBy={roleError ? "roleId-error" : undefined}
                onChange={(roleId) => update({ roleId })}
                onBlur={() => touch("roleId")}
              />
              {roleError ? (
                <p id="roleId-error" className="mt-2 text-sm text-danger" role="alert">
                  {roleError}
                </p>
              ) : null}
            </div>
          )
        ) : (
          <div className="flex flex-col gap-4">
            <TextField
              id="customRole"
              label="Job title"
              value={values.customRole}
              error={message("customRole")}
              autoComplete="organization-title"
              placeholder="Plumber"
              maxLength={NAME_MAX_LENGTH}
              onChange={(customRole) => update({ customRole })}
              onBlur={() => touch("customRole")}
            />
            <SkillField
              draft={values.skillDraft}
              skills={values.skills}
              error={skillError}
              onDraftChange={(skillDraft) => update({ skillDraft })}
              onBlur={() => touch("skillDraft")}
              onAdd={addSkill}
              onRemove={removeSkill}
            />
          </div>
        )}
      </fieldset>

      <button
        type="submit"
        className={`inline-flex min-h-11 w-full items-center justify-center self-stretch rounded-lg bg-accent px-6 text-sm font-semibold text-accent-ink transition-colors duration-150 hover:bg-accent-hover motion-reduce:transition-none sm:w-auto sm:self-start ${FOCUS_RING}`}
      >
        Start interview
      </button>
    </form>
  );
}

function focusFirstInvalid(errors: FieldErrors) {
  const field = FIELD_ORDER.find((name) => errors[name]);
  if (!field) return;
  document.getElementById(field)?.focus();
}
