import type { EvaluationAttempt, MessageComponent } from "../api/generated/models";

interface PromptCompositionProps {
  attempt: EvaluationAttempt;
}

function componentLabel(component: MessageComponent): string {
  return component.index === null ? component.field : `${component.field} ${component.index + 1}`;
}

function userComponents(attempt: EvaluationAttempt): MessageComponent[] {
  return attempt.messages.flatMap((message) =>
    message.role === "user" ? (message.components ?? []) : [],
  );
}

export function PromptComposition({ attempt }: PromptCompositionProps) {
  const components = userComponents(attempt);
  const maxTokens = Math.max(0, ...components.map((component) => component.estimatedTokens));

  if (components.length === 0) {
    return null;
  }

  return (
    <section className="mt-4">
      <h3 className="text-sm font-medium text-muted">Prompt composition</h3>
      <ul className="mt-3 flex flex-col gap-2">
        {components.map((component, index) => {
          const width = maxTokens > 0 ? `${(component.estimatedTokens / maxTokens) * 100}%` : "0%";
          return (
            <li key={`${component.field}-${component.index ?? "none"}-${index}`}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span>{componentLabel(component)}</span>
                <span className="text-muted">{component.estimatedTokens.toLocaleString()} tokens</span>
              </div>
              <div className="mt-1 h-2 overflow-hidden rounded-full bg-wash">
                <span className="block h-full bg-accent" style={{ width }} />
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
