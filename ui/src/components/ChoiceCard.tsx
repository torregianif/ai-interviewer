type ChoiceCardProps = {
  name: string;
  value: string;
  checked: boolean;
  title: string;
  description: string;
  onChange: () => void;
};

export function ChoiceCard({ name, value, checked, title, description, onChange }: ChoiceCardProps) {
  return (
    <label
      className={`flex min-h-11 cursor-pointer gap-3 rounded-xl border-2 px-4 py-3 transition-colors duration-150 motion-reduce:transition-none focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent ${checked ? "border-accent bg-wash" : "border-line bg-card hover:border-muted"}`}
    >
      <input
        type="radio"
        name={name}
        value={value}
        checked={checked}
        onChange={onChange}
        className="mt-1 size-4 shrink-0 accent-accent focus:outline-none"
      />
      <span>
        <span className="block text-sm font-medium">{title}</span>
        <span className="mt-0.5 block text-sm text-muted">{description}</span>
      </span>
    </label>
  );
}
