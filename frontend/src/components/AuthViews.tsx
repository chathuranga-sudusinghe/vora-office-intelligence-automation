import { useState, type FormEvent, type ReactNode } from "react";
import type { ThemePreference } from "../theme";
import { ThemeSelector } from "./ThemeSelector";

interface AuthFrameProps {
  title: string;
  showBrand?: boolean;
  subtitle: string;
  preference: ThemePreference;
  onThemeChange: (preference: ThemePreference) => void;
  children: ReactNode;
}

function AuthFrame({ title, showBrand = true, subtitle, preference, onThemeChange, children }: AuthFrameProps) {
  return (
    <main className="auth-shell">
      <header className="auth-shell__topbar">
        <div className="brand">
          <img className="brand__mark" src="/brand/vora-v.png" alt="Vora Technologies" width="248" height="250" />
          <span className="brand__text">
            <span className="brand__heading"><strong>OIAP</strong>{" "}<span className="brand__descriptor">Intelligence workspace</span></span>
            <small>Powered by Vora</small>
          </span>
        </div>
        <ThemeSelector preference={preference} onChange={onThemeChange} />
      </header>
      <section className="auth-card" aria-labelledby="auth-title">
        {showBrand ? <img className="auth-card__brand" src="/brand/vora-v.png" alt="" width="248" height="250" /> : null}
        <h1 id="auth-title">{title}</h1>
        <p className="auth-card__subtitle">{subtitle}</p>
        {children}
      </section>
    </main>
  );
}

interface SharedViewProps {
  preference: ThemePreference;
  onThemeChange: (preference: ThemePreference) => void;
  isSubmitting: boolean;
  error: "invalid_login" | "security" | "service" | null;
}

export function LoginView({ preference, onThemeChange, isSubmitting, error, onLogin }: SharedViewProps & {
  onLogin: (values: { tenant_id: string; email: string; password: string }) => Promise<void>;
}) {
  const [tenantId, setTenantId] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  function submit(event: FormEvent): void {
    event.preventDefault();
    void onLogin({ tenant_id: tenantId, email, password });
  }

  return (
    <AuthFrame
      title="Sign in to Vora"
      showBrand={false}
      subtitle="AI Assistant"
      preference={preference}
      onThemeChange={onThemeChange}
    >
      <form className="auth-form" onSubmit={submit}>
        {error === null ? null : (
          <p className="auth-form__error" role="alert">
            {error === "invalid_login"
              ? "Sign-in failed. Check your details and try again."
              : "Vora could not complete sign-in. Please try again."}
          </p>
        )}
        <label className="auth-field">
          <span>Company identifier</span>
          <input autoComplete="organization" name="tenant" required value={tenantId} onChange={(event) => setTenantId(event.target.value)} />
        </label>
        <label className="auth-field">
          <span>Email</span>
          <input autoComplete="username" name="email" required type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
        </label>
        <label className="auth-field">
          <span>Password</span>
          <input autoComplete="current-password" name="password" required type="password" value={password} onChange={(event) => setPassword(event.target.value)} />
        </label>
        <button className="auth-submit" disabled={isSubmitting} type="submit">
          {isSubmitting ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </AuthFrame>
  );
}

export function PasswordChangeView({ preference, onThemeChange, isSubmitting, error, onChangePassword }: SharedViewProps & {
  onChangePassword: (values: { current_password: string; new_password: string }) => Promise<void>;
}) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [mismatch, setMismatch] = useState(false);

  function submit(event: FormEvent): void {
    event.preventDefault();
    if (newPassword !== confirmation) {
      setMismatch(true);
      return;
    }
    setMismatch(false);
    void onChangePassword({ current_password: currentPassword, new_password: newPassword });
  }

  return (
    <AuthFrame title="Change your password" subtitle="Required before continuing" preference={preference} onThemeChange={onThemeChange}>
      <form className="auth-form" onSubmit={submit}>
        {mismatch ? <p className="auth-form__error" role="alert">New passwords do not match.</p> : null}
        {error === null ? null : <p className="auth-form__error" role="alert">The password could not be changed. Please try again.</p>}
        <label className="auth-field"><span>Current or temporary password</span><input autoComplete="current-password" required type="password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} /></label>
        <label className="auth-field"><span>New password</span><input autoComplete="new-password" required type="password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} /></label>
        <label className="auth-field"><span>Confirm new password</span><input autoComplete="new-password" required type="password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} /></label>
        <button className="auth-submit" disabled={isSubmitting} type="submit">{isSubmitting ? "Changing password…" : "Change password"}</button>
      </form>
    </AuthFrame>
  );
}

export function AuthLoadingView({ preference, onThemeChange }: Pick<AuthFrameProps, "preference" | "onThemeChange">) {
  return <AuthFrame title="Vora" subtitle="AI Assistant" preference={preference} onThemeChange={onThemeChange}><p className="auth-status" role="status">Checking your session…</p></AuthFrame>;
}

export function SecurityErrorView({ preference, onThemeChange, isSubmitting, onRetry }: Pick<AuthFrameProps, "preference" | "onThemeChange"> & { isSubmitting: boolean; onRetry: () => Promise<void> }) {
  return <AuthFrame title="Session verification needed" subtitle="Vora could not securely restore this session." preference={preference} onThemeChange={onThemeChange}><p className="auth-status auth-status--error" role="alert">Check that you opened Vora from the approved address, then try again.</p><button className="auth-submit" disabled={isSubmitting} onClick={() => void onRetry()} type="button">Try again</button></AuthFrame>;
}
