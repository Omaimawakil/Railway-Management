import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setToken, setUnauthorizedHandler } from "../api/client";

const movements = Array.from({ length: 26 }, (_, i) => ({
  movement_id: `M-${i}`, train_id: `T-${i}`, train_category: i % 2 ? "goods" : "passenger",
  section_id: "SEC-1", geo: { origin_station: "Ranchi", destination_station: "Muri" },
  scheduled_entry: i ? "2026-04-02T12:30:00Z" : "2026-04-01T09:15:00Z", delay_minutes: i,
  corridor_status: "Available",
}));

function setup(fail = false, rows = movements) {
  const calls = [];
  vi.stubGlobal("fetch", vi.fn((url) => {
    const u = new URL(url);
    let body;
    let status = 200;
    if (u.pathname.endsWith("/auth/me")) body = { user_id: "u", username: "viewer", role: "Viewer" };
    else if (u.pathname.endsWith("/sections")) body = [{ section_id: "SEC-1" }];
    else {
      calls.push(u.searchParams);
      if (fail) { status = 500; body = { error: { message: "Traffic unavailable" } }; }
      else {
        const category = u.searchParams.get("train_category");
        const filtered = rows.filter((r) => !category || r.train_category === category);
        const skip = Number(u.searchParams.get("skip"));
        body = filtered.slice(skip, skip + Number(u.searchParams.get("limit")));
      }
    }
    return Promise.resolve(new Response(JSON.stringify(body), { status }));
  }));
  localStorage.setItem("thinksync.token", "tok");
  render(<MemoryRouter initialEntries={["/traffic"]}><AuthProvider><App /></AuthProvider></MemoryRouter>);
  return calls;
}

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("train traffic", () => {
  it("shows movements and pages through the API", async () => {
    const calls = setup();
    const user = userEvent.setup();
    expect(await screen.findByText("T-0")).toBeInTheDocument();
    expect(screen.getAllByText("Ranchi to Muri")).toHaveLength(25);
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("T-25")).toBeInTheDocument();
    expect(calls.at(-1).get("skip")).toBe("25");
    await user.selectOptions(screen.getByLabelText("Train category"), "goods");
    await waitFor(() => expect(calls.at(-1).get("train_category")).toBe("goods"));
    expect(await screen.findByText("T-1")).toBeInTheDocument();
  });

  it("filters scheduled dates inclusively", async () => {
    setup();
    const user = userEvent.setup();
    await screen.findByText("T-0");
    await user.type(screen.getByLabelText("Scheduled through"), "2026-04-01");
    expect(await screen.findByText("T-0")).toBeInTheDocument();
    expect(screen.queryByText("T-1")).not.toBeInTheDocument();
  });

  it("shows an empty state", async () => {
    setup(false, []);
    expect(await screen.findByText("No train movements match these filters.")).toBeInTheDocument();
  });

  it("shows API errors", async () => {
    setup(true);
    expect(await screen.findByRole("alert")).toHaveTextContent("Traffic unavailable");
  });
});
