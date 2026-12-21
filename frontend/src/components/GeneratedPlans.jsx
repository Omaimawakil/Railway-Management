import { Link } from "react-router-dom";
import { ImpactBadge } from "./Badges";
import { Icon } from "./Icons";
import { formatDate, formatPct, formatWindow } from "../utils/format";
import { planUrl } from "../hooks/useRecentPlans";

const present = (value) => value !== null && value !== undefined && value !== "";
const metrics = [
  { key: "window", label: "Time window", has: (p) => present(p.start) && present(p.end), display: (p) => formatWindow(p.start, p.end) },
  { key: "impact", label: "Traffic impact", display: (p) => p.impact },
  { key: "confidence_pct", label: "Confidence", display: (p) => formatPct(p.confidence_pct) },
  { key: "overrun_risk_pct", label: "Overrun risk", display: (p) => formatPct(p.overrun_risk_pct) },
  { key: "maintenance_value", label: "Maintenance value", display: (p) => p.maintenance_value },
  { key: "block_minutes", label: "Block length (min)", display: (p) => p.block_minutes },
  { key: "expected_trains", label: "Expected trains affected", display: (p) => p.expected_trains },
  { key: "resource_readiness_pct", label: "Resource readiness", display: (p) => formatPct(p.resource_readiness_pct) },
];
const hasMetric = (metric, plan) => metric.has ? metric.has(plan) : present(plan[metric.key]);
const triggerText = { late_train: "a train running late", resource_unavailable: "crew or resources becoming unavailable",
  emergency_task: "an emergency task", higher_overrun_risk: "a higher overrun risk", overdue_priority: "an overdue priority" };

function PercentBar({ value, recommended = false }) {
  return <span className={`generated-bar${recommended ? " generated-bar-rec" : ""}`} aria-hidden="true">
    <span style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
  </span>;
}

function PlanCard({ plan, recommended, onViewDetails }) {
  return <article className={`panel generated-plan-card${recommended ? " generated-recommended" : ""}`}>
    <div className="generated-card-heading"><h3>Plan {plan.label}</h3>
      {recommended && <span className="badge generated-rec-badge">Recommended</span>}
    </div>
    <dl className="generated-metrics">{metrics.filter((m) => hasMetric(m, plan)).map((m) => <div key={m.key}>
      <dt>{m.label}</dt><dd className="mono">{m.key === "impact" ? <ImpactBadge value={plan.impact} /> : m.display(plan)}</dd>
      {m.key === "confidence_pct" && <PercentBar value={plan.confidence_pct} recommended={recommended} />}
    </div>)}</dl>
    <button type="button" className="btn btn-quiet generated-details" onClick={() => onViewDetails(plan.label)}>View details</button>
  </article>;
}

function Comparison({ plans, recommended }) {
  const common = metrics.filter((m) => plans.length && plans.every((p) => hasMetric(m, p)));
  return <section className="panel generated-section"><h2>Plan comparison</h2>
    <div className="table-wrap"><table className="data" aria-label="Plan comparison"><thead><tr><th scope="col">Field</th>
      {plans.map((p) => <th scope="col" key={p.label} className={p.label === recommended ? "generated-rec-heading" : ""}>Plan {p.label}</th>)}
    </tr></thead><tbody>{common.map((m) => <tr key={m.key}><th scope="row">{m.label}</th>
      {plans.map((p) => <td className="mono" key={p.label}>{m.display(p)}</td>)}
    </tr>)}</tbody></table></div>
  </section>;
}

export default function GeneratedPlans({ result, request, busy, allowed, error, onGenerate,
  loadingLatest, latestError, onRetryLatest, onViewDetails }) {
  const plans = (result?.plans || []).slice().sort((a, b) => a.label.localeCompare(b.label));
  const recommended = plans.find((p) => p.label === result?.recommended);
  return <div className="generated-results" aria-busy={busy || loadingLatest}>
    {busy || loadingLatest ? <div className="generated-card-grid" role="status" aria-label={busy ? "Generating plans" : "Loading saved plans"}>
      {[0, 1, 2].map((i) => <div key={i} className="panel generated-skeleton" aria-hidden="true"><span /><span /><span /></div>)}
    </div> : <>
      {error && <section className="panel generated-section" role="alert"><p className="message message-error">{error}</p>
        <button type="button" className="btn btn-quiet" onClick={onGenerate} disabled={!allowed}>Try again</button>
      </section>}
      {latestError && <section className="panel generated-section" role="alert"><p className="message message-error">{latestError}</p>
        <button type="button" className="btn btn-quiet" onClick={onRetryLatest}>Try again</button></section>}
      {!result && !latestError ? <section className="panel generated-section"><p>Choose a section and generate plans to see Plan A, B and C here.</p>
        {!allowed && <p className="muted">Sign in as a Planner or Admin to generate plans.</p>}
        <div className="generated-card-grid" aria-hidden="true">{[0, 1, 2].map((i) => <div key={i} className="generated-outline" />)}</div>
      </section> : result && <>
        <section className="panel generated-section generated-header"><div><h2>Generated plans</h2>
          {result.plan_id && <p className="muted">Saved as <Link className="mono" to={planUrl(result.plan_id)}>{result.plan_id}</Link></p>}
          <p className="muted">{result.status}{result.created_at ? ` · Created ${formatDate(result.created_at)}` : ""}{result.created_by ? ` by ${result.created_by}` : ""}</p>
          {result.replanned_from && <p className="muted">Replanned from <Link to={planUrl(result.replanned_from)}>{result.replanned_from}</Link>{result.trigger ? ` because of ${triggerText[result.trigger] || result.trigger}` : ""}</p>}
          {result.changes?.length > 0 && <ul>{result.changes.map((c, i) => <li key={i}>{c}</li>)}</ul>}
        </div><button type="button" className="btn btn-quiet" disabled={!allowed || !request} onClick={onGenerate}>Regenerate</button></section>
        <p className="muted generated-footnote">Showing {result.plan_id}.{!allowed && " Sign in as a Planner or Admin to generate a new one."}</p>
        <div className="generated-card-grid">{plans.map((p) => <PlanCard key={p.label} plan={p}
          recommended={p.label === result.recommended} onViewDetails={onViewDetails} />)}</div>
        {recommended && (result.explanation || recommended.reasons?.length > 0) && <section className="panel generated-section">
          <h2>Why Plan {recommended.label} is recommended</h2>
          {result.explanation && <p>{result.explanation}</p>}
          {recommended.reasons?.length > 0 && <ul className="generated-reasons">{recommended.reasons.map((reason, i) => <li key={i}>
            <Icon name="check" size={16} /><span>{reason}</span></li>)}</ul>}
        </section>}
        {plans.length > 0 && <Comparison plans={plans} recommended={result.recommended} />}
        {result.warnings?.length > 0 && <section className="panel generated-section"><h2>Warnings</h2>
          <ul>{result.warnings.map((warning, i) => <li key={i}>{warning}</li>)}</ul></section>}
      </>}
    </>}
    <p className="muted generated-footnote">Generated from simulated Jharkhand railway data. ML predicts, CP-SAT schedules.</p>
  </div>;
}
