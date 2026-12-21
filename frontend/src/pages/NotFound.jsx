import { Link } from "react-router-dom";
import "../styles/compact-text.css";

export default function NotFound() {
  return (
    <div className="compact-text-page">
      <h1>Page not found</h1>
      <section className="panel empty">
        <p>That address does not match any screen.</p>
        <p><Link to="/">Go to Home</Link></p>
      </section>
    </div>
  );
}
