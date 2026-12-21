import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import LoginTrack from "../components/LoginTrack";
import "../styles/login.css";

export default function Login() {
  const reduce = useReducedMotion();
  const { user, booting, notice, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (booting) return <div className="splash" role="status">Checking your sign-in…</div>;
  if (user && !user.is_guest) return <Navigate to="/" replace />;

  async function submit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(username.trim(), password);
      navigate(location.state?.from || "/", { replace: true });
    } catch (e) {
      setError(e.message);
      setBusy(false);
    }
  }

  return (
    <div className="login-screen">
      <section className="login-intro">
        <div className="login-intro-content">
          <h1 aria-label="Plan maintenance blocks.">
            {["Plan", "maintenance", "blocks"].map((word, i) => (
              <span className="login-word-mask" aria-hidden="true" key={word}>
                <motion.span className="login-word-rise" initial={reduce ? false : { y: "110%" }} animate={{ y: 0 }}
                  transition={{ duration: reduce ? 0 : 0.9, delay: reduce ? 0 : i * 0.09, ease: [0.16, 1, 0.3, 1] }}>{word}</motion.span>
                {i === 2 && <motion.span className="login-word-rise login-period" initial={reduce ? false : { y: "110%" }} animate={{ y: 0 }}
                  transition={{ duration: reduce ? 0 : 0.9, delay: reduce ? 0 : 0.27, ease: [0.16, 1, 0.3, 1] }}>.</motion.span>}
              </span>
            ))}
          </h1>
          <LoginTrack />
        </div>
      </section>

      <section className="login-panel">
        <form onSubmit={submit} className="login-form" noValidate>
          <h2>Sign in</h2>
          {notice && <p className="message message-info" role="status">{notice}</p>}
          {error && <p className="message message-error" role="alert">{error}</p>}

          <label htmlFor="username">Username</label>
          <input id="username" name="username" autoComplete="username" value={username}
                 onChange={(e) => setUsername(e.target.value)} required autoFocus />

          <label htmlFor="password">Password</label>
          <input id="password" name="password" type="password" autoComplete="current-password" value={password}
                 onChange={(e) => setPassword(e.target.value)} required />

          <button type="submit" className="btn btn-primary" disabled={busy || !username.trim() || !password}>
            {busy ? "Signing in…" : "Sign in"}
          </button>

          <p className="login-demo-hint">The demo server may take a moment to wake up.</p>
        </form>
      </section>
      <footer className="login-footer">Model on Simulated Jharkhand railway data</footer>
    </div>
  );
}
