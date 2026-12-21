import { useEffect, useState } from "react";
import { api } from "../api/client";
import { StatusBadge } from "../components/Badges";
import Pager from "../components/Pager";
import SectionSelect from "../components/SectionSelect";
import "../styles/traffic.css";

const PAGE_SIZE = 25;
const BATCH_SIZE = 1000;

// The API supports section and category filters, but has no date parameters.
// For a date range, read the matching records in batches before filtering locally.
function useTraffic(section, category, skip, dateMode) {
  const [state, setState] = useState({ items: [], loading: true, error: "" });
  const serverSkip = dateMode ? 0 : skip;
  useEffect(() => {
    let cancelled = false;
    setState({ items: [], loading: true, error: "" });
    async function load() {
      try {
        const items = [];
        const limit = dateMode ? BATCH_SIZE : PAGE_SIZE + 1;
        for (let offset = serverSkip; !cancelled; offset += limit) {
          const page = await api("/traffic", { params: {
            section_id: section, train_category: category, skip: offset, limit,
          } });
          if (!Array.isArray(page)) throw new Error("Unexpected traffic response.");
          items.push(...page);
          if (!dateMode || page.length < limit) break;
        }
        if (!cancelled) setState({ items, loading: false, error: "" });
      } catch (error) {
        if (!cancelled) setState({ items: [], loading: false, error: error.message });
      }
    }
    load();
    return () => { cancelled = true; };
  }, [section, category, serverSkip, dateMode]);
  return state;
}

// Times in the dataset are plant-local clock values. Preserve their clock fields.
function scheduledTime(value) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(value)) return "–";
  return value.slice(0, 16).replace("T", " ");
}

export default function Traffic() {
  const [section, setSection] = useState("");
  const [category, setCategory] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [skip, setSkip] = useState(0);
  const dateMode = Boolean(from || to);
  const { items, loading, error } = useTraffic(section, category, skip, dateMode);
  const invalidRange = Boolean(from && to && from > to);
  const matching = dateMode ? items.filter((item) => {
    const date = typeof item.scheduled_entry === "string" ? item.scheduled_entry.slice(0, 10) : "";
    return date && (!from || date >= from) && (!to || date <= to);
  }) : items;
  const visible = dateMode ? matching.slice(skip, skip + PAGE_SIZE) : matching.slice(0, PAGE_SIZE);
  const change = (setter) => (event) => { setter(event.target.value); setSkip(0); };

  return (
    <div className="traffic-page">
      <h1>Train traffic</h1>
      <p className="lede">Scheduled train movements and recorded delays.</p>
      <section className="panel panel-wide">
        <form className="filters" aria-label="Traffic filters" onSubmit={(e) => e.preventDefault()}>
          <div className="field">
            <label htmlFor="traffic-section">Section</label>
            <SectionSelect id="traffic-section" value={section} onChange={(value) => { setSection(value); setSkip(0); }} />
          </div>
          <div className="field">
            <label htmlFor="traffic-category">Train category</label>
            <select id="traffic-category" value={category} onChange={change(setCategory)}>
              <option value="">All categories</option>
              <option value="passenger">Passenger</option>
              <option value="goods">Freight</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="traffic-from">Scheduled from</label>
            <input id="traffic-from" type="date" value={from} onChange={change(setFrom)} />
          </div>
          <div className="field">
            <label htmlFor="traffic-to">Scheduled through</label>
            <input id="traffic-to" type="date" value={to} onChange={change(setTo)} />
          </div>
        </form>
      </section>
      {invalidRange && <p className="message message-error" role="alert">The end date must be on or after the start date.</p>}
      {error && <p className="message message-error" role="alert">{error}</p>}
      <section className="panel panel-wide">
        {loading && <p role="status">Loading train movements…</p>}
        {!loading && !error && !invalidRange && visible.length === 0 && <p>No train movements match these filters.</p>}
        {!loading && !error && !invalidRange && visible.length > 0 && (
          <>
            <div className="table-wrap">
              <table className="data">
                <caption>Train movements</caption>
                <thead><tr>
                  <th scope="col">Train</th><th scope="col">Category</th><th scope="col">From–to</th>
                  <th scope="col">Section</th><th scope="col">Scheduled entry</th><th scope="col">Corridor status</th><th scope="col">Delay</th>
                </tr></thead>
                <tbody>{visible.map((item) => (
                  <tr key={item.movement_id}>
                    <th scope="row" className="mono">{item.train_id || item.movement_id}</th>
                    <td>{item.train_category === "goods" ? "Freight" : item.train_category === "passenger" ? "Passenger" : item.train_category || "–"}</td>
                    <td>{item.geo?.origin_station || "–"} to {item.geo?.destination_station || "–"}</td>
                    <td className="mono">{item.section_id || "–"}</td>
                    <td className="mono">{scheduledTime(item.scheduled_entry)}</td>
                    <td><StatusBadge value={item.corridor_status} /></td>
                    <td>{typeof item.delay_minutes === "number" ? `${item.delay_minutes} min` : "–"}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
            <Pager skip={skip} limit={PAGE_SIZE} count={visible.length} total={dateMode ? matching.length : undefined}
              hasMore={matching.length > PAGE_SIZE} onSkip={setSkip} busy={loading} />
          </>
        )}
      </section>
    </div>
  );
}
