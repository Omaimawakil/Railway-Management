import { useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { canAcknowledge, canPlan } from "../auth/roles";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import Pager from "../components/Pager";
import SectionSelect from "../components/SectionSelect";
import { useApi } from "../hooks/useApi";
import { formatDate } from "../utils/format";
import "../styles/compact-text.css";

const PAGE_SIZE = 25;
const STATUS_OPTIONS = [
  ["", "Open and acknowledged"],
  ["Open", "Open"],
  ["Acknowledged", "Acknowledged"],
  ["Resolved", "Resolved"],
];
const TYPE_OPTIONS = ["Critical Overdue Task", "Block Overrun"];

export default function Alerts() {
  const { user } = useAuth();
  const mayRefresh = canPlan(user);
  const mayAcknowledge = canAcknowledge(user);

  const [filters, setFilters] = useState({ status: "", alert_type: "", section_id: "", severity: "" });
  const [skip, setSkip] = useState(0);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");

  // The list endpoint has no total, so ask for one extra row to know whether a next page exists.
  const params = { ...filters, skip, limit: PAGE_SIZE + 1 };
  const { data, error, loading, reload } = useApi("/alerts", params);
  const rows = Array.isArray(data) ? data : [];
  const items = rows.slice(0, PAGE_SIZE);
  const hasMore = rows.length > PAGE_SIZE;

  function setFilter(name, value) {
    setFilters((f) => ({ ...f, [name]: value }));
    setSkip(0);
  }

  async function refreshAlerts() {
    setBusy("refresh");
    setNotice("");
    setActionError("");
    try {
      const result = await api("/alerts/refresh", { method: "POST" });
      setNotice(`${result.created} new alert${result.created === 1 ? "" : "s"} created. ${result.active_total} active in total.`);
      setSkip(0);
      reload();
    } catch (e) {
      setActionError(e.message);
    } finally {
      setBusy("");
    }
  }

  async function acknowledge(alert) {
    setBusy(alert.alert_id);
    setNotice("");
    setActionError("");
    try {
      await api(`/alerts/${encodeURIComponent(alert.alert_id)}/acknowledge`, { method: "POST" });
      setNotice(`Alert ${alert.alert_id} acknowledged.`);
      reload();
    } catch (e) {
      setActionError(e.message);
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="compact-text-page">
      <h1>Alerts</h1>
      <p className="lede">
        Critical overdue tasks and blocks that ran over. Acknowledge an alert once someone is handling it.
        Completing or cancelling a task resolves its alert.
      </p>

      <section className="panel panel-wide">
        <form className="filters" onSubmit={(e) => e.preventDefault()} aria-label="Filters">
          <div className="field">
            <label htmlFor="a-status">Status</label>
            <select id="a-status" value={filters.status} onChange={(e) => setFilter("status", e.target.value)}>
              {STATUS_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="a-type">Type</label>
            <select id="a-type" value={filters.alert_type} onChange={(e) => setFilter("alert_type", e.target.value)}>
              <option value="">All types</option>
              {TYPE_OPTIONS.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="a-section">Section</label>
            <SectionSelect id="a-section" value={filters.section_id} onChange={(v) => setFilter("section_id", v)} />
          </div>
          {mayRefresh && (
            <button type="button" className="btn btn-primary" onClick={refreshAlerts} disabled={busy === "refresh"}>
              {busy === "refresh" ? "Refreshing…" : "Refresh alerts"}
            </button>
          )}
        </form>
      </section>

      {notice && <p className="message message-info" role="status">{notice}</p>}
      {actionError && <p className="message message-error" role="alert">{actionError}</p>}
      {error && <p className="message message-error" role="alert">{error}</p>}

      <section className="panel panel-wide">
        {data && (items.length > 0 || filters.severity) && (
          <div className="tabs" role="group" aria-label="Filter by severity">
            <button
              type="button"
              className={!filters.severity ? "tab tab-active" : "tab"}
              aria-pressed={!filters.severity}
              onClick={() => setFilter("severity", "")}
            >
              All ({items.length})
            </button>
            {["Critical", "High", "Medium", "Low"].map((sev) => {
              const count = items.filter((a) => (a.severity || "").toLowerCase() === sev.toLowerCase()).length;
              if (count === 0 && filters.severity !== sev) return null;
              const active = filters.severity === sev;
              return (
                <button
                  key={sev}
                  type="button"
                  className={active ? "tab tab-active" : "tab"}
                  aria-pressed={active}
                  onClick={() => setFilter("severity", active ? "" : sev)}
                >
                  {sev} ({count})
                </button>
              );
            })}
          </div>
        )}
        {!data && loading && <p role="status">Loading alerts…</p>}
        {data && items.length === 0 && <p>No alerts match these filters.</p>}
        {items.length > 0 && (
          <div className="table-wrap">
            <table className="data">
              <caption>Alerts, newest first</caption>
              <thead>
                <tr>
                  <th scope="col">Alert</th>
                  <th scope="col">Type</th>
                  <th scope="col">Severity</th>
                  <th scope="col">Section</th>
                  <th scope="col">Message</th>
                  <th scope="col">Departments</th>
                  <th scope="col">Raised</th>
                  <th scope="col">Status</th>
                  {mayAcknowledge && <th scope="col">Action</th>}
                </tr>
              </thead>
              <tbody>
                {items.map((a) => (
                  <tr key={a.alert_id}>
                    <th scope="row">{a.alert_id}</th>
                    <td>{a.alert_type}</td>
                    <td><SeverityBadge value={a.severity} /></td>
                    <td>{a.section_id}</td>
                    <td>{a.message}</td>
                    <td>{a.departments && a.departments.length ? a.departments.join(", ") : "–"}</td>
                    <td>{formatDate(a.created_at)}</td>
                    <td>
                      <StatusBadge value={a.status} />
                      {a.status === "Acknowledged" && a.acknowledged_by && (
                        <div className="muted small">by {a.acknowledged_by}, {formatDate(a.acknowledged_at)}</div>
                      )}
                      {a.status === "Resolved" && <div className="muted small">{formatDate(a.resolved_at)}</div>}
                    </td>
                    {mayAcknowledge && (
                      <td>
                        {a.status === "Open" && (
                          <button
                            type="button"
                            className="btn btn-quiet"
                            aria-label={`Acknowledge ${a.alert_id}`}
                            disabled={busy === a.alert_id}
                            onClick={() => acknowledge(a)}
                          >
                            Acknowledge
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {data && (
          <Pager skip={skip} limit={PAGE_SIZE} count={items.length} hasMore={hasMore} onSkip={setSkip} busy={loading} />
        )}
      </section>
    </div>
  );
}
