export default function NotAllowed({ message }) {
  return (
    <>
      <h1>Not available for your role</h1>
      <section className="panel empty">
        <p>{message || "Your role cannot open this screen."}</p>
      </section>
    </>
  );
}
