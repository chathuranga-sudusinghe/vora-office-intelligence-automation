import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";

const ACTIVE_USER = {
  user_id: "00000000-0000-4000-8000-000000000101",
  tenant_id: "00000000-0000-4000-8000-000000000001",
  tenant_key: "tenant-synthetic",
  department_id: null,
  normalized_email: "employee@example.test",
  display_name: "Synthetic Employee",
  account_status: "active" as const,
  roles: ["employee"],
  permissions: ["hr_chat.use"],
  must_change_password: false,
};

function response(
  body: unknown,
  status = 200,
  headers: Record<string, string> = {},
): Response {
  return new Response(body === null ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

function urlOf(input: RequestInfo | URL): string {
  return String(input);
}

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

describe("authentication flow", () => {
  it("shows bootstrap loading before the session check completes", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => undefined)));

    render(<App />);

    expect(screen.getByRole("status")).toHaveTextContent(/checking your session/i);
  });

  it("shows sign-in after an unauthenticated bootstrap", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => response({}, 401)));

    render(<App />);

    expect(await screen.findByRole("heading", { name: /sign in to vora/i })).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(vi.mocked(fetch).mock.calls[0]?.[1]).toMatchObject({
      credentials: "include",
    });
  });

  it("restores the assistant only after current-user and CSRF bootstrap succeed", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      if (urlOf(input).endsWith("/auth/me")) return response(ACTIVE_USER);
      return response(null, 204, { "X-CSRF-Token": "csrf-restored" });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    expect(await screen.findByRole("log", { name: /conversation/i })).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([input]) => urlOf(input))).toEqual([
      "http://localhost:8000/api/v1/auth/me",
      "http://localhost:8000/api/v1/auth/csrf",
    ]);
    expect(fetchMock.mock.calls.every(([, init]) => init?.credentials === "include")).toBe(true);
  });

  it("uses same-origin URLs for production session and CSRF bootstrap", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "");
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      if (urlOf(input).endsWith("/auth/me")) return response(ACTIVE_USER);
      return response(null, 204, { "X-CSRF-Token": "csrf-restored" });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    expect(await screen.findByRole("log", { name: /conversation/i })).toBeInTheDocument();
    expect(fetchMock.mock.calls.map(([input]) => urlOf(input))).toEqual([
      "/api/v1/auth/me", "/api/v1/auth/csrf",
    ]);
    expect(fetchMock.mock.calls.every(([, init]) => init?.credentials === "include")).toBe(true);
  });

  it("shows a safe security state when CSRF bootstrap is forbidden", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) =>
        urlOf(input).endsWith("/auth/me")
          ? response(ACTIVE_USER)
          : response({}, 403),
      ),
    );

    render(<App />);

    expect(await screen.findByRole("heading", { name: /session verification needed/i })).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(/approved address/i);
    expect(document.body.textContent).not.toContain("403");
  });

  it("returns to sign-in when CSRF bootstrap reports a stale session", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) =>
        urlOf(input).endsWith("/auth/me")
          ? response(ACTIVE_USER)
          : response({}, 401),
      ),
    );

    render(<App />);

    expect(await screen.findByRole("heading", { name: /sign in to vora/i })).toBeInTheDocument();
    expect(screen.queryByText("Synthetic Employee")).not.toBeInTheDocument();
  });

  it("signs in with credentials included and keeps the returned CSRF token in memory", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      if (urlOf(input).endsWith("/auth/me")) return response({}, 401);
      if (urlOf(input).endsWith("/auth/login")) {
        return response(ACTIVE_USER, 200, { "X-CSRF-Token": "csrf-login" });
      }
      if (urlOf(input).endsWith("/auth/logout")) return response(null, 204);
      throw new Error("Unexpected request");
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<App />);

    await user.type(await screen.findByLabelText(/company identifier/i), ACTIVE_USER.tenant_id);
    await user.type(screen.getByLabelText(/^email$/i), "employee@example.test");
    await user.type(screen.getByLabelText(/^password$/i), "temporary-password");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByRole("log", { name: /conversation/i })).toBeInTheDocument();
    const loginCall = fetchMock.mock.calls.find(([input]) => urlOf(input).endsWith("/auth/login"));
    expect(loginCall?.[1]).toMatchObject({ method: "POST", credentials: "include" });
    expect(JSON.parse(String(loginCall?.[1]?.body))).toEqual({
      tenant_id: ACTIVE_USER.tenant_id,
      email: "employee@example.test",
      password: "temporary-password",
    });

    await user.click(screen.getByRole("button", { name: /logout/i }));
    const logoutCall = fetchMock.mock.calls.find(([input]) => urlOf(input).endsWith("/auth/logout"));
    expect(new Headers(logoutCall?.[1]?.headers).get("X-CSRF-Token")).toBe("csrf-login");
    expect(await screen.findByRole("heading", { name: /sign in to vora/i })).toBeInTheDocument();
  });

  it("shows a generic sign-in failure without exposing backend details", async () => {
    const marker = "database-account-detail";
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) =>
        urlOf(input).endsWith("/auth/me")
          ? response({}, 401)
          : response({ detail: marker }, 401),
      ),
    );
    const user = userEvent.setup();
    render(<App />);

    await user.type(await screen.findByLabelText(/company identifier/i), ACTIVE_USER.tenant_id);
    await user.type(screen.getByLabelText(/^email$/i), "employee@example.test");
    await user.type(screen.getByLabelText(/^password$/i), "wrong-password");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/sign-in failed/i);
    expect(document.body.textContent).not.toContain(marker);
  });

  it("requires and completes first-login password change with CSRF rotation", async () => {
    const initialUser = { ...ACTIVE_USER, must_change_password: true };
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      if (urlOf(input).endsWith("/auth/me")) return response(initialUser);
      if (urlOf(input).endsWith("/auth/csrf")) {
        return response(null, 204, { "X-CSRF-Token": "csrf-before-change" });
      }
      if (urlOf(input).endsWith("/auth/change-password")) {
        return response(ACTIVE_USER, 200, { "X-CSRF-Token": "csrf-after-change" });
      }
      if (urlOf(input).endsWith("/auth/logout")) return response(null, 204);
      throw new Error("Unexpected request");
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(<App />);

    await user.type(await screen.findByLabelText(/current or temporary password/i), "temporary-password");
    await user.type(screen.getByLabelText(/^new password$/i), "new-password-value");
    await user.type(screen.getByLabelText(/confirm new password/i), "different-value");
    await user.click(screen.getByRole("button", { name: /change password/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/do not match/i);
    expect(fetchMock.mock.calls.some(([input]) => urlOf(input).endsWith("/auth/change-password"))).toBe(false);

    await user.clear(screen.getByLabelText(/confirm new password/i));
    await user.type(screen.getByLabelText(/confirm new password/i), "new-password-value");
    await user.click(screen.getByRole("button", { name: /change password/i }));
    expect(await screen.findByRole("log", { name: /conversation/i })).toBeInTheDocument();

    const changeCall = fetchMock.mock.calls.find(([input]) => urlOf(input).endsWith("/auth/change-password"));
    expect(new Headers(changeCall?.[1]?.headers).get("X-CSRF-Token")).toBe("csrf-before-change");
    await user.click(screen.getByRole("button", { name: /logout/i }));
    const logoutCall = fetchMock.mock.calls.find(([input]) => urlOf(input).endsWith("/auth/logout"));
    expect(new Headers(logoutCall?.[1]?.headers).get("X-CSRF-Token")).toBe("csrf-after-change");
  });

  it("clears authentication on an assistant 401 and preserves it on a 403", async () => {
    let hrStatus = 401;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      if (urlOf(input).endsWith("/auth/me")) return response(ACTIVE_USER);
      if (urlOf(input).endsWith("/auth/csrf")) {
        return response(null, 204, { "X-CSRF-Token": "csrf-token" });
      }
      if (urlOf(input).endsWith("/hr/ask")) return response({}, hrStatus);
      throw new Error("Unexpected request");
    });
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    const { unmount } = render(<App />);

    await user.type(await screen.findByLabelText(/ask vora/i), "Question one");
    await user.click(screen.getByRole("button", { name: /send question/i }));
    expect(await screen.findByRole("heading", { name: /sign in to vora/i })).toBeInTheDocument();

    unmount();
    hrStatus = 403;
    render(<App />);
    await user.type(await screen.findByLabelText(/ask vora/i), "Question two");
    await user.click(screen.getByRole("button", { name: /send question/i }));
    expect(await screen.findByRole("heading", { name: /session verification needed/i })).toBeInTheDocument();
  });

  it("does not persist authentication or CSRF material in browser storage", async () => {
    const localSet = vi.spyOn(Storage.prototype, "setItem");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) =>
        urlOf(input).endsWith("/auth/me")
          ? response(ACTIVE_USER)
          : response(null, 204, { "X-CSRF-Token": "csrf-memory-only" }),
      ),
    );

    render(<App />);
    await screen.findByRole("log", { name: /conversation/i });

    expect(localSet.mock.calls.flat().join(" ")).not.toMatch(/csrf|session|employee@example/i);
    expect(sessionStorage.length).toBe(0);
  });
});
