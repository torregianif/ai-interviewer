import { memo, useMemo, useState } from "react";
import { useListInterviews } from "../api/generated/interviews/interviews";
import type { InterviewListItem } from "../api/generated/models";
import { FOCUS_RING } from "../components/focus-ring";
import { ReviewerNav } from "../metrics/ReviewerNav";
import { dashboardDetailPath } from "./route";
import { formatInterviewDate, formatInterviewScore } from "./format";

interface InterviewRowProps {
  interview: InterviewListItem;
}

const CONTROL_CLASS = `rounded-xl border border-line bg-card px-3.5 py-2 text-sm text-ink placeholder:text-muted ${FOCUS_RING}`;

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
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const roles = useMemo(
    () => Array.from(new Set(items.map((item) => item.roleName))).sort((a, b) => a.localeCompare(b)),
    [items],
  );

  const statuses = useMemo(
    () => Array.from(new Set(items.map((item) => item.status))).sort((a, b) => a.localeCompare(b)),
    [items],
  );

  const filteredItems = useMemo(() => {
    const query = search.trim().toLowerCase();
    return items.filter((item) => {
      if (roleFilter && item.roleName !== roleFilter) {
        return false;
      }
      if (statusFilter && item.status !== statusFilter) {
        return false;
      }
      if (
        query &&
        !item.candidateName.toLowerCase().includes(query) &&
        !item.roleName.toLowerCase().includes(query)
      ) {
        return false;
      }
      return true;
    });
  }, [items, roleFilter, search, statusFilter]);

  const hasFilters = search.trim().length > 0 || roleFilter !== "" || statusFilter !== "";

  function clearFilters() {
    setSearch("");
    setRoleFilter("");
    setStatusFilter("");
  }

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
        <>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <input
              type="search"
              aria-label="Search interviews"
              placeholder="Search candidate or role…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              className={`min-w-[14rem] flex-1 ${CONTROL_CLASS}`}
            />
            <select
              aria-label="Filter by role"
              value={roleFilter}
              onChange={(event) => setRoleFilter(event.target.value)}
              className={CONTROL_CLASS}
            >
              <option value="">All roles</option>
              {roles.map((role) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              className={CONTROL_CLASS}
            >
              <option value="">All statuses</option>
              {statuses.map((status) => (
                <option key={status} value={status}>
                  {status}
                </option>
              ))}
            </select>
            {hasFilters ? (
              <button
                type="button"
                onClick={clearFilters}
                className={`text-sm font-medium text-accent underline-offset-2 hover:underline ${FOCUS_RING}`}
              >
                Clear filters
              </button>
            ) : null}
          </div>
          {filteredItems.length === 0 ? (
            <p className="mt-6 text-sm text-muted">No interviews match the current filters.</p>
          ) : (
            <div className="mt-4 overflow-x-auto rounded-2xl border border-line bg-card">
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
                  {filteredItems.map((interview) => (
                    <InterviewRow key={interview.id} interview={interview} />
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      ) : null}
    </main>
  );
}
