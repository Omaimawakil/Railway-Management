import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setToken, setUnauthorizedHandler } from "../api/client";

const user = { user_id: "u1", username: "ada", full_name: "Ada Admin", role: "Admin", department: null };

function setup(fail = false) {
  let profileCalls = 0;
  vi.stubGlobal("fetch", vi.fn((url) => {
    const path = new URL(url).pathname;
    const profile = path.endsWith("/auth/me");
    if (profile) profileCalls++;
    const error = profile && fail && profileCalls > 1;
    return Promise.resolve(new Response(JSON.stringify(error ? { error: { message: "Profile unavailable" } } : profile ? user : []), { status: error ? 500 : 200 }));
  }));
  localStorage.setItem("thinksync.token", "tok");
  render(<MemoryRouter initialEntries={["/settings"]}><AuthProvider><App /></AuthProvider></MemoryRouter>);
}

beforeEach(() => {
  setToken(null);
  setUnauthorizedHandler(null);
  vi.unstubAllGlobals();
  localStorage.removeItem("thinksync.theme");
  document.documentElement.removeAttribute("data-theme");
});

describe("settings", () => {
  it("shows the three user roles", async () => {
    setup();
    await screen.findByRole("heading", { name: "User roles" });
    const table = screen.getByRole("table");
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(3);
    expect(rows.map((row) => within(row).getByRole("rowheader").textContent)).toEqual(["Admin", "Planner", "Viewer"]);
  });

  it("shows the profile and role capabilities", async () => {
    setup();
    expect(await screen.findByText("Ada Admin", { selector: "dd" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "What your role can do" })).toBeInTheDocument();
    expect(screen.getByText("Create users.")).toBeInTheDocument();
  });

  it("keeps the dark theme when an old light preference exists", async () => {
    localStorage.setItem("thinksync.theme", "light");
    setup();
    await screen.findByRole("heading", { name: "Profile" });
    expect(screen.queryByRole("heading", { name: "Appearance" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Light" })).not.toBeInTheDocument();
    expect(document.documentElement).toHaveAttribute("data-theme", "dark");
  });

  it("shows profile errors", async () => {
    setup(true);
    expect(await screen.findByRole("alert")).toHaveTextContent("Profile unavailable");
  });
});
