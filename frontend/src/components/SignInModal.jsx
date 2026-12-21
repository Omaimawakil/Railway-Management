import { useEffect, useRef, useState } from "react";
import { useAuth } from "../auth/AuthContext";

export default function SignInModal() {
  const { signInOpen, closeSignInModal, login, notice } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const usernameRef = useRef(null);

  useEffect(() => {
    if (!signInOpen) {
      setUsername("");
      setPassword("");
      setError("");
      setBusy(false);
      return;
    }
    const timer = setTimeout(() => {
      usernameRef.current?.focus();
    }, 0);
    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        closeSignInModal();
      }
    };
    window.addEventListener("keydown", onKeyDown, true);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("keydown", onKeyDown, true);
    };
  }, [signInOpen, closeSignInModal]);

  if (!signInOpen) return null;

  async function submit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(username.trim(), password);
    } catch (e) {
      setError(e.message || "Sign in failed.");
      setBusy(false);
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) closeSignInModal();
      }}
    >
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="signin-modal-title"
      >
        <div className="modal-header">
          <h2 id="signin-modal-title">Sign in</h2>
          <button
            type="button"
            className="modal-close"
            aria-label="Close sign in"
            onClick={closeSignInModal}
          >
            ×
          </button>
        </div>

        <form onSubmit={submit} className="modal-form" noValidate>
          {notice && <p className="message message-info" role="status">{notice}</p>}
          {error && <p className="message message-error" role="alert">{error}</p>}

          <label htmlFor="signin-username">Username</label>
          <input
            ref={usernameRef}
            id="signin-username"
            name="username"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />

          <label htmlFor="signin-password">Password</label>
          <input
            id="signin-password"
            name="password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />

          <button
            type="submit"
            className="btn btn-primary modal-submit"
            disabled={busy || !username.trim() || !password}
          >
            {busy ? "Signing in…" : "Sign in"}
          </button>

          <p className="login-demo-hint">The demo server may take a moment to wake up.</p>
        </form>
      </div>
    </div>
  );
}
