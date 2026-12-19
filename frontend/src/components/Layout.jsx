import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { navFor, roleLabel } from "../auth/roles";

export default function Layout() {
  const { user, logout } = useAuth();
  const items = navFor(user);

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
                  <span className="stop-node" aria-hidden="true" />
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
          <div className="who">
            <strong>{user.full_name || user.username}</strong>
            <span className="role-chip">{roleLabel(user)}</span>
          </div>
          <button type="button" className="btn btn-quiet" onClick={logout}>Sign out</button>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
