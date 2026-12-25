import { useCallback, useState } from "react";
import { getLog } from "../api/client.js";
import { capitalize, formatTime, ROLE_NAMES } from "../format.js";
import { useLoad } from "../hooks/useLoad.js";
import Problem from "./Problem.jsx";
import Table from "./Table.jsx";

const PAGE_SIZE = 50; // same as in backend/routes/log.py

const COLUMNS = {
  Who: (line) => line.user_name || "Unknown email",
  Role: (line) => ROLE_NAMES[line.role] ?? "",
  Clinic: (line) => line.clinic_name,
};

/** The usage log. The server decides which lines this person may see. */
export default function LogTable({ path, show = [] }) {
  const [page, setPage] = useState(1);
  const load = useCallback(() => getLog(path, page), [path, page]);
  const { data, problem } = useLoad(load);
  if (!data) return problem ? <Problem>{problem}</Problem> : <p className="text-soft">Loading.</p>;

  const rows = data.lines.map((line) => ({
    id: line.id,
    cells: [
      <span key="time" className="whitespace-nowrap">
        {formatTime(line.time)}
      </span>,
      ...show.map((column) => COLUMNS[column](line)),
      <span key="action" className={line.action.endsWith("failed") ? "font-semibold text-bad" : ""}>
        {capitalize(line.action)}
      </span>,
      line.detail,
    ],
  }));
  const lastPage = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
  return (
    <>
      <Problem>{problem}</Problem>
      <Table
        label="Usage log"
        columns={["Date and time", ...show, "What happened", "Result"]}
        rows={rows}
        empty="Nothing has been logged yet."
      />
      {lastPage > 1 && (
        <div className="mt-4 flex items-center gap-4">
          <button
            type="button"
            className="btn btn-quiet btn-small"
            disabled={page === 1}
            onClick={() => setPage(page - 1)}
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
            onClick={() => setPage(page + 1)}
          >
            Older
          </button>
        </div>
      )}
    </>
  );
}
