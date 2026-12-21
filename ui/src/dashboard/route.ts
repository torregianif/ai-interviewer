const DASHBOARD_PATH = "/dashboard";

export type DashboardRoute =
  | { kind: "list" }
  | { kind: "detail"; interviewId: string }
  | { kind: "other" };

export function parseDashboardRoute(pathname: string): DashboardRoute {
  const normalized = pathname.replace(/\/+$/, "") || "/";
  if (normalized === DASHBOARD_PATH) {
    return { kind: "list" };
  }
  const prefix = `${DASHBOARD_PATH}/`;
  if (!normalized.startsWith(prefix)) {
    return { kind: "other" };
  }
  const interviewId = normalized.slice(prefix.length);
  if (!interviewId || interviewId.includes("/")) {
    return { kind: "other" };
  }
  return { kind: "detail", interviewId };
}

export function dashboardDetailPath(interviewId: string): string {
  return `${DASHBOARD_PATH}/${interviewId}`;
}

export const DASHBOARD_LIST_PATH = DASHBOARD_PATH;
