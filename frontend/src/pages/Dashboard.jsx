import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { canPlan } from "../auth/roles";
import { HealthBadge, ImpactBadge, SeverityBadge, StatusBadge } from "../components/Badges";
import { DonutChart, HorizontalStackedBars } from "../components/Charts";
import { Icon } from "../components/Icons";
import { useApi } from "../hooks/useApi";
import { formatDate, formatMinutes, formatPct, formatScore, labelFromKey } from "../utils/format";

function timeAgo(value) {
  if (!value) return "–";
  const ts = new Date(value).getTime();
  if (Number.isNaN(ts)) return "–";
  const mins = Math.max(0, Math.floor((Date.now() - ts) / 60000));
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

export default function Dashboard() {
  const { user } = useAuth();
  const dashReq = useApi("/dashboard");
  const healthReq = useApi("/health-map");
  const alertsReq = useApi("/alerts", { limit: 6 });
  const plansReq = useApi("/plans", { limit: 5 });
  const trafficReq = useApi("/traffic", { limit: 10 });

  const dash = dashReq.data;
  const health = healthReq.data;
  const alerts = Array.isArray(alertsReq.data) ? alertsReq.data : [];
  const plans = Array.isArray(plansReq.data) ? plansReq.data : [];
  const traffic = Array.isArray(trafficReq.data) ? trafficReq.data : [];

  const healthSummary = health?.summary || {};
  const summaryTotal = Object.values(healthSummary).reduce((sum, n) => sum + (Number(n) || 0), 0);
  const totalSections = summaryTotal || health?.sections?.length || 0;
  const criticalSections = healthSummary.Critical ?? 0;
  const moderateSections = (healthSummary.Watch ?? 0) + (healthSummary["At Risk"] ?? 0);
  const healthySections = healthSummary.Healthy ?? 0;

  const onTimeTrains = traffic.filter((t) => (t.delay_minutes ?? 0) <= 5).length;
  const latestPlan = plans.find((p) => p.status === "Generated") || plans[0] || null;
  const criticalAlerts = alerts.filter((a) => a.status !== "Resolved").slice(0, 4);

  let statusHeadline = "Stable operations";
  let statusTone = "sev-healthy";
  if (criticalSections > 0 || criticalAlerts.some((a) => (a.severity || "").toLowerCase() === "critical")) {
    statusHeadline = "Attention needed";
    statusTone = "sev-critical";
  } else if (moderateSections > 0) {
    statusHeadline = "Watch closely";
    statusTone = "sev-high";
  }

  const sevCounts = dash?.tasks?.by_severity || {};
  const taskSegments = [
    { label: "Critical", value: sevCounts.Critical ?? 0, color: "var(--red)" },
    { label: "High", value: sevCounts.High ?? 0, color: "var(--signal)" },
    { label: "Medium", value: sevCounts.Medium ?? 0, color: "var(--steel)" },
    { label: "Low", value: sevCounts.Low ?? 0, color: "var(--green)" },
  ];

  const summaryEntries = latestPlan?.summary ? Object.entries(latestPlan.summary).slice(0, 4) : [];

  return (
    <>
      <div className="page-header">
        <div className="page-header-left">
          <div className="page-header-icon">
            <Icon name="dashboard" size={22} />
          </div>
          <div>
            <h1>Dashboard</h1>
            <p className="lede">Network health, active alerts, planned blocks, and train movements from live API data.</p>
          </div>
        </div>
        <div className="page-header-actions">
          {canPlan(user) && (
            <Link to="/optimize" className="btn btn-primary">Plan a block</Link>
          )}
          <button
            type="button"
            className="btn btn-quiet"
            onClick={() => {
              dashReq.reload();
              healthReq.reload();
              alertsReq.reload();
              plansReq.reload();
              trafficReq.reload();
            }}
          >
            Refresh
          </button>
        </div>
      </div>

      {dashReq.error && (
        <div className="message message-error" role="alert">{dashReq.error}</div>
      )}
      {dashReq.loading && !dash && (
        <p role="status" className="muted">Loading dashboard metrics…</p>
      )}

      {dash && (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-icon"><Icon name="sections" size={20} /></div>
              <div className="kpi-body">
                <div className="kpi-label">Total sections</div>
                <div className="kpi-value-row">
                  <span className="kpi-value">{health ? totalSections : "–"}</span>
                  {criticalSections > 0 && <span className="trend-chip trend-down">{criticalSections} critical</span>}
                </div>
                <div className="kpi-caption">{healthySections} healthy across network</div>
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-icon tone-amber"><Icon name="tasks" size={20} /></div>
              <div className="kpi-body">
                <div className="kpi-label">Open tasks</div>
                <div className="kpi-value-row">
                  <span className="kpi-value">{dash.tasks.total_open}</span>
                  {dash.tasks.overdue_count > 0 && <span className="trend-chip trend-warn">{dash.tasks.overdue_count} overdue</span>}
                </div>
                <div className="kpi-caption">Avg risk score {formatScore(dash.tasks.avg_risk_score)}</div>
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-icon"><Icon name="calendar" size={20} /></div>
              <div className="kpi-body">
                <div className="kpi-label">Recorded blocks</div>
                <div className="kpi-value-row">
                  <span className="kpi-value">{dash.blocks.total_blocks}</span>
                  {dash.blocks.overrun_count > 0 && <span className="trend-chip trend-down">{dash.blocks.overrun_count} overruns</span>}
                </div>
                <div className="kpi-caption">Historical block records</div>
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-icon"><Icon name="traffic" size={20} /></div>
              <div className="kpi-body">
                <div className="kpi-label">Train movements</div>
                <div className="kpi-value-row">
                  <span className="kpi-value">{dash.traffic.total_movements}</span>
                </div>
                <div className="kpi-caption">{traffic.length ? `${onTimeTrains} of ${traffic.length} recent on time` : "Recent traffic sample"}</div>
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-icon tone-green"><Icon name="resources" size={20} /></div>
              <div className="kpi-body">
                <div className="kpi-label">Resource readiness</div>
                <div className="kpi-value-row">
                  <span className="kpi-value">{formatPct(dash.resources.readiness_pct)}</span>
                </div>
                <div className="kpi-caption">
                  {(dash.resources.by_status?.Available ?? 0)} of {dash.resources.total} available
                </div>
              </div>
            </div>
          </div>

          <div className="dash-grid-3">
            <section className="panel panel-wide" aria-label="Network overview">
              <div className="section-head">
                <h2>Network overview</h2>
                <Link to="/health" className="small">Full health map</Link>
              </div>
              {healthReq.error && <div className="message message-error" role="alert">{healthReq.error}</div>}
              {health ? (
                <>
                  <HorizontalStackedBars
                    title="Section health distribution"
                    rows={[
                      {
                        label: "Sections by health status",
                        totalLabel: `${totalSections} sections`,
                        parts: [
                          { name: "Critical", value: criticalSections, color: "var(--red)" },
                          { name: "At Risk", value: healthSummary["At Risk"] ?? 0, color: "var(--signal)" },
                          { name: "Watch", value: healthSummary.Watch ?? 0, color: "var(--steel)" },
                          { name: "Healthy", value: healthySections, color: "var(--green)" },
                        ],
                      },
                    ]}
                  />
                  <div className="table-wrap" style={{ marginTop: "0.9rem" }}>
                    <table className="data">
                      <thead>
                        <tr>
                          <th scope="col">Section</th>
                          <th scope="col">Status</th>
                          <th scope="col" className="num">Risk</th>
                          <th scope="col" className="num">Open tasks</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(health.sections || []).slice(0, 5).map((s) => (
                          <tr key={s.section_id}>
                            <th scope="row" className="mono">{s.section_id}</th>
                            <td><HealthBadge value={s.status} /></td>
                            <td className="num">{formatScore(s.risk_index)}</td>
                            <td className="num">{s.open_tasks}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : (
                !healthReq.error && <p className="muted">Loading section health…</p>
              )}
            </section>

            <section className="panel panel-wide" aria-label="Critical alerts">
              <div className="section-head">
                <h2>Critical alerts</h2>
                <Link to="/alerts" className="small">View all</Link>
              </div>
              {alertsReq.error && <div className="message message-error" role="alert">{alertsReq.error}</div>}
              {criticalAlerts.length === 0 && !alertsReq.loading && !alertsReq.error ? (
                <p className="muted">No active alerts right now.</p>
              ) : (
                <ul className="alert-feed">
                  {criticalAlerts.map((a) => (
                    <li key={a.alert_id} className="alert-feed-item">
                      <div className="alert-feed-top">
                        <span>
                          <SeverityBadge value={a.severity} />{" "}
                          <strong>{a.alert_type}</strong>
                        </span>
                        <span className="muted small mono">{timeAgo(a.created_at)}</span>
                      </div>
                      <div className="small">
                        <span className="mono">{a.section_id}</span> · {a.message}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="panel panel-wide" aria-label="Today's summary">
              <div className="section-head">
                <h2>Today&apos;s summary</h2>
                <span className={`badge ${statusTone}`}>{statusHeadline}</span>
              </div>
              <div className="tile-grid-2">
                <div className="mini-tile">
                  <div className="mini-tile-label">Critical sections</div>
                  <div className="mini-tile-val">{health ? criticalSections : "–"}</div>
                </div>
                <div className="mini-tile">
                  <div className="mini-tile-label">Moderate sections</div>
                  <div className="mini-tile-val">{health ? moderateSections : "–"}</div>
                </div>
                <div className="mini-tile">
                  <div className="mini-tile-label">Recorded blocks</div>
                  <div className="mini-tile-val">{dash.blocks.total_blocks}</div>
                </div>
                <div className="mini-tile">
                  <div className="mini-tile-label">On-time trains (sample)</div>
                  <div className="mini-tile-val">{traffic.length ? `${onTimeTrains}/${traffic.length}` : "–"}</div>
                </div>
              </div>
            </section>
          </div>

          <section aria-label="Plan suggestions">
            <div className="section-head">
              <h2>Plan suggestions {latestPlan ? <span className="muted small mono">({latestPlan.plan_id} · {latestPlan.section_id})</span> : null}</h2>
              <Link to="/plans" className="small">All saved plans</Link>
            </div>
            {plansReq.error && <div className="message message-error" role="alert">{plansReq.error}</div>}
            {!latestPlan && !plansReq.loading && !plansReq.error ? (
              <div className="panel panel-wide empty">
                <p>No saved plans yet. {canPlan(user) ? <Link to="/optimize">Generate your first plan</Link> : "A planner has not generated a plan yet."}</p>
              </div>
            ) : latestPlan ? (
              <div className="plan-cards-3">
                {latestPlan.plans.map((opt) => {
                  const isRec = latestPlan.recommended === opt.label;
                  const cls = opt.label === "A" ? "plan-a" : opt.label === "B" ? "plan-b" : "plan-c";
                  return (
                    <div key={opt.label} className={`plan-suggest-card ${cls}`}>
                      <div className="plan-suggest-head">
                        <strong>Plan {opt.label}</strong>
                        {isRec && <span className="badge sev-healthy">Recommended</span>}
                      </div>
                      <div className="plan-kv"><span className="muted">Block duration</span><span className="mono">{formatMinutes(opt.block_minutes)}</span></div>
                      <div className="plan-kv"><span className="muted">Expected trains</span><span>{formatScore(opt.expected_trains)}</span></div>
                      <div className="plan-kv"><span className="muted">Resource readiness</span><span>{formatPct(opt.resource_readiness_pct)}</span></div>
                      <div className="plan-kv"><span className="muted">Impact level</span><ImpactBadge value={opt.impact} /></div>
                      <Link to={`/plans/${latestPlan.plan_id}`} className="btn btn-quiet">View plan</Link>
                    </div>
                  );
                })}
              </div>
            ) : null}
          </section>

          {summaryEntries.length > 0 && (
            <div className="opt-strip" aria-label="Latest optimization summary">
              {summaryEntries.map(([k, v]) => (
                <div key={k} className="mini-tile">
                  <div className="mini-tile-label">{labelFromKey(k)}</div>
                  <div className="mini-tile-val">{String(v)}</div>
                </div>
              ))}
            </div>
          )}

          <div className="dash-grid-2">
            <section className="panel panel-wide" aria-label="Task overview">
              <h2>Task overview by severity</h2>
              <DonutChart
                title="Open tasks by severity"
                segments={taskSegments}
                centerValue={dash.tasks.total_open}
                centerLabel="Open tasks"
              />
            </section>

            <section className="panel panel-wide" aria-label="Recent train movements">
              <div className="section-head">
                <h2>Train movements</h2>
              </div>
              {trafficReq.error && <div className="message message-error" role="alert">{trafficReq.error}</div>}
              {traffic.length === 0 && !trafficReq.loading && !trafficReq.error ? (
                <p className="muted">No train movements returned.</p>
              ) : (
                <div className="table-wrap">
                  <table className="data">
                    <thead>
                      <tr>
                        <th scope="col">Train no.</th>
                        <th scope="col">Type</th>
                        <th scope="col">Route / Section</th>
                        <th scope="col">Status</th>
                        <th scope="col">Scheduled exit</th>
                      </tr>
                    </thead>
                    <tbody>
                      {traffic.slice(0, 6).map((t) => {
                        const delay = t.delay_minutes ?? 0;
                        const statusText = delay > 5 ? `Delayed ${delay}m` : "On time";
                        const route = t.geo?.origin_station && t.geo?.destination_station
                          ? `${t.geo.origin_station} → ${t.geo.destination_station}`
                          : (t.section_id || "–");
                        return (
                          <tr key={t.movement_id}>
                            <th scope="row" className="mono">{t.train_id || t.movement_id}</th>
                            <td>{t.train_type || t.train_category || "–"}</td>
                            <td>{route}</td>
                            <td><StatusBadge value={delay > 5 ? "Delayed" : "On time"} /> <span className="small muted">{delay > 5 ? statusText : ""}</span></td>
                            <td className="mono small">{formatDate(t.scheduled_exit || t.scheduled_entry)}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </>
  );
}
