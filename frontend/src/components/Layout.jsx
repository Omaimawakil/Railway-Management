import { useEffect, useRef, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { navFor, roleLabel } from "../auth/roles";
import { Icon } from "./Icons";
import SignInModal from "./SignInModal";
import HomeIntro from "./HomeIntro";
import "../styles/shell.css";

const MENU_ORDER = ["/", "/health", "/tasks", "/traffic", "/resources", "/optimize", "/alerts", "/reports", "/blocks", "/settings"];

export default function Layout() {
  const reduce = useReducedMotion();
  const railTransition = { duration: reduce ? 0 : 0.25, ease: [0.16, 1, 0.3, 1] };
  const { user, isGuest, booting, notice, clearNotice, openSignInModal, logout } = useAuth();
  const items = navFor(user).filter((item) => MENU_ORDER.includes(item.path))
    .sort((a, b) => MENU_ORDER.indexOf(a.path) - MENU_ORDER.indexOf(b.path));
  const location = useLocation();
  const home = location.pathname === "/";
  const isSmallScreen = () => home ? window.innerWidth < 1024 : window.innerWidth <= 860;
  const [mobile, setMobile] = useState(isSmallScreen);
  const [railOpen, setRailOpen] = useState(() => !isSmallScreen());
  const toggleRef = useRef(null);
  const railRef = useRef(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", "dark");
    document.documentElement.setAttribute("data-compact", localStorage.getItem("thinksync.compact") === "true" ? "true" : "false");
    document.documentElement.setAttribute("data-animations", localStorage.getItem("thinksync.animations") === "false" ? "false" : "true");
  }, []);

  useEffect(() => {
    const resize = () => {
      const nextMobile = isSmallScreen();
      if (nextMobile !== mobile) { setMobile(nextMobile); setRailOpen(!nextMobile); }
    };
    resize();
    window.addEventListener("resize", resize);
    return () => window.removeEventListener("resize", resize);
  }, [mobile, home]);

  useEffect(() => {
    if (!railOpen) return;
    if (mobile) railRef.current?.querySelector("a")?.focus();
    const keydown = (event) => {
      if (event.key === "Escape") { setRailOpen(false); toggleRef.current?.focus(); }
      if (event.key === "Tab" && mobile) {
        const links = [...(railRef.current?.querySelectorAll("a") || [])];
        if (!links.length) return;
        if (event.shiftKey && document.activeElement === links[0]) { event.preventDefault(); toggleRef.current?.focus(); }
        else if (event.shiftKey && document.activeElement === toggleRef.current) { event.preventDefault(); links.at(-1)?.focus(); }
        else if (!event.shiftKey && document.activeElement === links.at(-1)) { event.preventDefault(); toggleRef.current?.focus(); }
        else if (!event.shiftKey && document.activeElement === toggleRef.current) { event.preventDefault(); links[0]?.focus(); }
      }
    };
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  }, [railOpen, mobile]);

  function closeDrawer() {
    setRailOpen(false);
    toggleRef.current?.focus();
  }

  if (booting) return <div className="splash" role="status">Loading…</div>;

  return (
    <div className={`app-shell${home ? " home-shell" : ""}${railOpen ? " rail-open" : " rail-closed"}`}>
      {mobile && railOpen && <button className="rail-backdrop" aria-label="Close navigation" onClick={closeDrawer} />}
      <motion.aside id="app-sidebar" ref={railRef} className="app-sidebar" aria-hidden={!railOpen}
        initial={false} animate={{ x: railOpen ? 0 : "-100%" }} transition={railTransition}
        style={{ pointerEvents: railOpen ? "auto" : "none" }}>
        <nav aria-label="Main">
          <ul className="track-nav">
            {items.map((item, index) => (
              <motion.li key={item.path} initial={false} animate={{ opacity: railOpen ? 1 : 0, x: railOpen || reduce ? 0 : -8 }}
                transition={{ ...railTransition, delay: railOpen && !reduce ? index * 0.018 : 0 }}>
                <NavLink to={item.path} tabIndex={railOpen ? undefined : -1} onClick={() => { if (mobile) closeDrawer(); }} end={item.end} className={({ isActive }) => (isActive ? "stop active" : "stop")}>
                  <Icon name={item.icon} size={17} className="stop-icon" />
                  <span>{item.label}</span>
                </NavLink>
              </motion.li>
            ))}
          </ul>
        </nav>
      </motion.aside>

      <motion.div className="main" initial={false} animate={{ marginLeft: !mobile && railOpen ? (home ? 174 : 242) : 0 }} transition={railTransition}>
        <header className="topbar">
          <button type="button" className="rail-toggle" ref={toggleRef} aria-label="Toggle navigation"
            aria-expanded={railOpen} aria-controls="app-sidebar" onClick={() => setRailOpen((open) => !open)}>
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M3 6h18M3 12h18M3 18h18" /></svg>
          </button>

          <div className="topbar-right">
            {(!home || isGuest) && <span className="role-chip">{isGuest ? "Viewer (read-only)" : roleLabel(user)}</span>}
            {!home && <button type="button" className="btn btn-quiet" onClick={isGuest ? openSignInModal : logout}
              aria-description={isGuest ? undefined : (user?.full_name || user?.username)}>
              {isGuest ? "Sign in" : "Sign out"}
            </button>}
          </div>
        </header>
        <main className="content">
          {notice && (
            <div className="message message-info auth-notice" role="status">
              <span>{notice}</span>
              <button
                type="button"
                className="auth-notice-close"
                aria-label="Dismiss notice"
                onClick={clearNotice}
              >
                ×
              </button>
            </div>
          )}
          <Outlet />
        </main>
      </motion.div>
      {home && <HomeIntro actions={isGuest || !user ? (
        <button type="button" className="btn btn-quiet home-sign-in" onClick={openSignInModal}>Sign in</button>
      ) : (<>
        <span className="role-chip">{roleLabel(user)}</span>
        <button type="button" className="btn btn-quiet home-sign-in" onClick={logout}
          aria-description={user?.full_name || user?.username}>Sign out</button>
      </>)} />}
      <SignInModal />
    </div>
  );
}
