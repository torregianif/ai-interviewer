import { memo } from "react";
import { useListInterviews } from "../api/generated/interviews/interviews";
import type { InterviewListItem } from "../api/generated/models";
import { ReviewerNav } from "../metrics/ReviewerNav";
import { dashboardDetailPath } from "./route";
import { formatInterviewDate, formatInterviewScore } from "./format";

interface InterviewRowProps {
  interview: InterviewListItem;
}

const InterviewRow = memo(function InterviewRow({ interview }: InterviewRowProps) {
  return (
    <tr className="border-t border-line">
      <td className="px-4 py-3">
        <a
          className="font-medium text-accent underline-offset-2 hover:underline"
          href={dashboardDetailPath(interview.id)}
        >
          {interview.candidateName}
        </a>
      </td>
      <td className="px-4 py-3 text-muted">{formatInterviewDate(interview.interviewDate)}</td>
      <td className="px-4 py-3">{interview.roleName}</td>
      <td className="px-4 py-3 capitalize">{interview.status}</td>
      <td className="px-4 py-3">{formatInterviewScore(interview.evaluation)}</td>
    </tr>
  );
});

export function DashboardListPage() {
  const listQuery = useListInterviews({ query: { retry: false } });
  const items = listQuery.data?.items ?? [];

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-5xl flex-col px-6 py-10 text-ink">
      <ReviewerNav current="interviews" />
      <h1 className="mt-3 font-display text-4xl leading-tight font-medium tracking-tight">
        Interviews
      </h1>
      <p className="mt-3 max-w-prose text-base leading-relaxed text-muted">
        Review candidate interviews by name and date.
      </p>
      {listQuery.isPending ? (
        <p className="mt-8 text-sm text-muted">Loading interviews…</p>
      ) : null}
      {listQuery.isError ? (
        <p role="alert" className="mt-8 text-sm text-danger">
          Could not load interviews.
        </p>
      ) : null}
      {listQuery.isSuccess && items.length === 0 ? (
        <p className="mt-8 text-sm text-muted">No interviews yet.</p>
      ) : null}
      {items.length > 0 ? (
        <div className="mt-8 overflow-x-auto rounded-2xl border border-line bg-card">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <caption className="sr-only">Interview list</caption>
            <thead className="bg-wash text-muted">
              <tr>
                <th className="px-4 py-3 font-medium" scope="col">
                  Candidate
                </th>
                <th className="px-4 py-3 font-medium" scope="col">
                  Date
                </th>
                <th className="px-4 py-3 font-medium" scope="col">
                  Role
                </th>
                <th className="px-4 py-3 font-medium" scope="col">
                  Status
                </th>
                <th className="px-4 py-3 font-medium" scope="col">
                  Evaluation
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((interview) => (
                <InterviewRow key={interview.id} interview={interview} />
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </main>
  );
}
