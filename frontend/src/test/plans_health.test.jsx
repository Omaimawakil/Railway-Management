import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setToken, setUnauthorizedHandler } from "../api/client";

const USERS = {
  planner: { user_id: "u2", username: "planner1", full_name: "Pia Planner", role: "Planner", department: null },
  viewer: { user_id: "u3", username: "viewer1", full_name: null, role: "Viewer", department: null },
  eng: { user_id: "u4", username: "eng1", full_name: "Eli Engineer", role: "Engineering/S&T/TRD", department: "Engineering" },
};

const SECTIONS = [
  { section_id: "SEC-01", division: "Ranchi", origin_station: "Ranchi", destination_station: "Muri" },
  { section_id: "SEC-02", division: "Chakradharpur", origin_station: "Tatanagar", destination_station: "Chakradharpur" },
];

function option(label, start, end, extra = {}) {
  return {
    label, start, end, block_minutes: 150, work_minutes: 120, buffer_minutes: 30, block_type: "Mixed block",
    impact: label === "A" ? "Low" : "Medium", impact_index: 40, expected_trains: 1.5, overrun_risk_pct: 10, confidence_pct: 90,
    resource_readiness_pct: 100, maintenance_value: 55.5, value_per_block_min: 0.4, score: 80,
    tasks: [{ sequence: 1, task_id: `T-${label}1`, department: "Engineering", defect_type: "Rail crack", severity: "Critical",
      risk_score: 90, overdue_hours: 30, est_duration_min: 75, duration_range_min: [60, 95], value: 40 }],
    reasons: [`Reason for plan ${label}`], ...extra,
  };
}

const PLAN = {
  plan_id: "PLAN-2026-001", section_id: "SEC-01", planning_horizon: "Weekly", departments: ["Engineering", "S&T"],
  start_date: "2026-03-05T00:00:00", end_date: "2026-03-12T00:00:00", objective: "maximize_maintenance_value",
  status: "Generated", recommended: "A",
  plans: [option("A", "2026-03-05T02:00:00", "2026-03-05T04:30:00"), option("B", "2026-03-05T09:00:00", "2026-03-05T11:30:00"), option("C", "2026-03-05T13:00:00", "2026-03-05T14:00:00")],
  explanation: "Plan A: low traffic impact window.",
  warnings: ["No available supervisor resource recorded for Engineering in this section - confirm before the block."],
  deferred_tasks: [{ task_id: "T-X9", department: "TRD", severity: "High", reason: "machine not available" }],
  summary: { tasks_considered: 40, tasks_ready: 12 },
  method: "Some optimiser description from the backend.",
  constraints: {}, created_at: "2026-03-01T09:00:00", created_by: "u2", replanned_from: null, trigger: null, changes: [],
};

const HEALTH = {
  generated_at: "2026-03-01T09:00:00", method: "risk_index explanation from the backend",
  summary: { Healthy: 20, Watch: 15, "At Risk": 10, Critical: 7 },
  sections: [
    { section_id: "SEC-01", division: "Ranchi", origin_station: "Ranchi", destination_station: "Muri", open_tasks: 90, critical_open: 50, overdue_open: 70,
      avg_open_risk: 80.2, block_overrun_rate_pct: 12.5, resource_readiness_pct: 60, risk_index: 78.4, status: "Critical" },
    { section_id: "SEC-02", division: "Chakradharpur", origin_station: "Tatanagar", destination_station: "Chakradharpur", open_tasks: 10, critical_open: 1, overdue_open: 2,
      avg_open_risk: 40, block_overrun_rate_pct: null, resource_readiness_pct: 90, risk_index: 30, status: "Healthy" },
  ],
};

function reply(body, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

function fakeBackend(who, routes) {
  const calls = [];
  vi.stubGlobal("fetch", vi.fn((url, options = {}) => {
    const u = new URL(url);
    const key = `${options.method || "GET"} ${u.pathname.replace("/api", "")}`;
    calls.push({ key, search: u.searchParams, body: options.body ? JSON.parse(options.body) : null });
    if (key === "GET /auth/me") return reply(USERS[who]);
    if (key === "GET /sections") return reply(SECTIONS);
    const handler = routes[key];
    if (handler === undefined && key === "GET /plans") return reply([]);
    if (handler === undefined && key.startsWith("GET /plans/") && Array.isArray(routes["GET /plans"])) {
      const plan = routes["GET /plans"].find((p) => key === `GET /plans/${p.plan_id}`);
      if (plan) return reply(plan);
    }
    if (handler === undefined) return reply({ error: { code: "NOT_FOUND", message: `no route ${key}` } }, 404);
    const result = typeof handler === "function" ? handler(u) : handler;
    if (result instanceof Promise) return result;
    return result && result.__status ? reply(result.body, result.__status) : reply(result);
  }));
  return calls;
}

function Where() {
  const location = useLocation();
  return <div data-testid="where">{location.pathname}{location.search}</div>;
}

function renderAt(path) {
  localStorage.setItem("thinksync.token", "tok-123");
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
        <Where />
      </AuthProvider>
    </MemoryRouter>,
  );
}

const lastCall = (calls, key) => calls.filter((c) => c.key === key).at(-1);

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("section health", () => {
  it("shows status counts and the ranked sections", async () => {
    fakeBackend("viewer", { "GET /health-map": HEALTH });
    renderAt("/health");
    expect(await screen.findByText("SEC-01 · Ranchi to Muri")).toBeInTheDocument();
    const cards = screen.getByLabelText("Sections by status");
    expect(within(cards).getByText("7")).toBeInTheDocument();
    expect(within(cards).getByText("20")).toBeInTheDocument();
    expect(screen.getByText("78.4")).toBeInTheDocument();
    expect(screen.getByText("risk_index explanation from the backend")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Sections by health status" })).toBeInTheDocument();
  });

  it("sends the filters and hides the department filter for department users", async () => {
    const calls = fakeBackend("eng", { "GET /health-map": HEALTH });
    const user = userEvent.setup();
    renderAt("/health");
    await screen.findByText("SEC-01 · Ranchi to Muri");
    expect(screen.queryByLabelText("Department")).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Status"), "Critical");
    await waitFor(() => expect(lastCall(calls, "GET /health-map").search.get("status")).toBe("Critical"));
    expect(lastCall(calls, "GET /health-map").search.has("department")).toBe(false);
  });

  it("shows the server's error", async () => {
    fakeBackend("viewer", { "GET /health-map": { __status: 500, body: { error: { code: "INTERNAL_ERROR", message: "A database error occurred" } } } });
    renderAt("/health");
    expect(await screen.findByRole("alert")).toHaveTextContent("A database error occurred");
  });
});

describe("recent plans", () => {
  it("redirects the list and loads the latest plan by default", async () => {
    fakeBackend("viewer", { "GET /plans": [PLAN], "GET /plans/PLAN-2026-001": PLAN });
    renderAt("/plans");
    expect(await screen.findByText(/Showing PLAN-2026-001/)).toBeInTheDocument();
    expect(screen.getByLabelText("Recent plans")).toHaveValue("PLAN-2026-001");
    expect(screen.getByTestId("where")).toHaveTextContent("/optimize?plan=PLAN-2026-001");
    expect(screen.queryByRole("link", { name: "Saved plans" })).not.toBeInTheDocument();
  });

  it("says so when there are no plans", async () => {
    fakeBackend("viewer", { "GET /plans": [] });
    renderAt("/plans");
    expect(await screen.findByText(/Choose a section and generate plans/)).toBeInTheDocument();
  });

  it("loads another plan and updates the URL", async () => {
    const older = { ...PLAN, plan_id: "PLAN-2026-000", status: "Superseded" };
    const calls = fakeBackend("viewer", { "GET /plans": [PLAN, older], "GET /plans/PLAN-2026-001": PLAN, "GET /plans/PLAN-2026-000": older });
    const user = userEvent.setup();
    renderAt("/optimize");
    await screen.findByText(/Showing PLAN-2026-001/);
    await user.selectOptions(screen.getByLabelText("Recent plans"), older.plan_id);
    await screen.findByText(/Showing PLAN-2026-000/);
    expect(screen.getByTestId("where")).toHaveTextContent("/optimize?plan=PLAN-2026-000");
    expect(lastCall(calls, "GET /plans").search.get("limit")).toBe("20");
    expect(lastCall(calls, "GET /plans/PLAN-2026-000")).toBeDefined();
  });

  it("falls back when a shared plan is missing", async () => {
    fakeBackend("viewer", { "GET /plans": [PLAN], "GET /plans/NOPE": { __status: 404, body: { error: { message: "Not found" } } }, "GET /plans/PLAN-2026-001": PLAN });
    renderAt("/optimize?plan=NOPE");
    expect(await screen.findByText(/Plan NOPE was not found/)).toBeInTheDocument();
    await screen.findByText(/Showing PLAN-2026-001/);
    expect(screen.getByTestId("where")).toHaveTextContent("/optimize?plan=PLAN-2026-001");
  });

  it("redirects old detail links to the selected plan", async () => {
    fakeBackend("viewer", { "GET /plans/PLAN-2026-001": PLAN });
    renderAt("/plans/PLAN-2026-001");
    await screen.findByText(/Showing PLAN-2026-001/);
    expect(screen.getByTestId("where")).toHaveTextContent("/optimize?plan=PLAN-2026-001");
  });
});

describe("plan detail", () => {
  it("shows the recommended option first and switches between A, B and C", async () => {
    fakeBackend("viewer", { "GET /plans/PLAN-2026-001": PLAN });
    const user = userEvent.setup();
    renderAt("/plans/PLAN-2026-001");
    await user.click(await screen.findByText("Plan details and work orders"));
    expect(await screen.findByRole("heading", { name: /Plan A:/ })).toBeInTheDocument();
    expect(within(document.getElementById("plan-details")).getByText("Reason for plan A")).toBeInTheDocument();
    expect(screen.getByText(/1 h 15 min/)).toBeInTheDocument();
    expect(screen.getByText(/supervisor resource/)).toBeInTheDocument();
    expect(screen.queryByText("T-X9")).not.toBeInTheDocument();
    expect(screen.getByText("Some optimiser description from the backend.")).toBeInTheDocument();
    expect(screen.getByText("Tasks ready")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Plan C" }));
    expect(screen.getByRole("heading", { name: /Plan C:/ })).toBeInTheDocument();
    expect(screen.getByText("Reason for plan C")).toBeInTheDocument();
    expect(within(document.getElementById("plan-details")).queryByText("Reason for plan A")).not.toBeInTheDocument();
  });

  it("shows side-by-side comparison cards, recommendation reasons, and comparison chart", async () => {
    fakeBackend("viewer", { "GET /plans/PLAN-2026-001": PLAN });
    const user = userEvent.setup();
    renderAt("/plans/PLAN-2026-001");

    const comparison = await screen.findByRole("table", { name: "Plan comparison" });
    expect(within(comparison).getByText("Plan A")).toBeInTheDocument();
    expect(within(comparison).getByText("Plan B")).toBeInTheDocument();
    expect(within(comparison).getByText("Plan C")).toBeInTheDocument();

    expect(screen.getByRole("heading", { name: "Why Plan A is recommended" })).toBeInTheDocument();
    expect(within(comparison).getByText("Confidence")).toBeInTheDocument();
    expect(screen.getByText("Recommended")).toBeInTheDocument();
  });

  it("does not offer replanning to Viewers", async () => {
    fakeBackend("viewer", { "GET /plans/PLAN-2026-001": PLAN });
    renderAt("/plans/PLAN-2026-001");
    await screen.findByRole("heading", { name: /Plan A:/ });
    expect(screen.queryByRole("heading", { name: "Replan" })).not.toBeInTheDocument();
  });

  it("explains instead of offering replan for a superseded plan", async () => {
    fakeBackend("planner", { "GET /plans/PLAN-2026-001": { ...PLAN, status: "Superseded" } });
    renderAt("/plans/PLAN-2026-001");
    expect(await screen.findByText(/already replanned/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Replan" })).not.toBeInTheDocument();
  });

  it("shows what changed on a replanned plan", async () => {
    fakeBackend("viewer", { "GET /plans/PLAN-2026-002": { ...PLAN, plan_id: "PLAN-2026-002", replanned_from: "PLAN-2026-001", trigger: "late_train", changes: ["Plan A moved to Fri 06 Mar 02:00-04:30"] } });
    renderAt("/plans/PLAN-2026-002");
    expect(await screen.findByText(/a train running late/)).toBeInTheDocument();
    expect(screen.getByText("Plan A moved to Fri 06 Mar 02:00-04:30")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "PLAN-2026-001" })).toBeInTheDocument();
  });

  it("shows a clear message when the plan does not exist", async () => {
    fakeBackend("viewer", { "GET /plans/NOPE": { __status: 404, body: { error: { code: "NOT_FOUND", message: "Plan 'NOPE' not found" } } } });
    renderAt("/plans/NOPE");
    expect(await screen.findByRole("alert")).toHaveTextContent("Plan 'NOPE' not found");
  });

  it("replans with a late train and opens the new plan", async () => {
    const calls = fakeBackend("planner", {
      "GET /plans/PLAN-2026-001": PLAN,
      "GET /plans/PLAN-2026-002": { ...PLAN, plan_id: "PLAN-2026-002", replanned_from: "PLAN-2026-001", trigger: "late_train" },
      "POST /replan": { ...PLAN, plan_id: "PLAN-2026-002", replanned_from: "PLAN-2026-001", trigger: "late_train" },
    });
    const user = userEvent.setup();
    renderAt("/plans/PLAN-2026-001");
    await screen.findByRole("heading", { name: "Replan" });
    await user.click(screen.getByRole("button", { name: "Replan" }));
    await waitFor(() => expect(screen.getByTestId("where")).toHaveTextContent("/optimize?plan=PLAN-2026-002"));
    expect(screen.getByLabelText("Recent plans").options[0].value).toBe("PLAN-2026-002");
    expect(lastCall(calls, "POST /replan").body).toEqual({ plan_id: "PLAN-2026-001", trigger: "late_train" });
    expect(await screen.findByText(/a train running late/)).toBeInTheDocument();
  });

  it("sends only the fields each trigger needs", async () => {
    const calls = fakeBackend("planner", {
      "GET /plans/PLAN-2026-001": PLAN,
      "GET /plans/PLAN-2026-002": { ...PLAN, plan_id: "PLAN-2026-002" },
      "POST /replan": { ...PLAN, plan_id: "PLAN-2026-002" },
    });
    const user = userEvent.setup();
    renderAt("/plans/PLAN-2026-001");
    await screen.findByRole("heading", { name: "Replan" });

    await user.selectOptions(screen.getByLabelText("What changed?"), "higher_overrun_risk");
    await user.clear(screen.getByLabelText("Extra buffer (minutes)"));
    await user.type(screen.getByLabelText("Extra buffer (minutes)"), "30");
    await user.click(screen.getByRole("button", { name: "Replan" }));
    await waitFor(() => expect(lastCall(calls, "POST /replan")).toBeDefined());
    expect(lastCall(calls, "POST /replan").body).toEqual({ plan_id: "PLAN-2026-001", trigger: "higher_overrun_risk", extra_buffer_min: 30 });
  });

  it("checks required replan fields before calling the server", async () => {
    const calls = fakeBackend("planner", { "GET /plans/PLAN-2026-001": PLAN });
    const user = userEvent.setup();
    renderAt("/plans/PLAN-2026-001");
    await screen.findByRole("heading", { name: "Replan" });

    await user.selectOptions(screen.getByLabelText("What changed?"), "emergency_task");
    await user.click(screen.getByRole("button", { name: "Replan" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Enter the emergency task's ID.");

    await user.selectOptions(screen.getByLabelText("What changed?"), "resource_unavailable");
    await user.click(screen.getByRole("button", { name: "Replan" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Choose a department or a task.");

    await user.selectOptions(screen.getByLabelText("What changed?"), "late_train");
    await user.type(screen.getByLabelText("Avoid from (optional)"), "2026-03-05T10:00");
    await user.click(screen.getByRole("button", { name: "Replan" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Give both times");
    expect(calls.some((c) => c.key === "POST /replan")).toBe(false);
  });

  it("shows the server's message when replanning is refused", async () => {
    fakeBackend("planner", {
      "GET /plans/PLAN-2026-001": PLAN,
      "POST /replan": { __status: 409, body: { error: { code: "CONFLICT", message: "Plan PLAN-2026-001 was already replanned; replan from the newest plan for this section" } } },
    });
    const user = userEvent.setup();
    renderAt("/plans/PLAN-2026-001");
    await screen.findByRole("heading", { name: "Replan" });
    await user.click(screen.getByRole("button", { name: "Replan" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("already replanned");
  });
});

describe("plan a block", () => {
  function fakeOptimizeBackend(who, routes) {
    return fakeBackend(who, { "GET /plans": [], ...routes });
  }

  it("shows the latest saved plan to a viewer without enabling generation", async () => {
    const calls = fakeOptimizeBackend("viewer", { "GET /plans": [PLAN] });
    renderAt("/optimize");
    expect(await screen.findByText(/Showing PLAN-2026-001/)).toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(3);
    expect(screen.queryByRole("heading", { name: "Key assumptions" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Deferred tasks" })).not.toBeInTheDocument();
    expect(screen.queryByText("machine not available")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate plans" })).toBeDisabled();
    expect(lastCall(calls, "GET /plans").search.get("limit")).toBe("20");
  });

  it("replaces the latest saved plan after generating", async () => {
    fakeOptimizeBackend("planner", { "GET /plans": [PLAN], "POST /optimize": { ...PLAN, plan_id: "PLAN-NEW" } });
    const user = userEvent.setup();
    renderAt("/optimize");
    await screen.findByText(/Showing PLAN-2026-001/);
    await user.selectOptions(screen.getByLabelText("Section"), "SEC-01");
    await user.click(screen.getByRole("button", { name: "Generate plans" }));
    expect(await screen.findByRole("link", { name: "PLAN-NEW" })).toBeInTheDocument();
    expect(screen.getByLabelText("Recent plans")).toHaveValue("PLAN-NEW");
    expect(screen.getByLabelText("Recent plans").options[0].value).toBe("PLAN-NEW");
    expect(screen.getByTestId("where")).toHaveTextContent("/optimize?plan=PLAN-NEW");
  });

  it("retries a failed latest-plan request", async () => {
    let attempts = 0;
    fakeOptimizeBackend("viewer", { "GET /plans": () => ++attempts === 1
      ? { __status: 500, body: { error: { message: "Plans unavailable" } } } : [] });
    const user = userEvent.setup();
    renderAt("/optimize");
    expect(await screen.findByRole("alert")).toHaveTextContent("Plans unavailable");
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/Choose a section and generate plans/)).toBeInTheDocument();
  });
  it("shows three results, marks the recommendation and omits missing fields", async () => {
    const partial = { ...PLAN, recommended: "B", plans: PLAN.plans.map(({ confidence_pct, ...p }) => p) };
    const calls = fakeOptimizeBackend("planner", { "POST /optimize": partial });
    const user = userEvent.setup();
    renderAt("/optimize");
    await screen.findByRole("option", { name: /SEC-01/ });
    await user.selectOptions(screen.getByLabelText("Section"), "SEC-01");
    await user.click(screen.getByRole("button", { name: "Generate plans" }));
    expect(await screen.findByRole("heading", { name: "Generated plans" })).toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(3);
    expect(within(screen.getAllByRole("article")[1]).getByText("Recommended")).toBeInTheDocument();
    expect(screen.queryByText("Confidence")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Regenerate" }));
    await screen.findByRole("heading", { name: "Generated plans" });
    expect(calls.filter((c) => c.key === "POST /optimize").map((c) => c.body)).toEqual([
      lastCall(calls, "POST /optimize").body, lastCall(calls, "POST /optimize").body,
    ]);
  });

  it("shows skeletons during generation and preserves form values on error", async () => {
    let finish;
    const pending = new Promise((resolve) => { finish = resolve; });
    fakeOptimizeBackend("planner", { "POST /optimize": pending });
    const user = userEvent.setup();
    renderAt("/optimize");
    await screen.findByRole("option", { name: /SEC-01/ });
    await user.selectOptions(screen.getByLabelText("Section"), "SEC-01");
    await user.click(screen.getByRole("button", { name: "Generate plans" }));
    expect(screen.getByRole("status", { name: "Generating plans" })).toBeInTheDocument();
    expect(screen.getByLabelText("Section")).toBeDisabled();
    finish(new Response(JSON.stringify({ error: { message: "Window unavailable" } }), { status: 409 }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Window unavailable");
    expect(screen.getByLabelText("Section")).toHaveValue("SEC-01");
    expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled();
  });

  it("shows the empty state and disables generation for viewers", async () => {
    fakeOptimizeBackend("viewer", {});
    renderAt("/optimize");
    expect(await screen.findByText("Sign in as a Planner or Admin to generate plans.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate plans" })).toBeDisabled();
  });
  it("renders the form fields and action in order", async () => {
    fakeOptimizeBackend("planner", {});
    renderAt("/optimize");
    await screen.findByRole("heading", { name: "Plan a block" });
    const elements = ["Section", "Planning horizon", "Search from", "Search until (optional)"]
      .map((name) => screen.getByLabelText(name));
    elements.push(screen.getByRole("group", { name: "Departments to include" }), screen.getByRole("button", { name: "Generate plans" }));
    for (let i = 1; i < elements.length; i++) {
      expect(elements[i - 1].compareDocumentPosition(elements[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
  });

  it("requires a section before calling the server", async () => {
    const calls = fakeOptimizeBackend("planner", {});
    renderAt("/optimize");
    await screen.findByRole("heading", { name: "Plan a block" });
    expect(screen.getByRole("button", { name: "Generate plans" })).toBeDisabled();
    expect(screen.getByText("Choose a section first.")).toBeInTheDocument();
    expect(calls.some((c) => c.key === "POST /optimize")).toBe(false);
  });

  it("needs at least one department", async () => {
    fakeOptimizeBackend("planner", {});
    const user = userEvent.setup();
    renderAt("/optimize");
    await screen.findByRole("option", { name: /SEC-01/ });
    await user.selectOptions(screen.getByLabelText("Section"), "SEC-01");
    for (const d of ["Engineering", "S&T", "TRD"]) await user.click(screen.getByLabelText(d));
    await user.click(screen.getByRole("button", { name: "Generate plans" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Choose at least one department.");
  });

  it("sends the request and links to the saved plan", async () => {
    const calls = fakeOptimizeBackend("planner", {
      "POST /optimize": PLAN,
      "GET /plans/PLAN-2026-001": PLAN,
    });
    const user = userEvent.setup();
    renderAt("/optimize");
    await screen.findByRole("option", { name: /SEC-01/ });
    await user.selectOptions(screen.getByLabelText("Section"), "SEC-01");
    await user.selectOptions(screen.getByLabelText("Planning horizon"), "Daily");
    await user.click(screen.getByLabelText("TRD"));
    await user.click(screen.getByRole("button", { name: "Generate plans" }));

    expect(await screen.findByRole("link", { name: "PLAN-2026-001" })).toHaveAttribute("href", "/optimize?plan=PLAN-2026-001");
    expect(screen.getByTestId("where")).toHaveTextContent("/optimize");
    const body = lastCall(calls, "POST /optimize").body;
    expect(body.section_id).toBe("SEC-01");
    expect(body.planning_horizon).toBe("Daily");
    expect(body.departments).toEqual(["Engineering", "S&T"]);
    expect(body.start_date).toMatch(/^\d{4}-\d{2}-\d{2}T00:00$/);
    expect(body).not.toHaveProperty("end_date");
    expect(screen.getByRole("heading", { name: "Plan A" })).toBeInTheDocument();
  });

  it("shows the server's validation message", async () => {
    fakeOptimizeBackend("planner", {
      "POST /optimize": { __status: 400, body: { error: { code: "VALIDATION_ERROR", message: "Request validation failed", details: [{ field: "end_date", message: "Value error, end_date must be after start_date" }] } } },
    });
    const user = userEvent.setup();
    renderAt("/optimize");
    await screen.findByRole("option", { name: /SEC-01/ });
    await user.selectOptions(screen.getByLabelText("Section"), "SEC-01");
    await user.click(screen.getByRole("button", { name: "Generate plans" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("end_date must be after start_date");
    expect(screen.getByRole("button", { name: "Generate plans" })).toBeEnabled();
  });
});
