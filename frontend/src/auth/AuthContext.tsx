import {
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  AuthApiError,
  bootstrapCsrf,
  changePassword as requestPasswordChange,
  getCurrentUser,
  login as requestLogin,
  logout as requestLogout,
} from "../api/auth";
import type { ChangePasswordRequest, CurrentUser, LoginRequest } from "../api/auth";
import {
  AuthContext,
  type AuthContextValue,
  type AuthError,
  type AuthStatus,
} from "./context";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("bootstrapping");
  const [principal, setPrincipal] = useState<CurrentUser | null>(null);
  const [csrfToken, setCsrfToken] = useState<string | null>(null);
  const [error, setError] = useState<AuthError>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  function clearAuthentication(): void {
    setStatus("unauthenticated");
    setPrincipal(null);
    setCsrfToken(null);
  }

  function mapAuthenticatedError(caught: unknown): void {
    if (caught instanceof AuthApiError && caught.kind === "unauthenticated") {
      clearAuthentication();
      return;
    }
    if (caught instanceof AuthApiError && caught.kind === "forbidden") {
      setError("security");
      return;
    }
    setError("service");
  }

  async function acquireCsrf(): Promise<void> {
    const token = await bootstrapCsrf();
    setCsrfToken(token);
    setError(null);
    setStatus("authenticated");
  }

  useEffect(() => {
    let active = true;
    async function bootstrap(): Promise<void> {
      try {
        const current = await getCurrentUser();
        if (!active) return;
        setPrincipal(current);
        const token = await bootstrapCsrf();
        if (!active) return;
        setCsrfToken(token);
        setStatus("authenticated");
      } catch (caught) {
        if (!active) return;
        if (caught instanceof AuthApiError && caught.kind === "unauthenticated") {
          clearAuthentication();
        } else if (caught instanceof AuthApiError && caught.kind === "forbidden") {
          setStatus("authenticated");
          setError("security");
        } else {
          setStatus("unauthenticated");
          setError("service");
        }
      }
    }
    void bootstrap();
    return () => {
      active = false;
    };
  }, []);

  async function login(request: LoginRequest): Promise<void> {
    setIsSubmitting(true);
    setError(null);
    try {
      const result = await requestLogin(request);
      setPrincipal(result.principal);
      setCsrfToken(result.csrfToken);
      setStatus("authenticated");
    } catch (caught) {
      clearAuthentication();
      setError(
        caught instanceof AuthApiError && caught.kind === "unauthenticated"
          ? "invalid_login"
          : "service",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  async function changePassword(request: ChangePasswordRequest): Promise<void> {
    if (csrfToken === null) {
      setError("security");
      return;
    }
    setIsSubmitting(true);
    setError(null);
    try {
      const result = await requestPasswordChange(request, csrfToken);
      setPrincipal(result.principal);
      setCsrfToken(result.csrfToken);
      setStatus("authenticated");
    } catch (caught) {
      mapAuthenticatedError(caught);
    } finally {
      setIsSubmitting(false);
    }
  }

  async function logout(): Promise<void> {
    if (csrfToken === null) {
      clearAuthentication();
      return;
    }
    setIsSubmitting(true);
    try {
      await requestLogout(csrfToken);
      clearAuthentication();
      setError(null);
    } catch (caught) {
      if (caught instanceof AuthApiError && caught.kind === "forbidden") {
        setError("security");
      } else {
        clearAuthentication();
        setError(null);
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  async function retryCsrfBootstrap(): Promise<void> {
    setIsSubmitting(true);
    try {
      await acquireCsrf();
    } catch (caught) {
      mapAuthenticatedError(caught);
    } finally {
      setIsSubmitting(false);
    }
  }

  const value: AuthContextValue = {
    status,
    principal,
    csrfToken,
    error,
    isSubmitting,
    login,
    changePassword,
    logout,
    retryCsrfBootstrap,
    handleUnauthorized: clearAuthentication,
    handleForbidden: () => setError("security"),
    clearError: () => setError(null),
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function temporaryUntested(value: number): number {
  if (value === 1) return 10;
  if (value === 2) return 20;
  if (value === 3) return 30;
  if (value === 4) return 40;
  if (value === 5) return 50;
  if (value === 6) return 60;
  return 0;
}
