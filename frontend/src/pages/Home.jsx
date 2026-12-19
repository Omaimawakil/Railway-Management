import { useEffect, useState } from "react";
import { API_URL, api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { capabilitiesFor, roleLabel } from "../auth/roles";

export default function Home() {
  const { user } = useAuth();
  const [server, setServer] = useState({ state: "checking", message: "" });

  useEffect(() => {
    let cancelled = false;
    api("/health", { auth: false })
      .then(() => !cancelled && setServer({ state: "up", message: "" }))
      .catch((e) => !cancelled && setServer({ state: "down", message: e.message }));
    return () => { cancelled = true; };
  }, []);

  return (
    <>
      <h1>Hello, {user.full_name || user.username}</h1>
      <p className="lede">You are signed in as {roleLabel(user)}.</p>

      <section className="panel">
        <h2>What you can do here</h2>
        <ul className="plain-list">
          {capabilitiesFor(user).map((line) => <li key={line}>{line}</li>)}
        </ul>
      </section>

      <section className="panel">
        <h2>Server</h2>
        {server.state === "checking" && <p role="status">Checking the server…</p>}
        {server.state === "up" && <p className="status-ok" role="status">Connected to {API_URL}</p>}
        {server.state === "down" && <p className="status-bad" role="alert">{server.message}</p>}
      </section>
    </>
  );
}
