import { useEffect, useState } from "react";
import { api } from "../api/client";
import { StatusBadge } from "../components/Badges";

const PAGE_LIMIT = 1000;
const TYPE_ORDER = ["Crew", "Machine", "Material", "Supervisor", "Tool"];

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

export default function Resources() {
  const { items, loading, error } = useResources();
  const [section, setSection] = useState("");
  const [status, setStatus] = useState("");
  const sections = [...new Set(items.map((r) => r.section_id).filter(Boolean))].sort();
  const statuses = [...new Set(items.map((r) => r.status).filter(Boolean))].sort();
  const filtered = items.filter((r) => (!section || r.section_id === section) && (!status || r.status === status));
  const types = [...new Set(filtered.map((r) => r.resource_type || "Unspecified"))].sort((a, b) => {
    const rank = (type) => TYPE_ORDER.includes(type) ? TYPE_ORDER.indexOf(type) : TYPE_ORDER.length;
    return rank(a) - rank(b) || a.localeCompare(b);
  });
  const availableQuantity = (type) => items
    .filter((r) => r.resource_type === type && r.status === "Available" && r.is_usable !== false)
    .reduce((sum, r) => sum + (typeof r.quantity === "number" ? r.quantity : 0), 0);
  const summaryTypes = ["Crew", "Machine", "Material"].filter((type) =>
    items.some((r) => r.resource_type === type && typeof r.quantity === "number"));

  return (
    <>
      <h1>Resources</h1>
      <p className="lede">Resource quantities and availability by section.</p>
      {loading && <p role="status">Loading resources…</p>}
      {error && <p className="message message-error" role="alert">{error}</p>}
      {!loading && !error && items.length === 0 && <section className="panel panel-wide"><p>No resources found.</p></section>}
      {!loading && !error && items.length > 0 && (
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
          <section className="panel panel-wide">
            <form className="filters" aria-label="Resource filters" onSubmit={(e) => e.preventDefault()}>
              <div className="field">
                <label htmlFor="resource-section">Section</label>
                <select id="resource-section" value={section} onChange={(e) => setSection(e.target.value)}>
                  <option value="">All sections</option>
                  {sections.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
              <div className="field">
                <label htmlFor="resource-status">Status</label>
                <select id="resource-status" value={status} onChange={(e) => setStatus(e.target.value)}>
                  <option value="">All statuses</option>
                  {statuses.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </div>
            </form>
          </section>
          <section className="panel panel-wide">
            {filtered.length === 0 ? <p>No resources match these filters.</p> : (
              <div className="table-wrap">
                <table className="data">
                  <caption>Resources grouped by type</caption>
                  <thead><tr>
                    <th scope="col">Type</th><th scope="col">Resource</th><th scope="col">Item or skill</th>
                    <th scope="col">Section</th><th scope="col">Status</th><th scope="col">Quantity</th>
                  </tr></thead>
                  {types.map((type) => (
                    <tbody key={type}>
                      {filtered.filter((r) => (r.resource_type || "Unspecified") === type).map((r, index) => (
                        <tr key={r.resource_id}>
                          {index === 0 && <th scope="rowgroup" rowSpan={filtered.filter((item) => (item.resource_type || "Unspecified") === type).length}>{type}</th>}
                          <th scope="row" className="mono">{r.resource_id}</th>
                          <td>{r.skill_or_item || "–"}</td><td className="mono">{r.section_id || "–"}</td>
                          <td><StatusBadge value={r.status} /></td><td className="num">{r.quantity ?? "–"}</td>
                        </tr>
                      ))}
                    </tbody>
                  ))}
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </>
  );
}
