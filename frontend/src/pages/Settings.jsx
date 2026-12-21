import { capabilitiesFor, roleLabel } from "../auth/roles";
import { useApi } from "../hooks/useApi";
import "../styles/compact-text.css";

export default function Settings() {
  const { data: user, loading, error } = useApi("/auth/me");
  return <div className="compact-text-page">
    {loading && <p role="status">Loading profile…</p>}
    {error && <p className="message message-error" role="alert">{error}</p>}
    {!loading && !error && !user && <p>No profile returned.</p>}
    {!loading && !error && user && <div className="dash-grid-2">
      <section className="panel panel-wide"><h2>Profile</h2>
        <dl className="stats">
          {user.full_name && <div><dt>Full name</dt><dd>{user.full_name}</dd></div>}
          <div><dt>Username</dt><dd className="mono">{user.username}</dd></div>
          <div><dt>Role</dt><dd><span className="badge sev-info">{roleLabel(user)}</span></dd></div>
          {user.department && <div><dt>Department</dt><dd>{user.department}</dd></div>}
        </dl>
      </section>
      <section className="panel panel-wide"><h2>What your role can do</h2>
        <ul className="plain-list">{capabilitiesFor(user).map((item) => <li key={item}>{item}</li>)}</ul>
      </section>
    </div>}
    <section className="panel panel-wide">
      <h2>User roles</h2>
      <p className="muted">What each type of user can do in ThinkSync.</p>
      <div className="table-wrap">
        <table className="data">
          <thead><tr>
            <th scope="col">Role</th><th scope="col">Who it is for</th>
            <th scope="col">What they can do</th><th scope="col">What they cannot do</th>
          </tr></thead>
          <tbody>
            <tr>
              <th scope="row"><span className="badge sev-info">Admin</span></th>
              <td>Project team or system owner</td>
              <td>View all data<br />Plan and replan blocks<br />Update tasks and acknowledge alerts</td>
              <td>No restrictions</td>
            </tr>
            <tr>
              <th scope="row"><span className="badge sev-info">Planner</span></th>
              <td>Maintenance planners</td>
              <td>Generate and compare plans<br />Replan when conditions change<br />Update task statuses</td>
              <td>Create users or manage settings</td>
            </tr>
            <tr>
              <th scope="row"><span className="badge sev-info">Viewer</span></th>
              <td>Demo visitors and read-only users</td>
              <td>View dashboards and data<br />Browse tasks, sections and plans</td>
              <td>Plan or replan blocks<br />Update tasks or acknowledge alerts<br />Create users</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>;
}
