import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { canPlan } from "../auth/roles";
import NotAllowed from "../pages/NotAllowed";

// Everything inside needs a signed-in user.
export function RequireLogin() {
  const { user, booting } = useAuth();
  const location = useLocation();
  if (booting) return <div className="splash" role="status">Checking your sign-in…</div>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Outlet />;
}

// Screens only Planners and Admins may open.
export function RequirePlanner() {
  const { user } = useAuth();
  return canPlan(user) ? <Outlet /> : <NotAllowed message="Only Planners and Admins can plan blocks. Ask a Planner to run the plan, then open it under Saved plans." />;
}
