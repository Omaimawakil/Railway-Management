import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { api, setForbiddenHandler, setGuestRefreshHandler, setToken, setUnauthorizedHandler } from "../api/client";

const USERS = {
  planner: { user_id: "u1", username: "planner1", full_name: "Pia Planner", role: "Planner", department: null },
  viewer: { user_id: "u2", username: "viewer1", full_name: null, role: "Viewer", department: null, is_guest: false },
  guest: { user_id: "guest", username: "guest", full_name: "Guest viewer", role: "viewer", department: null },
  eng: { user_id: "u3", username: "eng1", full_name: "Eli Engineer", role: "Engineering/S&T/TRD", department: "Engineering" },
};

function json(body, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

// A tiny fake backend. `who` is the user returned when authenticated (or guest when guest token is used).
function fakeBackend({ who = "planner", loginOk = true, meStatus = 200, sections = [] } = {}) {
  const calls = [];
  vi.stubGlobal("fetch", vi.fn((url, options = {}) => {
    const path = new URL(url).pathname.replace("/api", "");
    const key = `${options.method || "GET"} ${path}`;
    calls.push({ key, options });
    if (key === "POST /auth/login") {
      return loginOk
        ? json({ access_token: "tok-123", token_type: "bearer", role: USERS[who].role })
        : json({ error: { code: "UNAUTHORIZED", message: "Invalid username or password" } }, 401);
    }
    if (key === "POST /auth/guest") {
      return json({ access_token: "tok-guest", token_type: "bearer", role: "viewer", user_id: "guest" });
    }
    if (key === "GET /auth/me") {
      const authHeader = options.headers && options.headers.Authorization;
      if (meStatus !== 200) {
        return json({ error: { code: "UNAUTHORIZED", message: "Not authenticated" } }, meStatus);
      }
      return json(authHeader === "Bearer tok-guest" ? USERS.guest : USERS[who]);
    }
    if (key === "GET /health") return json({ status: "ok" });
    if (key === "GET /sections") return json(sections);
    if (key === "GET /dashboard") return json({ scope: "network", tasks: { total_open: 0, by_severity: {}, overdue_count: 0 }, resources: { total: 0, by_status: {}, readiness_pct: 100 }, traffic: { total_movements: 0 }, blocks: { total_blocks: 0, overrun_count: 0 }, top_risk: [] });
    if (key === "GET /health-map") return json({ generated_at: "2026-09-21T00:00:00", method: "rule", summary: {}, sections: [] });
    if (key === "GET /alerts") return json([]);
    if (key === "GET /plans") return json([]);
    if (key === "GET /traffic") return json([]);
    return json({ error: { code: "NOT_FOUND", message: "nope" } }, 404);
  }));
  return calls;
}

function renderApp(path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}

async function openAndSignIn(user) {
  await user.click(await screen.findByRole("button", { name: "Sign in" }));
  await user.type(screen.getByLabelText("Username"), "someone");
  await user.type(screen.getByLabelText("Password"), "secret-pass");
  const buttons = screen.getAllByRole("button", { name: "Sign in" });
  await user.click(buttons[buttons.length - 1]);
}

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  setForbiddenHandler(null);
  setGuestRefreshHandler(null);
  vi.unstubAllGlobals();
});

describe("viewer default and sign in modal", () => {
  it("fetches a guest token on load without storing it in localStorage and opens on Dashboard as Viewer (read-only)", async () => {
    const calls = fakeBackend();
    renderApp("/");

    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.getByText("Viewer (read-only)", { selector: ".role-chip" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument();
    expect(localStorage.getItem("thinksync.token")).toBeNull();

    const guestCall = calls.find((c) => c.key === "POST /auth/guest");
    expect(guestCall).toBeDefined();
    const meCall = calls.find((c) => c.key === "GET /auth/me");
    expect(meCall.options.headers.Authorization).toBe("Bearer tok-guest");
    const dashCall = calls.find((c) => c.key === "GET /dashboard");
    expect(dashCall.options.headers.Authorization).toBe("Bearer tok-guest");
  });

  it("opens a compact sign-in modal with focus, Esc close, and signs in + refetches", async () => {
    const calls = fakeBackend({ who: "planner" });
    const user = userEvent.setup();
    renderApp("/");

    await user.click(await screen.findByRole("button", { name: "Sign in" }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toBeInTheDocument();
    expect(screen.getByText("The demo server may take a moment to wake up.")).toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Username")).toHaveFocus());

    // Esc closes the modal
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    // Open again and sign in
    await openAndSignIn(user);

    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(screen.queryByText("Pia Planner")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign out" })).toHaveAccessibleDescription("Pia Planner");
    expect(screen.getByText("Planner", { selector: ".role-chip" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument();

    const login = calls.find((c) => c.key === "POST /auth/login");
    expect(login.options.headers["Content-Type"]).toBe("application/x-www-form-urlencoded");
    expect(login.options.body).toBe("username=someone&password=secret-pass");
    const meCalls = calls.filter((c) => c.key === "GET /auth/me");
    expect(meCalls.at(-1).options.headers.Authorization).toBe("Bearer tok-123");
    expect(localStorage.getItem("thinksync.token")).toBe("tok-123");

    // Dashboard data refetched after sign-in
    expect(calls.filter((c) => c.key === "GET /dashboard").length).toBeGreaterThanOrEqual(2);
  });

  it("shows an inline error and keeps the modal open when the password is wrong", async () => {
    fakeBackend({ loginOk: false });
    const user = userEvent.setup();
    renderApp("/");
    await openAndSignIn(user);

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid username or password");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(localStorage.getItem("thinksync.token")).toBeNull();
  });

  it("explains when the backend cannot be reached", async () => {
    fakeBackend();
    const user = userEvent.setup();
    renderApp("/");
    await user.click(await screen.findByRole("button", { name: "Sign in" }));
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("Failed to fetch"))));
    await user.type(screen.getByLabelText("Username"), "someone");
    await user.type(screen.getByLabelText("Password"), "secret-pass");
    const buttons = screen.getAllByRole("button", { name: "Sign in" });
    await user.click(buttons[buttons.length - 1]);
    expect(await screen.findByRole("alert")).toHaveTextContent("Cannot reach the server");
  });

  it("keeps the modal sign-in button disabled until both fields are filled", async () => {
    fakeBackend();
    const user = userEvent.setup();
    renderApp("/");
    await user.click(await screen.findByRole("button", { name: "Sign in" }));
    const buttons = screen.getAllByRole("button", { name: "Sign in" });
    expect(buttons[buttons.length - 1]).toBeDisabled();
  });
});

describe("saved sign-in and sign out", () => {
  it("restores the session from a saved token", async () => {
    localStorage.setItem("thinksync.token", "tok-saved");
    fakeBackend({ who: "viewer" });
    renderApp("/");
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.queryByText("viewer1")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign out" })).toHaveAccessibleDescription("viewer1");
    expect(screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument();
  });

  it("falls back to viewer state and forgets a token the server rejects", async () => {
    localStorage.setItem("thinksync.token", "tok-bad");
    fakeBackend({ meStatus: 401 });
    renderApp("/");
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.getByText("Viewer (read-only)", { selector: ".role-chip" })).toBeInTheDocument();
    expect(localStorage.getItem("thinksync.token")).toBeNull();
  });

  it("signs out back to viewer state on the same page and fetches a new guest token", async () => {
    localStorage.setItem("thinksync.token", "tok-saved");
    const calls = fakeBackend({ who: "planner" });
    const user = userEvent.setup();
    renderApp("/plans");
    expect(await screen.findByRole("heading", { name: "Plan a block" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByText("Viewer (read-only)", { selector: ".role-chip" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Plan a block" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Saved plans" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
    expect(localStorage.getItem("thinksync.token")).toBeNull();
    expect(calls.filter((c) => c.key === "POST /auth/guest").length).toBe(1);
  });

  it("refreshes an expired guest token once on 401 and retries the request", async () => {
    let taskAttempts = 0;
    const calls = [];
    vi.stubGlobal("fetch", vi.fn((url, options = {}) => {
      const path = new URL(url).pathname.replace("/api", "");
      const key = `${options.method || "GET"} ${path}`;
      calls.push({ key, options });
      if (key === "POST /auth/guest") {
        const tok = calls.filter((c) => c.key === "POST /auth/guest").length === 1 ? "tok-guest-1" : "tok-guest-2";
        return json({ access_token: tok, token_type: "bearer", role: "viewer", user_id: "guest" });
      }
      if (key === "GET /auth/me") return json(USERS.guest);
      if (key === "GET /tasks") {
        taskAttempts += 1;
        if (taskAttempts === 1) return json({ error: { code: "UNAUTHORIZED", message: "Not authenticated" } }, 401);
        return json([]);
      }
      return json([]);
    }));
    renderApp("/");
    await screen.findByRole("heading", { name: "Dashboard" });

    const result = await api("/tasks");
    expect(result).toEqual([]);
    expect(taskAttempts).toBe(2);
    expect(calls.filter((c) => c.key === "POST /auth/guest").length).toBe(2);
    const taskCalls = calls.filter((c) => c.key === "GET /tasks");
    expect(taskCalls[1].options.headers.Authorization).toBe("Bearer tok-guest-2");
  });
});

describe("roles and sidebar navigation", () => {
  it("places Settings last in the shared sidebar", async () => {
    fakeBackend({ who: "guest" });
    renderApp("/settings");
    const nav = await screen.findByRole("navigation", { name: "Main" });
    const links = within(nav).getAllByRole("link");
    expect(links.at(-1)).toHaveAccessibleName("Settings");
  });

  it("lets Viewers open Plan a block from the sidebar with Generate plans disabled", async () => {
    fakeBackend({ who: "guest" });
    renderApp("/optimize");
    expect(await screen.findByRole("heading", { name: "Plan a block" })).toBeInTheDocument();
    const submitBtn = screen.getByRole("button", { name: "Generate plans" });
    expect(submitBtn).toBeDisabled();
    expect(submitBtn).toHaveAccessibleDescription("Sign in as a Planner or Admin to generate plans.");
    expect(screen.getByRole("link", { name: "Plan a block" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Urgent tasks" })).toBeInTheDocument();
  });

  it("lets a Planner open Plan a block with Generate plans enabled", async () => {
    localStorage.setItem("thinksync.token", "t");
    fakeBackend({ who: "planner", sections: [{ section_id: "SEC-01" }] });
    renderApp("/optimize");
    expect(await screen.findByRole("heading", { name: "Plan a block" })).toBeInTheDocument();
    await screen.findByRole("option", { name: "SEC-01" });
    await userEvent.setup().selectOptions(screen.getByLabelText("Section"), "SEC-01");
    expect(screen.getByRole("button", { name: "Generate plans" })).toBeEnabled();
  });

  it("labels department users with their team", async () => {
    localStorage.setItem("thinksync.token", "t");
    fakeBackend({ who: "eng" });
    renderApp("/");
    expect(await screen.findByText("Engineering team", { selector: ".role-chip" })).toBeInTheDocument();
  });

  it("shows a friendly page for an unknown address", async () => {
    fakeBackend({ who: "viewer" });
    renderApp("/nowhere");
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });
});

describe("401 and 403 handling", () => {
  it("does not open the sign-in modal when a GET request returns 401 or 403", async () => {
    fakeBackend({ who: "guest" });
    renderApp("/");
    await screen.findByRole("heading", { name: "Dashboard" });

    vi.stubGlobal("fetch", vi.fn(() => json({ error: { code: "UNAUTHORIZED", message: "Not authenticated" } }, 401)));
    await expect(api("/tasks")).rejects.toMatchObject({ status: 401 });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    vi.stubGlobal("fetch", vi.fn(() => json({ error: { code: "FORBIDDEN", message: "Forbidden" } }, 403)));
    await expect(api("/tasks")).rejects.toMatchObject({ status: 403 });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.queryByText("You need to sign in with an account that can make this change")).not.toBeInTheDocument();
  });

  it("opens the sign-in modal with a message on write 401 without crashing", async () => {
    localStorage.setItem("thinksync.token", "t");
    fakeBackend({ who: "planner" });
    renderApp("/");
    await screen.findByRole("heading", { name: "Dashboard" });

    vi.stubGlobal("fetch", vi.fn(() => json({ error: { code: "UNAUTHORIZED", message: "Not authenticated" } }, 401)));
    await expect(api("/optimize", { method: "POST", json: {} })).rejects.toMatchObject({ status: 401 });

    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    expect(screen.getAllByText("You need to sign in with an account that can make this change").length).toBeGreaterThan(0);
    expect(localStorage.getItem("thinksync.token")).toBeNull();
  });

  it("shows a short message on 403 without logging out of viewer state", async () => {
    fakeBackend({ who: "guest" });
    renderApp("/");
    await screen.findByRole("heading", { name: "Dashboard" });

    vi.stubGlobal("fetch", vi.fn(() => json({ error: { code: "FORBIDDEN", message: "Forbidden" } }, 403)));
    await expect(api("/optimize", { method: "POST", json: {} })).rejects.toMatchObject({ status: 403 });

    expect(await screen.findByText("You need to sign in with an account that can make this change")).toBeInTheDocument();
    expect(screen.getByText("Viewer (read-only)", { selector: ".role-chip" })).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});

describe("dashboard shell", () => {
  it("omits the notification bell", async () => {
    fakeBackend();
    renderApp("/");
    await screen.findByRole("heading", { name: "Dashboard" });
    expect(screen.queryByRole("link", { name: /Alerts \(\d+ open\)/ })).not.toBeInTheDocument();
  });
});

describe("api client", () => {
  it("triggers the unauthorized handler when a write request answers 401", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    setToken("tok");
    vi.stubGlobal("fetch", vi.fn(() => json({ error: { code: "UNAUTHORIZED", message: "Not authenticated" } }, 401)));
    await expect(api("/optimize", { method: "POST", json: {} })).rejects.toMatchObject({ status: 401 });
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("does not trigger the unauthorized handler when a GET request answers 401", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    vi.stubGlobal("fetch", vi.fn(() => json({ error: { code: "UNAUTHORIZED", message: "Not authenticated" } }, 401)));
    await expect(api("/tasks")).rejects.toMatchObject({ status: 401 });
    expect(handler).not.toHaveBeenCalled();
  });

  it("does not trigger the unauthorized handler for a failed login", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    setToken("tok");
    vi.stubGlobal("fetch", vi.fn(() => json({ error: { code: "UNAUTHORIZED", message: "Invalid username or password" } }, 401)));
    await expect(api("/auth/login", { method: "POST", form: { username: "a", password: "b" }, auth: false })).rejects.toThrow("Invalid username or password");
    expect(handler).not.toHaveBeenCalled();
  });

  it("builds query strings and skips empty values", async () => {
    const spy = vi.fn(() => json([]));
    vi.stubGlobal("fetch", spy);
    await api("/tasks", { params: { limit: 5, department: "", section_id: null, severity: "High" } });
    expect(spy.mock.calls[0][0]).toMatch(/\/tasks\?limit=5&severity=High$/);
  });

  it("joins validation details into one readable message", async () => {
    vi.stubGlobal("fetch", vi.fn(() => json({ error: { code: "VALIDATION_ERROR", message: "Request validation failed",
      details: [{ field: "", message: "end_date must be after start_date" }] } }, 400)));
    await expect(api("/optimize", { method: "POST", json: {} })).rejects.toThrow("Request validation failed: end_date must be after start_date");
  });
});
