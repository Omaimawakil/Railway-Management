import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import SectionSelect from "../components/SectionSelect";
import { toLocalInput } from "../utils/format";

const DEPARTMENTS = ["Engineering", "S&T", "TRD"];

function tomorrowMidnight() {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  d.setHours(0, 0, 0, 0);
  return toLocalInput(d);
}

export default function Optimize() {
  const navigate = useNavigate();
  const [sectionId, setSectionId] = useState("");
  const [horizon, setHorizon] = useState("Weekly");
  const [departments, setDepartments] = useState([...DEPARTMENTS]);
  const [start, setStart] = useState(tomorrowMidnight);
  const [end, setEnd] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function toggleDepartment(name) {
    setDepartments((list) => (list.includes(name) ? list.filter((d) => d !== name) : [...list, name]));
  }

  async function submit(event) {
    event.preventDefault();
    setError("");
    if (!sectionId) return setError("Choose a section.");
    if (departments.length === 0) return setError("Choose at least one department.");
    if (!start) return setError("Choose when the search window starts.");

    const body = { section_id: sectionId, planning_horizon: horizon, departments, start_date: start };
    if (end) body.end_date = end;

    setBusy(true);
    try {
      const plan = await api("/optimize", { method: "POST", json: body });
      navigate(`/plans/${plan.plan_id}`);
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Plan a block</h1>
      <p className="lede">Choose a section and a time window. You get Plan A, B and C, and the plan is saved.</p>

      <section className="panel">
        <form onSubmit={submit} noValidate>
          <label htmlFor="o-section">Section</label>
          <SectionSelect id="o-section" value={sectionId} onChange={setSectionId} placeholder="Choose a section" />

          <label htmlFor="o-horizon">Planning horizon</label>
          <select id="o-horizon" value={horizon} onChange={(e) => setHorizon(e.target.value)}>
            <option value="Daily">Daily (1 day)</option>
            <option value="Weekly">Weekly (7 days)</option>
            <option value="Monthly">Monthly (30 days)</option>
          </select>

          <fieldset className="checks">
            <legend>Departments to include</legend>
            {DEPARTMENTS.map((d) => (
              <label key={d} className="check">
                <input type="checkbox" checked={departments.includes(d)} onChange={() => toggleDepartment(d)} />
                {d}
              </label>
            ))}
          </fieldset>

          <label htmlFor="o-start">Search from</label>
          <input id="o-start" type="datetime-local" value={start} onChange={(e) => setStart(e.target.value)} />

          <label htmlFor="o-end">Search until (optional)</label>
          <input id="o-end" type="datetime-local" value={end} onChange={(e) => setEnd(e.target.value)} />
          <p className="muted small">Leave this empty to use the horizon. The window can be at most 31 days.</p>

          {error && <p className="message message-error" role="alert">{error}</p>}
          {busy && <p className="muted" role="status">Planning… the first plan can take several seconds.</p>}
          <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Planning…" : "Generate plans"}</button>
        </form>
      </section>
    </>
  );
}
