import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../auth/AuthContext";
import { setToken, setUnauthorizedHandler } from "../api/client";

const resources = [
  { resource_id: "C-1", resource_type: "Crew", section_id: "SEC-1", quantity: 6, status: "Available", is_usable: true },
  { resource_id: "C-2", resource_type: "Crew", section_id: "SEC-2", quantity: 3, status: "Reserved", is_usable: false },
  { resource_id: "M-1", resource_type: "Machine", section_id: "SEC-1", quantity: 2, status: "Available" },
  { resource_id: "S-1", resource_type: "Material", section_id: "SEC-2", quantity: 12, status: "Available" },
];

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
    expect(screen.getByText("No resources match these filters.")).toBeInTheDocument();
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
