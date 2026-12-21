import { useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { DEPARTMENT_ROLE, canUpdateTasks } from "../auth/roles";
import { SeverityBadge } from "../components/Badges";
import { DonutChart } from "../components/Charts";
import Pager from "../components/Pager";
import SectionSelect from "../components/SectionSelect";
import { useApi } from "../hooks/useApi";
import { formatDate, formatOverdue, formatScore } from "../utils/format";
import "../styles/tasks.css";

const PAGE_SIZE = 20;
const DEPARTMENTS = ["Engineering", "S&T", "TRD"];
const STATUSES = ["Pending", "In Progress", "Completed", "Cancelled"];

export default function Tasks() {
  const { user } = useAuth();
  const isDepartmentUser = user.role === DEPARTMENT_ROLE;
  const editable = canUpdateTasks(user);

  const [filters, setFilters] = useState({ section_id: "", department: "", overdue_only: false });
  const [skip, setSkip] = useState(0);
  const [busyTask, setBusyTask] = useState("");
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");

  // A department user is always limited to their own department by the server, so the filter is not sent.
  const params = {
    section_id: filters.section_id,
    department: isDepartmentUser ? "" : filters.department,
    overdue_only: filters.overdue_only ? "true" : "",
    skip,
    limit: PAGE_SIZE,
  };
  const { data, error, loading, reload } = useApi("/tasks/urgent", params);
  const items = data ? data.items : [];

  function setFilter(name, value) {
    setFilters((f) => ({ ...f, [name]: value }));
    setSkip(0);
  }

  async function changeStatus(task, status) {
    setBusyTask(task.task_id);
    setNotice("");
    setActionError("");
    try {
      await api(`/tasks/${encodeURIComponent(task.task_id)}/status`, { method: "PATCH", json: { status } });
      setNotice(`${task.task_id} is now ${status}.`);
      reload();
    } catch (e) {
      setActionError(e.message);
    } finally {
      setBusyTask("");
    }
  }

  return (
    <div className="tasks-page">
      <h1>Urgent tasks</h1>
      <p className="lede">
        Open Critical and High tasks, most urgent first.
        {isDepartmentUser ? ` You are seeing ${user.department} tasks only.` : ""}
      </p>

      <div className="tasks-sections">
      <section className="panel panel-wide">
        <form className="filters" onSubmit={(e) => e.preventDefault()} aria-label="Filters">
          <div className="field">
            <label htmlFor="f-section">Section</label>
            <SectionSelect id="f-section" value={filters.section_id} onChange={(v) => setFilter("section_id", v)} />
          </div>
          {!isDepartmentUser && (
            <div className="field">
              <label htmlFor="f-department">Department</label>
              <select id="f-department" value={filters.department} onChange={(e) => setFilter("department", e.target.value)}>
                <option value="">All departments</option>
                {DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
          )}
          <label className="check">
            <input type="checkbox" checked={filters.overdue_only} onChange={(e) => setFilter("overdue_only", e.target.checked)} />
            Overdue only
          </label>
        </form>
      </section>

      {notice && <p className="message message-info" role="status">{notice}</p>}
      {actionError && <p className="message message-error" role="alert">{actionError}</p>}
      {error && <p className="message message-error" role="alert">{error}</p>}

      {data && items.length > 0 && (
        <div className="tasks-summary">
          <div className="kpi-grid" aria-label="Urgent task summary">
            <div className="kpi-card">
              <div className="kpi-body">
                <div className="kpi-label">Total urgent</div>
                <div className="kpi-value">{data.total}</div>
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-body">
                <div className="kpi-label">Overdue (this page)</div>
                <div className="kpi-value">{items.filter((t) => t.is_overdue).length}</div>
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-body">
                <div className="kpi-label">Critical (this page)</div>
                <div className="kpi-value">{items.filter((t) => t.severity === "Critical").length}</div>
              </div>
            </div>
            <div className="kpi-card">
              <div className="kpi-body">
                <div className="kpi-label">Ready to start (this page)</div>
                <div className="kpi-value">{items.filter((t) => t.ready_to_start).length}</div>
              </div>
            </div>
          </div>

          <section className="panel panel-wide tasks-breakdown" aria-label="Tasks by department">
            <h2 style={{ marginBottom: "0.5rem" }}>By department (this page)</h2>
            <DonutChart
              hideLegendValues
              title="Urgent tasks by department"
              centerValue={items.length}
              centerLabel="On page"
              segments={[
                { label: "Engineering", value: items.filter((t) => t.department === "Engineering").length, color: "var(--green)" },
                { label: "S&T", value: items.filter((t) => t.department === "S&T").length, color: "var(--steel)" },
                { label: "TRD", value: items.filter((t) => t.department === "TRD").length, color: "var(--signal)" },
              ]}
            />
          </section>
        </div>
      )}

      <section className="panel panel-wide">
        {!data && loading && <p role="status">Loading tasks…</p>}
        {data && items.length === 0 && <p>No urgent tasks match these filters.</p>}
        {items.length > 0 && (
          <div className="table-wrap">
            <table className="data">
              <caption>Urgent tasks, most urgent first</caption>
              <thead>
                <tr>
                  <th scope="col">Task</th>
                  <th scope="col">Department</th>
                  <th scope="col">Section</th>
                  <th scope="col">Defect</th>
                  <th scope="col">Severity</th>
                  <th scope="col">Risk</th>
                  <th scope="col">Overdue</th>
                  <th scope="col">Due</th>
                  <th scope="col">Ready to start?</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {items.map((t) => (
                  <tr key={t.task_id}>
                    <th scope="row">{t.task_id}</th>
                    <td>{t.department || "–"}</td>
                    <td>{t.section_id || "–"}</td>
                    <td>{t.defect_type || "–"}</td>
                    <td><SeverityBadge value={t.severity} /></td>
                    <td className="num">{formatScore(t.risk_score)}</td>
                    <td>{t.is_overdue ? formatOverdue(t.overdue_hours) : "Not overdue"}</td>
                    <td>{formatDate(t.due_date)}</td>
                    <td>
                      {t.ready_to_start
                        ? <span className="status-ok">Ready to start</span>
                        : <span>{t.shortages && t.shortages.length ? t.shortages.join(", ") : "Not ready"}</span>}
                    </td>
                    <td>
                      {editable ? (
                        <select
                          className="row-select"
                          aria-label={`Status of ${t.task_id}`}
                          value={t.task_status}
                          disabled={busyTask === t.task_id}
                          onChange={(e) => changeStatus(t, e.target.value)}
                        >
                          {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                        </select>
                      ) : t.task_status}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && (
          <Pager skip={skip} limit={PAGE_SIZE} count={items.length} total={data.total} onSkip={setSkip} busy={loading} />
        )}
      </section>
      </div>
    </div>
  );
}
