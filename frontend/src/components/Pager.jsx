// Previous / Next buttons. Pass `total` when the server tells it, otherwise `hasMore`.
export default function Pager({ skip, limit, count, total, hasMore, onSkip, busy }) {
  const hasNext = total !== undefined && total !== null ? skip + limit < total : !!hasMore;
  const from = count ? skip + 1 : 0;
  const to = skip + count;
  const summary = total !== undefined && total !== null
    ? `Showing ${from}–${to} of ${total}`
    : `Showing ${from}–${to}`;

  return (
    <div className="pager">
      <button type="button" className="btn btn-quiet" disabled={busy || skip <= 0} onClick={() => onSkip(Math.max(0, skip - limit))}>
        Previous
      </button>
      <button type="button" className="btn btn-quiet" disabled={busy || !hasNext} onClick={() => onSkip(skip + limit)}>
        Next
      </button>
      <span className="muted" role="status">{summary}</span>
    </div>
  );
}
