import { useState } from "react";
import { capabilitiesFor, roleLabel } from "../auth/roles";
import { Icon } from "../components/Icons";
import { useApi } from "../hooks/useApi";

export default function Settings() {
  const { data: user, loading, error } = useApi("/auth/me");
  const [theme, setTheme] = useState(() => localStorage.getItem("thinksync.theme") === "light" ? "light" : "dark");

  function changeTheme(value) {
    setTheme(value);
    localStorage.setItem("thinksync.theme", value);
    document.documentElement.setAttribute("data-theme", value);
  }

  return <>
    <div className="page-header"><div className="page-header-left"><div className="page-header-icon"><Icon name="settings" size={22} /></div>
      <div><h1>Settings</h1><p className="lede">Your profile and display preferences.</p></div>
    </div></div>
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
    <section className="panel panel-wide"><h2>Appearance</h2>
      <div className="tabs" role="group" aria-label="Theme">
        {["dark", "light"].map((value) => <button key={value} type="button" className={`tab${theme === value ? " tab-active" : ""}`}
          aria-pressed={theme === value} onClick={() => changeTheme(value)}>{value === "dark" ? "Dark" : "Light"}</button>)}
      </div>
    </section>
  </>;
}
