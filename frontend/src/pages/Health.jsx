import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { DEPARTMENT_ROLE } from "../auth/roles";
import { HealthBadge } from "../components/Badges";
import { DonutChart } from "../components/Charts";
import { useApi } from "../hooks/useApi";
import { formatPct, formatScore, sectionLabel } from "../utils/format";
import "../styles/health.css";

const DEPARTMENTS = ["Engineering", "S&T", "TRD"];
const STATUSES = ["Critical", "At Risk", "Watch", "Healthy"];

export default function Health() {
  const { user } = useAuth();
  const isDepartmentUser = user.role === DEPARTMENT_ROLE;
  const [filters, setFilters] = useState({ division: "", department: "", status: "" });

  const { data: sectionList } = useApi("/sections");
  const divisions = [...new Set((Array.isArray(sectionList) ? sectionList : []).map((s) => s.division).filter(Boolean))].sort();

  const params = { ...filters, department: isDepartmentUser ? "" : filters.department };
  const { data, error, loading } = useApi("/health-map", params);
  const sections = data ? data.sections : [];

  const setFilter = (name, value) => setFilters((f) => ({ ...f, [name]: value }));

  return (
    <div className="health-page">
      <h1>Section health</h1>
      <p className="lede">
        Every section ranked by risk, worst first.
        {isDepartmentUser ? ` Based on ${user.department} work only.` : ""}
      </p>

      {data && (
        <div className="health-status-grid">
          <div className="health-status-cards" aria-label="Sections by status">
            {STATUSES.map((s) => (
              <div className="card" key={s}>
                <HealthBadge value={s} />
                <p className="card-number">{data.summary[s] ?? 0}</p>
                <p className="muted small">sections</p>
              </div>
            ))}
          </div>

          <section className="panel panel-wide health-breakdown" aria-label="Health distribution">
            <h2 style={{ marginBottom: "0.5rem" }}>Status breakdown</h2>
            <DonutChart
              hideLegendValues
              title="Sections by health status"
              centerValue={STATUSES.reduce((sum, s) => sum + (data.summary[s] ?? 0), 0)}
              centerLabel="Sections"
              segments={[
                { label: "Critical", value: data.summary.Critical ?? 0, color: "var(--red)" },
                { label: "At Risk", value: data.summary["At Risk"] ?? 0, color: "var(--signal)" },
                { label: "Watch", value: data.summary.Watch ?? 0, color: "var(--steel)" },
                { label: "Healthy", value: data.summary.Healthy ?? 0, color: "var(--green)" },
              ]}
            />
          </section>
        </div>
      )}

      <section className="panel panel-wide">
        <form className="filters" onSubmit={(e) => e.preventDefault()} aria-label="Filters">
          <div className="field">
            <label htmlFor="h-division">Division</label>
            <select id="h-division" value={filters.division} onChange={(e) => setFilter("division", e.target.value)}>
              <option value="">All divisions</option>
              {divisions.map((d) => <option key={d} value={d}>{d}</option>)}
            </select>
          </div>
          {!isDepartmentUser && (
            <div className="field">
              <label htmlFor="h-department">Department</label>
              <select id="h-department" value={filters.department} onChange={(e) => setFilter("department", e.target.value)}>
                <option value="">All departments</option>
                {DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
          )}
          <div className="field">
            <label htmlFor="h-status">Status</label>
            <select id="h-status" value={filters.status} onChange={(e) => setFilter("status", e.target.value)}>
              <option value="">All statuses</option>
              {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
        </form>
      </section>

      {error && <p className="message message-error" role="alert">{error}</p>}

      <section className="panel panel-wide">
        {!data && loading && <p role="status">Loading section health…</p>}
        {data && sections.length === 0 && <p>No sections match these filters.</p>}
        {sections.length > 0 && (
          <div className="table-wrap health-table-wrap">
            <table className="data health-table">
              <caption>{sections.length} section{sections.length === 1 ? "" : "s"}, highest risk first</caption>
              <colgroup>
                <col className="health-col-section" /><col className="health-col-division" /><col className="health-col-status" />
                <col className="health-col-risk" />{Array.from({ length: 6 }, (_, i) => <col key={i} className="health-col-number" />)}
              </colgroup>
              <thead>
                <tr>
                  <th scope="col">Section</th>
                  <th scope="col">Division</th>
                  <th scope="col">Status</th>
                  <th scope="col">Risk index</th>
                  <th scope="col">Open tasks</th>
                  <th scope="col">Critical open</th>
                  <th scope="col">Overdue open</th>
                  <th scope="col">Avg open risk</th>
                  <th scope="col">Block overruns</th>
                  <th scope="col">Resource readiness</th>
                </tr>
              </thead>
              <tbody>
                {sections.map((s) => (
                  <tr key={s.section_id}>
                    <th scope="row">{sectionLabel(s)}</th>
                    <td>{s.division || "–"}</td>
                    <td><HealthBadge value={s.status} /></td>
                    <td><span className="health-risk">
                      <span className="bar" aria-hidden="true"><span style={{ width: `${Math.min(100, Math.max(0, s.risk_index))}%` }} /></span>
                      <span>{formatScore(s.risk_index)}</span>
                    </span></td>
                    <td className="num">{s.open_tasks}</td>
                    <td className="num">{s.critical_open}</td>
                    <td className="num">{s.overdue_open}</td>
                    <td className="num">{formatScore(s.avg_open_risk)}</td>
                    <td className="num">{formatPct(s.block_overrun_rate_pct)}</td>
                    <td className="num">{formatPct(s.resource_readiness_pct)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && data.method && (
          <details>
            <summary>How the risk index is worked out</summary>
            <p>{data.method}</p>
          </details>
        )}
      </section>
    </div>
  );
}
