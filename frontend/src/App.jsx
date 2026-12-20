import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { RequireLogin, RequirePlanner } from "./components/RouteGuards";
import Alerts from "./pages/Alerts";
import BlockCalendar from "./pages/BlockCalendar";
import Dashboard from "./pages/Dashboard";
import Health from "./pages/Health";
import Login from "./pages/Login";
import NotFound from "./pages/NotFound";
import Optimize from "./pages/Optimize";
import PlanDetail from "./pages/PlanDetail";
import Plans from "./pages/Plans";
import Resources from "./pages/Resources";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import Tasks from "./pages/Tasks";
import Traffic from "./pages/Traffic";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireLogin />}>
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
          <Route path="plans" element={<Plans />} />
          <Route path="plans/:planId" element={<PlanDetail />} />
          <Route element={<RequirePlanner />}>
            <Route path="optimize" element={<Optimize />} />
          </Route>
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}
