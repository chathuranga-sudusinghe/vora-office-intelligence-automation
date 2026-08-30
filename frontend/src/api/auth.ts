/** Typed browser client for OIAP cookie-based authentication. */

const DEFAULT_API_BASE_URL = "http://localhost:8000";
const AUTH_PATH = "/api/v1/auth";
const CSRF_HEADER = "X-CSRF-Token";

export type AccountStatus = "pending" | "active" | "rejected" | "disabled";

export interface CurrentUser {
  user_id: string;
  tenant_id: string;
  tenant_key: string;
  department_id: string | null;
  normalized_email: string;
  display_name: string;
  account_status: AccountStatus;
  roles: string[];
  permissions: string[];
  must_change_password: boolean;
}

export interface LoginRequest {
  tenant_id: string;
  email: string;
  password: string;
}

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

export interface AuthenticatedResult {
  principal: CurrentUser;
  csrfToken: string;
}

export type AuthFailureKind =
  | "unauthenticated"
  | "forbidden"
  | "invalid_request"
  | "network"
  | "unexpected";

export class AuthApiError extends Error {
  readonly kind: AuthFailureKind;

  constructor(kind: AuthFailureKind) {
    super(`Authentication request failed: ${kind}`);
    this.name = "AuthApiError";
    this.kind = kind;
  }
}

function apiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL ?? DEFAULT_API_BASE_URL;
  return configured.replace(/\/+$/, "");
}

function failureKind(status: number): AuthFailureKind {
  if (status === 401) return "unauthenticated";
  if (status === 403) return "forbidden";
  if (status === 400 || status === 422) return "invalid_request";
  return "unexpected";
}

function isCurrentUser(value: unknown): value is CurrentUser {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Partial<CurrentUser>;
  return (
    typeof candidate.user_id === "string" &&
    typeof candidate.tenant_id === "string" &&
    typeof candidate.tenant_key === "string" &&
    (candidate.department_id === null || typeof candidate.department_id === "string") &&
    typeof candidate.normalized_email === "string" &&
    typeof candidate.display_name === "string" &&
    ["pending", "active", "rejected", "disabled"].includes(
      String(candidate.account_status),
    ) &&
    Array.isArray(candidate.roles) &&
    candidate.roles.every((role) => typeof role === "string") &&
    Array.isArray(candidate.permissions) &&
    candidate.permissions.every((permission) => typeof permission === "string") &&
    typeof candidate.must_change_password === "boolean"
  );
}

async function authFetch(path: string, init: RequestInit = {}): Promise<Response> {
  try {
    return await fetch(`${apiBaseUrl()}${AUTH_PATH}${path}`, {
      ...init,
      credentials: "include",
      headers: { Accept: "application/json", ...init.headers },
    });
  } catch {
    throw new AuthApiError("network");
  }
}

async function readPrincipal(response: Response): Promise<CurrentUser> {
  if (!response.ok) throw new AuthApiError(failureKind(response.status));
  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new AuthApiError("unexpected");
  }
  if (!isCurrentUser(payload)) throw new AuthApiError("unexpected");
  return payload;
}

function readCsrf(response: Response): string {
  const token = response.headers.get(CSRF_HEADER);
  if (token === null || token.length === 0) throw new AuthApiError("unexpected");
  return token;
}

export async function login(request: LoginRequest): Promise<AuthenticatedResult> {
  const response = await authFetch("/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  const principal = await readPrincipal(response);
  return { principal, csrfToken: readCsrf(response) };
}

export async function getCurrentUser(): Promise<CurrentUser> {
  return readPrincipal(await authFetch("/me"));
}

export async function bootstrapCsrf(): Promise<string> {
  const response = await authFetch("/csrf", { method: "POST" });
  if (!response.ok) throw new AuthApiError(failureKind(response.status));
  return readCsrf(response);
}

export async function logout(csrfToken: string): Promise<void> {
  const response = await authFetch("/logout", {
    method: "POST",
    headers: { [CSRF_HEADER]: csrfToken },
  });
  if (!response.ok) throw new AuthApiError(failureKind(response.status));
}

export async function changePassword(
  request: ChangePasswordRequest,
  csrfToken: string,
): Promise<AuthenticatedResult> {
  const response = await authFetch("/change-password", {
    method: "POST",
    headers: { "Content-Type": "application/json", [CSRF_HEADER]: csrfToken },
    body: JSON.stringify(request),
  });
  const principal = await readPrincipal(response);
  return { principal, csrfToken: readCsrf(response) };
}
