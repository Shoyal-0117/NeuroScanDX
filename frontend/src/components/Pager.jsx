/** Buttons to move through a long list. Shows nothing when everything fits on one page. */
export default function Pager({ page, total, pageSize, onChange }) {
  const lastPage = Math.max(1, Math.ceil(total / pageSize));
  if (lastPage === 1) return null;
  return (
    <div className="mt-4 flex items-center gap-4">
      <button
        type="button"
        className="btn btn-quiet btn-small"
        disabled={page === 1}
        onClick={() => onChange(page - 1)}
      >
        Newer
      </button>
      <span className="text-soft">
        Page {page} of {lastPage}
      </span>
      <button
        type="button"
        className="btn btn-quiet btn-small"
        disabled={page >= lastPage}
        onClick={() => onChange(page + 1)}
      >
        Older
      </button>
    </div>
  );
}
