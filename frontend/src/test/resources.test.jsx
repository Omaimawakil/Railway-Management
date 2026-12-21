import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setToken, setUnauthorizedHandler } from "../api/client";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const resourceStyles = readFileSync(resolve(process.cwd(), "src/styles/resource-summary.css"), "utf8");

const resources = [
  { resource_id: "C-1", resource_type: "Crew", section_id: "SEC-1", quantity: 6, status: "Available", is_usable: true },
  { resource_id: "C-2", resource_type: "Crew", section_id: "SEC-2", quantity: 3, status: "Reserved", is_usable: false },
  { resource_id: "M-1", resource_type: "Machine", section_id: "SEC-1", quantity: 2, status: "Available" },
  { resource_id: "S-1", resource_type: "Material", section_id: "SEC-2", quantity: 12, status: "Available" },
  { resource_id: "P-1", resource_type: "Supervisor", section_id: "SEC-1", quantity: 1, status: "Available" },
  { resource_id: "T-1", resource_type: "Tool", section_id: "SEC-2", quantity: 2, status: "Reserved" },
];

const summary = {
  overall: { total: 23, available: 20, readiness_pct: 87 },
  by_type: { Crew: { total: 9, available: 6, readiness_pct: 66.7 }, Machine: { total: 2, available: 2, readiness_pct: 100 }, Material: { total: 12, available: 12, readiness_pct: 100 } },
  by_status: { Available: 20, Reserved: 3 },
  shortages: [{ section_id: "SEC-2", section_label: "SEC-2", resource_type: "Crew", readiness_pct: 0, reason: "Only 0 of 3 Crew available" }],
};

function setupSummary(summaryResponse, rows = resources) {
  const fetch = vi.fn((url) => {
    const path = new URL(url).pathname;
    if (path.endsWith("/resources/summary")) return summaryResponse;
    const body = path.endsWith("/auth/me") ? { user_id: "u1", username: "viewer", role: "Viewer" } : rows;
    return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
  });
  vi.stubGlobal("fetch", fetch);
  localStorage.setItem("thinksync.token", "tok");
  render(<MemoryRouter initialEntries={["/resources"]}><AuthProvider><App /></AuthProvider></MemoryRouter>);
  return fetch;
}

function setup(response = resources, status = 200) {
  vi.stubGlobal("fetch", vi.fn((url) => {
    const path = new URL(url).pathname;
    const body = path.endsWith("/auth/me")
      ? { user_id: "u1", username: "viewer", role: "Viewer" }
      : response;
    const code = path.endsWith("/auth/me") ? 200 : status;
    return Promise.resolve(new Response(JSON.stringify(body), { status: code }));
  }));
  localStorage.setItem("thinksync.token", "tok");
  render(<MemoryRouter initialEntries={["/resources"]}><AuthProvider><App /></AuthProvider></MemoryRouter>);
}

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("resources", () => {
  it("renders summary cards from the response", async () => {
    const fetch = setupSummary(Promise.resolve(new Response(JSON.stringify(summary))));
    expect(await screen.findByRole("heading", { name: "Overall readiness" })).toBeInTheDocument();
    expect(screen.getByText("87%", { selector: ".resource-readiness" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Shortage alerts" })).not.toBeInTheDocument();
    expect(screen.queryByText("Only 0 of 3 Crew available")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Status breakdown" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Status breakdown" }).compareDocumentPosition(
      screen.getByRole("heading", { name: "Overall readiness" })
    ) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(fetch.mock.calls.filter(([url]) => new URL(url).pathname.endsWith("/resources/summary"))).toHaveLength(1);
  });

  it("shows skeletons while the summary loads", async () => {
    let finish;
    setupSummary(new Promise((resolve) => { finish = resolve; }));
    expect(await screen.findByText("C-1")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Loading resource summary" })).toBeInTheDocument();
    finish(new Response(JSON.stringify(summary)));
    expect(await screen.findByRole("heading", { name: "Overall readiness" })).toBeInTheDocument();
  });

  it("keeps resource filters and table working if the summary fails", async () => {
    setupSummary(Promise.resolve(new Response(JSON.stringify({ error: { message: "Summary unavailable" } }), { status: 500 })));
    expect(await screen.findByText(/Resource summary unavailable/)).toBeInTheDocument();
    expect(await screen.findByText("C-1")).toBeInTheDocument();
    await userEvent.setup().selectOptions(screen.getByLabelText("Section"), "SEC-2");
    expect(screen.getByText("C-2")).toBeInTheDocument();
  });

  it("shows available quantities and filters grouped resources", async () => {
    setup();
    const user = userEvent.setup();
    await screen.findByText("C-1");
    const summary = screen.getByRole("region", { name: "Available resource quantities" });
    expect(within(summary).getByText("6")).toBeInTheDocument();
    expect(within(summary).getByText("12")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Section"), "SEC-2");
    expect(screen.queryByText("C-1")).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Status"), "Reserved");
    expect(screen.getByText("C-2")).toBeInTheDocument();
    expect(screen.queryByText("S-1")).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Section"), "SEC-1");
    expect(screen.getAllByText("No matching resources.")).toHaveLength(5);
  });

  it("renders five resource tables in type order", async () => {
    setupSummary(Promise.resolve(new Response(JSON.stringify(summary))));
    await screen.findByText("C-1");
    const types = ["Crew", "Machine", "Material", "Supervisor", "Tool"];
    expect(screen.getAllByRole("table")).toHaveLength(5);
    for (const type of types) {
      const card = screen.getByRole("region", { name: `${type} resources` });
      expect(within(card).getByRole("heading", { name: type })).toBeInTheDocument();
      expect(within(card).getByRole("table")).toBeInTheDocument();
    }
    expect(screen.getAllByRole("table").map((table) => table.getAttribute("aria-label")))
      .toEqual(types.map((type) => `${type} resources`));
  });

  it("filters every type and keeps empty cards visible", async () => {
    const types = ["Crew", "Machine", "Material", "Supervisor", "Tool"];
    const rows = types.flatMap((type) => ["SEC-1", "SEC-2"].map((section) => ({
      resource_id: `${type}-${section}`, resource_type: type, section_id: section,
      status: section === "SEC-1" ? "Available" : "Reserved", quantity: 1,
    })));
    setupSummary(Promise.resolve(new Response(JSON.stringify(summary))), rows);
    const actor = userEvent.setup();
    await screen.findByText("Crew-SEC-1");
    await actor.selectOptions(screen.getByLabelText("Section"), "SEC-1");
    for (const type of types) {
      expect(screen.getByText(`${type}-SEC-1`)).toBeInTheDocument();
      expect(screen.queryByText(`${type}-SEC-2`)).not.toBeInTheDocument();
    }
    await actor.selectOptions(screen.getByLabelText("Status"), "Reserved");
    expect(screen.getAllByText("No matching resources.")).toHaveLength(5);
    for (const type of types) expect(screen.getByRole("heading", { name: type })).toBeInTheDocument();
  });

  it("uses two equal desktop columns without spanning type cards", async () => {
    setupSummary(Promise.resolve(new Response(JSON.stringify(summary))));
    await screen.findByText("C-1");
    const cards = ["Crew", "Machine", "Material", "Supervisor", "Tool"].map((type) =>
      screen.getByRole("region", { name: `${type} resources` }));
    expect(cards.every((card) => card.parentElement === cards[0].parentElement)).toBe(true);
    expect(resourceStyles).toMatch(/@media \(min-width: 1200px\)\s*\{\s*\.resource-type-tables\s*\{\s*grid-template-columns: repeat\(2, minmax\(0, 1fr\)\)/);
    expect(resourceStyles).not.toMatch(/\.resource-type-card[^\{]*\{[^\}]*grid-column\s*:/);
  });

  it("expands only one fixed-height table and updates counts after filtering", async () => {
    const rows = ["Crew", "Machine"].flatMap((type) => Array.from({ length: 12 }, (_, i) => ({
      resource_id: `${type}-${i}`, resource_type: type, section_id: i < 10 ? "SEC-1" : "SEC-2",
      status: i < 10 ? "Available" : "Reserved", quantity: 1,
    })));
    setupSummary(Promise.resolve(new Response(JSON.stringify(summary))), rows);
    const user = userEvent.setup();
    await screen.findByText("Crew-0");
    const crew = screen.getByRole("region", { name: "Crew resources" });
    const machine = screen.getByRole("region", { name: "Machine resources" });
    const bodies = screen.getAllByRole("region", { name: /table body$/ });
    const bodyClasses = bodies.map((body) => body.className);
    expect(resourceStyles).toMatch(/\.resource-table-viewport\s*\{[^\}]*height: 28\.75rem/);
    expect(within(crew).getByText("Showing 8 of 12")).toBeInTheDocument();
    const expand = within(crew).getByRole("button", { name: "Show all 12" });
    expect(expand).toHaveAttribute("aria-controls", bodies[0].id);
    await user.click(expand);
    expect(within(crew).getByText("Crew-11")).toBeInTheDocument();
    expect(within(crew).getByRole("button", { name: "Show less" })).toHaveAttribute("aria-expanded", "true");
    await user.click(within(machine).getByRole("button", { name: "Show all 12" }));
    expect(within(crew).queryByText("Crew-11")).not.toBeInTheDocument();
    expect(within(machine).getByText("Machine-11")).toBeInTheDocument();
    expect(bodies.map((body) => body.className)).toEqual(bodyClasses);
    await user.selectOptions(screen.getByLabelText("Section"), "SEC-1");
    for (const card of [crew, machine]) {
      expect(within(card).getByText("Showing 8 of 10")).toBeInTheDocument();
      expect(within(card).getByRole("button", { name: "Show all 10" })).toHaveAttribute("aria-expanded", "false");
    }
    await user.selectOptions(screen.getByLabelText("Status"), "Reserved");
    expect(within(crew).getByText("Showing 0 of 0")).toBeInTheDocument();
    expect(within(crew).getByText("No matching resources.")).toBeInTheDocument();
  });

  it("shows an empty state", async () => {
    setup([]);
    expect(await screen.findByText("No resources found.")).toBeInTheDocument();
  });

  it("shows the server error", async () => {
    setup({ error: { message: "Resources unavailable" } }, 500);
    expect(await screen.findByRole("alert")).toHaveTextContent("Resources unavailable");
  });
});
