import { DashboardDetailPage } from "./dashboard/DashboardDetailPage";
import { DashboardListPage } from "./dashboard/DashboardListPage";
import { parseDashboardRoute } from "./dashboard/route";
import { InterviewMetricsPage } from "./metrics/InterviewMetricsPage";
import { MetricsOverviewPage } from "./metrics/MetricsOverviewPage";
import { parseMetricsRoute } from "./metrics/route";
import { StartInterviewPage } from "./start-interview/StartInterviewPage";

export function App() {
  const pathname = window.location.pathname;
  const metricsRoute = parseMetricsRoute(pathname);
  if (metricsRoute.kind === "overview") {
    return <MetricsOverviewPage />;
  }
  if (metricsRoute.kind === "interview") {
    return <InterviewMetricsPage interviewId={metricsRoute.interviewId} />;
  }
  const route = parseDashboardRoute(pathname);
  if (route.kind === "list") {
    return <DashboardListPage />;
  }
  if (route.kind === "detail") {
    return <DashboardDetailPage interviewId={route.interviewId} />;
  }
  return <StartInterviewPage />;
}
