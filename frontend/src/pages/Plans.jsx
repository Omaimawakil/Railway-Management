import { useState } from "react";
import { Link } from "react-router-dom";
import Pager from "../components/Pager";
import SectionSelect from "../components/SectionSelect";
import { ImpactBadge } from "../components/Badges";
import { useApi } from "../hooks/useApi";
import { formatDate, formatWindow } from "../utils/format";

const PAGE_SIZE = 20;

export default function Plans() {
  const [filters, setFilters] = useState({ section_id: "", status: "" });
  const [skip, setSkip] = useState(0);

  // /plans has no total, so ask for one extra row to know whether a next page exists.
  const { data, error, loading } = useApi("/plans", { ...filters, skip, limit: PAGE_SIZE + 1 });
  const rows = Array.isArray(data) ? data : [];
  const items = rows.slice(0, PAGE_SIZE);

  function setFilter(name, value) {
    setFilters((f) => ({ ...f, [name]: value }));
    setSkip(0);
  }

  return (
    <>
      <h1>Saved plans</h1>
      <p className="lede">Plans already generated, newest first. Open one to see its A, B and C options.</p>

      <section className="panel panel-wide">
        <form className="filters" onSubmit={(e) => e.preventDefault()} aria-label="Filters">
          <div className="field">
            <label htmlFor="p-section">Section</label>
            <SectionSelect id="p-section" value={filters.section_id} onChange={(v) => setFilter("section_id", v)} />
          </div>
          <div className="field">
            <label htmlFor="p-status">Status</label>
            <select id="p-status" value={filters.status} onChange={(e) => setFilter("status", e.target.value)}>
              <option value="">All plans</option>
              <option value="Generated">Generated</option>
              <option value="Superseded">Superseded</option>
            </select>
          </div>
        </form>
      </section>

      {error && <p className="message message-error" role="alert">{error}</p>}

      <section className="panel panel-wide">
        {!data && loading && <p role="status">Loading plans…</p>}
        {data && items.length === 0 && <p>No plans yet. A Planner can create one under Plan a block.</p>}
        {items.length > 0 && (
          <div className="table-wrap">
            <table className="data">
              <caption>Saved plans</caption>
              <thead>
                <tr>
                  <th scope="col">Plan</th>
                  <th scope="col">Section</th>
                  <th scope="col">Recommended window</th>
                  <th scope="col">Traffic impact</th>
                  <th scope="col">Status</th>
                  <th scope="col">Created</th>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => {
                  const best = (p.plans || []).find((o) => o.label === p.recommended) || (p.plans || [])[0];
                  return (
                    <tr key={p.plan_id}>
                      <th scope="row"><Link to={`/plans/${p.plan_id}`}>{p.plan_id}</Link></th>
                      <td>{p.section_id}</td>
                      <td>{best ? formatWindow(best.start, best.end) : "–"}</td>
                      <td>{best ? <ImpactBadge value={best.impact} /> : "–"}</td>
                      <td>
                        {p.status}
                        {p.replanned_from && <div className="muted small">replan of {p.replanned_from}</div>}
                      </td>
                      <td>{formatDate(p.created_at)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        {data && <Pager skip={skip} limit={PAGE_SIZE} count={items.length} hasMore={rows.length > PAGE_SIZE} onSkip={setSkip} busy={loading} />}
      </section>
    </>
  );
}
