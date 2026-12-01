import { useGetHealth } from "./api/generated/health/health";

export function App() {
  const health = useGetHealth();
  const status = health.isError ? "unreachable" : (health.data?.status ?? "loading");

  return (
    <main>
      <h1>AI Interviewer</h1>
      <p>API status: {status}</p>
    </main>
  );
}
