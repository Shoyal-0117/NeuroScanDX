import { getClinic } from "../api/client.js";
import LogTable from "../components/LogTable.jsx";
import Machines from "../components/Machines.jsx";
import Page from "../components/Page.jsx";
import Problem from "../components/Problem.jsx";
import Status from "../components/Status.jsx";
import Table from "../components/Table.jsx";
import { formatDate, ROLE_NAMES } from "../format.js";
import { useLoad } from "../hooks/useLoad.js";

export default function ClinicPage() {
  const { data, problem } = useLoad(getClinic);
  if (!data) {
    return (
      <Page title="My clinic">
        {problem ? <Problem>{problem}</Problem> : <p className="text-soft">Loading.</p>}
      </Page>
    );
  }
  const { clinic, join_code, members } = data;
  const staff = members.map((member) => ({
    id: member.id,
    cells: [
      member.name,
      ROLE_NAMES[member.role] + (member.manages_clinic ? ", manager" : ""),
      member.id_number,
      <Status key="status" value={member.status} />,
    ],
  }));
  return (
    <Page
      title={clinic.name}
      intro={`Registration ${clinic.registration_number}, registered on this site ${formatDate(clinic.created_at)}`}
    >
      <div className="flex flex-wrap items-center gap-x-14 gap-y-4 bg-panel px-5 py-5 lg:px-6.5">
        <div>
          <p className="text-soft">Code for your staff</p>
          <p className="text-[30px] font-bold tracking-[0.08em]">{join_code}</p>
        </div>
        <p className="max-w-[44ch] text-soft">
          Share it only with people who work here. They enter it when they sign up, and an admin
          still approves each one.
        </p>
      </div>
      <h2 className="mt-10 mb-3">Staff</h2>
      <Table label="Staff" columns={["Name", "Role", "Registration", "Status"]} rows={staff} />
      <h2 className="mt-10 mb-3">MRI machines</h2>
      <Machines />
      <h2 className="mt-10 mb-3">Clinic log</h2>
      <LogTable path="/clinic/log" show={["Who"]} />
    </Page>
  );
}
