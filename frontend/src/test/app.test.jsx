import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { api, setToken, setUnauthorizedHandler } from "../api/client";

const USERS = {
  planner: { user_id: "u1", username: "planner1", full_name: "Pia Planner", role: "Planner", department: null },
  viewer: { user_id: "u2", username: "viewer1", full_name: null, role: "Viewer", department: null },
  eng: { user_id: "u3", username: "eng1", full_name: "Eli Engineer", role: "Engineering/S&T/TRD", department: "Engineering" },
};

function json(body, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

// A tiny fake backend. `who` is the user a valid login returns.
function fakeBackend({ who = "planner", loginOk = true, meStatus = 200 } = {}) {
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
    if (key === "GET /auth/me") {
      return meStatus === 200
        ? json(USERS[who])
        : json({ error: { code: "UNAUTHORIZED", message: "Not authenticated" } }, meStatus);
    }
    if (key === "GET /health") return json({ status: "ok" });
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

async function signIn(user) {
  await user.type(screen.getByLabelText("Username"), "someone");
  await user.type(screen.getByLabelText("Password"), "secret-pass");
  await user.click(screen.getByRole("button", { name: "Sign in" }));
}

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("sign in", () => {
  it("shows the sign-in screen when nobody is signed in", async () => {
    fakeBackend();
    renderApp("/");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("signs in, sends the form the backend expects, and lands on Dashboard", async () => {
    const calls = fakeBackend({ who: "planner" });
    const user = userEvent.setup();
    renderApp("/");
    await signIn(user);

    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.getByText("Pia Planner")).toBeInTheDocument();
    const login = calls.find((c) => c.key === "POST /auth/login");
    expect(login.options.headers["Content-Type"]).toBe("application/x-www-form-urlencoded");
    expect(login.options.body).toBe("username=someone&password=secret-pass");
    const me = calls.find((c) => c.key === "GET /auth/me");
    expect(me.options.headers.Authorization).toBe("Bearer tok-123");
    expect(localStorage.getItem("thinksync.token")).toBe("tok-123");
  });

  it("shows the server's message when the password is wrong", async () => {
    fakeBackend({ loginOk: false });
    const user = userEvent.setup();
    renderApp("/");
    await signIn(user);
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid username or password");
    expect(screen.getByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(localStorage.getItem("thinksync.token")).toBeNull();
  });

  it("explains when the backend cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("Failed to fetch"))));
    const user = userEvent.setup();
    renderApp("/");
    await signIn(user);
    expect(await screen.findByRole("alert")).toHaveTextContent("Cannot reach the server");
  });

  it("keeps the sign-in button disabled until both fields are filled", async () => {
    fakeBackend();
    renderApp("/");
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeDisabled();
  });
});

describe("saved sign-in", () => {
  it("restores the session from a saved token", async () => {
    localStorage.setItem("thinksync.token", "tok-saved");
    fakeBackend({ who: "viewer" });
    renderApp("/");
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.getByText("viewer1")).toBeInTheDocument();
  });

  it("falls back to sign-in and forgets a token the server rejects", async () => {
    localStorage.setItem("thinksync.token", "tok-bad");
    fakeBackend({ meStatus: 401 });
    renderApp("/");
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(localStorage.getItem("thinksync.token")).toBeNull();
  });

  it("signs out", async () => {
    localStorage.setItem("thinksync.token", "tok-saved");
    fakeBackend();
    const user = userEvent.setup();
    renderApp("/");
    await user.click(await screen.findByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(localStorage.getItem("thinksync.token")).toBeNull();
  });
});

describe("roles", () => {
  it("shows Planners the planning screen", async () => {
    localStorage.setItem("thinksync.token", "t");
    fakeBackend({ who: "planner" });
    renderApp("/");
    expect((await screen.findAllByRole("link", { name: "Plan a block" })).length).toBeGreaterThan(0);
    expect(screen.getByText("Planner", { selector: ".role-chip" })).toBeInTheDocument();
  });

  it("hides planning from Viewers and blocks the address", async () => {
    localStorage.setItem("thinksync.token", "t");
    fakeBackend({ who: "viewer" });
    renderApp("/optimize");
    expect(await screen.findByRole("heading", { name: "Not available for your role" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Plan a block" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Urgent tasks" })).toBeInTheDocument();
  });

  it("labels department users with their team and hides planning", async () => {
    localStorage.setItem("thinksync.token", "t");
    fakeBackend({ who: "eng" });
    renderApp("/");
    expect(await screen.findByText("Engineering team", { selector: ".role-chip" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Plan a block" })).not.toBeInTheDocument();
  });

  it("lets a Planner open the planning screen", async () => {
    localStorage.setItem("thinksync.token", "t");
    fakeBackend({ who: "planner" });
    renderApp("/optimize");
    expect(await screen.findByRole("heading", { name: "Plan a block" })).toBeInTheDocument();
  });

  it("shows a friendly page for an unknown address", async () => {
    localStorage.setItem("thinksync.token", "t");
    fakeBackend({ who: "viewer" });
    renderApp("/nowhere");
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });
});

describe("dashboard shell", () => {
  it("shows the notification bell badge for open alerts", async () => {
    localStorage.setItem("thinksync.token", "t");
    fakeBackend();
    renderApp("/");
    expect(await screen.findByRole("link", { name: /Alerts \(0 open\)/ })).toBeInTheDocument();
  });
});

describe("api client", () => {
  it("signs the user out when the server answers 401 while signed in", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    setToken("tok");
    vi.stubGlobal("fetch", vi.fn(() => json({ error: { code: "UNAUTHORIZED", message: "Not authenticated" } }, 401)));
    await expect(api("/tasks")).rejects.toMatchObject({ status: 401 });
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("does not trigger the sign-out handler for a failed login", async () => {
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
