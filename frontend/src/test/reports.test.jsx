import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setToken, setUnauthorizedHandler } from "../api/client";

const report = {
  tasks: { total_open: 4, total_in_progress: 2, total_completed: 9, overdue_count: 1, avg_risk_score: 42, by_severity: { Critical: 1, High: 3 } },
  resources: { total: 10, readiness_pct: 80, by_status: { Available: 8, Reserved: 2 } },
  blocks: { total_blocks: 5, overrun_count: 2, total_overrun_min: 20, avg_actual_duration_min: 60 },
  traffic: { total_movements: 12, by_category: { passenger: 8, goods: 4 }, avg_delay_minutes: 3 },
  efficiency_score: 75,
};

function setup(data = report, fail = false) {
  const calls = [];
  vi.stubGlobal("fetch", vi.fn((url) => {
    const u = new URL(url);
    const isUser = u.pathname.endsWith("/auth/me");
    if (!isUser) calls.push(u);
    const body = isUser ? { user_id: "u", username: "viewer", role: "Viewer" } : fail ? { error: { message: "Report unavailable" } } : data;
    return Promise.resolve(new Response(JSON.stringify(body), { status: !isUser && fail ? 500 : 200 }));
  }));
  localStorage.setItem("thinksync.token", "tok");
  render(<MemoryRouter initialEntries={["/reports"]}><AuthProvider><App /></AuthProvider></MemoryRouter>);
  return calls;
}

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("reports", () => {
  it("loads weekly metrics and switches to a selected month", async () => {
    const calls = setup();
    const user = userEvent.setup();
    expect(await screen.findByRole("img", { name: "Report tasks by severity" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Report movements by category" })).toBeInTheDocument();
    expect(calls[0].pathname).toMatch(/reports\/weekly$/);
    expect(calls[0].searchParams.has("start_date")).toBe(true);
    await user.click(screen.getByRole("button", { name: "Monthly" }));
    await screen.findByRole("heading", { name: "Report metrics" });
    expect(calls.at(-1).pathname).toMatch(/reports\/monthly$/);
    expect(calls.at(-1).searchParams.has("year")).toBe(true);
  });

  it("shows an empty period while retaining the resource snapshot", async () => {
    setup({ tasks: { total_open: 0, total_in_progress: 0, total_completed: 0 }, blocks: { total_blocks: 0 }, traffic: { total_movements: 0 }, resources: { readiness_pct: 80 } });
    expect(await screen.findByText(/No task, block or traffic activity/)).toBeInTheDocument();
    expect(screen.getByText(/Current resource readiness/)).toBeInTheDocument();
  });

  it("shows report errors", async () => {
    setup(null, true);
    expect(await screen.findByRole("alert")).toHaveTextContent("Report unavailable");
  });

  it("exports the displayed table as CSV", async () => {
    setup();
    const user = userEvent.setup();
    const create = vi.fn(() => "blob:report");
    const revoke = vi.fn();
    vi.stubGlobal("URL", Object.assign(class extends URL {}, { createObjectURL: create, revokeObjectURL: revoke }));
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    await user.click(await screen.findByRole("button", { name: "Download CSV" }));
    expect(create).toHaveBeenCalledWith(expect.any(Blob));
    expect(revoke).toHaveBeenCalledWith("blob:report");
    expect(click).toHaveBeenCalled();
    click.mockRestore();
  });
});
