import { FOCUS_RING } from "../../components/focus-ring";
import type { RoleOption as Role, RolesRequestStatus } from "../types";
import { RoleCombobox } from "./RoleCombobox";

type PredefinedRoleFieldProps = {
  roles: readonly Role[];
  status: RolesRequestStatus;
  roleId: string;
  error?: string;
  onChange: (roleId: string) => void;
  onBlur: () => void;
  onRetry: () => void;
};

export function PredefinedRoleField({
  roles,
  status,
  roleId,
  error,
  onChange,
  onBlur,
  onRetry,
}: PredefinedRoleFieldProps) {
  if (status === "pending") {
    return (
      <p id="roleId" tabIndex={-1} aria-live="polite" className="text-sm text-muted">
        Loading roles…
      </p>
    );
  }

  if (status === "error") {
    return (
      <div className="flex flex-col items-start gap-3">
        <p id="roleId" tabIndex={-1} className="text-sm text-danger" role="alert">
          Roles could not be loaded.
        </p>
        <button
          type="button"
          onClick={onRetry}
          className={`inline-flex min-h-11 items-center justify-center rounded-lg border border-line bg-paper px-4 text-sm font-semibold ${FOCUS_RING}`}
        >
          Retry
        </button>
      </div>
    );
  }

  if (roles.length === 0) {
    return (
      <p id="roleId" tabIndex={-1} className="text-sm text-muted">
        No roles are available yet. Use a custom role.
      </p>
    );
  }

  return (
    <div>
      <RoleCombobox
        roles={roles}
        roleId={roleId}
        invalid={Boolean(error)}
        describedBy={error ? "roleId-error" : undefined}
        onChange={onChange}
        onBlur={onBlur}
      />
      {error ? (
        <p id="roleId-error" className="mt-2 text-sm text-danger" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}
