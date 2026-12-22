const METRICS_PATH = "/metrics";

export type MetricsRoute =
  | { kind: "overview" }
  | { kind: "interview"; interviewId: string }
  | { kind: "other" };

export function parseMetricsRoute(pathname: string): MetricsRoute {
  const normalized = pathname.replace(/\/+$/, "") || "/";
  if (normalized === METRICS_PATH) {
    return { kind: "overview" };
  }
  const prefix = `${METRICS_PATH}/`;
  if (!normalized.startsWith(prefix)) {
    return { kind: "other" };
  }
  const interviewId = normalized.slice(prefix.length);
  if (!interviewId || interviewId.includes("/")) {
    return { kind: "other" };
  }
  return { kind: "interview", interviewId };
}

export function metricsInterviewPath(interviewId: string): string {
  return `${METRICS_PATH}/${interviewId}`;
}

export const METRICS_OVERVIEW_PATH = METRICS_PATH;
