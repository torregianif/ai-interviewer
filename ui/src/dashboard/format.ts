const DATE_FORMAT: Intl.DateTimeFormatOptions = {
  dateStyle: "medium",
  timeStyle: "short",
};

export function formatInterviewDate(value: string | null): string {
  if (!value) {
    return "No date";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toLocaleString(undefined, DATE_FORMAT);
}

export function formatInterviewScore(score: number | null): string {
  return score === null ? "Unscored" : `${score} / 100`;
}

export function formatQuestionScore(score: number | null): string {
  return score === null ? "Unscored" : `${score} / 2`;
}
