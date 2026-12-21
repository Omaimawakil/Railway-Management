import { Navigate, Route, Routes, useParams } from "react-router-dom";
import Layout from "./components/Layout";
import Alerts from "./pages/Alerts";
import BlockCalendar from "./pages/BlockCalendar";
import Dashboard from "./pages/Dashboard";
import Health from "./pages/Health";
import NotFound from "./pages/NotFound";
import Optimize from "./pages/Optimize";
import { planUrl } from "./hooks/useRecentPlans";
import Resources from "./pages/Resources";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import Tasks from "./pages/Tasks";
import Traffic from "./pages/Traffic";

function OldPlanRedirect() {
  const { planId } = useParams();
  return <Navigate to={planUrl(planId)} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/" replace />} />
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="tasks" element={<Tasks />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="health" element={<Health />} />
        <Route path="blocks" element={<BlockCalendar />} />
        <Route path="resources" element={<Resources />} />
        <Route path="reports" element={<Reports />} />
        <Route path="settings" element={<Settings />} />
        <Route path="traffic" element={<Traffic />} />
        <Route path="plans" element={<Navigate to="/optimize" replace />} />
        <Route path="plans/:planId" element={<OldPlanRedirect />} />
        <Route path="optimize" element={<Optimize />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
