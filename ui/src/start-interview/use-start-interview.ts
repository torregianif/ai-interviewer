import { useState } from "react";
import axios from "axios";
import type { CreateInterviewResponse } from "../api/generated/models";
import { useCreateInterview } from "../api/generated/interviews/interviews";
import type { StartInterviewPayload } from "./types";

const SUBMIT_ERROR = "Could not start the interview. Try again.";

export function interviewSubmitError(error: unknown): string {
  if (axios.isAxiosError<{ detail?: unknown }>(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string" && detail.trim()) return detail;
  }
  return SUBMIT_ERROR;
}

export function useStartInterview() {
  const [created, setCreated] = useState<CreateInterviewResponse | null>(null);
  const mutation = useCreateInterview();

  function start(payload: StartInterviewPayload) {
    mutation.mutate({ data: payload }, { onSuccess: setCreated });
  }

  return {
    start,
    pending: mutation.isPending,
    submitError: mutation.isError ? interviewSubmitError(mutation.error) : undefined,
    created,
  };
}
