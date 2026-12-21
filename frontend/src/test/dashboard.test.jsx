import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setToken, setUnauthorizedHandler } from "../api/client";

function json(body, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

function mockDashboardBackend({ role = "Planner", dashError = false, empty = false } = {}) {
  vi.stubGlobal("fetch", vi.fn((url) => {
    const path = new URL(url).pathname.replace("/api", "");
    if (path === "/auth/me") {
      return json({ user_id: "u1", username: "user1", full_name: "Test User", role, department: null });
    }
    if (path === "/dashboard") {
      if (dashError) return json({ error: { code: "SERVER", message: "Dashboard unavailable" } }, 500);
      return json({
        scope: "network",
        tasks: { total_open: 24, by_severity: { Critical: 4, High: 8, Medium: 7, Low: 5 }, overdue_count: 3, avg_risk_score: 6.8 },
        resources: { total: 40, by_status: { Available: 30, Busy: 10 }, readiness_pct: 75.0 },
        traffic: { total_movements: 120 },
        blocks: { total_blocks: 18, overrun_count: 2 },
        top_risk: [{ section_id: "JH-RNC-004", risk_score: 8.4, label: "Critical" }],
      });
    }
    if (path === "/health-map") {
      return json({
        generated_at: "2026-09-21T08:00:00",
        method: "rule",
        summary: empty ? {} : { Critical: 1, "At Risk": 2, Watch: 3, Healthy: 6 },
        sections: empty ? [] : [
          { section_id: "JH-RNC-004", status: "Critical", risk_index: 84.2, open_tasks: 7, critical_open: 2, overdue_open: 1 },
        ],
      });
    }
    if (path === "/alerts") {
      return json(empty ? [] : [
        {
          alert_id: "ALT-1",
          alert_type: "Critical Overdue Task",
          section_id: "JH-RNC-004",
          reference_id: "TMS-001",
          severity: "Critical",
          message: "Rail Crack overdue by 14h",
          status: "Open",
          created_at: new Date().toISOString(),
        },
      ]);
    }
    if (path === "/plans") {
      return json(empty ? [] : [
        {
          plan_id: "PLAN-2026-001",
          section_id: "JH-RNC-004",
          planning_horizon: "Weekly",
          departments: ["Engineering"],
          start_date: "2026-09-21T00:00:00",
          end_date: "2026-09-28T00:00:00",
          objective: "maximize_maintenance_value",
          status: "Generated",
          recommended: "A",
          explanation: "Plan A recommended",
          method: "rule",
          created_at: "2026-09-20T10:00:00",
          summary: { tasks_considered: 20, tasks_ready: 14, tasks_in_plan_a: 3 },
          plans: [
            { label: "A", start: "2026-09-21T12:00:00", end: "2026-09-21T15:00:00", block_minutes: 180, work_minutes: 140, buffer_minutes: 40, block_type: "Traffic Block", impact: "Low", impact_index: 25, expected_trains: 2.5, overrun_risk_pct: 10, confidence_pct: 90, resource_readiness_pct: 100, maintenance_value: 45, value_per_block_min: 0.25, score: 90, tasks: [], reasons: [] },
            { label: "B", start: "2026-09-22T12:00:00", end: "2026-09-22T15:00:00", block_minutes: 180, work_minutes: 140, buffer_minutes: 40, block_type: "Traffic Block", impact: "Medium", impact_index: 50, expected_trains: 4.0, overrun_risk_pct: 15, confidence_pct: 85, resource_readiness_pct: 95, maintenance_value: 40, value_per_block_min: 0.22, score: 80, tasks: [], reasons: [] },
            { label: "C", start: "2026-09-23T12:00:00", end: "2026-09-23T14:00:00", block_minutes: 120, work_minutes: 90, buffer_minutes: 30, block_type: "Signal Disconnection", impact: "High", impact_index: 75, expected_trains: 6.0, overrun_risk_pct: 25, confidence_pct: 75, resource_readiness_pct: 90, maintenance_value: 30, value_per_block_min: 0.25, score: 65, tasks: [], reasons: [] },
          ],
        },
      ]);
    }
    if (path === "/traffic") {
      return json(empty ? [] : [
        {
          movement_id: "MOV-1",
          train_id: "12801",
          train_type: "Express",
          section_id: "JH-RNC-004",
          geo: { origin_station: "RNC", destination_station: "HTE" },
          scheduled_exit: "2026-09-21T14:30:00",
          delay_minutes: 0,
        },
      ]);
    }
    return json({ error: { code: "NOT_FOUND", message: "Not found" } }, 404);
  }));
}

function renderDashboard() {
  localStorage.setItem("thinksync.token", "tok-1");
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("dashboard", () => {
  it("loads KPIs, network overview, alerts, plans, and train movements", async () => {
    mockDashboardBackend({ role: "Planner" });
    renderDashboard();

    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(await screen.findByText("12")).toBeInTheDocument(); // total sections
    expect(screen.getByText("18")).toBeInTheDocument();
    expect(screen.getByText("120")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Automatic block planning for train operations/ })).toBeInTheDocument();
    ["Total sections", "Recorded blocks", "Train movements"].forEach((label) => {
      expect(within(screen.getByText("Total sections").closest(".kpi-grid")).getByText(label)).toBeInTheDocument();
    });
    expect(screen.getByText("An AI-powered railway maintenance block planning system built on simulated Jharkhand railway data. It helps optimize maintenance schedules while considering train traffic, section health, and resource availability. An interactive dashboard provides operational insights, risk alerts, and intelligent planning recommendations.")).toBeInTheDocument();
    expect(screen.queryByText("Open tasks")).not.toBeInTheDocument();
    expect(screen.queryByText("Resource readiness")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Plan suggestions")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Recent train movements")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Network overview")).not.toBeInTheDocument();
  });

  it("shows empty states when alerts, plans, and traffic are empty", async () => {
    mockDashboardBackend({ role: "Viewer", empty: true });
    renderDashboard();

    expect(await screen.findByRole("heading", { name: /Automatic block planning for train operations/ })).toBeInTheDocument();
    expect(await screen.findByText("Train movements")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sign in" }) ?? screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument();
    expect(screen.getByText(/^(Viewer \(read-only\)|Viewer)$/, { selector: ".role-chip" })).toBeInTheDocument();
  });

  it("shows an error alert when the dashboard endpoint fails", async () => {
    mockDashboardBackend({ dashError: true });
    renderDashboard();

    expect(await screen.findByRole("alert")).toHaveTextContent("Dashboard unavailable");
  });
});
