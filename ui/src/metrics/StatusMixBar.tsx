import {
  EVALUATION_STATUS_BAR_CLASS,
  EVALUATION_STATUS_LABEL,
  EVALUATION_STATUS_ORDER,
} from "./labels";
import type { StatusCounts } from "./aggregate";

interface StatusMixBarProps {
  counts: StatusCounts;
}

export function StatusMixBar({ counts }: StatusMixBarProps) {
  const total = EVALUATION_STATUS_ORDER.reduce((sum, status) => sum + counts[status], 0);

  return (
    <section className="rounded-2xl border border-line bg-card px-4 py-4">
      <h2 className="text-sm font-medium text-muted">Evaluation status mix</h2>
      {total === 0 ? (
        <p className="mt-3 text-sm text-muted">No evaluation metrics yet.</p>
      ) : (
        <>
          <div
            className="mt-3 flex h-3 overflow-hidden rounded-full bg-wash"
            role="img"
            aria-label="Evaluation status mix"
          >
            {EVALUATION_STATUS_ORDER.map((status) => {
              const count = counts[status];
              if (count === 0) {
                return null;
              }
              return (
                <span
                  key={status}
                  className={EVALUATION_STATUS_BAR_CLASS[status]}
                  style={{ width: `${(count / total) * 100}%` }}
                />
              );
            })}
          </div>
          <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
            {EVALUATION_STATUS_ORDER.map((status) => (
              <li key={status}>
                {EVALUATION_STATUS_LABEL[status]} {counts[status]}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
