import { memo, type ReactNode } from "react";
import { FOCUS_RING } from "../../components/focus-ring";

interface InterviewBriefingProps {
  answerTimeSeconds: number;
  pending: boolean;
  error: string | null;
  onStart: () => void;
}

interface Step {
  icon: ReactNode;
  text: string;
}

export const InterviewBriefing = memo(function InterviewBriefing({
  answerTimeSeconds,
  pending,
  error,
  onStart,
}: InterviewBriefingProps) {
  const secondsLabel = answerTimeSeconds === 1 ? "second" : "seconds";
  const steps: Step[] = [
    { icon: <QuestionIcon />, text: "One question at a time." },
    {
      icon: <MicrophoneIcon />,
      text: "The interviewer asks each question out loud. Recording starts after the question.",
    },
    { icon: <DoneIcon />, text: "Press Done, or the time limit ends the answer." },
    {
      icon: <ClockIcon />,
      text: `You get one take, up to ${answerTimeSeconds} ${secondsLabel}.`,
    },
  ];

  return (
    <main className="flex min-h-screen items-center justify-center px-6 py-16 text-ink">
      <section className="w-full max-w-lg">
        <h1 className="font-display text-4xl leading-tight font-medium tracking-tight">
          How this interview works
        </h1>
        <ul className="mt-8 flex flex-col gap-5">
          {steps.map((step) => (
            <li key={step.text} className="flex items-center gap-4">
              <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-wash text-accent">
                {step.icon}
              </span>
              <p className="text-base leading-snug">{step.text}</p>
            </li>
          ))}
        </ul>
        {error ? (
          <p role="alert" className="mt-6 text-sm text-danger">
            {error}
          </p>
        ) : null}
        <button
          type="button"
          onClick={onStart}
          disabled={pending}
          aria-busy={pending || undefined}
          className={`mt-8 inline-flex min-h-11 items-center justify-center rounded-lg bg-accent px-6 text-sm font-semibold text-accent-ink transition-colors duration-150 hover:bg-accent-hover motion-reduce:transition-none disabled:cursor-not-allowed disabled:opacity-60 ${FOCUS_RING}`}
        >
          {pending ? "Starting…" : "Start interview"}
        </button>
      </section>
    </main>
  );
});

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className="size-5"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

function QuestionIcon() {
  return (
    <Icon>
      <rect x="4" y="5" width="16" height="14" rx="2" />
      <path d="M8 10h8M8 13.5h5" />
    </Icon>
  );
}

function MicrophoneIcon() {
  return (
    <Icon>
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M6 11a6 6 0 0 0 12 0M12 17v3" />
    </Icon>
  );
}

function DoneIcon() {
  return (
    <svg viewBox="0 0 24 24" className="size-5" aria-hidden="true">
      <rect x="7.5" y="7.5" width="9" height="9" rx="1.5" fill="currentColor" />
    </svg>
  );
}

function ClockIcon() {
  return (
    <Icon>
      <circle cx="12" cy="12" r="8" />
      <path d="M12 8v4.5l2.5 1.5" />
    </Icon>
  );
}
