import { memo } from "react";
import type { QuestionResult } from "../../api/generated/models";
import { useGetInterviewResults } from "../../api/generated/interviews/interviews";
import { FOCUS_RING } from "../../components/focus-ring";

interface InterviewResultsProps {
  interviewId: string;
}

function transcripts(question: QuestionResult): string {
  const lines = question.answers
    .map((answer) => answer.transcript?.trim() ?? "")
    .filter((transcript) => transcript.length > 0);
  return lines.length > 0 ? lines.join("\n\n") : "No transcript stored.";
}

export const InterviewResults = memo(function InterviewResults({
  interviewId,
}: InterviewResultsProps) {
  const { data, isPending, isError } = useGetInterviewResults(interviewId);
  const overall = data?.evaluation;

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-6 py-10 text-ink">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl leading-tight font-medium tracking-tight">
            Interview complete
          </h1>
          <p className="mt-3 text-base leading-relaxed text-muted">
            You have answered every question.
          </p>
        </div>
        <a
          href="/"
          className={`rounded-xl border border-line bg-card px-3.5 py-2 text-sm font-medium text-ink transition hover:border-accent hover:text-accent ${FOCUS_RING}`}
        >
          Start another interview
        </a>
      </div>
      {isPending ? <p className="mt-8 text-sm text-muted">Loading results…</p> : null}
      {isError ? (
        <p role="alert" className="mt-8 text-sm text-danger">
          Could not load the interview results.
        </p>
      ) : null}
      {data ? (
        <>
          <p className="mt-8 text-sm font-medium text-muted">
            Interview score{" "}
            <span className="text-ink">{overall ? `${overall.score} / 100` : "not scored"}</span>
          </p>
          {overall ? <p className="mt-2 text-base leading-relaxed">{overall.summary}</p> : null}
          <ol className="mt-8 flex flex-col gap-4">
            {data.questions.map((question) => (
              <li key={question.questionId} className="rounded-2xl border border-line bg-card px-5 py-4">
                <p className="text-sm font-medium text-muted">Question {question.position}</p>
                <h2 className="mt-1 font-display text-xl leading-snug font-medium">{question.text}</h2>
                <p className="mt-3 text-sm font-medium text-muted">
                  Score{" "}
                  <span className="text-ink">
                    {question.evaluation ? `${question.evaluation.score} / 2` : "not scored"}
                  </span>
                </p>
                {question.evaluation ? (
                  <p className="mt-1 text-sm leading-relaxed">{question.evaluation.summary}</p>
                ) : null}
                <p className="mt-3 whitespace-pre-wrap text-base leading-relaxed">{transcripts(question)}</p>
              </li>
            ))}
          </ol>
        </>
      ) : null}
    </main>
  );
});
