import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <>
      <h1>Page not found</h1>
      <section className="panel empty">
        <p>That address does not match any screen.</p>
        <p><Link to="/">Go to Home</Link></p>
      </section>
    </>
  );
}
