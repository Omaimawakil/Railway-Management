import { useState } from "react";
import { DonutChart, SimpleBarChart } from "../components/Charts";
import { Icon } from "../components/Icons";
import { useApi } from "../hooks/useApi";
import { formatPct, formatScore } from "../utils/format";
import "../styles/compact-text.css";

function localDay(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

function weekParams(ending) {
  const start = new Date(`${ending}T12:00:00Z`);
  start.setUTCDate(start.getUTCDate() - 6);
  return { start_date: `${start.toISOString().slice(0, 10)}T00:00:00`, end_date: `${ending}T23:59:59` };
}

function reportRows(report) {
  const rows = [];
  const add = (group, metric, value) => {
    if (typeof value === "number" && Number.isFinite(value)) rows.push({ group, metric, value });
  };
  const { tasks, resources, blocks, traffic } = report;
  add("Tasks", "Open", tasks?.total_open);
  add("Tasks", "In progress", tasks?.total_in_progress);
  add("Tasks", "Completed", tasks?.total_completed);
  add("Tasks", "Overdue", tasks?.overdue_count);
  add("Tasks", "Average risk score", tasks?.avg_risk_score);
  Object.entries(tasks?.by_severity || {}).forEach(([key, value]) => add("Task severity", key, value));
  add("Resources (current snapshot)", "Total", resources?.total);
  add("Resources (current snapshot)", "Readiness (%)", resources?.readiness_pct);
  Object.entries(resources?.by_status || {}).forEach(([key, value]) => add("Resource status", key, value));
  add("Blocks", "Total", blocks?.total_blocks);
  add("Blocks", "Overruns", blocks?.overrun_count);
  add("Blocks", "Average actual duration (min)", blocks?.avg_actual_duration_min);
  add("Blocks", "Total overrun minutes", blocks?.total_overrun_min);
  add("Traffic", "Movements", traffic?.total_movements);
  add("Traffic", "Average delay (min)", traffic?.avg_delay_minutes);
  Object.entries(traffic?.by_category || {}).forEach(([key, value]) => add("Traffic category", key, value));
  add("Report", "Efficiency score", report.efficiency_score);
  return rows;
}

function downloadCsv(rows, name) {
  const quote = (value) => `"${String(value).replace(/"/g, '""')}"`;
  const csv = [["Group", "Metric", "Value"], ...rows.map((r) => [r.group, r.metric, r.value])]
    .map((row) => row.map(quote).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${name}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

function ReportData({ mode, period }) {
  const params = mode === "weekly" ? weekParams(period) : { year: Number(period.slice(0, 4)), month: Number(period.slice(5, 7)) };
  const { data, loading, error } = useApi(`/reports/${mode}`, params);
  if (loading) return <p role="status">Loading report…</p>;
  if (error) return <p className="message message-error" role="alert">{error}</p>;
  if (!data) return <p>No report returned.</p>;
  const rows = reportRows(data);
  const activity = (data.tasks?.total_open || 0) + (data.tasks?.total_in_progress || 0)
    + (data.tasks?.total_completed || 0) + (data.blocks?.total_blocks || 0) + (data.traffic?.total_movements || 0);
  const kpis = [
    ["Completed tasks", data.tasks?.total_completed], ["Recorded blocks", data.blocks?.total_blocks],
    ["Block overruns", data.blocks?.overrun_count], ["Train movements", data.traffic?.total_movements],
    ["Efficiency score", typeof data.efficiency_score === "number" ? formatScore(data.efficiency_score) : null],
  ];
  const severity = Object.entries(data.tasks?.by_severity || {}).map(([label, value]) => ({ label, value,
    color: ({ Critical: "var(--red)", High: "var(--signal)", Medium: "var(--steel)", Low: "var(--green)" })[label] || "var(--slate)" }));
  const traffic = Object.entries(data.traffic?.by_category || {}).map(([label, value]) => ({ label, value }));
  return <>
    {!activity && <p className="message message-info" role="status">No task, block or traffic activity was returned for this period.</p>}
    <section className="kpi-grid" aria-label="Report summary">
      {kpis.filter(([, value]) => value != null).map(([label, value]) => <div className="kpi-card" key={label}>
        <div className="kpi-body"><div className="kpi-label">{label}</div><div className="kpi-value">{value}</div></div>
      </div>)}
    </section>
    {data.resources?.readiness_pct != null && <p className="muted">Current resource readiness · {formatPct(data.resources.readiness_pct)}. This is a current snapshot.</p>}
    {(severity.length > 0 || traffic.length > 0) && <div className="dash-grid-2">
      {severity.length > 0 && <section className="panel panel-wide"><h2>Tasks by severity</h2>
        <DonutChart title="Report tasks by severity" segments={severity} />
      </section>}
      {traffic.length > 0 && <section className="panel panel-wide"><h2>Movements by category</h2>
        <SimpleBarChart title="Report movements by category" items={traffic} />
      </section>}
    </div>}
    <section className="panel panel-wide">
      <div className="section-head"><h2>Report metrics</h2>
        {rows.length > 0 && <button className="btn btn-quiet" onClick={() => downloadCsv(rows, `thinksync-${mode}-${period}`)}>Download CSV</button>}
      </div>
      {rows.length === 0 ? <p>No report metrics available.</p> : <div className="table-wrap"><table className="data">
        <caption>Metrics for the selected period</caption>
        <thead><tr><th scope="col">Group</th><th scope="col">Metric</th><th scope="col">Value</th></tr></thead>
        <tbody>{rows.map((r, i) => <tr key={`${r.group}-${r.metric}-${i}`}><td>{r.group}</td><th scope="row">{r.metric}</th><td className="num">{r.value}</td></tr>)}</tbody>
      </table></div>}
    </section>
  </>;
}

export default function Reports() {
  const now = new Date();
  const [mode, setMode] = useState("weekly");
  const [ending, setEnding] = useState(() => localDay(now));
  const [month, setMonth] = useState(() => localDay(now).slice(0, 7));
  return <div className="compact-text-page">
    <div className="page-header"><div className="page-header-left"><div className="page-header-icon"><Icon name="reports" size={22} /></div>
      <div><h1>Reports</h1><p className="lede">Review maintenance and traffic metrics by period.</p></div>
    </div></div>
    <section className="panel panel-wide">
      <div className="tabs" role="group" aria-label="Report frequency">
        {["weekly", "monthly"].map((m) => <button key={m} className={`tab${mode === m ? " tab-active" : ""}`}
          aria-pressed={mode === m} onClick={() => setMode(m)}>{m === "weekly" ? "Weekly" : "Monthly"}</button>)}
      </div>
      <div className="field">{mode === "weekly" ? <><label htmlFor="week-ending">Week ending</label>
        <input id="week-ending" type="date" value={ending} onChange={(e) => { if (e.target.value) setEnding(e.target.value); }} /></>
        : <><label htmlFor="report-month">Month</label><input id="report-month" type="month" min="2020-01" max="2030-12" value={month}
          onChange={(e) => { if (e.target.value && e.target.validity.valid) setMonth(e.target.value); }} /></>}
      </div>
    </section>
    <ReportData key={mode} mode={mode} period={mode === "weekly" ? ending : month} />
  </div>;
}
