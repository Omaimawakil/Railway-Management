import { ImpactBadge, SeverityBadge } from "./Badges";
import { formatMinutes, formatPct, formatScore, formatWindow, labelFromKey } from "../utils/format";

// Detailed work orders remain available from the selected plan's results.
export default function PlanView({ plan, open, onOpenChange, label, onLabelChange }) {
  const options = plan.plans || [];
  const option = options.find((p) => p.label === label) || options[0];
  const summary = Object.entries(plan.summary || {});
  return <details id="plan-details" className="panel generated-section" open={open}
    onToggle={(e) => onOpenChange(e.currentTarget.open)}>
    <summary>Plan details and work orders</summary>
    {option && <>
      <div className="tabs" role="group" aria-label="Plan options">{options.map((p) => <button key={p.label} type="button"
        className={p.label === option.label ? "tab tab-active" : "tab"} aria-pressed={p.label === option.label}
        onClick={() => onLabelChange(p.label)}>Plan {p.label}{p.label === plan.recommended ? " (recommended)" : ""}</button>)}</div>
      <h2>Plan {option.label}: {formatWindow(option.start, option.end)}</h2>
      {option.reasons?.length > 0 && <ul>{option.reasons.map((reason, i) => <li key={i}>{reason}</li>)}</ul>}
      <dl className="stats">
        <div><dt>Block length</dt><dd>{formatMinutes(option.block_minutes)}</dd><dd className="muted small">{formatMinutes(option.work_minutes)} work + {formatMinutes(option.buffer_minutes)} buffer</dd></div>
        <div><dt>Traffic impact</dt><dd><ImpactBadge value={option.impact} /></dd><dd className="muted small">about {option.expected_trains} trains affected</dd></div>
        <div><dt>Chance of overrun</dt><dd>{formatPct(option.overrun_risk_pct)}</dd></div>
        <div><dt>Chance of finishing in time</dt><dd>{formatPct(option.confidence_pct)}</dd></div>
        <div><dt>Resource readiness</dt><dd>{formatPct(option.resource_readiness_pct)}</dd></div>
        <div><dt>Maintenance value</dt><dd>{formatScore(option.maintenance_value)}</dd><dd className="muted small">{formatScore(option.value_per_block_min)} per block minute</dd></div>
        <div><dt>Block type</dt><dd>{option.block_type || "–"}</dd></div>
      </dl>
      <h3>Tasks in this block</h3>
      {!option.tasks?.length ? <p>No tasks.</p> : <div className="table-wrap"><table className="data">
        <caption>Work order for Plan {option.label}</caption>
        <thead><tr><th scope="col">Order</th><th scope="col">Task</th><th scope="col">Department</th><th scope="col">Defect</th>
          <th scope="col">Severity</th><th scope="col">Risk</th><th scope="col">Overdue</th><th scope="col">Estimated time</th><th scope="col">Value</th></tr></thead>
        <tbody>{option.tasks.map((t) => <tr key={t.task_id}><td>{t.sequence}</td><th scope="row" className="mono">{t.task_id}</th>
          <td>{t.department}</td><td>{t.defect_type || "–"}</td><td><SeverityBadge value={t.severity} /></td>
          <td className="num">{formatScore(t.risk_score)}</td><td>{t.overdue_hours ? `${t.overdue_hours} h` : "–"}</td>
          <td>{formatMinutes(t.est_duration_min)}{t.duration_range_min?.length === 2 && <span className="muted small"> ({t.duration_range_min[0]}–{t.duration_range_min[1]} min)</span>}</td>
          <td className="num">{formatScore(t.value)}</td></tr>)}</tbody>
      </table></div>}
    </>}
    {summary.length > 0 && <dl className="stats">{summary.map(([key, value]) => <div key={key}>
      <dt>{labelFromKey(key)}</dt><dd>{String(value)}</dd></div>)}</dl>}
    {plan.method && <><h3>How this plan was made</h3><p>{plan.method}</p></>}
  </details>;
}
