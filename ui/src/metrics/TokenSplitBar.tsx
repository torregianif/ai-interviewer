interface TokenSplitBarProps {
  inputTokens: number | null;
  outputTokens: number | null;
  observedTokens: number | null;
}

export function TokenSplitBar({ inputTokens, outputTokens, observedTokens }: TokenSplitBarProps) {
  if (inputTokens === null || outputTokens === null) {
    return (
      <p className="mt-3 text-sm text-muted">
        {observedTokens === null
          ? "Token totals are incomplete."
          : `Observed ${observedTokens.toLocaleString()} tokens so far.`}
      </p>
    );
  }

  const total = inputTokens + outputTokens;
  if (total <= 0) {
    return <p className="mt-3 text-sm text-muted">No tokens recorded.</p>;
  }

  const inputWidth = `${(inputTokens / total) * 100}%`;
  const outputWidth = `${(outputTokens / total) * 100}%`;

  return (
    <div className="mt-3">
      <div
        className="flex h-2 overflow-hidden rounded-full bg-wash"
        role="img"
        aria-label={`Input ${inputTokens} tokens, output ${outputTokens} tokens`}
      >
        <span className="bg-accent" style={{ width: inputWidth }} />
        <span className="bg-accent/40" style={{ width: outputWidth }} />
      </div>
      <p className="mt-2 text-sm text-muted">
        Input {inputTokens.toLocaleString()} · Output {outputTokens.toLocaleString()}
      </p>
    </div>
  );
}
