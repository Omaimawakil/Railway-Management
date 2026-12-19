export default function Placeholder({ title, description }) {
  return (
    <>
      <h1>{title}</h1>
      <section className="panel empty">
        <p>{description}</p>
        <p className="muted">This screen is not built yet.</p>
      </section>
    </>
  );
}
