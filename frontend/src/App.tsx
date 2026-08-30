import { AuthProvider } from "./auth/AuthContext";
import { useAuth } from "./auth/useAuth";
import { AssistantApp } from "./components/AssistantApp";
import {
  AuthLoadingView,
  LoginView,
  PasswordChangeView,
  SecurityErrorView,
} from "./components/AuthViews";
import { useTheme } from "./theme";

function AuthenticatedApplication() {
  const auth = useAuth();
  const { preference, setPreference } = useTheme();
  const themeProps = { preference, onThemeChange: setPreference };

  if (auth.status === "bootstrapping") {
    return <AuthLoadingView {...themeProps} />;
  }

  if (auth.status === "unauthenticated") {
    return (
      <LoginView
        {...themeProps}
        error={auth.error}
        isSubmitting={auth.isSubmitting}
        onLogin={auth.login}
      />
    );
  }

  if (auth.error === "security" || auth.csrfToken === null) {
    return (
      <SecurityErrorView
        {...themeProps}
        isSubmitting={auth.isSubmitting}
        onRetry={auth.retryCsrfBootstrap}
      />
    );
  }

  if (auth.principal?.must_change_password) {
    return (
      <PasswordChangeView
        {...themeProps}
        error={auth.error}
        isSubmitting={auth.isSubmitting}
        onChangePassword={auth.changePassword}
      />
    );
  }

  return <AssistantApp preference={preference} onThemeChange={setPreference} />;
}

export function App() {
  return (
    <AuthProvider>
      <AuthenticatedApplication />
    </AuthProvider>
  );
}
