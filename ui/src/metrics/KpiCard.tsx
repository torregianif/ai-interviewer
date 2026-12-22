import type { ReactNode } from "react";

interface KpiCardProps {
  label: string;
  value: string;
  caption?: string;
  children?: ReactNode;
}

export function KpiCard({ label, value, caption, children }: KpiCardProps) {
  return (
    <article className="rounded-2xl border border-line bg-card px-4 py-4">
      <h2 className="text-sm font-medium text-muted">{label}</h2>
      <p className="mt-2 font-display text-3xl leading-tight font-medium tracking-tight">{value}</p>
      {caption ? <p className="mt-2 text-sm leading-relaxed text-muted">{caption}</p> : null}
      {children}
    </article>
  );
}
