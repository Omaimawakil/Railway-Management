import { DonutChart } from "./Charts";
import "../styles/resource-summary.css";

const TYPES = ["Crew", "Machine", "Material"];
const STATUS_COLORS = {
  Available: "var(--green)", Reserved: "var(--slate)", Maintenance: "var(--red)", Unavailable: "var(--muted)",
};
const percent = (value) => value == null ? "–" : `${value}%`;

function Bar({ value, max = 100, color = "var(--green)" }) {
  const width = max > 0 ? Math.max(0, Math.min(100, 100 * (value || 0) / max)) : 0;
  return <span className="resource-bar" aria-hidden="true"><span style={{ width: `${width}%`, background: color }} /></span>;
}

export default function ResourceSummaryCards({ data, loading, error }) {
  if (loading) return <div className="resource-summary-grid" role="status" aria-label="Loading resource summary">
    {Array.from({ length: 2 }, (_, i) => <div key={i} className="panel resource-summary-card resource-skeleton" aria-hidden="true"><span /><span /><span /></div>)}
  </div>;
  if (error) return <p className="message message-error" role="alert">Resource summary unavailable. {error}</p>;
  if (!data) return null;
  const segments = Object.entries(STATUS_COLORS).map(([label, color]) => ({ label, color, value: data.by_status?.[label] || 0 }));
  const unlisted = Object.entries(data.by_status || {}).filter(([key]) => !(key in STATUS_COLORS)).reduce((sum, [, value]) => sum + value, 0);
  if (unlisted) segments.push({ label: "Other statuses", color: "var(--slate)", value: unlisted });
  return <>
    <div className="resource-summary-grid">
      <section className="panel resource-summary-card"><h2>Status breakdown</h2>
        <DonutChart title={`Resource quantities by status: ${segments.map((s) => `${s.label} ${s.value}`).join(", ")}`}
          centerValue={data.overall.total} centerLabel="Total" segments={segments} hideLegendValues />
      </section>
      <section className="panel resource-summary-card"><h2>Overall readiness</h2>
        <p className="resource-readiness">{percent(data.overall.readiness_pct)}</p>
        <Bar value={data.overall.readiness_pct} />
        <ul className="resource-bars">{TYPES.map((type) => <li key={type}>
          <span>{type} <strong>{percent(data.by_type[type]?.readiness_pct)}</strong></span>
          <Bar value={data.by_type[type]?.readiness_pct} />
        </li>)}</ul>
      </section>
    </div>
    <p className="muted resource-footnote">Based on simulated Jharkhand resource data.</p>
  </>;
}
