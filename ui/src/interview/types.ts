export type InterviewPhase = "reading" | "recording" | "complete";

export interface InterviewQuestion {
  id: string;
  position: number;
  text: string;
}
