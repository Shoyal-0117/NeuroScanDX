import { useCallback, useState } from "react";
import { getLog } from "../api/client.js";
import { capitalize, formatTime, ROLE_NAMES } from "../format.js";
import { useLoad } from "../hooks/useLoad.js";
import Pager from "./Pager.jsx";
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
      <span key="time" className="lg:whitespace-nowrap">
        {formatTime(line.time)}
      </span>,
      ...show.map((column) => COLUMNS[column](line)),
      <span key="action" className={line.action.endsWith("failed") ? "font-semibold text-bad" : ""}>
        {capitalize(line.action)}
      </span>,
      line.detail,
    ],
  }));
  return (
    <>
      <Problem>{problem}</Problem>
      <Table
        label="Usage log"
        columns={["Date and time", ...show, "What happened", "Result"]}
        rows={rows}
        empty="Nothing has been logged yet."
      />
      <Pager page={page} total={data.total} pageSize={PAGE_SIZE} onChange={setPage} />
    </>
  );
}
