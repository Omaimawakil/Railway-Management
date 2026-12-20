import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setToken, setUnauthorizedHandler } from "../api/client";

function localDate() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const blocks = [
  { block_id: "B1", section_id: "SEC-1", block_start: `${localDate()}T12:00:00Z`, planned_duration_min: 90,
    departments: ["Engineering"], block_outcome: "Completed", overrun_flag: false },
  { block_id: "B2", section_id: "SEC-1", block_start: `${localDate()}T13:00:00Z`, planned_duration_min: 60,
    departments: ["S&T"], block_outcome: "Completed with Overrun", overrun_flag: true },
];

function setup(rows = blocks, fail = false) {
  vi.stubGlobal("fetch", vi.fn((url) => {
    const path = new URL(url).pathname;
    const isUser = path.endsWith("/auth/me");
    const body = isUser ? { user_id: "u", username: "viewer", role: "Viewer" } : fail ? { error: { message: "Blocks unavailable" } } : rows;
    return Promise.resolve(new Response(JSON.stringify(body), { status: !isUser && fail ? 500 : 200 }));
  }));
  localStorage.setItem("thinksync.token", "tok");
  render(<MemoryRouter initialEntries={["/blocks"]}><AuthProvider><App /></AuthProvider></MemoryRouter>);
}

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
});

describe("block calendar", () => {
  it("shows overlapping blocks, details, filters and week navigation", async () => {
    setup();
    const user = userEvent.setup();
    const cards = await screen.findAllByRole("button", { name: /Overlapping block/ });
    expect(cards).toHaveLength(2);
    await user.click(cards[0]);
    const details = screen.getByRole("complementary", { name: "Block details" });
    expect(within(details).getByText("B1")).toBeInTheDocument();
    await user.click(within(details).getByRole("button", { name: "Close" }));
    await user.selectOptions(screen.getByLabelText("Department"), "S&T");
    expect(screen.getAllByRole("button", { name: /Overlapping block/ })).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Next week" }));
    expect(screen.getByText(/No blocks in this week/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Today" }));
    expect(screen.getAllByRole("button", { name: /Overlapping block/ })).toHaveLength(1);
  });

  it("opens the latest recorded week when today is empty and can return to today", async () => {
    setup([{ ...blocks[0], block_start: "2000-01-03T12:00:00Z" }]);
    const user = userEvent.setup();
    expect(await screen.findByText(/Showing the latest recorded week/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /SEC-1.*Engineering/ })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Today" }));
    await user.click(await screen.findByRole("button", { name: "Jump to latest data" }));
    expect(screen.getByRole("button", { name: /SEC-1.*Engineering/ })).toBeInTheDocument();
  });

  it("shows an empty state", async () => {
    setup([]);
    expect(await screen.findByText(/No blocks in this week/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Jump to latest data" })).not.toBeInTheDocument();
  });

  it("shows API errors", async () => {
    setup([], true);
    expect(await screen.findByRole("alert")).toHaveTextContent("Blocks unavailable");
  });
});
