import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";

const TRIGGERS = [
  ["late_train", "A train is running late"],
  ["resource_unavailable", "Crew or resources are unavailable"],
  ["emergency_task", "An emergency task came in"],
  ["higher_overrun_risk", "Overrun risk is higher than expected"],
];
const DEPARTMENTS = ["Engineering", "S&T", "TRD"];

// Asks the backend to replan. The old plan becomes Superseded and the new plan opens on this same screen.
export default function ReplanPanel({ plan }) {
  const navigate = useNavigate();
  const [trigger, setTrigger] = useState("late_train");
  const [blockedStart, setBlockedStart] = useState("");
  const [blockedEnd, setBlockedEnd] = useState("");
  const [department, setDepartment] = useState("");
  const [taskId, setTaskId] = useState("");
  const [buffer, setBuffer] = useState(15);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const planTaskIds = [...new Set((plan.plans || []).flatMap((p) => p.tasks.map((t) => t.task_id)))];

  async function submit(event) {
    event.preventDefault();
    setError("");
    const body = { plan_id: plan.plan_id, trigger };

    if (trigger === "late_train") {
      if (!!blockedStart !== !!blockedEnd) return setError("Give both times, or leave both empty to avoid the current recommended window.");
      if (blockedStart) { body.blocked_start = blockedStart; body.blocked_end = blockedEnd; }
    } else if (trigger === "resource_unavailable") {
      if (!department && !taskId) return setError("Choose a department or a task.");
      if (department) body.department = department;
      if (taskId) body.task_id = taskId;
    } else if (trigger === "emergency_task") {
      if (!taskId.trim()) return setError("Enter the emergency task's ID.");
      body.task_id = taskId.trim();
    } else {
      body.extra_buffer_min = Number(buffer);
    }

    setBusy(true);
    try {
      const next = await api("/replan", { method: "POST", json: body });
      navigate(`/plans/${next.plan_id}`);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel panel-wide">
      <h2>Replan</h2>
      <p className="muted">Conditions changed? This keeps the old plan on record, marks it Superseded, and builds a new one.</p>
      <form onSubmit={submit} noValidate>
        <div className="filters">
          <div className="field">
            <label htmlFor="r-trigger">What changed?</label>
            <select id="r-trigger" value={trigger} onChange={(e) => { setTrigger(e.target.value); setTaskId(""); setError(""); }}>
              {TRIGGERS.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
            </select>
          </div>

          {trigger === "late_train" && (
            <>
              <div className="field">
                <label htmlFor="r-from">Avoid from (optional)</label>
                <input id="r-from" type="datetime-local" value={blockedStart} onChange={(e) => setBlockedStart(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="r-to">Avoid until (optional)</label>
                <input id="r-to" type="datetime-local" value={blockedEnd} onChange={(e) => setBlockedEnd(e.target.value)} />
              </div>
            </>
          )}

          {trigger === "resource_unavailable" && (
            <>
              <div className="field">
                <label htmlFor="r-dept">Department</label>
                <select id="r-dept" value={department} onChange={(e) => setDepartment(e.target.value)}>
                  <option value="">No department</option>
                  {DEPARTMENTS.map((d) => <option key={d} value={d}>{d}</option>)}
                </select>
              </div>
              <div className="field">
                <label htmlFor="r-task">Or one task</label>
                <select id="r-task" value={taskId} onChange={(e) => setTaskId(e.target.value)}>
                  <option value="">No single task</option>
                  {planTaskIds.map((id) => <option key={id} value={id}>{id}</option>)}
                </select>
              </div>
            </>
          )}

          {trigger === "emergency_task" && (
            <div className="field">
              <label htmlFor="r-emergency">Emergency task ID</label>
              <input id="r-emergency" value={taskId} onChange={(e) => setTaskId(e.target.value)} />
            </div>
          )}

          {trigger === "higher_overrun_risk" && (
            <div className="field">
              <label htmlFor="r-buffer">Extra buffer (minutes)</label>
              <input id="r-buffer" type="number" min="1" max="120" value={buffer} onChange={(e) => setBuffer(e.target.value)} />
            </div>
          )}
        </div>

        {error && <p className="message message-error" role="alert">{error}</p>}
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Replanning…" : "Replan"}</button>
      </form>
    </section>
  );
}
