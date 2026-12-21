import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { StatusBadge } from "../components/Badges";
import { useApi } from "../hooks/useApi";
import "../styles/block-calendar.css";

const BATCH = 1000;
const DAY = 86400000;
const HOURS = [0, 4, 8, 12, 16, 20];

// The API returns historical blocks without date filters or a total.
function BlockPage({ skip, onPage }) {
  const { data, loading, error } = useApi("/blocks", { skip, limit: BATCH });
  useEffect(() => {
    if (!loading && !error && Array.isArray(data)) onPage(skip, data);
  }, [data, loading, error, skip, onPage]);
  if (error) return <p className="message message-error block-calendar-message" role="alert">{error}</p>;
  if (loading) return <p className="block-calendar-message" role="status">Loading blocks…</p>;
  if (!Array.isArray(data)) return <p className="message message-error block-calendar-message" role="alert">Unexpected blocks response.</p>;
  return data.length === BATCH ? <BlockPage skip={skip + BATCH} onPage={onPage} /> : null;
}

function wallTime(value) {
  const match = typeof value === "string" && value.match(/^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})(:\d{2})?/);
  return match ? Date.parse(`${match[1]}${match[2] || ":00"}Z`) : NaN;
}

function today() {
  const now = new Date();
  return Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
}

function weekStart(day) {
  return day - ((new Date(day).getUTCDay() + 6) % 7) * DAY;
}

function dateLabel(day, options) {
  return new Date(day).toLocaleDateString("en-IN", { timeZone: "UTC", ...options });
}

function clock(time) {
  return new Date(time).toISOString().slice(11, 16);
}

function blockWindow(block) {
  const start = wallTime(block.block_start);
  if (!Number.isFinite(start)) return "–";
  const duration = block.planned_duration_min;
  return typeof duration === "number" ? `${clock(start)}–${clock(start + duration * 60000)}` : clock(start);
}

function conflictsFor(blocks) {
  const bySection = new Map();
  const conflicts = new Set();
  blocks.forEach((b) => {
    const start = wallTime(b.block_start);
    if (!b.section_id || !Number.isFinite(start) || !(b.planned_duration_min > 0)) return;
    if (!bySection.has(b.section_id)) bySection.set(b.section_id, []);
    bySection.get(b.section_id).push({ id: b.block_id, start, end: start + b.planned_duration_min * 60000 });
  });
  bySection.forEach((group) => {
    group.sort((a, b) => a.start - b.start);
    group.forEach((a, i) => {
      for (let j = i + 1; j < group.length && group[j].start < a.end; j++) {
        conflicts.add(a.id);
        conflicts.add(group[j].id);
      }
    });
  });
  return conflicts;
}

function departmentClass(departments = []) {
  return departments[0] === "Engineering" ? "engineering" : departments[0] === "S&T" ? "signal" : departments[0] === "TRD" ? "trd" : "other";
}

export default function BlockCalendar() {
  const [pages, setPages] = useState({});
  const [complete, setComplete] = useState(false);
  const [week, setWeek] = useState(() => weekStart(today()));
  const [section, setSection] = useState("");
  const [department, setDepartment] = useState("");
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState(null);
  const [showingLatest, setShowingLatest] = useState(false);
  const initialized = useRef(false);
  const onPage = useCallback((skip, data) => {
    setPages((previous) => ({ ...previous, [skip]: data }));
    if (data.length < BATCH) setComplete(true);
  }, []);
  const blocks = useMemo(() => Object.values(pages).flat(), [pages]);
  useEffect(() => {
    if (!complete || initialized.current) return;
    initialized.current = true;
    const currentWeek = weekStart(today());
    const times = blocks.map((b) => wallTime(b.block_start)).filter(Number.isFinite);
    if (!times.length || times.some((t) => t >= currentWeek && t < currentWeek + 7 * DAY)) return;
    const latestTime = times.reduce((max, t) => Math.max(max, t), -Infinity);
    setWeek(weekStart(Math.floor(latestTime / DAY) * DAY));
    setShowingLatest(true);
  }, [complete, blocks]);
  const sections = [...new Set(blocks.map((b) => b.section_id).filter(Boolean))].sort();
  const departments = [...new Set(blocks.flatMap((b) => b.departments || []))].sort();
  const statuses = [...new Set(blocks.map((b) => b.block_outcome).filter(Boolean))].sort();
  const filtered = blocks.filter((b) => (!section || b.section_id === section)
    && (!department || b.departments?.includes(department)) && (!status || b.block_outcome === status));
  const inWeek = filtered.filter((b) => { const t = wallTime(b.block_start); return t >= week && t < week + 7 * DAY; });
  const conflicts = useMemo(() => conflictsFor(blocks), [blocks]);
  const latest = filtered.reduce((max, b) => Math.max(max, wallTime(b.block_start) || 0), 0);
  const days = Array.from({ length: 7 }, (_, i) => week + i * DAY);
  const planned = inWeek.filter((b) => b.block_outcome === "Planned").length;
  const completed = inWeek.filter((b) => b.block_outcome?.startsWith("Completed")).length;
  const hasOutcomes = inWeek.some((b) => b.block_outcome);
  const hasOverrun = inWeek.some((b) => typeof b.overrun_flag === "boolean");
  const moveWeek = (next) => { setWeek(next); setSelected(null); setShowingLatest(false); };

  return (
    <>
      <h1 className="block-calendar-title">Block calendar</h1>
      <p className="lede block-calendar-lede">Read-only weekly view of recorded blocks.</p>
      <BlockPage skip={0} onPage={onPage} />
      {showingLatest && <p className="message message-info block-calendar-message" role="status">No blocks were recorded this week. Showing the latest recorded week.</p>}
      <section className="panel panel-wide block-calendar-controls">
        <div className="calendar-toolbar">
          <button className="btn btn-quiet" onClick={() => moveWeek(week - 7 * DAY)}>Previous week</button>
          <button className="btn btn-quiet" onClick={() => moveWeek(weekStart(today()))}>Today</button>
          <button className="btn btn-quiet" onClick={() => moveWeek(week + 7 * DAY)}>Next week</button>
          <strong className="mono">{dateLabel(week, { day: "numeric", month: "short", year: "numeric" })} – {dateLabel(week + 6 * DAY, { day: "numeric", month: "short", year: "numeric" })}</strong>
        </div>
        <form className="filters" aria-label="Block filters" onSubmit={(e) => e.preventDefault()}>
          {[ ["Section", section, setSection, sections], ["Department", department, setDepartment, departments], ["Status", status, setStatus, statuses] ].map(([label, value, setter, options]) => (
            <div className="field" key={label}>
              <label htmlFor={`block-${label}`}>{label}</label>
              <select id={`block-${label}`} value={value} onChange={(e) => { setter(e.target.value); setSelected(null); }}>
                <option value="">All {label === "Status" ? "statuses" : `${label.toLowerCase()}s`}</option>
                {options.map((v) => <option key={v} value={v}>{v}</option>)}
              </select>
            </div>
          ))}
        </form>
      </section>
      {complete && <>
        <section className="kpi-grid block-calendar-summary" aria-label="Weekly block summary">
          <div className="kpi-card"><div className="kpi-body"><div className="kpi-label">Blocks this week</div><div className="kpi-value">{inWeek.length}</div></div></div>
          {hasOutcomes && planned > 0 && <div className="kpi-card"><div className="kpi-body"><div className="kpi-label">Planned</div><div className="kpi-value">{planned}</div></div></div>}
          {hasOutcomes && <div className="kpi-card"><div className="kpi-body"><div className="kpi-label">Completed</div><div className="kpi-value">{completed}</div></div></div>}
          {hasOverrun && <div className="kpi-card"><div className="kpi-body"><div className="kpi-label">Overruns</div><div className="kpi-value">{inWeek.filter((b) => b.overrun_flag).length}</div></div></div>}
        </section>
        {inWeek.length === 0 && <section className="panel panel-wide">
          <p>No blocks in this week for these filters. The calendar shows recorded blocks.</p>
          {latest > 0 && <button className="btn btn-quiet" onClick={() => moveWeek(weekStart(Math.floor(latest / DAY) * DAY))}>Jump to latest data</button>}
        </section>}
        <div className={`calendar-layout${selected ? " calendar-with-details" : ""}`}>
          <div className="panel panel-wide calendar-scroll">
            <table className="calendar-grid">
              <caption>Weekly block grid</caption>
              <thead><tr><th scope="col">Time</th>{days.map((d) => <th scope="col" key={d}>{dateLabel(d, { weekday: "short", day: "numeric", month: "short" })}</th>)}</tr></thead>
              <tbody>{HOURS.map((hour) => <tr key={hour}>
                <th scope="row" className="mono">{String(hour).padStart(2, "0")}:00</th>
                {days.map((day) => <td key={day}>{inWeek.filter((b) => {
                  const t = wallTime(b.block_start);
                  return t >= day + hour * 3600000 && t < day + (hour + 4) * 3600000;
                }).map((b) => <button key={b.block_id} className={`calendar-block ${conflicts.has(b.block_id) ? "calendar-conflict" : departmentClass(b.departments)}`} onClick={() => setSelected(b)}>
                  <strong className="mono">{b.section_id || b.block_id}</strong>
                  <span className="mono">{blockWindow(b)}</span>
                  <span>{(b.departments || []).join(", ") || "Department unavailable"}</span>
                  {conflicts.has(b.block_id) && <span>Overlapping block</span>}
                </button>)}</td>)}
              </tr>)}</tbody>
            </table>
          </div>
          {selected && <aside className="panel panel-wide calendar-details" aria-label="Block details">
            <div className="section-head"><h2>Block details</h2><button className="btn btn-quiet" onClick={() => setSelected(null)}>Close</button></div>
            <dl className="stats">
              <div><dt>Block</dt><dd className="mono">{selected.block_id}</dd></div>
              <div><dt>Section</dt><dd className="mono">{selected.section_id || "–"}</dd></div>
              <div><dt>Date</dt><dd>{dateLabel(wallTime(selected.block_start), { day: "numeric", month: "long", year: "numeric" })}</dd></div>
              <div><dt>Time</dt><dd className="mono">{blockWindow(selected)}</dd></div>
              {typeof selected.planned_duration_min === "number" && <div><dt>Planned duration</dt><dd>{selected.planned_duration_min} min</dd></div>}
              <div><dt>Department</dt><dd>{(selected.departments || []).join(", ") || "–"}</dd></div>
              {selected.block_outcome && <div><dt>Status</dt><dd><StatusBadge value={selected.block_outcome} /></dd></div>}
              {selected.block_type && <div><dt>Block type</dt><dd>{selected.block_type}</dd></div>}
              {typeof selected.tasks_count === "number" && <div><dt>Tasks</dt><dd>{selected.tasks_count}</dd></div>}
              {typeof selected.resource_readiness_pct === "number" && <div><dt>Resource readiness</dt><dd>{selected.resource_readiness_pct}%</dd></div>}
            </dl>
          </aside>}
        </div>
      </>}
    </>
  );
}
