import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setToken, setUnauthorizedHandler } from "../api/client";

const USERS = {
  admin: { user_id: "u1", username: "admin", full_name: "Ada Admin", role: "Admin", department: null },
  planner: { user_id: "u2", username: "planner1", full_name: "Pia Planner", role: "Planner", department: null },
  viewer: { user_id: "u3", username: "viewer1", full_name: null, role: "Viewer", department: null },
  eng: { user_id: "u4", username: "eng1", full_name: "Eli Engineer", role: "Engineering/S&T/TRD", department: "Engineering" },
};

const TASKS = {
  total: 45, skip: 0, limit: 20,
  items: [
    { task_id: "T-1", department: "Engineering", section_id: "SEC-01", defect_type: "Rail crack", severity: "Critical", risk_score: 91.234,
      is_overdue: true, overdue_hours: 50, due_date: "2026-01-02T08:00:00", task_status: "Pending", readiness_score: 0.4,
      ready_to_start: false, shortages: ["Crew short by 2"] },
    { task_id: "T-2", department: "S&T", section_id: "SEC-02", defect_type: "Signal fault", severity: "High", risk_score: 70,
      is_overdue: false, overdue_hours: 0, due_date: "2026-02-02T08:00:00", task_status: "In Progress", readiness_score: 1,
      ready_to_start: true, shortages: [] },
  ],
};

const ALERTS = [
  { alert_id: "ALT-1", alert_type: "Critical Overdue Task", section_id: "SEC-01", reference_id: "T-1", severity: "Critical",
    message: "T-1 is 50 hours overdue", status: "Open", departments: ["Engineering"], created_at: "2026-03-01T09:00:00" },
  { alert_id: "ALT-2", alert_type: "Block Overrun", section_id: "SEC-02", reference_id: "B-9", severity: "High",
    message: "Block B-9 overran by 60 minutes", status: "Acknowledged", departments: ["S&T"], created_at: "2026-03-02T09:00:00",
    acknowledged_by: "u2", acknowledged_at: "2026-03-02T10:00:00" },
];

const SECTIONS = [{ section_id: "SEC-01", origin_station: "Ranchi", destination_station: "Muri" }];

function reply(body, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

// A tiny fake backend. `routes` maps "METHOD /path" to a body (or a function returning one).
function fakeBackend(who, routes) {
  const calls = [];
  vi.stubGlobal("fetch", vi.fn((url, options = {}) => {
    const u = new URL(url);
    const key = `${options.method || "GET"} ${u.pathname.replace("/api", "")}`;
    calls.push({ key, search: u.searchParams, body: options.body ? JSON.parse(options.body) : null });
    if (key === "GET /auth/me") return reply(USERS[who]);
    if (key === "GET /sections") return reply(SECTIONS);
    const handler = routes[key];
    if (handler === undefined) return reply({ error: { code: "NOT_FOUND", message: `no route ${key}` } }, 404);
    const result = typeof handler === "function" ? handler(u) : handler;
    return result && result.__status ? reply(result.body, result.__status) : reply(result);
  }));
  return calls;
}

function renderAt(path) {
  localStorage.setItem("thinksync.token", "tok-123");
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}

const countOf = (calls, key) => calls.filter((c) => c.key === key).length;

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("urgent tasks", () => {
  it("lists tasks with what is missing and a result count", async () => {
    fakeBackend("planner", { "GET /tasks/urgent": TASKS });
    renderAt("/tasks");
    expect(await screen.findByText("T-1")).toBeInTheDocument();
    expect(screen.getByText("Crew short by 2")).toBeInTheDocument();
    expect(screen.getByText("Ready to start")).toBeInTheDocument();
    expect(screen.getByText("2 d 2 h")).toBeInTheDocument();
    expect(screen.getByText("Showing 1–2 of 45")).toBeInTheDocument();
  });

  it("lets an Admin change a status, then reloads the list", async () => {
    const calls = fakeBackend("admin", {
      "GET /tasks/urgent": TASKS,
      "PATCH /tasks/T-1/status": { task_id: "T-1", new_status: "Completed", modified: true },
    });
    const user = userEvent.setup();
    renderAt("/tasks");
    await screen.findByText("T-1");
    await user.selectOptions(screen.getByLabelText("Status of T-1"), "Completed");

    expect(await screen.findByText("T-1 is now Completed.")).toBeInTheDocument();
    const patch = calls.find((c) => c.key === "PATCH /tasks/T-1/status");
    expect(patch.body).toEqual({ status: "Completed" });
    await waitFor(() => expect(countOf(calls, "GET /tasks/urgent")).toBe(2));
  });

  it("shows the server's message when a status change is refused", async () => {
    fakeBackend("admin", {
      "GET /tasks/urgent": TASKS,
      "PATCH /tasks/T-1/status": { __status: 403, body: { error: { code: "FORBIDDEN", message: "You can only update tasks of your own department" } } },
    });
    const user = userEvent.setup();
    renderAt("/tasks");
    await screen.findByText("T-1");
    await user.selectOptions(screen.getByLabelText("Status of T-1"), "Cancelled");
    expect(await screen.findByRole("alert")).toHaveTextContent("You can only update tasks of your own department");
  });

  it("is read-only for Planners and Viewers", async () => {
    fakeBackend("viewer", { "GET /tasks/urgent": TASKS });
    renderAt("/tasks");
    await screen.findByText("T-1");
    expect(screen.queryByLabelText("Status of T-1")).not.toBeInTheDocument();
    expect(screen.getByText("Pending")).toBeInTheDocument();
  });

  it("hides the department filter for department users and never sends it", async () => {
    const calls = fakeBackend("eng", { "GET /tasks/urgent": TASKS });
    renderAt("/tasks");
    await screen.findByText("T-1");
    expect(screen.queryByLabelText("Department")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Status of T-1")).toBeInTheDocument();
    expect(calls.find((c) => c.key === "GET /tasks/urgent").search.has("department")).toBe(false);
  });

  it("sends filters and pages through results", async () => {
    const calls = fakeBackend("planner", { "GET /tasks/urgent": TASKS });
    const user = userEvent.setup();
    renderAt("/tasks");
    await screen.findByText("T-1");

    await user.selectOptions(screen.getByLabelText("Department"), "S&T");
    await user.click(screen.getByLabelText("Overdue only"));
    await waitFor(() => {
      const last = calls.filter((c) => c.key === "GET /tasks/urgent").at(-1);
      expect(last.search.get("department")).toBe("S&T");
      expect(last.search.get("overdue_only")).toBe("true");
    });

    await user.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => {
      const last = calls.filter((c) => c.key === "GET /tasks/urgent").at(-1);
      expect(last.search.get("skip")).toBe("20");
      expect(last.search.get("limit")).toBe("20");
    });
  });

  it("shows an error message when the server fails", async () => {
    fakeBackend("planner", { "GET /tasks/urgent": { __status: 500, body: { error: { code: "INTERNAL_ERROR", message: "Internal server error" } } } });
    renderAt("/tasks");
    expect(await screen.findByRole("alert")).toHaveTextContent("Internal server error");
  });

  it("says so when nothing matches", async () => {
    fakeBackend("planner", { "GET /tasks/urgent": { total: 0, skip: 0, limit: 20, items: [] } });
    renderAt("/tasks");
    expect(await screen.findByText("No urgent tasks match these filters.")).toBeInTheDocument();
  });

  it("shows KPI summary cards and department donut above the table", async () => {
    fakeBackend("viewer", { "GET /tasks/urgent": TASKS });
    renderAt("/tasks");
    await screen.findByText("T-1");
    expect(screen.getByLabelText("Urgent task summary")).toHaveTextContent("Total urgent");
    expect(screen.getByRole("img", { name: "Urgent tasks by department" })).toBeInTheDocument();
  });
});

describe("alerts", () => {
  it("lists alerts and asks the server for one extra row to detect a next page", async () => {
    const calls = fakeBackend("viewer", { "GET /alerts": ALERTS });
    renderAt("/alerts");
    expect(await screen.findByText("T-1 is 50 hours overdue")).toBeInTheDocument();
    expect(screen.getByText("Block B-9 overran by 60 minutes")).toBeInTheDocument();
    expect(calls.find((c) => c.key === "GET /alerts").search.get("limit")).toBe("26");
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
  });

  it("gives Viewers no buttons that change anything", async () => {
    fakeBackend("viewer", { "GET /alerts": ALERTS });
    renderAt("/alerts");
    await screen.findByText("T-1 is 50 hours overdue");
    expect(screen.queryByRole("button", { name: "Refresh alerts" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Acknowledge/ })).not.toBeInTheDocument();
  });

  it("lets a Planner refresh alerts", async () => {
    const calls = fakeBackend("planner", {
      "GET /alerts": ALERTS,
      "POST /alerts/refresh": { created: 3, active_total: 2879 },
    });
    const user = userEvent.setup();
    renderAt("/alerts");
    await screen.findByText("T-1 is 50 hours overdue");
    await user.click(screen.getByRole("button", { name: "Refresh alerts" }));
    expect(await screen.findByText("3 new alerts created. 2879 active in total.")).toBeInTheDocument();
    await waitFor(() => expect(countOf(calls, "GET /alerts")).toBe(2));
  });

  it("lets a Planner acknowledge an Open alert, and only an Open one", async () => {
    const calls = fakeBackend("planner", {
      "GET /alerts": ALERTS,
      "POST /alerts/ALT-1/acknowledge": { ...ALERTS[0], status: "Acknowledged" },
    });
    const user = userEvent.setup();
    renderAt("/alerts");
    await screen.findByText("T-1 is 50 hours overdue");
    expect(screen.queryByRole("button", { name: "Acknowledge ALT-2" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Acknowledge ALT-1" }));
    expect(await screen.findByText("Alert ALT-1 acknowledged.")).toBeInTheDocument();
    expect(countOf(calls, "POST /alerts/ALT-1/acknowledge")).toBe(1);
  });

  it("lets a department user acknowledge but not refresh", async () => {
    fakeBackend("eng", { "GET /alerts": ALERTS });
    renderAt("/alerts");
    await screen.findByText("T-1 is 50 hours overdue");
    expect(screen.getByRole("button", { name: "Acknowledge ALT-1" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Refresh alerts" })).not.toBeInTheDocument();
  });

  it("sends the chosen filters", async () => {
    const calls = fakeBackend("planner", { "GET /alerts": ALERTS });
    const user = userEvent.setup();
    renderAt("/alerts");
    await screen.findByText("T-1 is 50 hours overdue");
    await user.selectOptions(screen.getByLabelText("Status"), "Resolved");
    await user.selectOptions(screen.getByLabelText("Type"), "Block Overrun");
    await waitFor(() => {
      const last = calls.filter((c) => c.key === "GET /alerts").at(-1);
      expect(last.search.get("status")).toBe("Resolved");
      expect(last.search.get("alert_type")).toBe("Block Overrun");
    });
  });

  it("shows the server's message when something fails", async () => {
    fakeBackend("planner", { "GET /alerts": { __status: 500, body: { error: { code: "INTERNAL_ERROR", message: "A database error occurred" } } } });
    renderAt("/alerts");
    expect(await screen.findByRole("alert")).toHaveTextContent("A database error occurred");
  });

  it("filters by clicking a severity chip", async () => {
    const calls = fakeBackend("viewer", { "GET /alerts": ALERTS });
    const user = userEvent.setup();
    renderAt("/alerts");
    await screen.findByText("T-1 is 50 hours overdue");
    await user.click(screen.getByRole("button", { name: "Critical (1)" }));
    await waitFor(() => {
      const last = calls.filter((c) => c.key === "GET /alerts").at(-1);
      expect(last.search.get("severity")).toBe("Critical");
    });
  });
});
