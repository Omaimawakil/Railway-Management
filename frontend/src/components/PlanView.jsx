import { useState } from "react";
import { Link } from "react-router-dom";
import { ImpactBadge, SeverityBadge } from "./Badges";
import { formatMinutes, formatPct, formatScore, formatWindow, formatDate, labelFromKey } from "../utils/format";

const TRIGGER_TEXT = {
  late_train: "a train running late",
  resource_unavailable: "crew or resources becoming unavailable",
  emergency_task: "an emergency task",
  higher_overrun_risk: "a higher overrun risk",
};

// Shows one saved plan exactly as the backend returns it. It only reads the plan's own fields
// (options, reasons, warnings, summary, method), so a different optimiser behind /optimize needs no change here.
export default function PlanView({ plan }) {
  const [label, setLabel] = useState(plan.recommended);
  const options = plan.plans || [];
  const option = options.find((p) => p.label === label) || options[0];
  const summary = Object.entries(plan.summary || {});

  return (
    <>
      <section className="panel panel-wide">
        <h2>
          {plan.plan_id}{" "}
          <span className={`badge ${plan.status === "Generated" ? "sev-healthy" : "sev-other"}`}>{plan.status}</span>
        </h2>
        <p className="muted">
          Section {plan.section_id} · {plan.planning_horizon} plan · {(plan.departments || []).join(", ")} ·
          searched {formatWindow(plan.start_date, plan.end_date)}
        </p>
        <p className="muted small">Created {formatDate(plan.created_at)}{plan.created_by ? ` by ${plan.created_by}` : ""}</p>

        {plan.replanned_from && (
          <div className="message message-info">
            <p>
              Replanned from <Link to={`/plans/${plan.replanned_from}`}>{plan.replanned_from}</Link>
              {plan.trigger ? ` because of ${TRIGGER_TEXT[plan.trigger] || plan.trigger}.` : "."}
            </p>
            {plan.changes && plan.changes.length > 0 && (
              <ul className="plain-list">{plan.changes.map((c) => <li key={c}>{c}</li>)}</ul>
            )}
          </div>
        )}

        {plan.explanation && <p>{plan.explanation}</p>}
        {(plan.warnings || []).map((w) => <p key={w} className="message message-warn" role="status">{w}</p>)}
      </section>

      {options.length === 0 ? (
        <section className="panel panel-wide"><p>No block could be planned for these conditions.</p></section>
      ) : (
        <section className="panel panel-wide">
          <div className="tabs" role="group" aria-label="Plan options">
            {options.map((p) => (
              <button
                key={p.label}
                type="button"
                className={p.label === option.label ? "tab tab-active" : "tab"}
                aria-pressed={p.label === option.label}
                onClick={() => setLabel(p.label)}
              >
                Plan {p.label}{p.label === plan.recommended ? " (recommended)" : ""}
              </button>
            ))}
          </div>

          <h2>Plan {option.label}: {formatWindow(option.start, option.end)}</h2>
          <dl className="stats">
            <div><dt>Block length</dt><dd>{formatMinutes(option.block_minutes)}</dd><dd className="muted small">{formatMinutes(option.work_minutes)} work + {formatMinutes(option.buffer_minutes)} buffer</dd></div>
            <div><dt>Traffic impact</dt><dd><ImpactBadge value={option.impact} /></dd><dd className="muted small">about {option.expected_trains} trains affected</dd></div>
            <div><dt>Chance of overrun</dt><dd>{formatPct(option.overrun_risk_pct)}</dd></div>
            <div><dt>Chance of finishing in time</dt><dd>{formatPct(option.confidence_pct)}</dd></div>
            <div><dt>Resource readiness</dt><dd>{formatPct(option.resource_readiness_pct)}</dd></div>
            <div><dt>Maintenance value</dt><dd>{formatScore(option.maintenance_value)}</dd><dd className="muted small">{formatScore(option.value_per_block_min)} per block minute</dd></div>
            <div><dt>Block type</dt><dd>{option.block_type || "–"}</dd></div>
          </dl>

          {option.reasons && option.reasons.length > 0 && (
            <>
              <h3>Why this option</h3>
              <ul className="plain-list">{option.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            </>
          )}

          <h3>Tasks in this block</h3>
          {option.tasks.length === 0 ? <p>No tasks.</p> : (
            <div className="table-wrap">
              <table className="data">
                <caption>Work order for Plan {option.label}</caption>
                <thead>
                  <tr>
                    <th scope="col">Order</th><th scope="col">Task</th><th scope="col">Department</th><th scope="col">Defect</th>
                    <th scope="col">Severity</th><th scope="col">Risk</th><th scope="col">Overdue</th><th scope="col">Estimated time</th><th scope="col">Value</th>
                  </tr>
                </thead>
                <tbody>
                  {option.tasks.map((t) => (
                    <tr key={t.task_id}>
                      <td>{t.sequence}</td>
                      <th scope="row">{t.task_id}</th>
                      <td>{t.department}</td>
                      <td>{t.defect_type || "–"}</td>
                      <td><SeverityBadge value={t.severity} /></td>
                      <td className="num">{formatScore(t.risk_score)}</td>
                      <td>{t.overdue_hours ? `${t.overdue_hours} h` : "–"}</td>
                      <td>
                        {formatMinutes(t.est_duration_min)}
                        {t.duration_range_min && t.duration_range_min.length === 2 && (
                          <span className="muted small"> ({t.duration_range_min[0]}–{t.duration_range_min[1]} min)</span>
                        )}
                      </td>
                      <td className="num">{formatScore(t.value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {plan.deferred_tasks && plan.deferred_tasks.length > 0 && (
        <section className="panel panel-wide">
          <h2>Not planned</h2>
          <p className="muted">Urgent tasks that were left out, and why.</p>
          <div className="table-wrap">
            <table className="data">
              <caption>Tasks not included in Plan {plan.recommended}</caption>
              <thead><tr><th scope="col">Task</th><th scope="col">Department</th><th scope="col">Severity</th><th scope="col">Reason</th></tr></thead>
              <tbody>
                {plan.deferred_tasks.map((d) => (
                  <tr key={d.task_id}>
                    <th scope="row">{d.task_id}</th><td>{d.department}</td><td><SeverityBadge value={d.severity} /></td><td>{d.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="panel panel-wide">
        {summary.length > 0 && (
          <dl className="stats">
            {summary.map(([key, value]) => (
              <div key={key}><dt>{labelFromKey(key)}</dt><dd>{String(value)}</dd></div>
            ))}
          </dl>
        )}
        {plan.method && (
          <details>
            <summary>How this plan was made</summary>
            <p>{plan.method}</p>
          </details>
        )}
      </section>
    </>
  );
}
