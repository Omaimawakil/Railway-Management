import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { navFor, roleLabel } from "../auth/roles";
import { Icon } from "./Icons";

function initialsFor(user) {
  const name = (user?.full_name || user?.username || "U").trim();
  const parts = name.split(/\s+/);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return name.slice(0, 2).toUpperCase();
}

export default function Layout() {
  const { user, logout } = useAuth();
  const items = navFor(user);
  const navigate = useNavigate();
  const location = useLocation();
  const [search, setSearch] = useState("");
  const [openAlertsCount, setOpenAlertsCount] = useState(0);

  useEffect(() => {
    if (location.pathname === "/alerts") return;
    let cancelled = false;
    api("/alerts", { params: { status: "Open", limit: 100 } })
      .then((data) => {
        if (!cancelled && Array.isArray(data)) setOpenAlertsCount(data.length);
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [location.pathname]);

  useEffect(() => {
    const theme = localStorage.getItem("thinksync.theme") || "dark";
    const resolved = theme === "system"
      ? (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark")
      : theme;
    document.documentElement.setAttribute("data-theme", resolved);
    document.documentElement.setAttribute("data-compact", localStorage.getItem("thinksync.compact") === "true" ? "true" : "false");
    document.documentElement.setAttribute("data-animations", localStorage.getItem("thinksync.animations") === "false" ? "false" : "true");
  }, []);

  function onSearchSubmit(e) {
    e.preventDefault();
    const q = search.trim();
    if (!q) return;
    if (q.toUpperCase().startsWith("PLAN-")) {
      navigate(`/plans/${encodeURIComponent(q.toUpperCase())}`);
    } else {
      navigate(`/tasks?section_id=${encodeURIComponent(q)}`);
    }
    setSearch("");
  }

  return (
    <div className="shell">
      <aside className="rail">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true" />
          <span className="brand-name">ThinkSync</span>
        </div>
        <nav aria-label="Main">
          <ul className="track-nav">
            {items.map((item) => (
              <li key={item.path}>
                <NavLink to={item.path} end={item.end} className={({ isActive }) => (isActive ? "stop active" : "stop")}>
                  <Icon name={item.icon} size={17} className="stop-icon" />
                  <span>{item.label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <p className="rail-note">Simulated Jharkhand data. Plans are decision support.</p>
      </aside>

      <div className="main">
        <header className="topbar">
          <form className="topbar-search" onSubmit={onSearchSubmit} role="search">
            <Icon name="search" size={16} className="search-icon" />
            <input
              type="search"
              aria-label="Global search"
              placeholder="Jump to section ID or PLAN-ID..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </form>

          <div className="topbar-right">
            <Link to="/alerts" className="bell-btn" aria-label={`Alerts (${openAlertsCount} open)`}>
              <Icon name="alerts" size={18} />
              {openAlertsCount > 0 && <span className="bell-badge">{openAlertsCount}</span>}
            </Link>
            <div className="who">
              <span className="avatar" aria-hidden="true">{initialsFor(user)}</span>
              <div className="who-meta">
                <strong>{user.full_name || user.username}</strong>
                <span className="role-chip">{roleLabel(user)}</span>
              </div>
            </div>
            <button type="button" className="btn btn-quiet" onClick={logout}>Sign out</button>
          </div>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
