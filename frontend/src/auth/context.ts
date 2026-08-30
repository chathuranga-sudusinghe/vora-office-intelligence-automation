import { createContext } from "react";
import type { ChangePasswordRequest, CurrentUser, LoginRequest } from "../api/auth";

export type AuthStatus = "bootstrapping" | "unauthenticated" | "authenticated";
export type AuthError = "invalid_login" | "security" | "service" | null;

export interface AuthContextValue {
  status: AuthStatus;
  principal: CurrentUser | null;
  csrfToken: string | null;
  error: AuthError;
  isSubmitting: boolean;
  login: (request: LoginRequest) => Promise<void>;
  changePassword: (request: ChangePasswordRequest) => Promise<void>;
  logout: () => Promise<void>;
  retryCsrfBootstrap: () => Promise<void>;
  handleUnauthorized: () => void;
  handleForbidden: () => void;
  clearError: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
