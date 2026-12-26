import type { InterviewDetailResponse } from "../api/generated/models";
import { formatInterviewDate, formatInterviewScore, formatQuestionScore } from "./format";

function slugify(value: string): string {
  return value
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

function isoDatePrefix(iso: string | null): string {
  if (!iso) {
    return "undated";
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "undated";
  }
  return date.toISOString().slice(0, 10);
}

export function buildInterviewReportFilename(
  interview: InterviewDetailResponse,
  extension: "md" | "json",
): string {
  const candidate = slugify(interview.candidateName) || "candidate";
  const role = slugify(interview.roleName) || "interview";
  const date = isoDatePrefix(interview.interviewDate);
  return `${candidate}-${role}-${date}.${extension}`;
}

export function buildInterviewMarkdownReport(interview: InterviewDetailResponse): string {
  const lines: string[] = [
    `# Interview Report: ${interview.candidateName}`,
    "",
    `- **Candidate:** ${interview.candidateName}`,
    `- **Email:** ${interview.email}`,
    `- **Role:** ${interview.roleName}`,
    `- **Date:** ${formatInterviewDate(interview.interviewDate)}`,
    `- **Status:** ${interview.status}`,
    `- **Overall Score:** ${formatInterviewScore(interview.evaluation?.score ?? null)}`,
    "",
  ];

  if (interview.evaluation) {
    lines.push("## Overall Summary", "", interview.evaluation.summary.trim(), "");
  }

  lines.push("## Questions & Answers", "");

  for (const question of interview.questions) {
    lines.push(`### Question ${question.position}: ${question.text}`, "");
    lines.push(`- **Score:** ${formatQuestionScore(question.evaluation?.score ?? null)}`);
    if (question.evaluation?.summary) {
      lines.push(`- **Evaluation:** ${question.evaluation.summary.trim()}`);
    }

    const candidateAnswers = question.turns.filter((turn) => turn.speaker === "candidate");
    if (candidateAnswers.length === 0) {
      lines.push("", "_No transcript stored._", "");
    } else {
      lines.push("");
      for (const turn of candidateAnswers) {
        const transcript = turn.transcript?.trim() ?? "";
        lines.push(transcript.length > 0 ? transcript : "_No transcript stored._", "");
      }
    }
  }

  return `${lines.join("\n").trimEnd()}\n`;
}

export function buildInterviewJsonReport(interview: InterviewDetailResponse): string {
  return `${JSON.stringify(interview, null, 2)}\n`;
}

export function downloadTextFile(content: string, filename: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
