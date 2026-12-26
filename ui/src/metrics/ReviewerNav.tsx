import { DASHBOARD_LIST_PATH } from "../dashboard/route";
import { METRICS_OVERVIEW_PATH } from "./route";

interface ReviewerNavProps {
  current: "interviews" | "metrics";
}

export function ReviewerNav({ current }: ReviewerNavProps) {
  return (
    <nav
      aria-label="Reviewer"
      className="flex flex-wrap items-center justify-between gap-4 text-sm font-medium print:hidden"
    >
      <div className="flex gap-4">
        <a
          className={
            current === "interviews"
              ? "text-ink"
              : "text-accent underline-offset-2 hover:underline"
          }
          href={DASHBOARD_LIST_PATH}
          aria-current={current === "interviews" ? "page" : undefined}
        >
          Interviews
        </a>
        <a
          className={
            current === "metrics" ? "text-ink" : "text-accent underline-offset-2 hover:underline"
          }
          href={METRICS_OVERVIEW_PATH}
          aria-current={current === "metrics" ? "page" : undefined}
        >
          Metrics
        </a>
      </div>
      <a className="text-muted underline-offset-2 hover:text-ink hover:underline" href="/">
        New interview
      </a>
    </nav>
  );
}
