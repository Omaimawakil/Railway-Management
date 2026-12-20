import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
  it("shows the profile and role capabilities", async () => {
    setup();
    expect(await screen.findByText("Ada Admin", { selector: "dd" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "What your role can do" })).toBeInTheDocument();
    expect(screen.getByText("Create users.")).toBeInTheDocument();
  });

  it("applies and saves the selected theme", async () => {
    setup();
    const actor = userEvent.setup();
    await actor.click(await screen.findByRole("button", { name: "Light" }));
    expect(localStorage.getItem("thinksync.theme")).toBe("light");
    expect(document.documentElement).toHaveAttribute("data-theme", "light");
    await actor.click(screen.getByRole("button", { name: "Dark" }));
    expect(document.documentElement).toHaveAttribute("data-theme", "dark");
  });

  it("shows profile errors", async () => {
    setup(true);
    expect(await screen.findByRole("alert")).toHaveTextContent("Profile unavailable");
  });
});
