import { useEffect, useState, type FocusEvent, type KeyboardEvent } from "react";
import type { RoleOption as Role } from "../types";

const LIST_MAX_HEIGHT = "max-h-[16.5rem]";

type RoleComboboxProps = {
  roles: readonly Role[];
  roleId: string;
  invalid: boolean;
  describedBy?: string;
  onChange: (roleId: string) => void;
  onBlur: () => void;
};

export function RoleCombobox({ roles, roleId, invalid, describedBy, onChange, onBlur }: RoleComboboxProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState<string | null>(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const selected = roles.find((role) => role.id === roleId);
  const inputValue = query ?? selected?.name ?? "";
  const filtered = filterRoles(roles, query);
  const highlightedIndex = filtered.length === 0 ? -1 : Math.min(activeIndex, filtered.length - 1);
  const highlighted = highlightedIndex >= 0 ? filtered[highlightedIndex] : undefined;

  useEffect(() => {
    if (!open || !highlighted) return;
    document.getElementById(optionId(highlighted.id))?.scrollIntoView({ block: "nearest" });
  }, [open, highlighted]);

  function close() {
    setOpen(false);
    setQuery(null);
  }

  function select(id: string) {
    onChange(id);
    close();
  }

  function handleFocus(event: FocusEvent<HTMLInputElement>) {
    setOpen(true);
    const index = roles.findIndex((role) => role.id === roleId);
    setActiveIndex(index >= 0 ? index : 0);
    const input = event.currentTarget;
    requestAnimationFrame(() => input.select());
  }

  function handleBlur(event: FocusEvent<HTMLDivElement>) {
    const next = event.relatedTarget;
    if (next instanceof Node && event.currentTarget.contains(next)) return;
    close();
    onBlur();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!open) {
        setOpen(true);
        const index = roles.findIndex((role) => role.id === roleId);
        setActiveIndex(index >= 0 ? index : 0);
        return;
      }
      if (filtered.length === 0) return;
      const delta = event.key === "ArrowDown" ? 1 : -1;
      setActiveIndex(Math.min(Math.max(highlightedIndex + delta, 0), filtered.length - 1));
      return;
    }
    if (event.key === "Escape") {
      if (!open) return;
      event.preventDefault();
      close();
      return;
    }
    if (event.key === "Enter" && open) {
      event.preventDefault();
      if (highlighted) select(highlighted.id);
    }
  }

  return (
    <div className="relative" onBlur={handleBlur}>
      <input
        id="roleId"
        role="combobox"
        type="text"
        value={inputValue}
        placeholder="Search roles"
        autoComplete="off"
        aria-expanded={open}
        aria-controls="role-listbox"
        aria-autocomplete="list"
        aria-activedescendant={open && highlighted ? optionId(highlighted.id) : undefined}
        aria-invalid={invalid ? true : undefined}
        aria-label="Search roles"
        aria-describedby={describedBy}
        onClick={() => setOpen(true)}
        onFocus={handleFocus}
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
          setActiveIndex(0);
        }}
        onKeyDown={handleKeyDown}
        className={`min-h-11 w-full rounded-lg border bg-paper px-3 text-base text-ink outline-none placeholder:text-muted/70 focus-visible:border-accent focus-visible:ring-2 focus-visible:ring-accent/30 ${invalid ? "border-danger" : "border-line"}`}
      />
      {open ? (
        <ul
          id="role-listbox"
          role="listbox"
          className={`absolute z-10 mt-1 w-full overflow-y-auto rounded-lg border border-line bg-card py-1 shadow-[0_12px_40px_rgba(28,25,23,0.05)] ${LIST_MAX_HEIGHT}`}
        >
          {filtered.length === 0 ? (
            <li className="px-3 py-2 text-sm text-muted">No roles match.</li>
          ) : (
            filtered.map((role, index) => (
              <li
                key={role.id}
                id={optionId(role.id)}
                role="option"
                aria-selected={role.id === roleId}
                onMouseEnter={() => setActiveIndex(index)}
                onMouseDown={(event) => {
                  event.preventDefault();
                  select(role.id);
                }}
                className={`flex min-h-11 cursor-pointer items-center px-3 text-sm ${index === highlightedIndex ? "bg-wash" : ""} ${role.id === roleId ? "font-medium text-accent" : ""}`}
              >
                {role.name}
              </li>
            ))
          )}
        </ul>
      ) : null}
    </div>
  );
}

function filterRoles(roles: readonly Role[], query: string | null): Role[] {
  const normalized = query?.trim().toLowerCase() ?? "";
  if (!normalized) return [...roles];
  return roles.filter((role) => role.name.toLowerCase().includes(normalized));
}

function optionId(roleId: string): string {
  return `role-option-${roleId}`;
}
