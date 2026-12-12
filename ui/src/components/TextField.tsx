type TextFieldProps = {
  id: string;
  label: string;
  value: string;
  error?: string;
  autoComplete: string;
  placeholder: string;
  maxLength: number;
  type?: "text" | "email";
  onChange: (value: string) => void;
  onBlur: () => void;
};

export function TextField({
  id,
  label,
  value,
  error,
  autoComplete,
  placeholder,
  maxLength,
  type = "text",
  onChange,
  onBlur,
}: TextFieldProps) {
  const errorId = `${id}-error`;
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-medium">
        {label}
      </label>
      <input
        id={id}
        name={id}
        type={type}
        value={value}
        placeholder={placeholder}
        autoComplete={autoComplete}
        maxLength={maxLength}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        onChange={(event) => onChange(event.target.value)}
        onBlur={onBlur}
        className={`mt-1.5 min-h-11 w-full rounded-lg border bg-paper px-3 text-base text-ink outline-none placeholder:text-muted/70 focus-visible:border-accent focus-visible:ring-2 focus-visible:ring-accent/30 ${error ? "border-danger" : "border-line"}`}
      />
      {error ? (
        <p id={errorId} className="mt-1.5 text-sm text-danger" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}
