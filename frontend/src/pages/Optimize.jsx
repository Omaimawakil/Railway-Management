import { useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { canOptimize } from "../auth/roles";
import SectionSelect from "../components/SectionSelect";
import { toLocalInput } from "../utils/format";
import GeneratedPlans from "../components/GeneratedPlans";
import PlanView from "../components/PlanView";
import ReplanPanel from "../components/ReplanPanel";
import useRecentPlans from "../hooks/useRecentPlans";
import "../styles/compact-text.css";
import "../styles/optimize.css";

const DEPARTMENTS = ["Engineering", "S&T", "TRD"];

function tomorrowMidnight() {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  d.setHours(0, 0, 0, 0);
  return toLocalInput(d);
}

export default function Optimize() {
  const { user, booting, authVersion } = useAuth();
  const allowed = canOptimize(user);
  const [sectionId, setSectionId] = useState("");
  const [horizon, setHorizon] = useState("Weekly");
  const [departments, setDepartments] = useState([...DEPARTMENTS]);
  const [start, setStart] = useState(tomorrowMidnight);
  const [end, setEnd] = useState("");
  const [error, setError] = useState("");
  const [validation, setValidation] = useState("");
  const [busy, setBusy] = useState(false);
  const recent = useRecentPlans({ booting, authVersion });
  const plan = recent.detail.plan;
  const [lastRequest, setLastRequest] = useState(null);
  const [generatedId, setGeneratedId] = useState(null);
  const [detailSelection, setDetailSelection] = useState(null);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const savedRequest = plan?.section_id && plan?.planning_horizon && plan?.start_date && Array.isArray(plan?.departments)
    ? { section_id: plan.section_id, planning_horizon: plan.planning_horizon,
      departments: plan.departments, start_date: plan.start_date, ...(plan.end_date ? { end_date: plan.end_date } : {}) }
    : null;

  async function generate(body) {
    setError("");
    setLastRequest(body);
    setBusy(true);
    try {
      const plan = await api("/optimize", { method: "POST", json: body });
      setGeneratedId(plan.plan_id);
      recent.addPlan(plan);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function toggleDepartment(name) {
    setDepartments((list) => (list.includes(name) ? list.filter((d) => d !== name) : [...list, name]));
  }

  async function submit(event) {
    event.preventDefault();
    if (!allowed) return;
    setError("");
    setValidation("");
    if (!sectionId) return setValidation("Choose a section.");
    if (departments.length === 0) return setValidation("Choose at least one department.");
    if (!start) return setValidation("Choose when the search window starts.");

    const body = { section_id: sectionId, planning_horizon: horizon, departments, start_date: start };
    if (end) body.end_date = end;

    await generate(body);
  }

  return (
    <div className="compact-text-page optimize-page">
      <h1>Plan a block</h1>
      <p className="lede">Choose a section and a time window. You get Plan A, B and C, and the plan is saved.</p>

      <div className="optimize-layout">
      <section className="panel optimize-form-card">
        <form onSubmit={submit} noValidate>
          <fieldset className="optimize-form-fields" disabled={busy}>
            <div className="optimize-fields-row">
              <div className="optimize-field"><label htmlFor="o-section">Section</label>
                <SectionSelect id="o-section" value={sectionId} onChange={setSectionId} placeholder="Choose a section" /></div>
              <div className="optimize-field"><label htmlFor="o-horizon">Planning horizon</label>
                <select id="o-horizon" value={horizon} onChange={(e) => setHorizon(e.target.value)}>
                  <option value="Daily">Daily (1 day)</option><option value="Weekly">Weekly (7 days)</option><option value="Monthly">Monthly (30 days)</option>
                </select></div>
              <div className="optimize-field"><label htmlFor="o-start">Search from</label>
                <input id="o-start" type="datetime-local" value={start} onChange={(e) => setStart(e.target.value)} /></div>
              <div className="optimize-field"><label htmlFor="o-end">Search until (optional)</label>
                <input id="o-end" type="datetime-local" value={end} onChange={(e) => setEnd(e.target.value)} /></div>
            </div>
            <div className="optimize-actions-row">
              <fieldset className="checks optimize-departments"><legend>Departments to include</legend>
                <div className="optimize-checks">{DEPARTMENTS.map((d) => <label key={d} className="check">
                  <input type="checkbox" checked={departments.includes(d)} onChange={() => toggleDepartment(d)} />{d}
                </label>)}</div>
              </fieldset>
              <p className="muted small optimize-window-help">Leave this empty to use the horizon. The window can be at most 31 days.</p>
              <button type="submit" className="btn btn-primary optimize-generate" disabled={busy || !allowed || !sectionId}
                aria-describedby={!allowed || !sectionId ? "generate-help" : undefined}>
                {busy ? "Planning…" : "Generate plans"}
              </button>
              {(!allowed || !sectionId) && <p id="generate-help" className="muted small optimize-generate-help">
                {!allowed ? "Sign in as a Planner or Admin to generate plans." : "Choose a section first."}
              </p>}
            </div>

          {validation && <p className="message message-error" role="alert">{validation}</p>}
          </fieldset>
        </form>
      </section>
      <div className="generated-results">
        <section className="panel generated-section">
          <label htmlFor="recent-plans">Recent plans</label>
          <select id="recent-plans" value={recent.id || ""} disabled={busy || recent.list.loading || !recent.list.items.length}
            onChange={(e) => { setError(""); recent.select(e.target.value); }}>
            {!recent.id && <option value="">Select a plan</option>}
            {recent.id && !recent.list.items.some((p) => p.plan_id === recent.id) && <option value={recent.id}>{recent.id}</option>}
            {recent.list.items.map((p) => <option key={p.plan_id} value={p.plan_id}>
              {p.plan_id} · {p.section_id} · {new Date(p.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}{p.status ? ` · ${p.status}` : ""}
            </option>)}
          </select>
          {recent.list.error && <p className="message message-error" role="alert">{recent.list.error} <button type="button" className="btn btn-quiet" onClick={recent.retryList}>Try again</button></p>}
          {recent.notice && <p className="muted" role="status">{recent.notice}</p>}
        </section>
        <GeneratedPlans result={plan} allowed={allowed} busy={busy}
          loadingLatest={(!plan && recent.list.loading) || recent.detail.loading} latestError={recent.detail.error} onRetryLatest={recent.retryDetail}
          request={plan?.plan_id === generatedId ? lastRequest : savedRequest} onViewDetails={(label) => { setDetailSelection({ id: plan.plan_id, label }); setDetailsOpen(true);
            document.getElementById("plan-details")?.scrollIntoView?.({ block: "start" }); }}
          error={error} onGenerate={() => { const body = error || plan?.plan_id === generatedId ? lastRequest : savedRequest;
            if (allowed && body && !busy) generate(body); }} />
        {!busy && plan && <>
          <PlanView key={plan.plan_id} plan={plan} open={detailsOpen} onOpenChange={setDetailsOpen}
            label={detailSelection?.id === plan.plan_id ? detailSelection.label : plan.recommended}
            onLabelChange={(label) => setDetailSelection({ id: plan.plan_id, label })} />
          {allowed && plan.status === "Generated" && <ReplanPanel key={`replan-${plan.plan_id}`} plan={plan} onReplanned={recent.addPlan} />}
          {allowed && plan.status === "Superseded" && <p className="message message-info">This plan was already replanned. Open the newest plan for this section to replan again.</p>}
        </>}
      </div>
      </div>
    </div>
  );
}
