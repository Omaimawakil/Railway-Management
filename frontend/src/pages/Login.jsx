import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import TrackDiagram from "../components/TrackDiagram";

export default function Login() {
  const { user, booting, notice, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (booting) return <div className="splash" role="status">Checking your sign-in…</div>;
  if (user) return <Navigate to="/" replace />;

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
    <div className="login">
      <section className="login-hero">
        <h1>ThinkSync</h1>
        <p className="login-tag">Plan maintenance blocks around the trains.</p>
        <TrackDiagram />
        <p className="login-fine">Prototype on simulated Jharkhand railway data.</p>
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
        </form>
      </section>
    </div>
  );
}
