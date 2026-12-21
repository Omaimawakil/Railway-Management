import { useEffect, useId, useRef, useState } from "react";
import { api } from "../api/client";
import { StatusBadge } from "../components/Badges";
import ResourceSummaryCards from "../components/ResourceSummaryCards";
import "../styles/compact-text.css";

const PAGE_LIMIT = 1000;
const TYPE_ORDER = ["Crew", "Machine", "Material", "Supervisor", "Tool"];
let pendingSummary;

function useResourceSummary() {
  const [state, setState] = useState({ data: null, loading: true, error: "" });
  useEffect(() => {
    let cancelled = false;
    // Share the in-flight request across React's development effect replay.
    if (!pendingSummary) {
      pendingSummary = api("/resources/summary").then((data) => {
        if (!data?.overall || !data?.by_type) throw new Error("Unexpected summary response.");
        return data;
      }).finally(() => { pendingSummary = null; });
    }
    pendingSummary.then((data) => { if (!cancelled) setState({ data, loading: false, error: "" }); })
      .catch((error) => { if (!cancelled) setState({ data: null, loading: false, error: error.message }); });
    return () => { cancelled = true; };
  }, []);
  return state;
}

// The endpoint returns a plain list and has no total. Read each page so the
// summary and filters cover the same complete set of resources.
function useResources() {
  const [state, setState] = useState({ items: [], loading: true, error: "" });
  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const items = [];
        for (let skip = 0; !cancelled; skip += PAGE_LIMIT) {
          const page = await api("/resources", { params: { skip, limit: PAGE_LIMIT } });
          if (!Array.isArray(page)) throw new Error("Unexpected resources response.");
          items.push(...page);
          if (page.length < PAGE_LIMIT) break;
        }
        if (!cancelled) setState({ items, loading: false, error: "" });
      } catch (error) {
        if (!cancelled) setState({ items: [], loading: false, error: error.message });
      }
    }
    load();
    return () => { cancelled = true; };
  }, []);
  return state;
}

function ResourceTypeTable({ type, rows, expanded, onToggle }) {
  const viewportId = useId();
  const viewport = useRef(null);
  useEffect(() => {
    if (!expanded && viewport.current) viewport.current.scrollTop = 0;
  }, [expanded]);
  const visibleRows = expanded ? rows : rows.slice(0, 8);
  return <section className="panel panel-wide resource-type-card" aria-label={`${type} resources`}>
    <div className="resource-type-heading">
      <h2>{type}</h2><span className="badge sev-other" aria-label={`${rows.length} resources`}>{rows.length}</span>
    </div>
    <div id={viewportId} ref={viewport} className="resource-table-viewport"
      role="region" aria-label={`${type} table body`} tabIndex={0}>
      <table className="data" aria-label={`${type} resources`}>
        <colgroup><col className="resource-col-id" /><col className="resource-col-item" />
          <col className="resource-col-section" /><col className="resource-col-status" /><col className="resource-col-quantity" /></colgroup>
        <thead><tr>
          <th scope="col">Resource</th><th scope="col">Item or skill</th><th scope="col">Section</th>
          <th scope="col">Status</th><th scope="col">Quantity</th>
        </tr></thead>
        <tbody>{visibleRows.map((r) => <tr key={r.resource_id}>
          <th scope="row" className="mono">{r.resource_id}</th>
          <td>{r.skill_or_item || "–"}</td><td className="mono">{r.section_id || "–"}</td>
          <td><StatusBadge value={r.status} /></td><td className="num">{r.quantity ?? "–"}</td>
        </tr>)}</tbody>
      </table>
      {rows.length === 0 && <p className="muted resource-table-empty">No matching resources.</p>}
    </div>
    <div className="resource-table-footer">
      <span className="muted">Showing {visibleRows.length} of {rows.length}</span>
      {rows.length > 8 && <button type="button" className="btn btn-quiet" aria-expanded={expanded}
        aria-controls={viewportId} onClick={onToggle}>{expanded ? "Show less" : `Show all ${rows.length}`}</button>}
    </div>
  </section>;
}

export default function Resources() {
  const { items, loading, error } = useResources();
  const summary = useResourceSummary();
  const [section, setSection] = useState("");
  const [status, setStatus] = useState("");
  const [expandedType, setExpandedType] = useState(null);
  const sections = [...new Set(items.map((r) => r.section_id).filter(Boolean))].sort();
  const statuses = [...new Set(items.map((r) => r.status).filter(Boolean))].sort();
  const filtered = items.filter((r) => (!section || r.section_id === section) && (!status || r.status === status));
  const extraTypes = [...new Set(items.map((r) => r.resource_type || "Unspecified"))]
    .filter((type) => !TYPE_ORDER.includes(type)).sort();
  const types = [...TYPE_ORDER, ...extraTypes];
  const availableQuantity = (type) => items
    .filter((r) => r.resource_type === type && r.status === "Available" && r.is_usable !== false)
    .reduce((sum, r) => sum + (typeof r.quantity === "number" ? r.quantity : 0), 0);
  const summaryTypes = ["Crew", "Machine", "Material"].filter((type) =>
    items.some((r) => r.resource_type === type && typeof r.quantity === "number"));

  return (
    <div className="compact-text-page">
      <h1>Resources</h1>
      <p className="lede">Resource quantities and availability by section.</p>
      {loading && <ResourceSummaryCards loading />}
      {error && <p className="message message-error" role="alert">{error}</p>}
      {!loading && !error && (
        <>
          {summaryTypes.length > 0 && (
            <section className="kpi-grid" aria-label="Available resource quantities">
              {summaryTypes.map((type) => (
                <div className="kpi-card" key={type}>
                  <div className="kpi-body">
                    <div className="kpi-label">Available {type.toLowerCase()}</div>
                    <div className="kpi-value">{availableQuantity(type)}</div>
                  </div>
                </div>
              ))}
            </section>
          )}
          <ResourceSummaryCards {...summary} />
          {items.length === 0 && <section className="panel panel-wide"><p>No resources found.</p></section>}
          {items.length > 0 && <section className="panel panel-wide">
            <form className="filters" aria-label="Resource filters" onSubmit={(e) => e.preventDefault()}>
              <div className="field">
                <label htmlFor="resource-section">Section</label>
                <select id="resource-section" value={section} onChange={(e) => { setSection(e.target.value); setExpandedType(null); }}>
                  <option value="">All sections</option>
                  {sections.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
              <div className="field">
                <label htmlFor="resource-status">Status</label>
                <select id="resource-status" value={status} onChange={(e) => { setStatus(e.target.value); setExpandedType(null); }}>
                  <option value="">All statuses</option>
                  {statuses.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
            </form>
          </section>}
          <div className="resource-type-tables">
            {types.map((type) => <ResourceTypeTable key={type} type={type}
              expanded={expandedType === type} onToggle={() => setExpandedType((current) => current === type ? null : type)}
              rows={filtered.filter((r) => (r.resource_type || "Unspecified") === type)} />)}
          </div>
        </>
      )}
    </div>
  );
}
