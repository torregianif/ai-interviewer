export type StartInterviewPayload =
  | {
      firstName: string;
      lastName: string;
      email: string;
      roleId: string;
    }
  | {
      firstName: string;
      lastName: string;
      email: string;
      customRole: string;
      skills: string[];
    };

export type RoleMode = "predefined" | "custom";

export type RoleOption = {
  id: string;
  name: string;
};

export type RolesRequestStatus = "pending" | "error" | "success";

export type StartInterviewValues = {
  firstName: string;
  lastName: string;
  email: string;
  roleMode: RoleMode;
  roleId: string;
  customRole: string;
  skills: string[];
  skillDraft: string;
};

export type StartInterviewField =
  | "firstName"
  | "lastName"
  | "email"
  | "roleId"
  | "customRole"
  | "skillDraft";

export type FieldErrors = Partial<Record<StartInterviewField, string>>;
