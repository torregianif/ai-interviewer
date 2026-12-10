import { useGetRoles } from "../api/generated/roles/roles";
import { CreatedInterview } from "./CreatedInterview";
import { StartInterviewForm } from "./StartInterviewForm";
import type { RolesRequestStatus } from "./types";
import { useStartInterview } from "./use-start-interview";

export function StartInterviewPage() {
  const rolesQuery = useGetRoles({ query: { retry: false } });
  const { start, pending, submitError, created } = useStartInterview();
  const rolesStatus: RolesRequestStatus = rolesQuery.data
    ? "success"
    : rolesQuery.isError && !rolesQuery.isFetching
      ? "error"
      : "pending";

  return (
    <main className="min-h-screen text-ink antialiased lg:flex lg:items-center">
      <div className="mx-auto w-full max-w-[40rem] px-5 py-12 sm:px-6 sm:py-16">
        <h1 className="mt-2 font-display text-4xl leading-tight font-medium tracking-tight sm:text-5xl">
          {created ? "Interview ready" : "Start your interview"}
        </h1>
        <p className="mt-3 max-w-prose text-base leading-relaxed text-muted">
          {created
            ? "These are the questions for this interview. You will answer them out loud."
            : "Tell us who you are and which role you are interviewing for. You will answer out loud."}
        </p>
        <section className="mt-8 rounded-2xl border border-line bg-card p-5 shadow-[0_12px_40px_rgba(28,25,23,0.05)] sm:p-8">
          {created ? (
            <CreatedInterview interview={created} />
          ) : (
            <StartInterviewForm
              roles={rolesQuery.data?.items ?? []}
              rolesStatus={rolesStatus}
              onRetryRoles={() => {
                void rolesQuery.refetch();
              }}
              pending={pending}
              submitError={submitError}
              onStart={start}
            />
          )}
        </section>
        <p className="mt-4 text-sm text-muted">
          No account. Your name and email are stored with this interview only.
        </p>
      </div>
    </main>
  );
}
