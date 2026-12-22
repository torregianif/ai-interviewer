import { useGetInterview } from "../api/generated/interviews/interviews";
import { ReviewerNav } from "../metrics/ReviewerNav";
import { QuestionReview } from "./QuestionReview";
import { DASHBOARD_LIST_PATH } from "./route";
import {
  formatInterviewDate,
  formatInterviewScore,
} from "./format";

interface DashboardDetailPageProps {
  interviewId: string;
}

export function DashboardDetailPage({ interviewId }: DashboardDetailPageProps) {
  const detailQuery = useGetInterview(interviewId, { query: { retry: false } });
  const interview = detailQuery.data;

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-6 py-10 text-ink">
      <ReviewerNav current="interviews" />
      <p className="mt-4 text-sm font-medium text-muted">
        <a className="text-accent underline-offset-2 hover:underline" href={DASHBOARD_LIST_PATH}>
          Back to interviews
        </a>
      </p>
      {detailQuery.isPending ? (
        <p className="mt-8 text-sm text-muted">Loading interview…</p>
      ) : null}
      {detailQuery.isError ? (
        <p role="alert" className="mt-8 text-sm text-danger">
          Could not load this interview.
        </p>
      ) : null}
      {interview ? (
        <>
          <h1 className="mt-3 font-display text-4xl leading-tight font-medium tracking-tight">
            {interview.candidateName}
          </h1>
          <p className="mt-3 text-base leading-relaxed text-muted">
            {interview.email} · {interview.roleName} · {formatInterviewDate(interview.interviewDate)} ·{" "}
            <span className="capitalize">{interview.status}</span>
          </p>
          <p className="mt-8 text-sm font-medium text-muted">
            Interview score{" "}
            <span className="text-ink">
              {formatInterviewScore(interview.evaluation?.score ?? null)}
            </span>
          </p>
          {interview.evaluation ? (
            <p className="mt-2 text-base leading-relaxed">{interview.evaluation.summary}</p>
          ) : null}
          <ol className="mt-8 flex flex-col gap-4">
            {interview.questions.map((question) => (
              <QuestionReview key={question.id} question={question} />
            ))}
          </ol>
        </>
      ) : null}
    </main>
  );
}
