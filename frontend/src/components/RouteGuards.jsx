import { Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

// Visitors without a token are treated as read-only viewers, never redirected to /login.
export function RequireLogin() {
  const { booting } = useAuth();
  if (booting) return <div className="splash" role="status">Loading…</div>;
  return <Outlet />;
}

// All sidebar pages are open to viewers (write controls inside are disabled by role).
export function RequirePlanner() {
  return <Outlet />;
}
