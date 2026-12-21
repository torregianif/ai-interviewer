import { DashboardDetailPage } from "./dashboard/DashboardDetailPage";
import { DashboardListPage } from "./dashboard/DashboardListPage";
import { parseDashboardRoute } from "./dashboard/route";
import { StartInterviewPage } from "./start-interview/StartInterviewPage";

export function App() {
  const route = parseDashboardRoute(window.location.pathname);
  if (route.kind === "list") {
    return <DashboardListPage />;
  }
  if (route.kind === "detail") {
    return <DashboardDetailPage interviewId={route.interviewId} />;
  }
  return <StartInterviewPage />;
}
