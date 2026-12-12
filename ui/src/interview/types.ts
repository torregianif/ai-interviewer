export type InterviewPhase = "reading" | "recording" | "submitting" | "submit-error" | "complete";

export interface InterviewQuestion {
  id: string;
  position: number;
  text: string;
}
