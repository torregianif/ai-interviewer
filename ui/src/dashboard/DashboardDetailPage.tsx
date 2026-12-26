import { useGetInterview } from "../api/generated/interviews/interviews";
import { FOCUS_RING } from "../components/focus-ring";
import { ReviewerNav } from "../metrics/ReviewerNav";
import { metricsInterviewPath } from "../metrics/route";
import {
  buildInterviewJsonReport,
  buildInterviewMarkdownReport,
  buildInterviewReportFilename,
  downloadTextFile,
} from "./export-report";
import { formatInterviewDate, formatInterviewScore } from "./format";
import { QuestionReview } from "./QuestionReview";
import { DASHBOARD_LIST_PATH } from "./route";

interface DashboardDetailPageProps {
  interviewId: string;
}

const ACTION_BUTTON_CLASS = `rounded-xl border border-line bg-card px-3.5 py-2 text-sm font-medium text-ink transition hover:border-accent hover:text-accent ${FOCUS_RING}`;

export function DashboardDetailPage({ interviewId }: DashboardDetailPageProps) {
  const detailQuery = useGetInterview(interviewId, { query: { retry: false } });
  const interview = detailQuery.data;

  function handleExportMarkdown() {
    if (!interview) return;
    downloadTextFile(
      buildInterviewMarkdownReport(interview),
      buildInterviewReportFilename(interview, "md"),
      "text/markdown;charset=utf-8",
    );
  }

  function handleExportJson() {
    if (!interview) return;
    downloadTextFile(
      buildInterviewJsonReport(interview),
      buildInterviewReportFilename(interview, "json"),
      "application/json;charset=utf-8",
    );
  }

  function handlePrint() {
    window.print();
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-6 py-10 text-ink">
      <ReviewerNav current="interviews" />
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm font-medium text-muted print:hidden">
        <a className="text-accent underline-offset-2 hover:underline" href={DASHBOARD_LIST_PATH}>
          Back to interviews
        </a>
        <a
          className="text-accent underline-offset-2 hover:underline"
          href={metricsInterviewPath(interviewId)}
        >
          View metrics
        </a>
      </div>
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
          <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
            <div>
              <h1 className="font-display text-4xl leading-tight font-medium tracking-tight">
                {interview.candidateName}
              </h1>
              <p className="mt-3 text-base leading-relaxed text-muted">
                {interview.email} · {interview.roleName} ·{" "}
                {formatInterviewDate(interview.interviewDate)} ·{" "}
                <span className="capitalize">{interview.status}</span>
              </p>
            </div>
            <div className="flex flex-wrap gap-2 print:hidden">
              <button
                type="button"
                className={ACTION_BUTTON_CLASS}
                onClick={handleExportMarkdown}
              >
                Export Markdown
              </button>
              <button type="button" className={ACTION_BUTTON_CLASS} onClick={handleExportJson}>
                Export JSON
              </button>
              <button type="button" className={ACTION_BUTTON_CLASS} onClick={handlePrint}>
                Print / PDF
              </button>
            </div>
          </div>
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
