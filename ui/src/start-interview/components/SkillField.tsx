import { FOCUS_RING } from "../../components/focus-ring";
import { SKILL_MAX_LENGTH } from "../utils";

type SkillFieldProps = {
  draft: string;
  skills: string[];
  error?: string;
  onDraftChange: (value: string) => void;
  onBlur: () => void;
  onAdd: () => void;
  onRemove: (skill: string) => void;
};

export function SkillField({
  draft,
  skills,
  error,
  onDraftChange,
  onBlur,
  onAdd,
  onRemove,
}: SkillFieldProps) {
  const describedBy = error ? "skill-hint skillDraft-error" : "skill-hint";
  return (
    <div>
      <label htmlFor="skillDraft" className="block text-sm font-medium">
        Skills
      </label>
      <p id="skill-hint" className="mt-1 text-sm text-muted">
        Optional. Add the skills you want the questions to cover.
      </p>
      <div className="mt-2 flex gap-2">
        <input
          id="skillDraft"
          name="skillDraft"
          value={draft}
          maxLength={SKILL_MAX_LENGTH}
          placeholder="Leak detection"
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          onChange={(event) => onDraftChange(event.target.value)}
          onBlur={onBlur}
          onKeyDown={(event) => {
            if (event.key !== "Enter") return;
            event.preventDefault();
            onAdd();
          }}
          className={`min-h-11 w-full rounded-lg border bg-paper px-3 text-base text-ink outline-none placeholder:text-muted/70 focus-visible:border-accent focus-visible:ring-2 focus-visible:ring-accent/30 ${error ? "border-danger" : "border-line"}`}
        />
        <button
          type="button"
          onClick={onAdd}
          className={`inline-flex min-h-11 shrink-0 items-center justify-center rounded-lg border border-line bg-card px-4 text-sm font-medium transition-colors duration-150 hover:border-muted motion-reduce:transition-none ${FOCUS_RING}`}
        >
          Add
        </button>
      </div>
      {error ? (
        <p id="skillDraft-error" className="mt-1.5 text-sm text-danger" role="alert">
          {error}
        </p>
      ) : null}
      {skills.length > 0 ? (
        <ul className="mt-3 flex flex-wrap gap-2">
          {skills.map((skill) => (
            <li key={skill}>
              <button
                type="button"
                aria-label={`Remove ${skill}`}
                onClick={() => onRemove(skill)}
                className={`inline-flex min-h-11 items-center gap-2 rounded-full border border-line bg-paper px-3 text-sm transition-colors duration-150 hover:border-muted motion-reduce:transition-none ${FOCUS_RING}`}
              >
                <span aria-hidden="true">{skill}</span>
                <span aria-hidden="true" className="text-muted">
                  ×
                </span>
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
