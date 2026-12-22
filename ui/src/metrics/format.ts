const INCOMPLETE = "Incomplete";
const USD_FRACTION_DIGITS = 6;

export function formatMs(value: number | null): string {
  if (value === null) {
    return INCOMPLETE;
  }
  return `${Math.round(value).toLocaleString()} ms`;
}

export function formatCount(value: number): string {
  return value.toLocaleString();
}

export function formatPercent(numerator: number, denominator: number): string {
  if (denominator <= 0) {
    return "—";
  }
  return `${Math.round((numerator / denominator) * 100)}%`;
}

export function formatUsd(value: string | number | null): string {
  if (value === null) {
    return INCOMPLETE;
  }
  const amount = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(amount)) {
    return INCOMPLETE;
  }
  return amount.toLocaleString(undefined, {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: USD_FRACTION_DIGITS,
  });
}

export function formatTokens(value: number | null): string {
  if (value === null) {
    return INCOMPLETE;
  }
  return value.toLocaleString();
}

export function formatCoverage(measured: number, total: number): string {
  return `${measured.toLocaleString()} / ${total.toLocaleString()} attempts measured`;
}

export function formatOptionalText(value: string | null): string {
  return value && value.length > 0 ? value : "—";
}

export function shortId(value: string): string {
  return value.slice(0, 8);
}
