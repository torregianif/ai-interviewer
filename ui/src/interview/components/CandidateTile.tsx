import { memo } from "react";

interface CandidateTileProps {
  recording: boolean;
}

export const CandidateTile = memo(function CandidateTile({ recording }: CandidateTileProps) {
  return (
    <aside
      aria-label={recording ? "You, recording" : "You, listening"}
      className={`relative w-32 rounded-2xl border bg-card p-2 shadow-[0_12px_40px_rgba(28,25,23,0.08)] sm:w-40 ${recording ? "border-danger" : "border-line"}`}
    >
      {recording ? (
        <span className="absolute top-3 right-3 size-2.5 animate-pulse rounded-full bg-danger motion-reduce:animate-none" />
      ) : null}
      <div
        className={`flex h-24 items-center justify-center rounded-xl sm:h-28 ${recording ? "bg-wash" : "bg-paper"}`}
      >
        <svg viewBox="0 0 64 64" className="h-16 w-16" aria-hidden="true">
          <circle cx="32" cy="24" r="10" fill="#0c4f42" />
          <path d="M14 54c2-12 8-18 18-18s16 6 18 18" fill="#0c4f42" />
        </svg>
      </div>
      <div className="mt-2 flex items-center justify-between gap-2 px-1 pb-1">
        <p className="text-sm font-semibold">You</p>
        <p className="text-xs text-muted" aria-hidden="true">
          {recording ? "Recording" : "Listening"}
        </p>
      </div>
    </aside>
  );
});
