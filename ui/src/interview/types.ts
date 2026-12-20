export type InterviewPhase = "reading" | "recording" | "submitting" | "submit-error" | "complete";

export type SpeechStatus = "idle" | "loading" | "playing" | "ended" | "blocked" | "error";

export interface InterviewQuestion {
  id: string;
  position: number;
  text: string;
  audioUrl: string;
}
