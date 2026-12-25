import { useCallback, useState } from "react";
import { getPatients } from "../api/client.js";
import Page from "../components/Page.jsx";
import Pager from "../components/Pager.jsx";
import Problem from "../components/Problem.jsx";
import Table from "../components/Table.jsx";
import { CLASS_NAMES, formatDate } from "../format.js";
import { useLoad } from "../hooks/useLoad.js";

const PAGE_SIZE = 50; // same as in backend/routes/patients.py

export default function PatientsPage({ clinic }) {
  const [text, setText] = useState("");
  const [query, setQuery] = useState({ search: "", page: 1 });
  const load = useCallback(() => getPatients(query.search, query.page), [query]);
  const { data, problem } = useLoad(load);

  function handleSearch(event) {
    event.preventDefault();
    setQuery({ search: text.trim(), page: 1 });
  }

  const rows = data?.patients.map((patient) => ({
    id: patient.id,
    cells: [
      <a key="name" href={`#/patients/${patient.id}`} className="text-link font-semibold">
        {patient.name}
      </a>,
      patient.number,
      patient.reports,
      formatDate(patient.last_exam),
      CLASS_NAMES[patient.last_label],
    ],
  }));
  return (
    <Page
      title="Patients"
      intro={clinic ? `Records of ${clinic.name}. Only its staff can open them.` : "Only you can open these records."}
    >
      <form role="search" className="mb-5 flex max-w-xl gap-3" onSubmit={handleSearch}>
        <input
          type="search"
          aria-label="Name or patient number"
          placeholder="Name or patient number"
          className="min-h-12 min-w-0 flex-1 border border-bar bg-raised px-3 placeholder:text-soft"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <button type="submit" className="btn">
          Search
        </button>
      </form>
      <Problem>{problem}</Problem>
      {!data && !problem && <p className="text-soft">Loading.</p>}
      {data && (
        <>
          <Table
            label="Patients"
            columns={["Name", "Number", "Reports", "Last scan", "Last result"]}
            rows={rows}
            empty={
              query.search
                ? "No patient matches this search."
                : "No patients yet. Analyze a scan, then choose Save to a patient."
            }
          />
          <Pager
            page={query.page}
            total={data.total}
            pageSize={PAGE_SIZE}
            onChange={(page) => setQuery({ ...query, page })}
          />
        </>
      )}
    </Page>
  );
}
