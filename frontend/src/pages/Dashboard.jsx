import { useEffect } from "react";
import { Icon } from "../components/Icons";
import { HomeIntroContent } from "../components/HomeIntro";
import { useApi } from "../hooks/useApi";
import "../styles/dashboard.css";

export default function Dashboard() {
  const dashReq = useApi("/dashboard");
  const healthReq = useApi("/health-map");
  const { refreshSilently: refreshDash } = dashReq;
  const { refreshSilently: refreshHealth } = healthReq;
  useEffect(() => {
    const refresh = () => { refreshDash(); refreshHealth(); };
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, [refreshDash, refreshHealth]);

  const dash = dashReq.data;
  const health = healthReq.data;
  const healthSummary = health?.summary || {};
  const summaryTotal = Object.values(healthSummary).reduce((sum, n) => sum + (Number(n) || 0), 0);
  const totalSections = summaryTotal || health?.sections?.length || 0;
  const loading = dashReq.loading || healthReq.loading;

  return (
    <div className="dashboard-page">
      <h1 className="sr-only">Dashboard</h1>
      <HomeIntroContent />

      {(dashReq.error || healthReq.error) && (
        <div className="message message-error" role="alert">{dashReq.error || healthReq.error}</div>
      )}
      {loading && (!dash || !health) && (
        <div className="dashboard-skeleton" role="status" aria-label="Loading dashboard metrics">{Array.from({ length: 3 }, (_, i) => <span key={i} />)}</div>
      )}
      {!loading && !dashReq.error && !healthReq.error && (!dash || !health) && <p className="message message-info">No dashboard data returned.</p>}

      {dash && health && (
        <div className="kpi-grid">
          <div className="kpi-card">
            <div className="kpi-icon"><Icon name="sections" size={20} /></div>
            <div className="kpi-body">
              <div className="kpi-label">Total sections</div>
              <div className="kpi-value-row"><span className="kpi-value">{totalSections}</span></div>
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon"><Icon name="calendar" size={20} /></div>
            <div className="kpi-body">
              <div className="kpi-label">Recorded blocks</div>
              <div className="kpi-value-row"><span className="kpi-value">{dash.blocks?.total_blocks ?? "–"}</span></div>
            </div>
          </div>

          <div className="kpi-card">
            <div className="kpi-icon"><Icon name="traffic" size={20} /></div>
            <div className="kpi-body">
              <div className="kpi-label">Train movements</div>
              <div className="kpi-value-row"><span className="kpi-value">{dash.traffic?.total_movements ?? "–"}</span></div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
